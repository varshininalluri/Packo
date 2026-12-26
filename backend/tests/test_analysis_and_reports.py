def test_shelf_life_sustainability_cost_and_pdf_report(client, user_headers):
    # Shelf-life prediction
    r_sl = client.post(
        "/api/shelf-life/predict",
        json={
            "food_name": "Roasted Almonds",
            "food_category": "Nuts and Oilseeds",
            "processing_condition": "processed",
            "moisture_content_pct": 3.0,
            "fat_content_pct": 52.0,
            "oxygen_sensitivity": "high",
            "moisture_sensitivity": "high",
            "oxidation_sensitivity": "high",
            "storage_type": "ambient",
            "storage_temp_c": 22.0,
            "desired_shelf_life_days": 270,
        },
    )
    assert r_sl.status_code == 200
    sl = r_sl.json()
    assert sl["estimated_min_days"] <= sl["estimated_midpoint_days"] <= sl["estimated_max_days"]
    assert "ESTIMATE" in sl["confidence_note"].upper()

    # Sustainability analysis
    r_sust = client.post("/api/sustainability/analyze", json={})
    assert r_sust.status_code == 200
    assert len(r_sust.json()["results"]) >= 20
    assert "caveat" in r_sust.json()

    # Cost comparison
    r_cost = client.post("/api/cost/compare", json={"max_budget_usd": 0.08})
    assert r_cost.status_code == 200
    assert len(r_cost.json()["results"]) >= 20
    assert "ILLUSTRATIVE" in r_cost.json()["disclaimer"].upper()

    # Create a recommendation session first (keeps test independent of execution order)
    r_rec = client.post(
        "/api/recommendations/analyze",
        json={
            "food_name": "Baby Spinach",
            "food_category": "Vegetables",
            "processing_condition": "fresh",
            "moisture_content_pct": 91.5,
            "fat_content_pct": 0.4,
            "ph_value": 6.4,
            "water_activity": 0.99,
            "microbial_risk": "high",
            "respiration_rate_ml_o2_kg_h": 32.0,
            "oxygen_sensitivity": "low",
            "light_sensitivity": "medium",
            "moisture_sensitivity": "high",
            "oxidation_sensitivity": "low",
            "desired_shelf_life_days": 10,
            "storage_temp_c": 4.0,
            "relative_humidity_pct": 95.0,
            "storage_type": "chilled",
        },
        headers=user_headers,
    )
    assert r_rec.status_code == 201
    sid = r_rec.json()["id"]

    r_pdf = client.get(f"/api/reports/{sid}/download", headers=user_headers)
    assert r_pdf.status_code == 200
    assert r_pdf.headers["content-type"] == "application/pdf"
    assert r_pdf.content.startswith(b"%PDF")
    assert len(r_pdf.content) > 1500

    # Dashboard summary reflects actual backend data
    r_dash = client.get("/api/dashboard/summary", headers=user_headers)
    assert r_dash.status_code == 200
    dash = r_dash.json()
    assert dash["total_recommendations"] >= 1
    assert dash["total_reports_generated"] >= 1
