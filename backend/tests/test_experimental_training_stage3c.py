"""Phase 5 — Stage 3C tests: Isolated Experimental Regression Training & Evaluation.

All temporary records and model artifacts are isolated to temp dirs and cleaned
up strictly in `finally` so the real DB and active SYNTHETIC_DEMO_DATA model are
never polluted or modified.
"""

import json
from pathlib import Path
import tempfile
import numpy as np
import pytest

from app.database.session import SessionLocal
from app.ml.experimental_trainer import (
    _build_laboratory_coverage,
    _build_material_generalization_summary,
    _build_validation_summary,
    _compute_regression_metrics,
    _select_feature_columns,
    get_training_run_detail,
    list_training_runs,
    train_experimental_property_model,
)
from app.ml.model_manager import ml_manager
from app.models.experimental import DataAuditLog, ExperimentalImportBatch
from app.models.user import User


def _build_synthetic_test_fixture_rows(property_name: str = "otr", n_groups: int = 12, reps_per_group: int = 10):
    """In-test ONLY fixture rows (deleted in finally; NEVER treated as real lab data)."""
    mats = [
        ("PET", 30.0),
        ("LDPE", 2500.0),
        ("PP", 1400.0),
        ("HDPE", 950.0),
    ]
    rows = []
    unit = "um" if property_name == "thickness" else "cm3/m2_day_atm"
    std = "ASTM D6988" if property_name == "thickness" else "ASTM D3985"
    for g in range(n_groups):
        mat_code, base_val = mats[g % len(mats)]
        temp = 20.0 + (g % 3) * 5.0
        rh = 0.0 if g % 2 == 0 else 50.0
        thick = 25.0 + (g % 4) * 10.0
        for r in range(reps_per_group):
            val = base_val * (1.0 + 0.02 * (temp - 20.0)) * (25.0 / thick) + (r * 0.5)
            rows.append({
                "material_code": mat_code,
                "property_name": property_name,
                "measured_value": round(val if property_name != "thickness" else (thick + r * 0.1), 3),
                "unit": unit,
                "test_standard": std,
                "test_temperature_c": temp,
                "test_relative_humidity_pct": rh,
                "thickness_um": thick,
                "sample_id": f"FIX-S-{property_name}-{g}",
                "experiment_group_id": f"FIX-G-{property_name}-{g}",
                "replicate_id": f"R{r + 1}",
                "measurement_date": "2026-01-15",
                "lab_organization": "Fixture Lab A" if g % 2 == 0 else "Fixture Lab B",
                "source_reference": f"FIX-REF-{g}",
                "measurement_uncertainty": "±1%",
            })
    return rows


def _seed_and_approve(client, admin_headers, rows: list[dict]) -> int:
    r = client.post(
        "/api/admin/experimental-data/import",
        files={"file": ("fixture.json", json.dumps(rows).encode("utf-8"), "application/json")},
        headers=admin_headers,
    )
    assert r.status_code == 201, r.text
    bid = r.json()["batch"]["id"]
    for rec in r.json()["records"]:
        ar = client.post(
            f"/api/admin/experimental-data/records/{rec['id']}/approve",
            json={"reason": "In-test Stage 3C fixture approval."},
            headers=admin_headers,
        )
        assert ar.status_code == 200, ar.text
    return bid


def _cleanup_batch_and_run_logs(bid: int, run_ids: list[str] | None = None):
    with SessionLocal() as db:
        b = db.query(ExperimentalImportBatch).filter_by(id=bid).first()
        if b:
            db.delete(b)
        if run_ids:
            logs = db.query(DataAuditLog).filter_by(action="experimental_model_trained").all()
            for log in logs:
                if (log.after_json or {}).get("run_id") in set(run_ids):
                    db.delete(log)
        db.commit()


def test_stage3c_rbac_and_empty_readiness_refuses_forced_training(client, user_headers, admin_headers):
    assert client.get("/api/admin/experimental-data/training/readiness").status_code == 401
    assert client.get("/api/admin/experimental-data/training/readiness", headers=user_headers).status_code == 403
    assert client.post("/api/admin/experimental-data/training/run/otr", headers=user_headers).status_code == 403
    assert client.get("/api/admin/experimental-data/training/runs", headers=user_headers).status_code == 403

    # With 0 experimental rows in live DB, ALL 9 properties MUST report not_trainable
    rd = client.get("/api/admin/experimental-data/training/readiness", headers=admin_headers)
    assert rd.status_code == 200, rd.text
    items = rd.json()
    assert len(items) == 9
    assert all(i["training_status"] == "not_trainable" for i in items)
    assert all(i["scientific_validation_readiness"] == "not_established" for i in items)

    # Attempting to train without eligible data MUST fail with HTTP 422 (no forced training!)
    attempt = client.post("/api/admin/experimental-data/training/run/otr", headers=admin_headers)
    assert attempt.status_code == 422
    assert "not trainable" in attempt.json()["detail"].lower()

    # Path traversal attempt on run_id -> 404
    assert client.get("/api/admin/experimental-data/training/runs/..%2F..%2Fsecret", headers=admin_headers).status_code == 404


def test_thickness_feature_selection_prevents_target_leakage_and_negative_r2_preserved():
    sample_rows = [
        {"material_code": "PET", "test_temperature_c": 23.0, "test_relative_humidity_pct": 0.0, "thickness_um": 25.0}
    ]
    _, otr_num = _select_feature_columns("otr", sample_rows)
    assert "thickness_um" in otr_num

    _, thk_num = _select_feature_columns("thickness", sample_rows)
    assert "thickness_um" not in thk_num

    # Negative R² MUST be preserved honestly (never clamped to 0)
    m = _compute_regression_metrics(np.array([1.0, 2.0, 3.0]), np.array([10.0, -5.0, 12.0]))
    assert m["r2"] < 0.0


def test_isolated_training_grouped_cv_untouched_test_and_non_activation(client, admin_headers):
    rows = _build_synthetic_test_fixture_rows("otr", n_groups=12, reps_per_group=10)
    bid = _seed_and_approve(client, admin_headers, rows)
    run_ids: list[str] = []

    with SessionLocal() as db:
        admin = db.query(User).join(User.role).filter_by(name="admin").first()
        admin_id = admin.id

    ml_meta_before = dict(ml_manager.get_model_info())

    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            with SessionLocal() as db:
                report = train_experimental_property_model(
                    db,
                    "otr",
                    actor_user_id=admin_id,
                    test_fraction=0.25,
                    seed=42,
                    artifacts_root=tmp_root,
                )
            run_ids.append(report["run_id"])

            # Verify strict isolation & non-activation
            assert report["is_active"] is False
            assert report["activation_status"] == "isolated_stage_3c_not_activated"
            assert report["scientific_validation_readiness"] == "not_established"
            assert report["data_source_type"] == "EXPERIMENTAL_IMPORTED_DATA"
            assert report["task_type"] == "continuous_regression"
            assert report["target_unit"] == "cm3/m2_day_atm"

            # Verify baseline + candidates evaluated via train-only GroupKFold
            algos = {c["algorithm_key"] for c in report["cv_comparison"]}
            assert {"dummy_median", "ridge", "random_forest", "gradient_boosting"} == algos
            assert report["leakage_check"]["passed"] is True
            assert report["residual_diagnostics"]["p90_abs_error"] >= 0.0
            assert len(report["actual_vs_predicted"]) == report["partition_summary"]["test_record_count"]
            assert len(report["slice_metrics_by_material"]) >= 1
            assert len(report["slice_metrics_by_lab"]) >= 1

            # New Stage 3C completeness summaries
            vs = report["validation_summary"]
            assert vs["n_folds"] == len(vs["folds"]) >= 1
            assert vs["untouched_test_partition"]["record_count"] == report["partition_summary"]["test_record_count"]
            for fold in vs["folds"]:
                assert fold["val_group_count"] >= 1
                assert fold["val_atomic_units"] >= 1
                assert fold["val_record_count"] >= 1

            lc = report["laboratory_coverage"]
            assert lc["train"]["unique_lab_count"] >= 1
            assert lc["test"]["unique_lab_count"] >= 1
            assert len(lc["validation_folds"]) == vs["n_folds"]
            assert isinstance(lc["labs_in_test_absent_from_train"], list)

            mg = report["material_generalization_summary"]
            assert "seen_in_train" in mg and "unseen_in_train" in mg
            assert all(r["material_seen_status"] in {"seen_in_train", "unseen_in_train"} for r in report["actual_vs_predicted"])
            if not mg["has_unseen_materials"]:
                assert "NOT evaluated" in mg["generalization_note"]

            # Verify saved manifest & artifact files exist in temp dir only
            listed = list_training_runs(artifacts_root=tmp_root)
            assert len(listed) == 1
            assert listed[0]["is_active"] is False
            detail = get_training_run_detail(report["run_id"], artifacts_root=tmp_root)
            manifest = detail["split_manifest"]
            train_ids_set = set(manifest["train"]["record_ids"])
            test_ids_set = set(manifest["test"]["record_ids"])
            assert len(train_ids_set & test_ids_set) == 0

            # Every CV validation record MUST belong strictly to train, NEVER to untouched test
            for fold in manifest["cv_folds_from_train_only"]:
                assert set(fold["val_record_ids"]).issubset(train_ids_set)
                assert len(set(fold["val_record_ids"]) & test_ids_set) == 0

            # Confirm live SYNTHETIC_DEMO_DATA model metadata remained completely untouched
            assert ml_manager.get_model_info() == ml_meta_before
            assert ml_manager.get_model_info()["data_source_type"] == "SYNTHETIC_DEMO_DATA"
    finally:
        _cleanup_batch_and_run_logs(bid, run_ids)


def test_report_completeness_helpers_empty_and_unseen_cases():
    # Empty validation folds
    vs_empty = _build_validation_summary([], test_record_count=0, test_group_count=0, test_atomic_unit_count=0)
    assert vs_empty["n_folds"] == 0
    assert vs_empty["folds"] == []
    assert "No validation folds" in vs_empty["note"]

    # Empty labs + unseen test lab detection
    lc_empty = _build_laboratory_coverage([], [], [])
    assert lc_empty["train"]["unique_lab_count"] == 0
    assert lc_empty["test"]["unique_lab_count"] == 0
    assert lc_empty["has_unseen_test_labs"] is False

    lc_unseen = _build_laboratory_coverage(
        [{"lab_organization": "Lab A"}],
        [{"fold": 1, "unique_lab_count": 1, "labs": ["Lab A"]}],
        [{"lab_organization": "Lab A"}, {"lab_organization": "Lab B"}],
    )
    assert lc_unseen["labs_in_test_absent_from_train"] == ["Lab B"]
    assert lc_unseen["has_unseen_test_labs"] is True

    # Represented vs unseen materials (including empty unseen case)
    mg_none_unseen = _build_material_generalization_summary(
        [{"material_code": "PET", "actual": 30.0, "predicted": 29.0}],
        [{"material_code": "PET"}],
    )
    assert mg_none_unseen["has_unseen_materials"] is False
    assert mg_none_unseen["unseen_in_train"]["record_count"] == 0
    assert mg_none_unseen["unseen_in_train"]["metrics"] is None
    assert "NOT evaluated" in mg_none_unseen["generalization_note"]

    # Mixed seen + unseen materials
    avp = [
        {"material_code": "PET", "actual": 30.0, "predicted": 29.0},
        {"material_code": "PET", "actual": 31.0, "predicted": 30.5},
        {"material_code": "BOPP", "actual": 1500.0, "predicted": 1200.0},
    ]
    mg_mixed = _build_material_generalization_summary(avp, [{"material_code": "PET"}])
    assert mg_mixed["has_unseen_materials"] is True
    assert mg_mixed["seen_in_train"]["record_count"] == 2
    assert mg_mixed["seen_in_train"]["small_sample_warning"] is True
    assert mg_mixed["unseen_in_train"]["record_count"] == 1
    assert mg_mixed["unseen_in_train"]["material_codes"] == ["BOPP"]
    assert mg_mixed["by_material"]["BOPP"]["material_seen_status"] == "unseen_in_train"
    assert mg_mixed["by_material"]["PET"]["material_seen_status"] == "seen_in_train"
    assert avp[2]["material_seen_status"] == "unseen_in_train"

