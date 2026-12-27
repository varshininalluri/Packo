import pytest
from app.rules.food_safety_gate import cap_preserving_critical


@pytest.mark.parametrize("proc", ["fresh", "ready-to-eat", "frozen"])
def test_blocks_unsafe_ambient_low_acid_high_aw_states(client, user_headers, proc):
    payload = {
        "food_name": f"Unsafe {proc} Curry",
        "food_category": "Processed Foods",
        "processing_condition": proc,
        "moisture_content_pct": 72.0,
        "fat_content_pct": 6.0,
        "ph_value": 5.8,
        "water_activity": 0.94,
        "microbial_risk": "high",
        "storage_type": "ambient",
        "storage_temp_c": 24.0,
        "relative_humidity_pct": 60.0,
        "desired_shelf_life_days": 30,
    }
    r = client.post("/api/recommendations/analyze", json=payload, headers=user_headers)
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["summary"]["safety_blocked"] is True
    assert data["summary"]["safety_gate"]["status"] == "blocked"
    assert data["summary"]["safety_gate"]["aw_basis"] == "measured_input"
    assert data["recommendations"] == []
    assert data["shelf_life_prediction"] is None

    # Preserved in history
    hist = client.get("/api/recommendations", headers=user_headers).json()
    matched = next(item for item in hist if item["id"] == data["id"])
    assert matched["top_material_code"] is None

    # PDF notice can still be generated without crashing
    r_pdf = client.get(f"/api/reports/{data['id']}/download", headers=user_headers)
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF")


def test_blocks_processed_ambient_without_declaration_or_details(client, user_headers):
    base = {
        "food_name": "Low-Acid Bean Soup",
        "food_category": "Processed Foods",
        "processing_condition": "processed",
        "moisture_content_pct": 80.0,
        "fat_content_pct": 2.0,
        "ph_value": 5.9,
        "water_activity": 0.97,
        "storage_type": "ambient",
        "storage_temp_c": 22.0,
        "desired_shelf_life_days": 180,
    }
    # No declaration at all
    r1 = client.post("/api/recommendations/analyze", json=base, headers=user_headers)
    assert r1.status_code == 201
    assert r1.json()["summary"]["safety_blocked"] is True
    assert r1.json()["recommendations"] == []

    # Checkbox ticked alone WITHOUT process type / details is STILL blocked
    r2 = client.post(
        "/api/recommendations/analyze",
        json={**base, "thermal_process_confirmed": True},
        headers=user_headers,
    )
    assert r2.status_code == 201
    assert r2.json()["summary"]["safety_blocked"] is True
    assert r2.json()["recommendations"] == []


def test_processed_with_declaration_and_details_is_conditional_with_warning(client, user_headers):
    payload = {
        "food_name": "Retort Lentil Stew",
        "food_category": "Processed Foods",
        "processing_condition": "processed",
        "moisture_content_pct": 78.0,
        "fat_content_pct": 3.0,
        "ph_value": 5.6,
        "water_activity": 0.96,
        "storage_type": "ambient",
        "storage_temp_c": 22.0,
        "desired_shelf_life_days": 365,
        "thermal_process_confirmed": True,
        "thermal_process_type": "retort",
        "thermal_process_authority": "PA-TEST-2026",
        "thermal_process_details": "Retort 121C for 28 min, target F0 >= 6, commercial sterility incubation.",
    }
    r = client.post("/api/recommendations/analyze", json=payload, headers=user_headers)
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["summary"]["safety_blocked"] is False
    gate = data["summary"]["safety_gate"]
    assert gate["status"] == "conditional_declaration"
    assert gate["process_declaration_status"] == "user_declared_not_verified"
    assert len(data["recommendations"]) == 5
    # Every recommendation must carry the non-truncated conditional declaration warning
    for rec in data["recommendations"]:
        assert any("CONDITIONAL — USER DECLARATION ONLY" in lim for lim in rec["limitations"])


def test_unknown_aw_uses_conservative_policy_never_moisture_proxy(client, user_headers):
    payload = {
        "food_name": "Unlabeled Cooked Pasta",
        "food_category": "Processed Foods",
        "processing_condition": "ready-to-eat",
        "moisture_content_pct": 25.0,  # deliberately low enough that a naive proxy might guess low aw
        "fat_content_pct": 1.0,
        "ph_value": 5.9,
        "storage_type": "ambient",
        "storage_temp_c": 22.0,
        "desired_shelf_life_days": 14,
    }
    r = client.post("/api/recommendations/analyze", json=payload, headers=user_headers)
    assert r.status_code == 201
    gate = r.json()["summary"]["safety_gate"]
    assert gate["is_blocked"] is True
    assert gate["aw_basis"] == "unknown_conservative_assumption"
    assert gate["aw_used"] is None
    assert "WATER ACTIVITY UNCERTAIN" in (gate["aw_uncertainty_note"] or "")


def test_standalone_shelf_life_endpoint_respects_safety_gate(client):
    r = client.post(
        "/api/shelf-life/predict",
        json={
            "food_name": "Ambient Fresh Fish",
            "food_category": "Fish and Seafood",
            "processing_condition": "fresh",
            "moisture_content_pct": 70.0,
            "ph_value": 6.2,
            "water_activity": 0.99,
            "storage_type": "ambient",
            "storage_temp_c": 22.0,
            "desired_shelf_life_days": 7,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["safety_blocked"] is True
    assert body["estimated_midpoint_days"] is None
    assert body["estimated_min_days"] is None


def test_dried_ambient_with_high_moisture_and_unknown_aw_blocks(client, user_headers):
    r = client.post(
        "/api/recommendations/analyze",
        json={
            "food_name": "Unverified Semi-Dry Jerky",
            "food_category": "Meat and Poultry",
            "processing_condition": "dried",
            "moisture_content_pct": 22.0,
            "fat_content_pct": 5.0,
            "ph_value": 5.7,
            "storage_type": "ambient",
            "storage_temp_c": 22.0,
            "desired_shelf_life_days": 60,
        },
        headers=user_headers,
    )
    assert r.status_code == 201
    assert r.json()["summary"]["safety_blocked"] is True
    assert r.json()["summary"]["safety_gate"]["reason_code"] == "LOW_ACID_AMBIENT_DRIED_UNVERIFIED_AW"


def test_ambient_acidic_food_still_allowed_regression(client, user_headers):
    r = client.post(
        "/api/recommendations/analyze",
        json={
            "food_name": "Tomato Salsa",
            "food_category": "Processed Foods",
            "processing_condition": "processed",
            "moisture_content_pct": 85.0,
            "fat_content_pct": 0.5,
            "ph_value": 4.0,
            "water_activity": 0.97,
            "storage_type": "ambient",
            "storage_temp_c": 22.0,
            "desired_shelf_life_days": 180,
        },
        headers=user_headers,
    )
    assert r.status_code == 201
    assert r.json()["summary"]["safety_blocked"] is False
    assert len(r.json()["recommendations"]) == 5


def test_cap_preserving_critical_never_truncates_safety_warnings():
    items = [
        "Minor note 1",
        "Minor note 2",
        "Minor note 3",
        "Minor note 4",
        "Minor note 5",
        "CRITICAL FOOD SAFETY WARNING: C. botulinum risk!",
        "WATER ACTIVITY UNCERTAIN: aw not measured.",
    ]
    kept = cap_preserving_critical(items, max_regular=4)
    assert "CRITICAL FOOD SAFETY WARNING: C. botulinum risk!" in kept
    assert "WATER ACTIVITY UNCERTAIN: aw not measured." in kept
    assert len(kept) == 6
