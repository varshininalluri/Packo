"""Shelf-Life Estimation Service.

Combines:
1. Temperature-dependent Q10 rule-of-thumb kinetic adjustment (valid over narrow ΔT,
   NOT across freezing/thawing phase boundaries).
2. Packaging barrier-alignment multiplier.
3. Auxiliary ML RandomForestRegressor signal (explicitly labeled SYNTHETIC_DEMO_DATA).

NEVER guarantees food safety or shelf life — always outputs an ESTIMATE RANGE
with explicit assumptions, phase-boundary warnings, and microbial safety disclaimers.
"""

from typing import Any
from app.ml.model_manager import ml_manager
from app.models.food import FoodCommodity
from app.models.material import PackagingMaterial
from app.rules.food_safety_gate import evaluate_food_safety_gate
from app.rules.food_science_rules import LEVEL_RANK


def estimate_shelf_life(
    food_input: dict[str, Any],
    material: PackagingMaterial | None = None,
    matched_commodity: FoodCommodity | None = None,
) -> dict[str, Any]:
    desired_days = int(food_input.get("desired_shelf_life_days", 30))
    storage_temp = float(food_input.get("storage_temp_c", 20.0))
    storage_type = food_input.get("storage_type", "ambient")
    cat = food_input.get("food_category", "")
    proc = food_input.get("processing_condition", "processed")
    moisture = float(food_input.get("moisture_content_pct", 50.0))
    fat = float(food_input.get("fat_content_pct", 5.0))
    o2_sens = food_input.get("oxygen_sensitivity", "medium")
    moisture_sens = food_input.get("moisture_sensitivity", "medium")
    ox_sens = food_input.get("oxidation_sensitivity", "medium")
    microbial_risk = food_input.get("microbial_risk", "medium")

    safety_gate = evaluate_food_safety_gate(food_input, matched_commodity=matched_commodity)
    if safety_gate.is_blocked:
        return {
            "food_name": food_input.get("food_name", "Food Product"),
            "material_id": material.id if material else None,
            "material_code": material.code if material else None,
            "material_name": material.name if material else None,
            "safety_blocked": True,
            "safety_gate": safety_gate.to_dict(),
            "baseline_shelf_life_days": None,
            "kinetic_estimate_days": None,
            "estimated_min_days": None,
            "estimated_max_days": None,
            "estimated_midpoint_days": None,
            "desired_shelf_life_days": desired_days,
            "meets_target": False,
            "model_method": "Blocked by food-safety gate (no estimate generated)",
            "confidence_note": safety_gate.message or "Safety conditions not established.",
            "phase_boundary_warning": None,
            "assumptions": [],
            "factors": safety_gate.warnings,
            "ml_demo_signal_days": None,
        }

    is_fresh_produce = proc == "fresh" and cat in {"Fruits", "Vegetables"}

    # Determine reference shelf life (typical packaged baseline) & reference temp
    if matched_commodity is not None:
        ref_shelf = float(matched_commodity.typical_shelf_life_days)
        ref_temp = float(matched_commodity.default_storage_temp_c)
        q10 = float(matched_commodity.properties.q10_factor or 2.2) if matched_commodity.properties else 2.2
        ref_source = f"seeded reference commodity '{matched_commodity.name}' ({ref_shelf:g}d at {ref_temp:g}°C)"
    else:
        q10 = 2.2
        if storage_type == "frozen":
            ref_shelf, ref_temp = 240.0, -18.0
        elif is_fresh_produce:
            ref_shelf, ref_temp = 7.0, 4.0
        elif cat in {"Meat and Poultry", "Fish and Seafood"} and proc == "fresh":
            ref_shelf, ref_temp = 5.0, 2.0
        elif moisture <= 12.0:
            ref_shelf, ref_temp = 150.0, 22.0
        else:
            ref_shelf, ref_temp = 30.0, 20.0
        ref_source = f"generic category fallback ({ref_shelf:g}d at {ref_temp:g}°C)"

    # Detect physically invalid extrapolation across phase boundaries or wide ΔT
    raw_delta_t = storage_temp - ref_temp
    phase_warning = None
    if (ref_temp <= -5.0 and storage_temp >= 0.0) or (ref_temp >= 0.0 and storage_temp <= -5.0):
        phase_warning = (
            f"PHASE-BOUNDARY WARNING: Storage temperature ({storage_temp:g}°C) crosses the freezing boundary "
            f"relative to reference ({ref_temp:g}°C). Simple Q10 kinetic scaling is NOT physically valid across ice/water phase changes."
        )

    delta_t = max(-15.0, min(20.0, raw_delta_t))
    temp_factor = q10 ** (-delta_t / 10.0)
    # 0.65× is an assumed unoptimized/minimal-packaging baseline proxy (not measured unpackaged data)
    baseline_days = round(max(1.0, ref_shelf * 0.65 * temp_factor), 1)

    factors: list[str] = [
        f"Q10 temperature scaling (Q10≈{q10:.1f}, ΔT={raw_delta_t:+.1f}°C vs {ref_source}).",
        "Baseline proxy assumes 0.65× typical reference life under minimal/basic packaging (not experimentally measured).",
    ]
    if abs(raw_delta_t) > 10.0:
        factors.append(f"CAUTION: |ΔT| = {abs(raw_delta_t):.1f}°C exceeds typical narrow Q10 approximation validity (~±10°C).")
    if phase_warning:
        factors.append(phase_warning)

    pkg_multiplier = 1.0
    if material is not None:
        otr_lvl = LEVEL_RANK.get(material.oxygen_barrier_level, 2)
        wvtr_lvl = LEVEL_RANK.get(material.moisture_barrier_level, 2)
        light_lvl = LEVEL_RANK.get(material.light_barrier_level, 2)

        if is_fresh_produce:
            if material.breathable_or_perforated:
                pkg_multiplier = 1.55
                factors.append("Breathable/micro-perforated film slows wilting and prevents anaerobic decay.")
            elif material.code in {"PET", "PLA", "LDPE"}:
                pkg_multiplier = 1.30
                factors.append("Ventilated/non-hermetic rigid or film packaging reduces mechanical injury and dehydration.")
            else:
                pkg_multiplier = 0.65
                factors.append("WARNING: Impermeable packaging risks rapid anaerobic fermentation in fresh respiring produce.")
        else:
            barrier_bonus = 0.0
            if o2_sens == "high" or ox_sens == "high" or fat >= 15.0:
                barrier_bonus += (otr_lvl - 3) * 0.14
                factors.append(f"Oxygen barrier level ({material.oxygen_barrier_level.replace('_', ' ')}) adjusts oxidation rate.")
            if moisture_sens == "high" or moisture <= 12.0 or storage_type == "frozen":
                barrier_bonus += (wvtr_lvl - 3) * 0.12
                factors.append(f"Moisture barrier level ({material.moisture_barrier_level.replace('_', ' ')}) adjusts moisture/freezer-burn control.")
            if food_input.get("light_sensitivity") == "high":
                barrier_bonus += (light_lvl - 3) * 0.06
                factors.append(f"Light barrier level ({material.light_barrier_level.replace('_', ' ')}) adjusts photo-oxidation.")
            pkg_multiplier = max(0.55, min(1.85, 1.35 + barrier_bonus))

        if storage_type == "frozen" and not material.low_temp_suitable:
            pkg_multiplier *= 0.72
            factors.append("Sub-zero brittleness penalty applied for material unsuitable for deep-freeze storage.")

    kinetic_estimate = round(max(1.5, baseline_days * pkg_multiplier), 1)
    ml_signal_days = ml_manager.predict_shelf_life_days(food_input)

    # Weighted blend: 80% transparent Q10 kinetic estimate + 20% synthetic demo ML signal
    midpoint = round(max(1.5, kinetic_estimate * 0.80 + min(ml_signal_days, kinetic_estimate * 1.6) * 0.20), 1)
    est_min = round(max(1.0, midpoint * 0.80), 1)
    est_max = round(midpoint * 1.20, 1)

    meets_target = midpoint >= desired_days * 0.90

    if microbial_risk == "high":
        factors.append("High initial microbial risk: packaging alone cannot ensure safety; cold-chain & hygiene govern safe life.")

    assumptions = [
        f"Assumes uninterrupted storage near {storage_temp:g}°C and {food_input.get('relative_humidity_pct', 60):g}% RH.",
        "Uses a Q10 rule-of-thumb approximation (NOT a calibrated Arrhenius activation-energy model) plus 0.65× minimal-pack baseline proxy.",
        "Includes a 20% auxiliary signal from a RandomForestRegressor trained on SYNTHETIC_DEMO_DATA.",
        "Assumes intact hermetic or properly ventilated seal quality without pinholes or transit damage.",
        "DOES NOT model pathogen growth kinetics or replace real-time/accelerated microbiological challenge studies.",
    ]

    return {
        "food_name": food_input.get("food_name", "Food Product"),
        "material_id": material.id if material else None,
        "material_code": material.code if material else None,
        "material_name": material.name if material else "Selected / Best-Ranked Packaging",
        "baseline_shelf_life_days": baseline_days,
        "kinetic_estimate_days": kinetic_estimate,
        "estimated_min_days": est_min,
        "estimated_max_days": est_max,
        "estimated_midpoint_days": midpoint,
        "desired_shelf_life_days": desired_days,
        "meets_target": meets_target,
        "model_method": "Q10 Kinetic Approximation (80%) + Synthetic RF Regressor Demo Signal (20%)",
        "confidence_note": (
            "ESTIMATE ONLY — requires real-time or accelerated experimental shelf-life & microbial validation. "
            "Do not use directly to set regulatory 'Use By' dates."
        ),
        "phase_boundary_warning": phase_warning,
        "assumptions": assumptions,
        "factors": factors,
        "ml_demo_signal_days": ml_signal_days,
    }
