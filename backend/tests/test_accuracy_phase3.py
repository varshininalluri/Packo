from types import SimpleNamespace
import pytest
from app.database.session import SessionLocal
from app.models.recommendation import PackagingCompatibilityRule
from app.recommendation.hybrid_engine import run_hybrid_recommendation
from app.rules.food_science_rules import DEFAULT_RULE_WEIGHTS, evaluate_material_rules
from app.models.material import PackagingMaterial
from app.services.food_matcher import match_food_commodity


def _sample_commodities():
    names = [
        "Basmati Rice",
        "Strawberries",
        "Tomatoes",
        "Apples",
        "Baby Spinach",
        "Fresh Broccoli",
        "Whole Milk (Pasteurized)",
        "Roasted Almonds",
        "Walnut Halves",
        "Butter Biscuits / Crackers",
        "Potato Chips / Crisps",
        "Roasted Ground Coffee",
        "Frozen Green Peas",
        "Frozen Beef Steaks",
    ]
    return [SimpleNamespace(name=n) for n in names]


@pytest.mark.parametrize(
    "query,expected",
    [
        ("Strawberry", "Strawberries"),
        ("strawberry", "Strawberries"),
        ("Fresh Strawberries", "Strawberries"),
        ("Tomato", "Tomatoes"),
        ("Apple", "Apples"),
        ("Spinach", "Baby Spinach"),
        ("Whole Milk", "Whole Milk (Pasteurized)"),
        ("ground coffee", "Roasted Ground Coffee"),
        ("Frozen Peas", "Frozen Green Peas"),
        ("Almonds", "Roasted Almonds"),
        ("Butter Biscuit", "Butter Biscuits / Crackers"),
        ("Ice", None),
        ("ice", None),
        ("Mat", None),
        ("Nut", None),
        ("Unknown Mystery Food", None),
    ],
)
def test_exact_food_matcher_and_aliases(query, expected):
    matched = match_food_commodity(query, _sample_commodities())
    if expected is None:
        assert matched is None, f"Query '{query}' falsely matched '{matched.name}'"
    else:
        assert matched is not None and matched.name == expected


def test_untrained_materials_drop_ml_weight_and_rebalance(client, user_headers):
    payload = {
        "food_name": "Strawberry",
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
    r = client.post("/api/recommendations/analyze", json=payload, headers=user_headers)
    assert r.status_code == 201, r.text
    data = r.json()
    # Alias 'Strawberry' matched 'Strawberries' literature MAP range
    assert data["map_analysis"]["suggested_o2_range_pct"] is not None

    with SessionLocal() as db:
        engine_out = run_hybrid_recommendation(db, payload)
    by_code = {item["material_code"]: item for item in engine_out["recommendations"]}

    # Trained material uses non-zero ML weight
    micro = by_code["MICRO_PERF"]
    assert micro["ml_trained_for_material"] is True
    assert micro["ml_weight_applied"] == pytest.approx(0.13, abs=1e-4)
    assert sum(micro["weights_applied"].values()) == pytest.approx(1.0, abs=1e-3)

    # Untrained material (e.g., CORRUGATED or STARCH_BIO) has NO ML score or weight and re-balances to 1.0
    for code in ("CORRUGATED", "STARCH_BIO"):
        if code in by_code:
            item = by_code[code]
            assert item["ml_signal_score"] is None
            assert item["ml_trained_for_material"] is False
            assert item["ml_weight_applied"] == 0.0
            assert sum(item["weights_applied"].values()) == pytest.approx(1.0, abs=1e-3)
            # Verify formula did NOT use artificial 45.0 fallback
            expected_score = round(
                item["rule_score"] * (0.62 / 0.87)
                + item["sustainability_score"] * (0.13 / 0.87)
                + item["cost_score"] * (0.12 / 0.87),
                1,
            )
            assert item["compatibility_score"] == expected_score
            assert "ML excluded" in item["ranking_explanation"]


def test_default_rule_weights_match_exact_baseline_scores():
    with SessionLocal() as db:
        almonds_payload = {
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
        }
        out = run_hybrid_recommendation(db, almonds_payload)
        got = [(r["material_code"], r["compatibility_score"]) for r in out["recommendations"]]
        assert got == [
            ("MET_FILM", 89.8),
            ("ALU_FOIL", 80.2),
            ("MULTILAYER", 76.5),
            ("VACUUM_STRUCT", 75.7),
            ("METAL_CAN", 72.6),
        ]

        beef_payload = {
            "food_name": "Frozen Beef Steaks",
            "food_category": "Meat and Poultry",
            "processing_condition": "frozen",
            "moisture_content_pct": 68.0,
            "fat_content_pct": 12.0,
            "ph_value": 5.6,
            "water_activity": 0.99,
            "microbial_risk": "low",
            "oxygen_sensitivity": "high",
            "light_sensitivity": "medium",
            "moisture_sensitivity": "high",
            "oxidation_sensitivity": "high",
            "desired_shelf_life_days": 270,
            "storage_temp_c": -18.0,
            "relative_humidity_pct": 85.0,
            "storage_type": "frozen",
        }
        out_beef = run_hybrid_recommendation(db, beef_payload)
        got_beef = [(r["material_code"], r["compatibility_score"]) for r in out_beef["recommendations"]]
        assert got_beef == [
            ("VACUUM_STRUCT", 87.0),
            ("MULTILAYER", 80.2),
            ("MET_FILM", 76.8),
            ("ALU_FOIL", 73.9),
            ("METAL_CAN", 72.6),
        ]


def test_modified_db_rule_weights_change_scoring(client, admin_headers):
    with SessionLocal() as db:
        ldpe = db.query(PackagingMaterial).filter_by(code="LDPE").first()
        strawberries = {
            "food_name": "Strawberries",
            "food_category": "Fruits",
            "processing_condition": "fresh",
            "moisture_content_pct": 91.0,
            "fat_content_pct": 0.3,
            "ph_value": 3.4,
            "water_activity": 0.99,
            "microbial_risk": "high",
            "respiration_rate_ml_o2_kg_h": 22.0,
            "oxygen_sensitivity": "low",
            "light_sensitivity": "low",
            "moisture_sensitivity": "high",
            "oxidation_sensitivity": "low",
            "desired_shelf_life_days": 7,
            "storage_temp_c": 2.0,
            "relative_humidity_pct": 92.0,
            "storage_type": "chilled",
        }
        default_res = evaluate_material_rules(ldpe, strawberries, rule_weights=dict(DEFAULT_RULE_WEIGHTS))
        no_weight_res = evaluate_material_rules(ldpe, strawberries, rule_weights=None)
        assert default_res.score == no_weight_res.score

        # Halve R04 weight (28 -> 14): LDPE's +10 bonus drops to +5
        half_weights = dict(DEFAULT_RULE_WEIGHTS)
        half_weights["R04_FRESH_PRODUCE_RESPIRATION"] = 14.0
        half_res = evaluate_material_rules(ldpe, strawberries, rule_weights=half_weights)
        assert half_res.score < default_res.score
        assert default_res.score - half_res.score == pytest.approx(5.0, abs=0.1)

    # Also verify end-to-end via admin API -> recommendation analyze (save original and restore)
    rules = client.get("/api/admin/rules", headers=admin_headers).json()
    r04 = next(r for r in rules if r["rule_code"] == "R04_FRESH_PRODUCE_RESPIRATION")
    orig_w = r04["weight"]
    strawberries_api = {
        "food_name": "Strawberries",
        "food_category": "Fruits",
        "processing_condition": "fresh",
        "moisture_content_pct": 91.0,
        "fat_content_pct": 0.3,
        "ph_value": 3.4,
        "water_activity": 0.99,
        "microbial_risk": "high",
        "respiration_rate_ml_o2_kg_h": 22.0,
        "oxygen_sensitivity": "low",
        "light_sensitivity": "low",
        "moisture_sensitivity": "high",
        "oxidation_sensitivity": "low",
        "desired_shelf_life_days": 7,
        "storage_temp_c": 2.0,
        "relative_humidity_pct": 92.0,
        "storage_type": "chilled",
    }
    try:
        before = client.post("/api/recommendations/analyze", json=strawberries_api, headers=admin_headers).json()
        micro_before = next(x for x in before["recommendations"] if x["material_code"] == "MICRO_PERF")

        resp = client.put(f"/api/admin/rules/{r04['id']}", json={"weight": 14.0}, headers=admin_headers)
        assert resp.status_code == 200
        assert resp.json()["weight"] == 14.0

        after = client.post("/api/recommendations/analyze", json=strawberries_api, headers=admin_headers).json()
        micro_after = next(x for x in after["recommendations"] if x["material_code"] == "MICRO_PERF")
        assert micro_after["rule_score"] < micro_before["rule_score"]
        assert micro_after["compatibility_score"] < micro_before["compatibility_score"]
    finally:
        client.put(f"/api/admin/rules/{r04['id']}", json={"weight": orig_w}, headers=admin_headers)


@pytest.mark.parametrize("bad_pref", ["maximum", "strict", "low", "super_eco", "anything"])
def test_invalid_sustainability_preference_returns_422(client, user_headers, bad_pref):
    r = client.post(
        "/api/recommendations/analyze",
        json={
            "food_name": "Strawberries",
            "food_category": "Fruits",
            "processing_condition": "fresh",
            "moisture_content_pct": 91.0,
            "desired_shelf_life_days": 7,
            "storage_temp_c": 2.0,
            "storage_type": "chilled",
            "sustainability_preference": bad_pref,
        },
        headers=user_headers,
    )
    assert r.status_code == 422
