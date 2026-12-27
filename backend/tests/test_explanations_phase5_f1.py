"""Phase 5 Feature 1 tests: 'Why Not This Material?' Explanation Service & API."""

import pytest
from app.database.session import SessionLocal
from app.models.material import PackagingMaterial
from app.models.recommendation import (
    PackagingCompatibilityRule,
    RecommendationResult,
    RecommendationSession,
)
from app.models.user import User


def _produce_payload():
    return {
        "food_name": "Strawberries",
        "food_category": "Fruits",
        "processing_condition": "fresh",
        "moisture_content_pct": 91.0,
        "fat_content_pct": 0.3,
        "ph_value": 3.4,
        "water_activity": 0.99,
        "microbial_risk": "high",
        "respiration_rate_ml_o2_kg_h": 22.0,
        "respiration_rate_ml_co2_kg_h": 24.0,
        "oxygen_sensitivity": "low",
        "light_sensitivity": "low",
        "moisture_sensitivity": "high",
        "oxidation_sensitivity": "low",
        "desired_shelf_life_days": 7,
        "storage_temp_c": 2.0,
        "relative_humidity_pct": 92.0,
        "storage_type": "chilled",
    }


def _create_session(client, headers, payload):
    r = client.post("/api/recommendations/analyze", json=payload, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def test_candidates_returns_all_20_without_extra_result_rows(client, user_headers):
    session = _create_session(client, user_headers, _produce_payload())
    sid = session["id"]

    with SessionLocal() as db:
        before_rows = db.query(RecommendationResult).filter_by(session_id=sid).count()
    assert before_rows == 5

    r = client.get(f"/api/recommendations/{sid}/candidates", headers=user_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["safety_blocked"] is False
    assert data["reproducibility_status"] == "exact_historical_snapshot"
    assert data["total_materials_evaluated"] == 20
    assert len(data["candidates"]) + len(data["safety_disqualified_candidates"]) == 20

    # Must NOT persist extra recommendation_results rows
    with SessionLocal() as db:
        after_rows = db.query(RecommendationResult).filter_by(session_id=sid).count()
    assert after_rows == 5


@pytest.mark.parametrize(
    "payload",
    [
        _produce_payload(),
        {
            "food_name": "Roasted Almonds",
            "food_category": "Nuts and Oilseeds",
            "processing_condition": "dried",
            "moisture_content_pct": 3.0,
            "fat_content_pct": 52.0,
            "ph_value": 6.4,
            "water_activity": 0.35,
            "microbial_risk": "low",
            "oxygen_sensitivity": "high",
            "light_sensitivity": "high",
            "moisture_sensitivity": "high",
            "oxidation_sensitivity": "high",
            "desired_shelf_life_days": 270,
            "storage_temp_c": 22.0,
            "relative_humidity_pct": 50.0,
            "storage_type": "ambient",
        },
        {
            "food_name": "Frozen Beef Steaks",
            "food_category": "Meat and Poultry",
            "processing_condition": "frozen",
            "moisture_content_pct": 68.0,
            "fat_content_pct": 12.0,
            "ph_value": 5.6,
            "water_activity": 0.99,
            "microbial_risk": "high",
            "oxygen_sensitivity": "high",
            "light_sensitivity": "medium",
            "moisture_sensitivity": "high",
            "oxidation_sensitivity": "high",
            "desired_shelf_life_days": 180,
            "storage_temp_c": -18.0,
            "relative_humidity_pct": 85.0,
            "storage_type": "frozen",
        },
        {
            "food_name": "Whole Milk (Pasteurized)",
            "food_category": "Dairy Products",
            "processing_condition": "processed",
            "moisture_content_pct": 87.5,
            "fat_content_pct": 3.5,
            "ph_value": 6.7,
            "water_activity": 0.99,
            "microbial_risk": "high",
            "oxygen_sensitivity": "medium",
            "light_sensitivity": "high",
            "moisture_sensitivity": "low",
            "oxidation_sensitivity": "high",
            "desired_shelf_life_days": 14,
            "storage_temp_c": 4.0,
            "relative_humidity_pct": 75.0,
            "storage_type": "chilled",
        },
        {
            "food_name": "Sparkling Citrus Soda",
            "food_category": "Beverages",
            "processing_condition": "processed",
            "moisture_content_pct": 90.0,
            "fat_content_pct": 0.0,
            "ph_value": 3.1,
            "water_activity": 0.98,
            "microbial_risk": "low",
            "oxygen_sensitivity": "medium",
            "light_sensitivity": "medium",
            "moisture_sensitivity": "low",
            "oxidation_sensitivity": "low",
            "desired_shelf_life_days": 180,
            "storage_temp_c": 22.0,
            "relative_humidity_pct": 55.0,
            "storage_type": "ambient",
        },
    ],
)
def test_math_consistency_and_top5_score_parity(client, user_headers, payload):
    session = _create_session(client, user_headers, payload)
    sid = session["id"]
    top5_by_id = {rec["material_id"]: rec for rec in session["recommendations"]}

    cand_resp = client.get(f"/api/recommendations/{sid}/candidates", headers=user_headers)
    assert cand_resp.status_code == 200
    all_items = cand_resp.json()["candidates"] + cand_resp.json()["safety_disqualified_candidates"]

    for item in all_items:
        exp_resp = client.get(
            f"/api/recommendations/{sid}/explain/{item['material_id']}",
            headers=user_headers,
        )
        assert exp_resp.status_code == 200
        exp = exp_resp.json()
        mc = exp["math_consistency_check"]
        mat = exp["material"]

        # Exact mathematical relationship: base + sum(rule_trace deltas) == raw_unclamped
        assert round(mc["base_rule_score"] + mc["sum_of_rule_deltas"], 2) == pytest.approx(
            mc["raw_unclamped_rule_score"], abs=0.02
        )
        expected_clamped = max(0.0, min(100.0, round(mc["raw_unclamped_rule_score"], 1)))
        assert mc["final_clamped_rule_score"] == pytest.approx(expected_clamped, abs=0.01)
        assert round(mc["final_clamped_rule_score"] - mc["raw_unclamped_rule_score"], 2) == pytest.approx(
            mc["clamped_delta"], abs=0.02
        )

        # Ensure exact parity with persisted Top 5 scores from hybrid_engine
        if mat["material_id"] in top5_by_id:
            saved = top5_by_id[mat["material_id"]]
            assert mat["rule_score"] == pytest.approx(saved["rule_score"], abs=0.01)
            assert mat["compatibility_score"] == pytest.approx(saved["compatibility_score"], abs=0.01)

        # Verify Sealability gap row reports actual sealability (not light barrier)
        gap_map = {g["parameter"]: g for g in exp["barrier_gaps"]}
        assert "Sealability" in gap_map
        assert "Light / UV Barrier" in gap_map
        assert not gap_map["Sealability"]["material_value"].startswith("Light barrier:")


def test_safety_disqualification_separation_and_provenance(client, user_headers):
    session = _create_session(client, user_headers, _produce_payload())
    sid = session["id"]

    cand_resp = client.get(f"/api/recommendations/{sid}/candidates", headers=user_headers)
    assert cand_resp.status_code == 200
    data = cand_resp.json()

    disq_codes = {c["material_code"] for c in data["safety_disqualified_candidates"]}
    safe_codes = {c["material_code"] for c in data["candidates"]}
    assert "ALU_FOIL" in disq_codes
    assert "ALU_FOIL" not in safe_codes
    assert "VACUUM_STRUCT" in disq_codes

    with SessionLocal() as db:
        alu = db.query(PackagingMaterial).filter_by(code="ALU_FOIL").first()
        alu_id = alu.id

    exp_resp = client.get(f"/api/recommendations/{sid}/explain/{alu_id}", headers=user_headers)
    assert exp_resp.status_code == 200
    exp = exp_resp.json()
    mat = exp["material"]

    assert mat["candidate_status"] == "safety_disqualified"
    assert mat["has_safety_disqualifier"] is True
    assert len(mat["safety_disqualifiers"]) >= 1
    assert any("anaerobic" in sd["reason"].lower() for sd in mat["safety_disqualifiers"])
    # Provenance must never mark seeded literature/estimated/unavailable entries as experimentally verified
    assert len(mat["property_provenance"]) >= 1
    for p in mat["property_provenance"]:
        if p["data_status"] in {"sourced_typical", "published_literature", "estimated_range", "unavailable"}:
            assert p["is_verified_experimental"] is False


def test_historical_reproducibility_after_admin_rule_weight_change(client, user_headers, admin_headers):
    session = _create_session(client, user_headers, _produce_payload())
    sid = session["id"]

    with SessionLocal() as db:
        micro = db.query(PackagingMaterial).filter_by(code="MICRO_PERF").first()
        micro_id = micro.id
        rule = db.query(PackagingCompatibilityRule).filter_by(rule_code="R04_FRESH_PRODUCE_RESPIRATION").first()
        rule_id = rule.id
        orig_weight = float(rule.weight)

    before_exp = client.get(f"/api/recommendations/{sid}/explain/{micro_id}", headers=user_headers).json()
    orig_compat = before_exp["material"]["compatibility_score"]
    orig_raw = before_exp["material"]["raw_unclamped_rule_score"]
    assert before_exp["reproducibility_status"] == "exact_historical_snapshot"
    assert before_exp["weights_differ_from_current"] is False

    try:
        upd = client.put(
            f"/api/admin/rules/{rule_id}",
            json={"weight": orig_weight * 0.5},
            headers=admin_headers,
        )
        assert upd.status_code == 200, upd.text

        after_exp = client.get(f"/api/recommendations/{sid}/explain/{micro_id}", headers=user_headers).json()
        assert after_exp["reproducibility_status"] == "exact_historical_snapshot"
        assert after_exp["weights_differ_from_current"] is True
        assert after_exp["material"]["compatibility_score"] == orig_compat
        assert after_exp["material"]["raw_unclamped_rule_score"] == orig_raw
        assert after_exp["rule_weights_used"]["R04_FRESH_PRODUCE_RESPIRATION"] == orig_weight
    finally:
        client.put(
            f"/api/admin/rules/{rule_id}",
            json={"weight": orig_weight},
            headers=admin_headers,
        )


def test_legacy_session_without_snapshot_flagged_honestly(client, user_headers):
    session = _create_session(client, user_headers, _produce_payload())
    sid = session["id"]

    with SessionLocal() as db:
        rec = db.query(RecommendationSession).filter_by(id=sid).first()
        summary = dict(rec.summary_json or {})
        summary.pop("scoring_snapshot", None)
        rec.summary_json = summary
        db.commit()

    cand_resp = client.get(f"/api/recommendations/{sid}/candidates", headers=user_headers)
    assert cand_resp.status_code == 200
    data = cand_resp.json()
    assert data["reproducibility_status"] == "legacy_session_current_settings"
    assert data["scoring_reproducibility"] == "current_settings_and_catalog"
    assert data["provenance_reproducibility"] == "current_catalog"
    assert "before scoring/material snapshots" in data["reproducibility_note"].lower()


def test_safety_blocked_session_returns_no_candidates(client, user_headers):
    blocked_payload = {
        "food_name": "Cooked Ambient Curry",
        "food_category": "Processed Foods",
        "processing_condition": "ready-to-eat",
        "moisture_content_pct": 75.0,
        "fat_content_pct": 8.0,
        "ph_value": 5.8,
        "water_activity": 0.96,
        "microbial_risk": "high",
        "oxygen_sensitivity": "medium",
        "light_sensitivity": "medium",
        "moisture_sensitivity": "high",
        "oxidation_sensitivity": "medium",
        "desired_shelf_life_days": 30,
        "storage_temp_c": 24.0,
        "relative_humidity_pct": 60.0,
        "storage_type": "ambient",
    }
    session = _create_session(client, user_headers, blocked_payload)
    sid = session["id"]

    with SessionLocal() as db:
        mat_id = db.query(PackagingMaterial).first().id

    cand_resp = client.get(f"/api/recommendations/{sid}/candidates", headers=user_headers)
    assert cand_resp.status_code == 200
    assert cand_resp.json()["safety_blocked"] is True
    assert cand_resp.json()["candidates"] == []
    assert cand_resp.json()["safety_disqualified_candidates"] == []

    exp_resp = client.get(f"/api/recommendations/{sid}/explain/{mat_id}", headers=user_headers)
    assert exp_resp.status_code == 200
    assert exp_resp.json()["safety_blocked"] is True
    assert exp_resp.json()["reproducibility_status"] == "safety_blocked_session"


def test_untrained_material_explanation_excludes_ml(client, user_headers):
    session = _create_session(client, user_headers, _produce_payload())
    sid = session["id"]

    with SessionLocal() as db:
        corrugated = db.query(PackagingMaterial).filter_by(code="CORRUGATED").first()
        cid = corrugated.id

    exp_resp = client.get(f"/api/recommendations/{sid}/explain/{cid}", headers=user_headers)
    assert exp_resp.status_code == 200
    mat = exp_resp.json()["material"]
    assert mat["ml_trained_for_material"] is False
    assert mat["ml_signal_score"] is None
    assert mat["component_contributions"]["ml_points"] is None
    assert mat["weights_applied"]["ml_demo_signal"] == 0.0
    assert sum(mat["weights_applied"].values()) == pytest.approx(1.0, abs=1e-3)


def test_explanation_endpoints_user_isolation(client, user_headers):
    session = _create_session(client, user_headers, _produce_payload())
    sid = session["id"]

    other_email = "iso.explainer@packsense.ai"
    client.post(
        "/api/auth/register",
        json={"full_name": "Other User", "email": other_email, "password": "StrongPassword!123"},
    )
    login = client.post("/api/auth/login", json={"email": other_email, "password": "StrongPassword!123"})
    assert login.status_code == 200
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    with SessionLocal() as db:
        mat_id = db.query(PackagingMaterial).first().id

    assert client.get(f"/api/recommendations/{sid}/candidates", headers=other_headers).status_code == 404
    assert client.get(f"/api/recommendations/{sid}/explain/{mat_id}", headers=other_headers).status_code == 404

    # Cleanup isolated test user
    with SessionLocal() as db:
        u = db.query(User).filter_by(email=other_email).first()
        if u:
            db.delete(u)
            db.commit()


def test_historical_material_catalog_reproducibility_after_catalog_edits(client, user_headers):
    """Mutate material properties, cost, recyclability, test condition & reference
    AFTER creating session A. Confirm:
      1. Session A's explanation STILL replays original snapshot values (score,
         cost, sustainability, property value, provenance status, test standard, ref).
      2. Session A accurately flags `catalog_differs_from_current: True` and
         separates live values into `current_catalog_info`.
      3. A brand-new Session B picks up the updated live catalog values.
      4. Original DB rows are restored cleanly afterward.
    """
    payload = _produce_payload()
    session_a = _create_session(client, user_headers, payload)
    sid_a = session_a["id"]
    top_count_before = len(session_a["recommendations"])

    with SessionLocal() as db:
        mat = db.query(PackagingMaterial).filter_by(code="MICRO_PERF").first()
        assert mat is not None
        mat_id = mat.id
        orig_recyc = mat.recyclability_score
        orig_renew = mat.renewable_content_pct
        orig_o2_lvl = mat.oxygen_barrier_level

        cost = mat.costs[0] if mat.costs else None
        orig_cost_kg = cost.cost_per_kg_usd if cost else None
        orig_cost_wt = cost.assumed_unit_weight_g if cost else None

        struct = next((s for s in mat.structures if s.is_default), mat.structures[0])
        orig_struct_wt = struct.typical_unit_weight_g

        otr_prop = next(p for p in mat.properties if p.property_name == "otr")
        orig_prop_min = otr_prop.value_min
        orig_prop_max = otr_prop.value_max
        orig_prop_typ = otr_prop.typical_value
        orig_prop_status = otr_prop.data_status

        cond = otr_prop.test_condition
        orig_cond_std = cond.test_standard if cond else None
        ref = otr_prop.reference
        orig_ref_authors = ref.authors if ref else None

    exp_before = client.get(f"/api/recommendations/{sid_a}/explain/{mat_id}", headers=user_headers).json()
    assert exp_before["snapshot_version"] == 2
    assert exp_before["reproducibility_status"] == "exact_historical_snapshot"
    assert exp_before["scoring_reproducibility"] == "exact_snapshot"
    assert exp_before["provenance_reproducibility"] == "exact_snapshot"
    assert exp_before["catalog_differs_from_current"] is False
    assert exp_before["current_catalog_info"]["differs_from_snapshot"] is False

    orig_compat = exp_before["material"]["compatibility_score"]
    orig_sust = exp_before["material"]["sustainability_score"]
    orig_cost_score = exp_before["material"]["cost_score"]
    orig_otr_prov = next(p for p in exp_before["material"]["property_provenance"] if p["property_name"] == "otr")
    orig_otr_display = orig_otr_prov["value_display"]
    orig_otr_status = orig_otr_prov["data_status"]
    orig_std_seen = orig_otr_prov["test_condition"]["test_standard"] if orig_otr_prov["test_condition"] else None
    orig_authors_seen = orig_otr_prov["reference"]["authors"] if orig_otr_prov["reference"] else None

    try:
        # Mutate live catalog across rules, sustainability, cost, weight, property, provenance, test cond & ref
        with SessionLocal() as db:
            mat = db.query(PackagingMaterial).filter_by(id=mat_id).first()
            mat.recyclability_score = 12.0
            mat.renewable_content_pct = 95.0
            if mat.costs:
                mat.costs[0].cost_per_kg_usd = 49.0
                mat.costs[0].assumed_unit_weight_g = 90.0
            struct = next((s for s in mat.structures if s.is_default), mat.structures[0])
            struct.typical_unit_weight_g = 95.0
            otr_prop = next(p for p in mat.properties if p.property_name == "otr")
            otr_prop.value_min = 99999.0
            otr_prop.value_max = 120000.0
            otr_prop.typical_value = 110000.0
            otr_prop.data_status = "experimentally_verified"
            if otr_prop.test_condition:
                otr_prop.test_condition.test_standard = "MODIFIED TEST STD 9999"
            if otr_prop.reference:
                otr_prop.reference.authors = "Updated Catalog Author, Z."
            db.commit()

        # 1) Old Session A MUST remain completely locked to its saved v2 snapshot
        cand_a = client.get(f"/api/recommendations/{sid_a}/candidates", headers=user_headers).json()
        assert cand_a["catalog_differs_from_current"] is True
        assert "MICRO_PERF" in cand_a["catalog_drift_material_codes"]

        exp_after = client.get(f"/api/recommendations/{sid_a}/explain/{mat_id}", headers=user_headers).json()
        assert exp_after["reproducibility_status"] == "exact_historical_snapshot"
        assert exp_after["scoring_reproducibility"] == "exact_snapshot"
        assert exp_after["provenance_reproducibility"] == "exact_snapshot"
        assert exp_after["material"]["compatibility_score"] == orig_compat
        assert exp_after["material"]["sustainability_score"] == orig_sust
        assert exp_after["material"]["cost_score"] == orig_cost_score

        after_otr_prov = next(p for p in exp_after["material"]["property_provenance"] if p["property_name"] == "otr")
        assert after_otr_prov["value_display"] == orig_otr_display
        assert after_otr_prov["data_status"] == orig_otr_status
        assert after_otr_prov["is_verified_experimental"] is False
        if orig_std_seen is not None:
            assert after_otr_prov["test_condition"]["test_standard"] == orig_std_seen
        if orig_authors_seen is not None:
            assert after_otr_prov["reference"]["authors"] == orig_authors_seen

        # Live catalog changes are surfaced SEPARATELY in current_catalog_info
        cur = exp_after["current_catalog_info"]
        assert cur["source_for_this_explanation"] == "historical_snapshot"
        assert cur["differs_from_snapshot"] is True
        assert "recyclability_score" in cur["changed_fields"]
        assert "renewable_content_pct" in cur["changed_fields"]
        assert "packaging_costs" in cur["changed_fields"]
        assert "structures_and_unit_weight" in cur["changed_fields"]
        assert "property:otr" in cur["changed_fields"]
        assert cur["current_recyclability_score"] == 12.0
        assert cur["current_cost_per_kg_usd"] == 49.0

        # 2) New Session B MUST use the updated catalog values
        session_b = _create_session(client, user_headers, payload)
        exp_b = client.get(f"/api/recommendations/{session_b['id']}/explain/{mat_id}", headers=user_headers).json()
        assert exp_b["catalog_differs_from_current"] is False
        assert exp_b["material"]["cost_score"] != orig_cost_score
        assert exp_b["material"]["sustainability_score"] != orig_sust
        b_otr_prov = next(p for p in exp_b["material"]["property_provenance"] if p["property_name"] == "otr")
        assert "99999" in b_otr_prov["value_display"]
        assert b_otr_prov["data_status"] == "experimentally_verified"
        assert b_otr_prov["is_verified_experimental"] is True

        # Existing recommendation_results row count for session A untouched
        with SessionLocal() as db:
            assert db.query(RecommendationResult).filter_by(session_id=sid_a).count() == top_count_before
    finally:
        # Restore catalog values cleanly so existing DB records remain unchanged
        with SessionLocal() as db:
            mat = db.query(PackagingMaterial).filter_by(id=mat_id).first()
            mat.recyclability_score = orig_recyc
            mat.renewable_content_pct = orig_renew
            mat.oxygen_barrier_level = orig_o2_lvl
            if mat.costs and orig_cost_kg is not None:
                mat.costs[0].cost_per_kg_usd = orig_cost_kg
                mat.costs[0].assumed_unit_weight_g = orig_cost_wt
            struct = next((s for s in mat.structures if s.is_default), mat.structures[0])
            struct.typical_unit_weight_g = orig_struct_wt
            otr_prop = next(p for p in mat.properties if p.property_name == "otr")
            otr_prop.value_min = orig_prop_min
            otr_prop.value_max = orig_prop_max
            otr_prop.typical_value = orig_prop_typ
            otr_prop.data_status = orig_prop_status
            if otr_prop.test_condition and orig_cond_std is not None:
                otr_prop.test_condition.test_standard = orig_cond_std
            if otr_prop.reference and orig_ref_authors is not None:
                otr_prop.reference.authors = orig_ref_authors
            db.commit()


def test_v1_snapshot_without_materials_labeled_partial_not_exact(client, user_headers):
    session = _create_session(client, user_headers, _produce_payload())
    sid = session["id"]

    with SessionLocal() as db:
        rec = db.query(RecommendationSession).filter_by(id=sid).first()
        summary = dict(rec.summary_json or {})
        snap = dict(summary["scoring_snapshot"])
        snap["snapshot_version"] = 1
        snap.pop("materials_snapshot", None)
        summary["scoring_snapshot"] = snap
        rec.summary_json = summary
        db.commit()

    cand_resp = client.get(f"/api/recommendations/{sid}/candidates", headers=user_headers)
    assert cand_resp.status_code == 200
    data = cand_resp.json()
    assert data["snapshot_version"] == 1
    assert data["reproducibility_status"] == "partial_historical_snapshot"
    assert data["scoring_reproducibility"] == "partial_snapshot_current_catalog"
    assert data["provenance_reproducibility"] == "current_catalog"
    assert data["catalog_differs_from_current"] is None
    assert "current catalog" in data["reproducibility_note"].lower()

