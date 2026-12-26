"""Synthetic Demonstration Dataset Generator for ML Pipeline Development.

IMPORTANT SCIENTIFIC DISCLOSURE:
This module generates a SYNTHETIC dataset derived from established food-science
heuristics solely to demonstrate, train, and test the end-to-end scikit-learn
ML pipeline. It does NOT represent experimentally validated laboratory data.
Replace this generator with verified experimental datasets once available.
"""

import numpy as np
import pandas as pd

CATEGORIES = [
    "Fruits",
    "Vegetables",
    "Dairy Products",
    "Meat and Poultry",
    "Fish and Seafood",
    "Bakery Products",
    "Cereals and Grains",
    "Nuts and Oilseeds",
    "Processed Foods",
    "Beverages",
]

PROCESSING_CONDITIONS = ["fresh", "processed", "dried", "frozen", "ready-to-eat"]
STORAGE_TYPES = ["ambient", "chilled", "frozen"]

# Representative canonical material targets for synthetic training labels
MATERIAL_CODES = [
    "LDPE", "HDPE", "PET", "PP", "BOPP", "ALU_FOIL", "MET_FILM",
    "PAPER", "GLASS", "METAL_CAN", "PLA", "MULTILAYER",
    "MICRO_PERF", "BREATHABLE", "VACUUM_STRUCT",
]


def _choose_synthetic_material(row: dict, rng: np.random.Generator) -> str:
    cat = row["food_category"]
    proc = row["processing_condition"]
    storage = row["storage_type"]
    fat = row["fat_content_pct"]
    moisture = row["moisture_content_pct"]
    resp = row["respiration_rate_ml_o2_kg_h"]
    shelf = row["desired_shelf_life_days"]
    ph = row["ph_value"]

    if proc == "fresh" and cat in {"Fruits", "Vegetables"}:
        if resp >= 15:
            return rng.choice(["MICRO_PERF", "BREATHABLE", "PET"], p=[0.65, 0.25, 0.10])
        return rng.choice(["BREATHABLE", "MICRO_PERF", "PET", "PLA"], p=[0.50, 0.20, 0.20, 0.10])

    if storage == "frozen":
        if fat >= 8 or cat in {"Meat and Poultry", "Fish and Seafood"}:
            return rng.choice(["VACUUM_STRUCT", "MULTILAYER", "LDPE"], p=[0.55, 0.30, 0.15])
        return rng.choice(["LDPE", "VACUUM_STRUCT", "HDPE"], p=[0.55, 0.25, 0.20])

    if cat == "Beverages":
        if shelf >= 240:
            return rng.choice(["METAL_CAN", "GLASS", "PET"], p=[0.40, 0.35, 0.25])
        return rng.choice(["PET", "GLASS", "METAL_CAN"], p=[0.55, 0.25, 0.20])

    if cat in {"Meat and Poultry", "Fish and Seafood"}:
        if proc == "processed" and shelf >= 180:
            return rng.choice(["METAL_CAN", "MULTILAYER", "ALU_FOIL"], p=[0.55, 0.25, 0.20])
        return rng.choice(["VACUUM_STRUCT", "MULTILAYER", "PP"], p=[0.55, 0.30, 0.15])

    if cat == "Nuts and Oilseeds" or (fat >= 20 and moisture <= 12):
        if shelf >= 240:
            return rng.choice(["ALU_FOIL", "MET_FILM", "VACUUM_STRUCT"], p=[0.45, 0.35, 0.20])
        return rng.choice(["MET_FILM", "ALU_FOIL", "MULTILAYER"], p=[0.50, 0.25, 0.25])

    if cat == "Dairy Products":
        if moisture <= 10:
            return rng.choice(["ALU_FOIL", "METAL_CAN", "MET_FILM"], p=[0.45, 0.30, 0.25])
        if fat >= 20:
            return rng.choice(["VACUUM_STRUCT", "MULTILAYER", "ALU_FOIL"], p=[0.45, 0.40, 0.15])
        return rng.choice(["HDPE", "GLASS", "PP"], p=[0.55, 0.25, 0.20])

    if cat == "Bakery Products":
        if proc == "dried" or moisture <= 10:
            return rng.choice(["BOPP", "MET_FILM", "ALU_FOIL"], p=[0.55, 0.30, 0.15])
        return rng.choice(["LDPE", "BOPP", "PAPER"], p=[0.45, 0.30, 0.25])

    if cat == "Cereals and Grains":
        if moisture <= 15:
            return rng.choice(["HDPE", "BOPP", "PAPER", "LDPE"], p=[0.35, 0.30, 0.20, 0.15])
        return rng.choice(["PP", "HDPE", "MULTILAYER"], p=[0.45, 0.35, 0.20])

    # Processed foods fallback
    if ph <= 4.3 and moisture >= 50:
        return rng.choice(["GLASS", "METAL_CAN", "PP", "MULTILAYER"], p=[0.40, 0.25, 0.20, 0.15])
    if shelf >= 180 and moisture <= 10:
        return rng.choice(["MET_FILM", "ALU_FOIL", "MULTILAYER"], p=[0.45, 0.35, 0.20])
    return rng.choice(["MULTILAYER", "MET_FILM", "PP", "BOPP"], p=[0.35, 0.25, 0.25, 0.15])


def generate_synthetic_dataset(n_samples: int = 1200, random_state: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(random_state)
    rows = []

    for _ in range(n_samples):
        cat = str(rng.choice(CATEGORIES))
        if cat in {"Fruits", "Vegetables"}:
            proc = str(rng.choice(["fresh", "frozen", "dried"], p=[0.70, 0.15, 0.15]))
        elif cat == "Beverages":
            proc = str(rng.choice(["ready-to-eat", "processed"], p=[0.6, 0.4]))
        elif cat in {"Cereals and Grains", "Nuts and Oilseeds"}:
            proc = str(rng.choice(["dried", "processed"], p=[0.65, 0.35]))
        else:
            proc = str(rng.choice(PROCESSING_CONDITIONS))

        if proc == "frozen":
            storage = "frozen"
            temp = float(rng.uniform(-22, -12))
            rh = float(rng.uniform(75, 92))
            shelf = int(rng.integers(120, 420))
        elif proc == "fresh" and cat in {"Fruits", "Vegetables", "Meat and Poultry", "Fish and Seafood"}:
            storage = "chilled"
            temp = float(rng.uniform(0, 10))
            rh = float(rng.uniform(80, 96))
            shelf = int(rng.integers(4, 30))
        elif cat == "Dairy Products" and proc != "dried":
            storage = "chilled"
            temp = float(rng.uniform(2, 6))
            rh = float(rng.uniform(65, 85))
            shelf = int(rng.integers(7, 150))
        else:
            storage = str(rng.choice(["ambient", "chilled"], p=[0.78, 0.22]))
            temp = float(rng.uniform(16, 28) if storage == "ambient" else rng.uniform(1, 8))
            rh = float(rng.uniform(45, 75))
            shelf = int(rng.integers(14, 540))

        if proc == "dried":
            moisture = float(rng.uniform(2.0, 14.0))
            aw = float(rng.uniform(0.18, 0.65))
        elif cat in {"Nuts and Oilseeds"}:
            moisture = float(rng.uniform(2.0, 7.0))
            aw = float(rng.uniform(0.25, 0.55))
        else:
            moisture = float(rng.uniform(30.0, 94.0))
            aw = float(rng.uniform(0.85, 0.99))

        if cat == "Nuts and Oilseeds":
            fat = float(rng.uniform(35.0, 68.0))
        elif cat in {"Dairy Products", "Meat and Poultry", "Fish and Seafood", "Processed Foods"}:
            fat = float(rng.uniform(2.0, 38.0))
        else:
            fat = float(rng.uniform(0.0, 15.0))

        ph = float(rng.uniform(2.8, 4.5) if cat in {"Fruits", "Beverages"} else rng.uniform(4.8, 7.0))
        resp = float(rng.uniform(3.0, 38.0)) if (proc == "fresh" and cat in {"Fruits", "Vegetables"}) else 0.0

        row = {
            "food_category": cat,
            "processing_condition": proc,
            "storage_type": storage,
            "moisture_content_pct": round(moisture, 1),
            "fat_content_pct": round(fat, 1),
            "ph_value": round(ph, 2),
            "water_activity": round(aw, 2),
            "respiration_rate_ml_o2_kg_h": round(resp, 1),
            "storage_temp_c": round(temp, 1),
            "relative_humidity_pct": round(rh, 1),
            "desired_shelf_life_days": shelf,
            "transport_duration_hours": round(float(rng.uniform(2, 120)), 1),
        }
        row["target_material_code"] = _choose_synthetic_material(row, rng)

        # Synthetic shelf-life baseline (days) for regressor demonstration only
        base_days = max(
            3.0,
            shelf * (0.45 + 0.35 * (1.0 - min(aw, 0.99)) + 0.25 * (storage == "frozen") + rng.normal(0, 0.08)),
        )
        row["synthetic_achieved_shelf_life_days"] = round(float(np.clip(base_days, 2.0, 1100.0)), 1)
        rows.append(row)

    return pd.DataFrame(rows)
