"""Phase 5 — Stage 3A tests: Experimental Data Foundation.

Covers CSV/JSON import, content sniffing, unit conversion, row-level validation,
duplicate detection, file/row limits, RBAC, approval/rejection/correction workflows,
approved-record immutability, audit logs, raw-payload preservation, Alembic
upgrade/downgrade/upgrade round-trip on a temp DB, and non-interference with the
active synthetic ML model & recommendation engine.
"""

import contextlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import pytest

from app.database.session import SessionLocal
from app.ml.model_manager import ml_manager
from app.models.experimental import (
    DataAuditLog,
    ExperimentalDataRecord,
    ExperimentalImportBatch,
)
from app.services.experimental_data_service import MAX_IMPORT_FILE_BYTES, MAX_IMPORT_ROWS


def _cleanup_batch(batch_id: int):
    with SessionLocal() as db:
        b = db.query(ExperimentalImportBatch).filter_by(id=batch_id).first()
        if b:
            db.delete(b)
            db.commit()


def test_import_schema_and_rbac(client, user_headers, admin_headers):
    # Unauthenticated -> 401
    assert client.get("/api/admin/experimental-data/schema").status_code == 401
    # Regular user -> 403
    assert client.get("/api/admin/experimental-data/schema", headers=user_headers).status_code == 403
    assert client.get("/api/admin/experimental-data/batches", headers=user_headers).status_code == 403
    assert (
        client.post(
            "/api/admin/experimental-data/import",
            files={"file": ("test.csv", b"material_code,property_name\nLDPE,otr\n", "text/csv")},
            headers=user_headers,
        ).status_code
        == 403
    )

    # Admin -> 200
    r = client.get("/api/admin/experimental-data/schema", headers=admin_headers)
    assert r.status_code == 200, r.text
    schema = r.json()
    assert "otr" in schema["supported_properties"]
    assert "wvtr" in schema["supported_properties"]
    assert schema["limits"]["max_rows_per_batch"] == MAX_IMPORT_ROWS
    assert "NOT automatically certify" in schema["review_disclaimer"]


def test_valid_csv_import_unit_conversion_duplicates_and_audit(client, admin_headers):
    csv_text = (
        "material_code,property_name,measured_value,unit,test_standard,test_temperature_c,"
        "test_relative_humidity_pct,thickness_um,sample_id,experiment_group_id,replicate_id,"
        "measurement_date,lab_organization,source_reference,measurement_uncertainty,notes\n"
        # Valid complete OTR in cm3/100in2_day (converted to cm3/m2_day_atm by ×15.500031)
        "PET,otr,2.0,cm3/100in2_day,ASTM D3985,23,0,25,S-001,GRP-A,R1,2026-01-15,Test Lab,LAB-REP-01,±0.1,clean\n"
        # Valid incomplete WVTR (missing test_relative_humidity_pct & sample_id & group_id)
        "LDPE,wvtr,12.5,g/m2_day,ASTM F1249,38,,50,,,,2026-01-16,Test Lab,LAB-REP-02,,partial\n"
        # Invalid row (bad unit + out of bounds RH + synthetic origin) — MUST be preserved, not dropped
        "LDPE,otr,10.0,liters/year,ASTM D3985,23,120,25,S-002,GRP-A,R1,2026-01-16,Test Lab,LAB-REP-03,,bad\n"
        # In-batch duplicate of row 1
        "PET,otr,2.0,cm3/100in2_day,ASTM D3985,23,0,25,S-001,GRP-A,R1,2026-01-15,Test Lab,LAB-REP-01,±0.1,dup\n"
        # Forbidden synthetic data_origin row
        "PET,otr,5.0,cm3/m2_day_atm,ASTM D3985,23,0,25,S-003,GRP-B,R1,2026-01-15,Test Lab,LAB-REP-04,,mix\n"
    )
    # Deliberately upload CSV bytes with wrong .json extension to verify content sniffing
    # Note: we append data_origin check via JSON in next test, here row 5 uses standard columns:
    r = client.post(
        "/api/admin/experimental-data/import",
        files={"file": ("misleading_name.json", csv_text.encode("utf-8"), "application/json")},
        data={"source_organization": "Test Lab", "source_reference": "LAB-BATCH-1"},
        headers=admin_headers,
    )
    assert r.status_code == 201, r.text
    payload = r.json()
    batch = payload["batch"]
    recs = payload["records"]
    bid = batch["id"]

    try:
        assert batch["content_format"] == "csv"
        assert batch["original_filename"] == "misleading_name.json"
        assert batch["total_rows"] == 5
        assert batch["invalid_rows"] == 1
        assert batch["valid_incomplete_rows"] == 1
        assert batch["duplicate_rows"] == 1

        row1 = recs[0]
        assert row1["validation_status"] == "valid_for_review"
        assert row1["normalized_unit"] == "cm3/m2_day_atm"
        assert row1["normalized_value"] == pytest.approx(31.000062, abs=1e-4)
        assert row1["conversion_factor_applied"] == pytest.approx(15.500031, abs=1e-5)
        assert row1["raw_payload_json"]["measured_value"] == "2.0"
        assert row1["raw_payload_json"]["unit"] == "cm3/100in2_day"

        row2 = recs[1]
        assert row2["validation_status"] == "valid_incomplete"
        assert "test_relative_humidity_pct" in row2["missing_fields"]
        assert "sample_id" in row2["missing_fields"]

        row3 = recs[2]
        assert row3["validation_status"] == "invalid"
        assert len(row3["validation_errors"]) >= 2

        row4 = recs[3]
        assert row4["is_duplicate"] is True
        assert row4["duplicate_of_record_id"] == row1["id"]

        # Approve row 1 -> OK; cannot re-approve, reject, or correct approved row (409)
        app_r = client.post(
            f"/api/admin/experimental-data/records/{row1['id']}/approve",
            json={"reason": "Checked against lab certificate."},
            headers=admin_headers,
        )
        assert app_r.status_code == 200, app_r.text
        assert app_r.json()["review_status"] == "approved"

        assert (
            client.post(
                f"/api/admin/experimental-data/records/{row1['id']}/approve",
                json={"reason": "Duplicate approve"},
                headers=admin_headers,
            ).status_code
            == 409
        )
        assert (
            client.post(
                f"/api/admin/experimental-data/records/{row1['id']}/reject",
                json={"reason": "Try reject approved"},
                headers=admin_headers,
            ).status_code
            == 409
        )
        assert (
            client.put(
                f"/api/admin/experimental-data/records/{row1['id']}/correct",
                json={"reason": "Try overwrite approved", "updates": {"measured_value": 9.9}},
                headers=admin_headers,
            ).status_code
            == 409
        )

        # Incomplete row cannot be approved without reason, CAN be approved with acknowledgment reason
        assert (
            client.post(
                f"/api/admin/experimental-data/records/{row2['id']}/approve",
                json={},
                headers=admin_headers,
            ).status_code
            == 422
        )
        assert (
            client.post(
                f"/api/admin/experimental-data/records/{row2['id']}/approve",
                json={"reason": "Accepted incomplete for archival staging only."},
                headers=admin_headers,
            ).status_code
            == 200
        )

        # Invalid row CANNOT be approved
        assert (
            client.post(
                f"/api/admin/experimental-data/records/{row3['id']}/approve",
                json={"reason": "Trying anyway"},
                headers=admin_headers,
            ).status_code
            == 422
        )

        # Auditable correction fixes row 3 while preserving original raw_payload_json untouched!
        corr = client.put(
            f"/api/admin/experimental-data/records/{row3['id']}/correct",
            json={
                "reason": "Fixed unit typo and RH entry from original PDF certificate.",
                "updates": {"unit": "cm3/m2_day_atm", "test_relative_humidity_pct": 0},
            },
            headers=admin_headers,
        )
        assert corr.status_code == 200, corr.text
        corr_rec = corr.json()
        assert corr_rec["validation_status"] == "valid_for_review"
        assert corr_rec["raw_payload_json"]["unit"] == "liters/year"
        assert corr_rec["raw_payload_json"]["test_relative_humidity_pct"] == "120"

        # Reject duplicate row 4 requires reason >= 5 chars
        assert (
            client.post(
                f"/api/admin/experimental-data/records/{row4['id']}/reject",
                json={"reason": "dup"},
                headers=admin_headers,
            ).status_code
            == 422
        )
        rej = client.post(
            f"/api/admin/experimental-data/records/{row4['id']}/reject",
            json={"reason": "Exact duplicate of row 1 specimen S-001."},
            headers=admin_headers,
        )
        assert rej.status_code == 200
        assert rej.json()["review_status"] == "rejected"

        # Verify audit logs recorded all actions
        detail = client.get(f"/api/admin/experimental-data/batches/{bid}", headers=admin_headers).json()
        actions = {log["action"] for log in detail["audit_logs"]}
        assert {"batch_imported", "record_approved", "record_corrected", "record_rejected"}.issubset(actions)

        # Verify active ML model remains strictly SYNTHETIC_DEMO_DATA
        assert ml_manager.get_model_info()["data_source_type"] == "SYNTHETIC_DEMO_DATA"
    finally:
        _cleanup_batch(bid)


def test_valid_json_import_forbidden_origin_and_cross_batch_duplicate(client, admin_headers):
    json_payload = [
        {
            "material_code": "PP",
            "property_name": "seal_temp",
            "measured_value": 248.0,
            "unit": "F",
            "test_standard": "ASTM F2029",
            "sample_id": "PP-SEAL-99",
            "experiment_group_id": "EXP-G9",
            "replicate_id": "R1",
            "measurement_date": "2026-02-01",
            "lab_organization": "Seal Lab",
            "source_reference": "SL-2026-9",
        },
        {
            "material_code": "PP",
            "property_name": "otr",
            "measured_value": 100.0,
            "unit": "cm3/m2_day_atm",
            "data_origin": "synthetic",
        },
        {
            "material_code": "PP",
            "property_name": "otr",
            "measured_value": 100.0,
            "unit": "cm3/m2_day_atm",
            "measurement_date": "2099-01-01",
        },
    ]
    r1 = client.post(
        "/api/admin/experimental-data/import",
        files={"file": ("batch1.json", json.dumps(json_payload).encode("utf-8"), "application/json")},
        headers=admin_headers,
    )
    assert r1.status_code == 201, r1.text
    b1 = r1.json()["batch"]["id"]
    b2 = None
    try:
        recs = r1.json()["records"]
        assert recs[0]["normalized_value"] == pytest.approx(120.0, abs=0.01)
        assert recs[0]["normalized_unit"] == "C"
        assert recs[1]["validation_status"] == "invalid"
        assert any("synthetic" in e.lower() for e in recs[1]["validation_errors"])
        assert recs[2]["validation_status"] == "invalid"
        assert any("future" in e.lower() for e in recs[2]["validation_errors"])

        # Cross-batch duplicate detection
        r2 = client.post(
            "/api/admin/experimental-data/import",
            files={"file": ("batch2.json", json.dumps([json_payload[0]]).encode("utf-8"), "application/json")},
            headers=admin_headers,
        )
        assert r2.status_code == 201
        b2 = r2.json()["batch"]["id"]
        assert r2.json()["records"][0]["is_duplicate"] is True
        assert r2.json()["records"][0]["duplicate_of_record_id"] == recs[0]["id"]
    finally:
        if b2:
            _cleanup_batch(b2)
        _cleanup_batch(b1)


def test_malformed_files_and_import_limits(client, admin_headers):
    # Empty file
    assert (
        client.post(
            "/api/admin/experimental-data/import",
            files={"file": ("empty.csv", b"", "text/csv")},
            headers=admin_headers,
        ).status_code
        == 422
    )
    # Binary file disguised as .csv
    assert (
        client.post(
            "/api/admin/experimental-data/import",
            files={"file": ("fake.csv", b"\x89PNG\r\n\x1a\n\x00\x00\x00", "text/csv")},
            headers=admin_headers,
        ).status_code
        == 422
    )
    # Malformed JSON
    assert (
        client.post(
            "/api/admin/experimental-data/import",
            files={"file": ("broken.json", b"{not valid json", "application/json")},
            headers=admin_headers,
        ).status_code
        == 422
    )
    # Oversized file (> 2 MB) -> 413
    oversized = b"[" + b"{}," * (MAX_IMPORT_FILE_BYTES // 3 + 10) + b"{}]"
    assert (
        client.post(
            "/api/admin/experimental-data/import",
            files={"file": ("huge.json", oversized, "application/json")},
            headers=admin_headers,
        ).status_code
        == 413
    )
    # Too many rows (> 500) -> 422
    too_many = [
        {"material_code": "LDPE", "property_name": "otr", "measured_value": 100, "unit": "cm3/m2_day_atm"}
        for _ in range(MAX_IMPORT_ROWS + 1)
    ]
    assert (
        client.post(
            "/api/admin/experimental-data/import",
            files={"file": ("many.json", json.dumps(too_many).encode("utf-8"), "application/json")},
            headers=admin_headers,
        ).status_code
        == 422
    )


def test_alembic_migration_upgrade_downgrade_roundtrip_on_temp_db():
    """Verify the Stage 3A migration upgrades, downgrades cleanly, and re-upgrades
    without touching the real project database.
    """
    backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    with tempfile.TemporaryDirectory() as tmp:
        db_path = os.path.join(tmp, "migration_test.db")
        env = dict(os.environ)
        env["DATABASE_URL"] = f"sqlite:///{db_path.replace(os.sep, '/')}"
        env["SECRET_KEY"] = "test-migration-secret-key-at-least-32-chars-long"
        env["DEFAULT_ADMIN_PASSWORD"] = "MigrationTestAdmin!2026"

        def _run_alembic(*args):
            res = subprocess.run(
                [sys.executable, "-m", "alembic", *args],
                cwd=backend_dir,
                env=env,
                capture_output=True,
                text=True,
            )
            assert res.returncode == 0, f"alembic {args} failed:\n{res.stderr}\n{res.stdout}"

        _run_alembic("upgrade", "head")
        with contextlib.closing(sqlite3.connect(db_path)) as con:
            tables_up = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        assert {"experimental_import_batches", "experimental_data_records", "data_audit_logs"}.issubset(tables_up)

        _run_alembic("downgrade", "422ac6851b21")
        with contextlib.closing(sqlite3.connect(db_path)) as con:
            tables_down = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        assert "experimental_import_batches" not in tables_down
        assert "experimental_data_records" not in tables_down
        assert "data_audit_logs" not in tables_down
        # Original tables stay intact
        assert "packaging_materials" in tables_down
        assert "recommendation_sessions" in tables_down

        _run_alembic("upgrade", "head")
        with contextlib.closing(sqlite3.connect(db_path)) as con:
            tables_reup = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        assert {"experimental_import_batches", "experimental_data_records", "data_audit_logs"}.issubset(tables_reup)
