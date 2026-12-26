def test_materials_catalog_and_metadata(client):
    r = client.get("/api/materials")
    assert r.status_code == 200
    mats = r.json()
    assert len(mats) >= 20
    codes = {m["code"] for m in mats}
    for required in ("LDPE", "HDPE", "PET", "PP", "BOPP", "PVC", "ALU_FOIL", "MET_FILM",
                     "PAPER", "CORRUGATED", "GLASS", "METAL_CAN", "PLA", "CELLULOSE",
                     "CHITOSAN", "STARCH_BIO", "MULTILAYER", "MICRO_PERF", "BREATHABLE", "VACUUM_STRUCT"):
        assert required in codes, f"Missing material {required}"

    # Filter biodegradable
    r_bio = client.get("/api/materials?biodegradable=true")
    assert r_bio.status_code == 200
    assert all(m["biodegradable"] for m in r_bio.json())

    # Detail endpoint contains units, test conditions, and references
    first_id = mats[0]["id"]
    r_det = client.get(f"/api/materials/{first_id}")
    assert r_det.status_code == 200
    det = r_det.json()
    assert len(det["properties"]) >= 2
    assert det["properties"][0]["unit"]
    assert det["properties"][0]["data_status"] in {
        "sourced_typical", "estimated_range", "unavailable", "experimentally_verified"
    }

    # References endpoint
    r_ref = client.get("/api/materials/references")
    assert r_ref.status_code == 200
    assert len(r_ref.json()) >= 8


def test_foods_catalog_and_saved_products(client, user_headers):
    r_cats = client.get("/api/foods/categories")
    assert r_cats.status_code == 200
    assert len(r_cats.json()) >= 10

    r_foods = client.get("/api/foods")
    assert r_foods.status_code == 200
    assert len(r_foods.json()) >= 20

    # Save & delete user product
    sp_payload = {
        "name": "Test Dried Mango",
        "category_name": "Fruits",
        "payload_json": {"food_name": "Test Dried Mango", "moisture_content_pct": 14.0},
        "notes": "Saved test note",
    }
    r_save = client.post("/api/foods/saved", json=sp_payload, headers=user_headers)
    assert r_save.status_code == 201
    sp_id = r_save.json()["id"]

    r_list = client.get("/api/foods/saved/list", headers=user_headers)
    assert r_list.status_code == 200
    assert any(x["id"] == sp_id for x in r_list.json())

    r_del = client.delete(f"/api/foods/saved/{sp_id}", headers=user_headers)
    assert r_del.status_code == 204
