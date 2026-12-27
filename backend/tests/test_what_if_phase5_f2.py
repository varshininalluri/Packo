"""Phase 5 Feature 2 tests: One-Input Sensitivity / What-If Analysis."""

import copy
import pytest
from app.database.session import SessionLocal
from app.models.material import PackagingMaterial
from app.models.recommendation import RecommendationResult, RecommendationSession
from app.models.user import User
from app.services.what_if_service import assess_storage_consistency


def _base_chilled_milk():
    return {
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
    }


def _base_almonds():
    return {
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
    }


def _create_session(client, headers, payload):
    r = client.post("/api/recommendations/analyze", json=payload, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def _snapshot_db_session(session_id: int) -> dict:
    with SessionLocal() as db:
        s = db.query(RecommendationSession).filter_by(id=session_id).first()
        rows = db.query(RecommendationResult).filter_by(session_id=session_id).count()
        return {
            "summary_json": copy.deepcopy(s.summary_json),
            "input_payload": copy.deepcopy(s.input_payload),
            "top_material_id": s.top_material_id,
            "top_compatibility_score": s.top_compatibility_score,
            "result_rows": rows,
        }


def test_list_what_if_variables_returns_allowlist(client, user_headers):
    r = client.get("/api/recommendations/what-if/variables", headers=user_headers)
    assert r.status_code == 200, r.text
    keys = {v["key"] for v in r.json()}
    assert "storage_temp_c" in keys
    assert "storage_type" in keys
    assert "ph_value" in keys
    assert "water_activity" in keys
    assert "desired_shelf_life_days" in keys
    assert "sustainability_preference" in keys
    # Unimplemented / non-scoring fields must NOT be exposed
    assert "storage_atmosphere" not in keys
    assert "food_name" not in keys
    assert "product_description" not in keys


@pytest.mark.parametrize(
    "bad_body",
    [
        # Multiple variables / extra fields
        {"variable": "storage_temp_c", "values": [10], "second_variable": "ph_value"},
        {"variable": "storage_temp_c", "values": [10], "changes": {"ph_value": 4.0}},
        {"variable": "storage_temp_c", "values": [10], "overrides": {"storage_type": "frozen"}},
        {"variable": "storage_temp_c", "values": [10], "baseline": {"scores": []}},
        {"variable": "storage_temp_c", "values": [10], "safety_status": "clear"},
        # Too many / empty values
        {"variable": "storage_temp_c", "values": []},
        {"variable": "storage_temp_c", "values": [0, 2, 4, 6, 8, 10]},
        # Unsupported variables
        {"variable": "storage_atmosphere", "values": ["nitrogen"]},
        {"variable": "food_name", "values": ["Tomatoes"]},
        {"variable": "unknown_field", "values": [1]},
        # Invalid types (no silent coercion; bools rejected for numbers)
        {"variable": "storage_temp_c", "values": ["hot"]},
        {"variable": "storage_temp_c", "values": [True]},
        {"variable": "desired_shelf_life_days", "values": [14.5]},
        {"variable": "desired_shelf_life_days", "values": [False]},
        {"variable": "exposure_to_sunlight", "values": ["yes"]},
        {"variable": "storage_type", "values": ["vacuum"]},
        {"variable": "sustainability_preference", "values": ["maximum"]},
        # Out-of-range values (no silent clamping)
        {"variable": "storage_temp_c", "values": [-100]},
        {"variable": "storage_temp_c", "values": [150]},
        {"variable": "ph_value", "values": [15.5]},
        {"variable": "water_activity", "values": [1.2]},
        {"variable": "max_packaging_cost_usd", "values": [0]},
        {"variable": "packaging_weight_g", "values": [-5]},
        {"variable": "relative_humidity_pct", "values": [None]},
    ],
)
def test_what_if_validation_rejects_invalid_requests(client, user_headers, bad_body):
    session = _create_session(client, user_headers, _base_almonds())
    sid = session["id"]
    before = _snapshot_db_session(sid)

    r = client.post(f"/api/recommendations/{sid}/what-if", json=bad_body, headers=user_headers)
    assert r.status_code == 422, f"Expected 422 for {bad_body}, got {r.status_code}: {r.text}"

    # Original session must remain completely untouched after failed request
    assert _snapshot_db_session(sid) == before


def test_what_if_ephemeral_deterministic_and_compares_scores_cost_shelf_life(client, user_headers):
    session = _create_session(client, user_headers, _base_almonds())
    sid = session["id"]
    before = _snapshot_db_session(sid)

    r1 = client.post(
        f"/api/recommendations/{sid}/what-if",
        json={"variable": "sustainability_preference", "values": ["high", "performance_first"]},
        headers=user_headers,
    )
    assert r1.status_code == 200, r1.text
    d1 = r1.json()
    assert d1["ephemeral"] is True
    assert "NOT modified" in d1["ephemeral_notice"]
    assert d1["reproducibility_status"] == "exact_historical_snapshot"
    assert d1["snapshot_version"] == 2
    assert len(d1["scenarios"]) == 2
    assert "probabilities" in d1["score_disclaimer"].lower()

    # Check deterministic replay
    r2 = client.post(
        f"/api/recommendations/{sid}/what-if",
        json={"variable": "sustainability_preference", "values": ["high", "performance_first"]},
        headers=user_headers,
    )
    assert r2.status_code == 200
    assert r2.json() == d1

    # Verify original DB state untouched
    assert _snapshot_db_session(sid) == before

    # Verify score/rank deltas populated on scenarios
    high_scen = d1["scenarios"][0]
    assert high_scen["scenario_value"] == "high"
    assert len(high_scen["recommendations"]) == 5
    assert any(rec["score_delta"] != 0 for rec in high_scen["recommendations"])
    assert high_scen["shelf_life_comparison"] is not None


def test_what_if_safety_gate_blocks_unsafe_storage_type_change(client, user_headers):
    # Start with SAFE chilled pasteurized milk
    session = _create_session(client, user_headers, _base_chilled_milk())
    sid = session["id"]
    before = _snapshot_db_session(sid)

    r = client.post(
        f"/api/recommendations/{sid}/what-if",
        json={"variable": "storage_type", "values": ["ambient", "frozen"]},
        headers=user_headers,
    )
    assert r.status_code == 200, r.text
    data = r.json()

    amb = data["scenarios"][0]
    assert amb["scenario_value"] == "ambient"
    assert amb["safety_blocked"] is True
    assert amb["consistency"]["status"] == "inconsistent"
    assert amb["ranking_validity"] == "not_applicable_blocked"
    assert amb["recommendations"] == []
    assert amb["shelf_life_comparison"] is None
    assert amb["safety_gate"]["is_blocked"] is True

    frz = data["scenarios"][1]
    assert frz["scenario_value"] == "frozen"
    assert frz["safety_blocked"] is False
    assert frz["consistency"]["status"] == "inconsistent"
    assert frz["ranking_validity"] == "diagnostic_only_inconsistent"
    assert frz["diagnostic_only"] is True
    assert len(frz["recommendations"]) == 5
    # Because storage_temp_c stayed at 4°C (one-variable rule), mismatch warning must be surfaced honestly
    assert any("consistency note" in w.lower() and "frozen" in w.lower() for w in frz["warnings"])

    # Changing storage_temp_c directly to -18°C crosses the freezing boundary AND is inconsistent with chilled
    r_temp = client.post(
        f"/api/recommendations/{sid}/what-if",
        json={"variable": "storage_temp_c", "values": [-18.0]},
        headers=user_headers,
    )
    assert r_temp.status_code == 200, r_temp.text
    temp_scen = r_temp.json()["scenarios"][0]
    assert temp_scen["consistency"]["status"] == "inconsistent"
    assert temp_scen["diagnostic_only"] is True
    assert temp_scen["safety_blocked"] is False
    assert temp_scen["shelf_life_comparison"]["scenario"]["phase_boundary_warning"] is not None

    # Original chilled session must NOT be altered
    assert _snapshot_db_session(sid) == before


def test_what_if_from_blocked_session_can_explore_safe_chilled_option(client, user_headers):
    blocked = dict(_base_chilled_milk())
    blocked["storage_type"] = "ambient"
    blocked["processing_condition"] = "ready-to-eat"
    blocked["storage_temp_c"] = 24.0
    session = _create_session(client, user_headers, blocked)
    sid = session["id"]
    assert session["summary"]["safety_blocked"] is True
    before = _snapshot_db_session(sid)

    r = client.post(
        f"/api/recommendations/{sid}/what-if",
        json={"variable": "storage_type", "values": ["chilled"]},
        headers=user_headers,
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["baseline"]["safety_blocked"] is True
    chilled_scen = data["scenarios"][0]
    assert chilled_scen["safety_blocked"] is False
    assert len(chilled_scen["recommendations"]) == 5

    # Original blocked session must stay blocked and unmodified
    assert _snapshot_db_session(sid) == before


def test_what_if_uses_v2_snapshot_even_after_catalog_edits(client, user_headers):
    session = _create_session(client, user_headers, _base_almonds())
    sid = session["id"]

    with SessionLocal() as db:
        mat = db.query(PackagingMaterial).filter_by(code="MET_FILM").first()
        mat_id = mat.id
        orig_recyc = mat.recyclability_score

    before_wi = client.post(
        f"/api/recommendations/{sid}/what-if",
        json={"variable": "sustainability_preference", "values": ["high"]},
        headers=user_headers,
    ).json()

    try:
        with SessionLocal() as db:
            mat = db.query(PackagingMaterial).filter_by(id=mat_id).first()
            mat.recyclability_score = 5.0
            db.commit()

        after_wi = client.post(
            f"/api/recommendations/{sid}/what-if",
            json={"variable": "sustainability_preference", "values": ["high"]},
            headers=user_headers,
        ).json()
        assert after_wi["reproducibility_status"] == "exact_historical_snapshot"
        assert after_wi["scenarios"][0]["recommendations"] == before_wi["scenarios"][0]["recommendations"]
    finally:
        with SessionLocal() as db:
            mat = db.query(PackagingMaterial).filter_by(id=mat_id).first()
            mat.recyclability_score = orig_recyc
            db.commit()


def test_what_if_discloses_v1_partial_and_legacy_sessions(client, user_headers):
    s_v1 = _create_session(client, user_headers, _base_almonds())
    sid_v1 = s_v1["id"]
    s_leg = _create_session(client, user_headers, _base_almonds())
    sid_leg = s_leg["id"]

    with SessionLocal() as db:
        r1 = db.query(RecommendationSession).filter_by(id=sid_v1).first()
        sum1 = dict(r1.summary_json or {})
        snap1 = dict(sum1["scoring_snapshot"])
        snap1["snapshot_version"] = 1
        snap1.pop("materials_snapshot", None)
        sum1["scoring_snapshot"] = snap1
        r1.summary_json = sum1

        r2 = db.query(RecommendationSession).filter_by(id=sid_leg).first()
        sum2 = dict(r2.summary_json or {})
        sum2.pop("scoring_snapshot", None)
        r2.summary_json = sum2
        db.commit()

    res_v1 = client.post(
        f"/api/recommendations/{sid_v1}/what-if",
        json={"variable": "exposure_to_sunlight", "values": [True]},
        headers=user_headers,
    )
    assert res_v1.status_code == 200
    assert res_v1.json()["reproducibility_status"] == "partial_historical_snapshot"

    res_leg = client.post(
        f"/api/recommendations/{sid_leg}/what-if",
        json={"variable": "exposure_to_sunlight", "values": [True]},
        headers=user_headers,
    )
    assert res_leg.status_code == 200
    assert res_leg.json()["reproducibility_status"] == "legacy_session_current_settings"


def test_what_if_cross_user_isolation_returns_404(client, user_headers):
    session = _create_session(client, user_headers, _base_almonds())
    sid = session["id"]

    other_email = "iso.whatif@packsense.ai"
    client.post(
        "/api/auth/register",
        json={"full_name": "Other User", "email": other_email, "password": "StrongPassword!123"},
    )
    login = client.post("/api/auth/login", json={"email": other_email, "password": "StrongPassword!123"})
    assert login.status_code == 200
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    r = client.post(
        f"/api/recommendations/{sid}/what-if",
        json={"variable": "storage_temp_c", "values": [30]},
        headers=other_headers,
    )
    assert r.status_code == 404

    with SessionLocal() as db:
        u = db.query(User).filter_by(email=other_email).first()
        if u:
            db.delete(u)
            db.commit()


@pytest.mark.parametrize(
    "storage_type,storage_temp_c,expected_status",
    [
        ("frozen", -18.0, "consistent"),
        ("frozen", -10.0, "consistent"),
        ("frozen", 4.0, "inconsistent"),
        ("chilled", 4.0, "consistent"),
        ("chilled", 0.0, "consistent"),
        ("chilled", 8.0, "consistent"),
        ("chilled", -18.0, "inconsistent"),
        ("chilled", 22.0, "inconsistent"),
        ("ambient", 22.0, "consistent"),
        ("ambient", 5.0, "inconsistent"),
        ("ambient", 42.0, "inconsistent"),
        ("ambient", None, "not_assessed"),
        ("unknown", 20.0, "not_assessed"),
    ],
)
def test_assess_storage_consistency_unit(storage_type, storage_temp_c, expected_status):
    res = assess_storage_consistency({"storage_type": storage_type, "storage_temp_c": storage_temp_c})
    assert res["status"] == expected_status
    assert "not a universal" in res["engineering_assumption_note"].lower()


def test_consistency_separate_from_safety_and_applied_to_baseline(client, user_headers):
    # Ambient roasted almonds at 22°C: baseline is consistent and safe
    session = _create_session(client, user_headers, _base_almonds())
    sid = session["id"]
    before = _snapshot_db_session(sid)

    r = client.post(
        f"/api/recommendations/{sid}/what-if",
        json={"variable": "storage_temp_c", "values": [25.0, 5.0]},
        headers=user_headers,
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["baseline"]["consistency"]["status"] == "consistent"
    assert data["baseline"]["ranking_validity"] == "valid"
    assert data["baseline"]["diagnostic_only"] is False

    consistent_scen = data["scenarios"][0]
    assert consistent_scen["consistency"]["status"] == "consistent"
    assert consistent_scen["ranking_validity"] == "valid"
    assert consistent_scen["diagnostic_only"] is False
    assert consistent_scen["safety_blocked"] is False

    # Ambient at 5°C is inconsistent, yet NOT safety-blocked (low-aw dried almonds)
    inconsistent_safe = data["scenarios"][1]
    assert inconsistent_safe["consistency"]["status"] == "inconsistent"
    assert inconsistent_safe["ranking_validity"] == "diagnostic_only_inconsistent"
    assert inconsistent_safe["diagnostic_only"] is True
    assert inconsistent_safe["safety_blocked"] is False

    # Original session remains completely unchanged
    assert _snapshot_db_session(sid) == before

