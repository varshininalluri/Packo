"""Phase 5 — Stage 3B tests: Data Quality, Independence & Training Eligibility."""

import json
import pytest

from app.database.session import SessionLocal
from app.ml.model_manager import ml_manager
from app.models.experimental import ExperimentalImportBatch
from app.services.experimental_quality_service import (
    MIN_ELIGIBLE_RECORDS,
    MIN_INDEPENDENT_GROUPS,
)
from app.services.grouped_split_service import compute_grouped_split


def _cleanup_batches(batch_ids: list[int]):
    with SessionLocal() as db:
        for bid in batch_ids:
            b = db.query(ExperimentalImportBatch).filter_by(id=bid).first()
            if b:
                db.delete(b)
        db.commit()


def _import_and_approve(client, admin_headers, rows: list[dict], approve_indices: list[int] | None = None):
    r = client.post(
        "/api/admin/experimental-data/import",
        files={"file": ("stage3b.json", json.dumps(rows).encode("utf-8"), "application/json")},
        headers=admin_headers,
    )
    assert r.status_code == 201, r.text
    data = r.json()
    bid = data["batch"]["id"]
    recs = data["records"]
    targets = approve_indices if approve_indices is not None else list(range(len(recs)))
    for idx in targets:
        rec = recs[idx]
        if rec["validation_status"] != "invalid":
            ar = client.post(
                f"/api/admin/experimental-data/records/{rec['id']}/approve",
                json={"reason": "Reviewed for Stage 3B quality test."},
                headers=admin_headers,
            )
            assert ar.status_code == 200, ar.text
    return bid, recs


def test_stage3b_admin_only_rbac(client, user_headers):
    endpoints = [
        "/api/admin/experimental-data/quality/summary",
        "/api/admin/experimental-data/quality/records",
        "/api/admin/experimental-data/quality/eligibility",
        "/api/admin/experimental-data/quality/eligibility/otr",
        "/api/admin/experimental-data/quality/groups",
        "/api/admin/experimental-data/quality/split-preview/otr",
    ]
    for url in endpoints:
        assert client.get(url).status_code == 401
        assert client.get(url, headers=user_headers).status_code == 403


def test_quality_stages_grouping_duplicates_and_eligibility_by_property(client, admin_headers):
    rows = [
        # 0: Valid approved OTR — group G1, replicate R1
        {
            "material_code": "PET", "property_name": "otr", "measured_value": 30.0,
            "unit": "cm3/m2_day_atm", "test_standard": "ASTM D3985",
            "test_temperature_c": 23, "test_relative_humidity_pct": 0, "thickness_um": 25,
            "sample_id": "S-1", "experiment_group_id": "G1", "replicate_id": "R1",
            "measurement_date": "2026-01-10", "lab_organization": "Lab Alpha",
            "source_reference": "REF-A1", "measurement_uncertainty": "±1.0",
        },
        # 1: Valid approved OTR — SAME group G1, SAME sample S-1, replicate R2 (NOT a near-duplicate!)
        {
            "material_code": "PET", "property_name": "otr", "measured_value": 30.1,
            "unit": "cm3/m2_day_atm", "test_standard": "ASTM D3985",
            "test_temperature_c": 23, "test_relative_humidity_pct": 0, "thickness_um": 25,
            "sample_id": "S-1", "experiment_group_id": "G1", "replicate_id": "R2",
            "measurement_date": "2026-01-10", "lab_organization": "Lab Alpha",
            "source_reference": "REF-A1",
        },
        # 2: Near-duplicate OTR from different sample/group (~0.3% diff, same conditions)
        {
            "material_code": "PET", "property_name": "otr", "measured_value": 30.2,
            "unit": "cm3/m2_day_atm", "test_standard": "ASTM D3985",
            "test_temperature_c": 23, "test_relative_humidity_pct": 0, "thickness_um": 25,
            "sample_id": "S-2", "experiment_group_id": "G2", "replicate_id": "R1",
            "measurement_date": "2026-01-11", "lab_organization": "Lab Alpha",
            "source_reference": "REF-A2",
        },
        # 3: Exact duplicate of row 0
        {
            "material_code": "PET", "property_name": "otr", "measured_value": 30.0,
            "unit": "cm3/m2_day_atm", "test_standard": "ASTM D3985",
            "test_temperature_c": 23, "test_relative_humidity_pct": 0, "thickness_um": 25,
            "sample_id": "S-1", "experiment_group_id": "G1", "replicate_id": "R1",
            "measurement_date": "2026-01-10", "lab_organization": "Lab Alpha",
            "source_reference": "REF-A1",
        },
        # 4: Approved WVTR missing required RH condition -> ineligible
        {
            "material_code": "LDPE", "property_name": "wvtr", "measured_value": 12.0,
            "unit": "g/m2_day", "test_standard": "ASTM F1249",
            "test_temperature_c": 38, "thickness_um": 50,
            "sample_id": "S-3", "experiment_group_id": "G3",
            "lab_organization": "Lab Beta", "source_reference": "REF-B1",
        },
        # 5: Approved OTR WITHOUT sample_id or experiment_group_id -> insufficiently_documented
        {
            "material_code": "PP", "property_name": "otr", "measured_value": 1400.0,
            "unit": "cm3/m2_day_atm", "test_standard": "ASTM D3985",
            "test_temperature_c": 23, "test_relative_humidity_pct": 0, "thickness_um": 25,
            "lab_organization": "Lab Beta", "source_reference": "REF-B2",
        },
        # 6: Pending (NOT approved) OTR -> ineligible
        {
            "material_code": "HDPE", "property_name": "otr", "measured_value": 900.0,
            "unit": "cm3/m2_day_atm", "test_standard": "ASTM D3985",
            "test_temperature_c": 23, "test_relative_humidity_pct": 0, "thickness_um": 25,
            "sample_id": "S-4", "experiment_group_id": "G4",
            "lab_organization": "Lab Beta", "source_reference": "REF-B3",
        },
    ]

    bid, recs = _import_and_approve(client, admin_headers, rows, approve_indices=[0, 1, 2, 3, 4, 5])
    try:
        summary = client.get("/api/admin/experimental-data/quality/summary", headers=admin_headers).json()
        assert summary["funnel_counts"]["imported"] == 7
        assert summary["funnel_counts"]["admin_approved"] == 6
        assert summary["funnel_counts"]["ml_task_eligible"] == 3  # rows 0, 1, 2
        assert summary["insufficiently_documented_independence_count"] == 1
        assert summary["duplicate_stats"]["exact_duplicates"] == 1

        # Replicate R2 (row 1) should NOT be flagged as near-duplicate of R1 (row 0)
        q0 = client.get(f"/api/admin/experimental-data/quality/records/{recs[0]['id']}", headers=admin_headers).json()
        q1 = client.get(f"/api/admin/experimental-data/quality/records/{recs[1]['id']}", headers=admin_headers).json()
        q2 = client.get(f"/api/admin/experimental-data/quality/records/{recs[2]['id']}", headers=admin_headers).json()
        assert q0["eligibility_status"] == "eligible"
        assert q1["eligibility_status"] == "eligible"
        assert q0["group_key"] == q1["group_key"]
        assert recs[1]["id"] not in q0["near_duplicate_record_ids"]
        # Row 2 IS a near-duplicate of row 0
        assert recs[0]["id"] in q2["near_duplicate_record_ids"]

        # Undocumented independence row 5 is ineligible
        q5 = client.get(f"/api/admin/experimental-data/quality/records/{recs[5]['id']}", headers=admin_headers).json()
        assert q5["is_independent_documented"] is False
        assert q5["eligibility_status"] == "ineligible"

        # Unapproved row 6 is ineligible
        q6 = client.get(f"/api/admin/experimental-data/quality/records/{recs[6]['id']}", headers=admin_headers).json()
        assert q6["eligibility_status"] == "ineligible"

        # Filter records endpoint
        elig_only = client.get(
            "/api/admin/experimental-data/quality/records",
            params={"property_name": "otr", "eligibility_status": "eligible"},
            headers=admin_headers,
        ).json()
        assert len(elig_only) == 3

        # Per-property eligibility reports ineligible with explicit reasons
        otr_elig = client.get("/api/admin/experimental-data/quality/eligibility/otr", headers=admin_headers).json()
        assert otr_elig["status"] == "ineligible"
        assert otr_elig["counts"]["eligible_records"] == 3
        assert otr_elig["counts"]["independent_groups"] == 2
        assert any(str(MIN_ELIGIBLE_RECORDS) in r for r in otr_elig["blocking_reasons"])
        assert any(str(MIN_INDEPENDENT_GROUPS) in r for r in otr_elig["blocking_reasons"])

        wvtr_elig = client.get("/api/admin/experimental-data/quality/eligibility/wvtr", headers=admin_headers).json()
        assert wvtr_elig["status"] == "ineligible"
        assert wvtr_elig["counts"]["eligible_records"] == 0

        # Active ML model remains SYNTHETIC_DEMO_DATA
        assert ml_manager.get_model_info()["data_source_type"] == "SYNTHETIC_DEMO_DATA"
    finally:
        _cleanup_batches([bid])


def test_100_correlated_rows_in_2_groups_stay_ineligible():
    """Verify 100 rows in only 2 independent groups do NOT pass the independent-group floor."""
    from app.services.experimental_quality_service import _evaluate_property_dataset

    fake_eligible = []
    for i in range(100):
        mat = ["PET", "LDPE", "PP"][i % 3]
        grp = "grp::lab::1" if i < 50 else "grp::lab::2"
        fake_eligible.append({
            "record_id": i + 1,
            "property_name": "otr",
            "material_code": mat,
            "normalized_unit": "cm3/m2_day_atm",
            "group_key": grp,
            "is_duplicate": False,
            "near_duplicate_record_ids": [],
            "missing_fields": [],
            "hard_failures": [],
            "stage_flags": {"admin_approved": True, "ml_task_eligible": True},
        })

    elig = _evaluate_property_dataset("otr", fake_eligible)
    assert elig["counts"]["eligible_records"] == 100
    assert elig["counts"]["independent_groups"] == 2
    assert elig["status"] == "ineligible"
    assert any("independent experimental group" in r.lower() for r in elig["blocking_reasons"])


def test_grouped_split_prevents_group_and_near_duplicate_leakage_and_is_deterministic():
    # 12 independent groups across 3 materials; groups G1 and G2 share a near-duplicate pair
    recs = []
    rid = 1
    for g in range(1, 13):
        mat = ["PET", "LDPE", "PP"][g % 3]
        for rep in range(3):
            recs.append({
                "record_id": rid,
                "group_key": f"exp_grp::lab::G{g}",
                "material_code": mat,
                "near_duplicate_record_ids": [],
            })
            rid += 1

    # Link record in G1 and record in G2 as near-duplicates so Union-Find MUST fuse them
    recs[0]["near_duplicate_record_ids"] = [recs[3]["record_id"]]
    recs[3]["near_duplicate_record_ids"] = [recs[0]["record_id"]]

    s1 = compute_grouped_split(recs, test_fraction=0.25, seed=42)
    s2 = compute_grouped_split(recs, test_fraction=0.25, seed=42)
    assert s1 == s2  # Strictly deterministic
    assert s1["is_feasible"] is True
    assert s1["meets_preliminary_group_floor"] is True
    assert s1["leakage_check"]["passed"] is True
    assert s1["leakage_check"]["overlapping_group_keys"] == 0
    assert s1["leakage_check"]["overlapping_near_dup_pairs"] == 0
    assert s1["leakage_check"]["overlapping_atomic_units"] == 0

    # G1 and G2 must live in the exact same partition
    in_train_g1 = "exp_grp::lab::G1" in s1["train"]["group_keys"]
    in_train_g2 = "exp_grp::lab::G2" in s1["train"]["group_keys"]
    assert in_train_g1 == in_train_g2

    # Too few groups (< 4) -> infeasible
    tiny = recs[:6]  # only 2 groups
    s_tiny = compute_grouped_split(tiny, test_fraction=0.2, seed=42)
    assert s_tiny["is_feasible"] is False
    assert s_tiny["blocking_reasons"]


def test_split_preview_endpoint_and_groups_endpoint(client, admin_headers):
    rows = []
    for g in range(1, 5):
        rows.append({
            "material_code": ["PET", "LDPE", "PP", "HDPE"][g - 1],
            "property_name": "otr",
            "measured_value": 10.0 * g,
            "unit": "cm3/m2_day_atm",
            "test_standard": "ASTM D3985",
            "test_temperature_c": 23,
            "test_relative_humidity_pct": 0,
            "thickness_um": 25,
            "sample_id": f"SG-{g}",
            "experiment_group_id": f"EG-{g}",
            "replicate_id": "R1",
            "measurement_date": f"2026-01-1{g}",
            "lab_organization": "Split Lab",
            "source_reference": f"SP-{g}",
        })
    bid, _ = _import_and_approve(client, admin_headers, rows)
    try:
        groups = client.get("/api/admin/experimental-data/quality/groups", headers=admin_headers).json()
        assert groups["total_independent_groups"] == 4

        # With 4 independent groups, test_fraction=0.25 puts only 1 unit in test -> INFEASIBLE
        pv_small = client.get(
            "/api/admin/experimental-data/quality/split-preview/otr",
            params={"test_fraction": 0.25, "seed": 42},
            headers=admin_headers,
        ).json()
        assert pv_small["is_feasible"] is False
        assert pv_small["split_feasibility_status"] == "infeasible"
        assert pv_small["scientific_validation_readiness"] == "not_established"
        assert pv_small["leakage_check"]["passed"] is True

        # With 4 independent groups, test_fraction=0.5 puts 2 in train and 2 in test -> FEASIBLE
        # (still below preliminary floor of 10 groups and NOT scientifically validated)
        preview = client.get(
            "/api/admin/experimental-data/quality/split-preview/otr",
            params={"test_fraction": 0.5, "seed": 42},
            headers=admin_headers,
        )
        assert preview.status_code == 200, preview.text
        pv = preview.json()
        assert pv["is_feasible"] is True
        assert pv["split_feasibility_status"] == "feasible"
        assert pv["scientific_validation_readiness"] == "not_established"
        assert pv["meets_preliminary_group_floor"] is False  # 4 < 10
        assert pv["leakage_check"]["passed"] is True
        assert pv["train"]["record_count"] + pv["test"]["record_count"] == 4
    finally:
        _cleanup_batches([bid])


def test_audit_regression_group_identity_zero_scale_transitive_and_seed_variation(client, admin_headers):
    from types import SimpleNamespace
    from app.services.experimental_quality_service import (
        _are_near_duplicates,
        _build_global_near_dup_clusters,
        _build_near_duplicate_map,
        resolve_experimental_group,
    )

    # 1) sample_id + measurement_date WITHOUT lab_organization must NOT create a date-keyed false group
    no_lab = SimpleNamespace(
        lab_organization=None, experiment_group_id=None, sample_id="S-1", measurement_date="2026-01-10"
    )
    gi = resolve_experimental_group(no_lab)
    assert gi["is_independent_documented"] is False
    assert gi["group_key"] is None

    # 2) Same sample_id + lab_organization across DIFFERENT dates resolves to the SAME group_key
    d1 = SimpleNamespace(lab_organization="Lab X", experiment_group_id=None, sample_id="S-9", measurement_date="2026-01-01")
    d2 = SimpleNamespace(lab_organization="Lab X", experiment_group_id=None, sample_id="S-9", measurement_date="2026-02-15")
    assert resolve_experimental_group(d1)["group_key"] == resolve_experimental_group(d2)["group_key"]

    # 3) Near-zero OTR measurements (0.0 vs 0.005) caught by property-specific abs_tol (0.01)
    z1 = SimpleNamespace(
        id=1, material_code="ALU_FOIL", property_name="otr", normalized_value=0.0,
        normalized_unit="cm3/m2_day_atm", sample_id="A", replicate_id="R1",
        test_temperature_c=23.0, test_relative_humidity_pct=0.0, thickness_um=12.0, review_status="approved"
    )
    z2 = SimpleNamespace(
        id=2, material_code="ALU_FOIL", property_name="otr", normalized_value=0.005,
        normalized_unit="cm3/m2_day_atm", sample_id="B", replicate_id="R1",
        test_temperature_c=23.0, test_relative_humidity_pct=0.0, thickness_um=12.0, review_status="approved"
    )
    assert _are_near_duplicates(z1, z2) is True

    # 4) Global transitive near-dup clustering: A (approved) ~ B (pending) ~ C (approved) -> SAME cluster!
    b_mid = SimpleNamespace(
        id=3, material_code="PET", property_name="otr", normalized_value=10.0,
        normalized_unit="cm3/m2_day_atm", sample_id="M", replicate_id="R1",
        test_temperature_c=23.0, test_relative_humidity_pct=0.0, thickness_um=25.0, review_status="pending_review"
    )
    a_end = SimpleNamespace(
        id=4, material_code="PET", property_name="otr", normalized_value=9.92,
        normalized_unit="cm3/m2_day_atm", sample_id="L", replicate_id="R1",
        test_temperature_c=23.0, test_relative_humidity_pct=0.0, thickness_um=25.0, review_status="approved"
    )
    c_end = SimpleNamespace(
        id=5, material_code="PET", property_name="otr", normalized_value=10.08,
        normalized_unit="cm3/m2_day_atm", sample_id="R", replicate_id="R1",
        test_temperature_c=23.0, test_relative_humidity_pct=0.0, thickness_um=25.0, review_status="approved"
    )
    nd_map = _build_near_duplicate_map([a_end, b_mid, c_end])
    clusters = _build_global_near_dup_clusters([a_end, b_mid, c_end], nd_map)
    assert clusters[4] == clusters[5] == clusters[3]

    # 5) Sample-identity fusion across different experiment_group_ids + different-seed variation
    recs = []
    rid = 1
    for g in range(1, 13):
        mat = ["PET", "LDPE", "PP"][g % 3]
        recs.append({
            "record_id": rid,
            "group_key": f"exp_grp::lab::G{g}",
            "sample_identity_key": "sample::lab::SHARED" if g in (1, 2) else f"sample::lab::S{g}",
            "near_dup_cluster_id": clusters[4] if g == 3 else (clusters[5] if g == 4 else None),
            "material_code": mat,
            "near_duplicate_record_ids": [],
        })
        rid += 1

    s_a = compute_grouped_split(recs, test_fraction=0.25, seed=1)
    s_b = compute_grouped_split(recs, test_fraction=0.25, seed=99)
    assert s_a["leakage_check"]["passed"] is True
    assert s_b["leakage_check"]["passed"] is True
    assert s_a["leakage_check"]["overlapping_sample_identities"] == 0
    assert s_a["leakage_check"]["overlapping_near_dup_clusters"] == 0
    assert s_a["train"]["group_keys"] != s_b["train"]["group_keys"]  # seed varies assignment safely

    # G1 & G2 share physical sample -> always same side
    assert ("exp_grp::lab::G1" in s_a["train"]["group_keys"]) == ("exp_grp::lab::G2" in s_a["train"]["group_keys"])
    # G3 & G4 share transitive near-dup cluster bridged via pending B -> always same side
    assert ("exp_grp::lab::G3" in s_a["train"]["group_keys"]) == ("exp_grp::lab::G4" in s_a["train"]["group_keys"])

    # 6) Regression task semantics explicitly exposed on property eligibility endpoint
    otr = client.get("/api/admin/experimental-data/quality/eligibility/otr", headers=admin_headers).json()
    assert otr["task_type"] == "continuous_regression"
    assert otr["scientific_validation_readiness"] == "not_established"
    assert "NOT a classification target" in otr["material_coverage_note"]

