def test_admin_rbac_and_management(client, user_headers, admin_headers):
    # General user is forbidden from admin endpoints
    assert client.get("/api/admin/statistics", headers=user_headers).status_code == 403
    assert client.get("/api/admin/ml-info", headers=user_headers).status_code == 403

    # Admin statistics
    r_stats = client.get("/api/admin/statistics", headers=admin_headers)
    assert r_stats.status_code == 200
    stats = r_stats.json()
    assert stats["total_packaging_materials"] >= 20
    assert stats["total_food_commodities"] >= 20
    assert stats["total_rules"] >= 10

    # Admin ML info transparently discloses synthetic data
    r_ml = client.get("/api/admin/ml-info", headers=admin_headers)
    assert r_ml.status_code == 200
    assert r_ml.json()["data_source_type"] == "SYNTHETIC_DEMO_DATA"

    # Admin update material cost
    mats = client.get("/api/admin/materials", headers=admin_headers).json()
    ldpe = next(m for m in mats if m["code"] == "LDPE")
    r_upd = client.put(
        f"/api/admin/materials/{ldpe['id']}",
        json={"cost_per_kg_usd": 2.15, "cost_basis": "supplier_quote"},
        headers=admin_headers,
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["costs"][0]["cost_per_kg_usd"] == 2.15

    # Admin rules list & update
    rules = client.get("/api/admin/rules", headers=admin_headers).json()
    assert len(rules) >= 10
    r_rule = client.put(
        f"/api/admin/rules/{rules[0]['id']}",
        json={"weight": 20.0},
        headers=admin_headers,
    )
    assert r_rule.status_code == 200
    assert r_rule.json()["weight"] == 20.0

    # Admin health check
    r_health = client.get("/api/admin/health", headers=admin_headers)
    assert r_health.status_code == 200
    assert r_health.json()["database_connected"] is True
