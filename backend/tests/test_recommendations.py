def test_fresh_produce_recommends_breathable_and_map(client, user_headers):
    payload = {
        "food_name": "Strawberries",
        "food_category": "Fruits",
        "variety": "Fresh whole",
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
        "desired_shelf_life_days": 8,
        "storage_temp_c": 2.0,
        "relative_humidity_pct": 92.0,
        "storage_type": "chilled",
        "transport_duration_hours": 18,
        "mechanical_handling_intensity": "medium",
        "sustainability_preference": "balanced",
        "product_mass_kg": 0.5,
        "package_surface_area_m2": 0.08,
        "headspace_volume_l": 0.7,
    }
    r = client.post("/api/recommendations/analyze", json=payload, headers=user_headers)
    assert r.status_code == 201, r.text
    data = r.json()
    assert len(data["recommendations"]) == 5
    top_codes = [rec["material_code"] for rec in data["recommendations"][:3]]
    assert any(c in {"MICRO_PERF", "BREATHABLE"} for c in top_codes), f"Expected breathable film in top 3, got {top_codes}"
    assert data["recommendations"][0]["material_code"] not in {"ALU_FOIL", "METAL_CAN", "VACUUM_STRUCT"}
    assert data["map_analysis"]["is_fresh_produce"] is True
    assert data["map_analysis"]["map_suitable"] is True
    assert len(data["map_analysis"]["anaerobic_risks"]) >= 1
    assert data["ml_metadata"]["data_source_type"] == "SYNTHETIC_DEMO_DATA"


def test_high_fat_nuts_recommend_high_barrier(client, user_headers):
    payload = {
        "food_name": "Roasted Almonds",
        "food_category": "Nuts and Oilseeds",
        "processing_condition": "processed",
        "moisture_content_pct": 3.0,
        "fat_content_pct": 52.0,
        "ph_value": 6.2,
        "water_activity": 0.35,
        "microbial_risk": "low",
        "oxygen_sensitivity": "high",
        "light_sensitivity": "high",
        "moisture_sensitivity": "high",
        "oxidation_sensitivity": "high",
        "desired_shelf_life_days": 270,
        "storage_temp_c": 22.0,
        "relative_humidity_pct": 55.0,
        "storage_type": "ambient",
        "transport_duration_hours": 48,
        "mechanical_handling_intensity": "medium",
        "sustainability_preference": "performance_first",
    }
    r = client.post("/api/recommendations/analyze", json=payload, headers=user_headers)
    assert r.status_code == 201, r.text
    data = r.json()
    top_codes = [rec["material_code"] for rec in data["recommendations"][:3]]
    assert any(c in {"MET_FILM", "ALU_FOIL", "MULTILAYER", "VACUUM_STRUCT", "METAL_CAN"} for c in top_codes)
    assert "PVC" not in top_codes
    assert "PAPER" not in top_codes


def test_invalid_input_validation_and_user_isolation(client, user_headers):
    # Invalid moisture > 100
    bad = {
        "food_name": "Bad Food",
        "food_category": "Fruits",
        "moisture_content_pct": 150.0,
        "desired_shelf_life_days": 10,
        "storage_temp_c": 4.0,
    }
    r_bad = client.post("/api/recommendations/analyze", json=bad, headers=user_headers)
    assert r_bad.status_code == 422

    # Create a session as demo user
    good = {
        "food_name": "Frozen Beef Steaks",
        "food_category": "Meat and Poultry",
        "processing_condition": "frozen",
        "moisture_content_pct": 68.0,
        "fat_content_pct": 12.0,
        "ph_value": 5.6,
        "oxygen_sensitivity": "high",
        "moisture_sensitivity": "high",
        "oxidation_sensitivity": "high",
        "desired_shelf_life_days": 240,
        "storage_temp_c": -18.0,
        "relative_humidity_pct": 85.0,
        "storage_type": "frozen",
    }
    s1 = client.post("/api/recommendations/analyze", json=good, headers=user_headers)
    assert s1.status_code == 201
    s1_id = s1.json()["id"]

    # Second user cannot read first user's session
    reg = client.post(
        "/api/auth/register",
        json={"full_name": "Other User", "email": "other.isolation@example.com", "password": "Password123!"},
    )
    assert reg.status_code == 201
    other_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    r_iso = client.get(f"/api/recommendations/{s1_id}", headers=other_headers)
    assert r_iso.status_code == 404

    # Compare endpoint with demo user's sessions
    listing = client.get("/api/recommendations", headers=user_headers).json()
    assert len(listing) >= 2
    r_cmp = client.post(
        "/api/recommendations/compare",
        json={"session_ids": [listing[0]["id"], listing[1]["id"]]},
        headers=user_headers,
    )
    assert r_cmp.status_code == 200
    assert len(r_cmp.json()) == 2
