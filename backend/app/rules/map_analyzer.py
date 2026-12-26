"""Dedicated Modified Atmosphere Packaging (MAP) Analysis Module.

Evaluates suitability of passive vs active MAP, estimates theoretical steady-state
O2 and CO2 transmission demand using Fick's law mass-balance assumptions,
computes worst-case sealed headspace O2 depletion time using headspace volume,
and explicitly flags anaerobic respiration, temperature mismatch, and missing inputs.
"""

from typing import Any
from app.models.food import FoodCommodity


def analyze_map(food_input: dict[str, Any], matched_commodity: FoodCommodity | None = None) -> dict[str, Any]:
    cat = food_input.get("food_category", "")
    proc = food_input.get("processing_condition", "fresh")
    is_fresh_produce = proc == "fresh" and cat in {"Fruits", "Vegetables"}
    storage_temp = float(food_input.get("storage_temp_c", 4.0))
    resp_o2 = food_input.get("respiration_rate_ml_o2_kg_h")
    resp_co2 = food_input.get("respiration_rate_ml_co2_kg_h")
    product_mass_kg = float(food_input.get("product_mass_kg") or 0.5)
    headspace_l = float(food_input.get("headspace_volume_l") or 0.6)
    surface_area_m2 = float(food_input.get("package_surface_area_m2") or 0.08)

    missing_inputs: list[str] = []
    if is_fresh_produce:
        if resp_o2 is None:
            missing_inputs.append("Respiration rate (mL O2/kg·h) measured at actual storage temperature")
        if not food_input.get("product_mass_kg"):
            missing_inputs.append("Exact product mass per package (kg) [default 0.5 kg used]")
        if not food_input.get("package_surface_area_m2"):
            missing_inputs.append("Effective film surface area (m²) [default 0.08 m² used]")
        if not food_input.get("headspace_volume_l"):
            missing_inputs.append("Package headspace volume (L) [default 0.6 L used]")

    # Non-produce cases (meat, seafood, cheese, dry roasted nuts, snacks)
    if not is_fresh_produce:
        o2_sens = food_input.get("oxygen_sensitivity", "medium")
        fat = float(food_input.get("fat_content_pct", 0.0))
        if cat in {"Meat and Poultry", "Fish and Seafood"} and proc in {"fresh", "ready-to-eat"}:
            return {
                "is_fresh_produce": False,
                "map_suitable": True,
                "recommended_mode": "Active MAP (gas-flushed) or Vacuum",
                "gas_composition_note": (
                    "Non-respiring perishable protein typically uses low-O2 CO2/N2 flush (or high-O2 for red meat bloom) "
                    "combined with strict cold-chain control. Exact mixture must be validated microbiologically per product."
                ),
                "suggested_o2_range_pct": None,
                "suggested_co2_range_pct": None,
                "required_film_otr_estimate": "Low-OTR barrier film (< 10 cm³/(m²·day·atm) preferred)",
                "micro_perforation_needed": False,
                "breathable_film_guidance": "Do NOT use breathable/perforated films for oxygen-sensitive MAP meat/seafood.",
                "anaerobic_risks": [
                    "CRITICAL FOOD SAFETY WARNING: Low-O2 / vacuum seafood and meat carry psychrotrophic Clostridium botulinum risk if temperature rises above 3–4°C.",
                    "Packaging atmosphere is NOT a substitute for thermal or cold-chain safety validation.",
                ],
                "missing_inputs": [],
                "validation_status": "Experimental microbiological & shelf-life trial required before commercial use.",
            }
        elif o2_sens == "high" or fat >= 15.0:
            if cat == "Beverages" or ("milk" in (food_input.get("food_name") or "").lower() and proc != "dried"):
                return {
                    "is_fresh_produce": False,
                    "map_suitable": False,
                    "recommended_mode": "Headspace Minimized / Inert Rigid Closure (Not Film MAP)",
                    "gas_composition_note": "Liquid dairy/beverages typically rely on pasteurization, aseptic filling, UV-opaque rigid walls, and minimal headspace rather than flexible MAP pouches.",
                    "suggested_o2_range_pct": None,
                    "suggested_co2_range_pct": None,
                    "required_film_otr_estimate": "Container-dependent (per-package OTR, not flat film)",
                    "micro_perforation_needed": False,
                    "breathable_film_guidance": "Not applicable to liquid containers.",
                    "anaerobic_risks": ["Maintain strict cold-chain (≤4°C) for pasteurized milk and chilled juices."],
                    "missing_inputs": [],
                    "validation_status": "Standard liquid-container integrity & cold-chain verification required.",
                }
            return {
                "is_fresh_produce": False,
                "map_suitable": True,
                "recommended_mode": "Active MAP (Nitrogen flush / O2 absorber)",
                "gas_composition_note": (
                    "Inert N2 flush (minimizing residual O2, commonly <1–2% in commercial dry snack/nut packs) "
                    "slows oxidative rancidity and cushions fragile items (e.g., crisps, biscuits)."
                ),
                "suggested_o2_range_pct": "Minimize (< 2% target — verify experimentally)",
                "suggested_co2_range_pct": "Optional/trace (except degassing roasted coffee)",
                "required_film_otr_estimate": "High barrier (≤ 2 cm³/(m²·day·atm))",
                "micro_perforation_needed": False,
                "breathable_film_guidance": "Use metallized, aluminum foil, or EVOH multilayer barrier structures.",
                "anaerobic_risks": [
                    "For low-aw dry foods (aw < 0.65), anaerobic pathogen risk is minimal; monitor oil rancidity and moisture ingress.",
                ],
                "missing_inputs": [],
                "validation_status": "Verify residual O2 and headspace integrity with an O2 analyzer.",
            }
        return {
            "is_fresh_produce": False,
            "map_suitable": False,
            "recommended_mode": "Not typically required (standard protective packaging)",
            "gas_composition_note": "Standard ambient or chilled barrier packaging is normally sufficient for this product profile.",
            "suggested_o2_range_pct": None,
            "suggested_co2_range_pct": None,
            "required_film_otr_estimate": "Driven by moisture/light protection rather than gas flushing",
            "micro_perforation_needed": False,
            "breathable_film_guidance": "Not applicable.",
            "anaerobic_risks": [],
            "missing_inputs": [],
            "validation_status": "Standard packaging specification recommended.",
        }

    # Fresh respiring produce MAP analysis
    has_commodity_gas = (
        matched_commodity is not None
        and matched_commodity.map_gas_o2_min_pct is not None
        and matched_commodity.map_gas_co2_min_pct is not None
    )

    effective_resp_o2 = float(resp_o2) if resp_o2 is not None else 12.0
    if resp_co2 is not None and effective_resp_o2 > 0:
        effective_resp_co2 = float(resp_co2)
        rq = round(effective_resp_co2 / effective_resp_o2, 2)
    else:
        effective_resp_co2 = effective_resp_o2
        rq = 1.0

    # Fick's-law steady-state gas gradients (atm): use published commodity midpoint when available
    if has_commodity_gas:
        target_o2_pct = 0.5 * (matched_commodity.map_gas_o2_min_pct + matched_commodity.map_gas_o2_max_pct)
        target_co2_pct = 0.5 * (matched_commodity.map_gas_co2_min_pct + matched_commodity.map_gas_co2_max_pct)
        delta_o2_atm = max(0.05, round(0.209 - (target_o2_pct / 100.0), 3))
        delta_co2_atm = max(0.02, round((target_co2_pct / 100.0) - 0.0004, 3))
        grad_source = f"commodity literature midpoint ({target_o2_pct:g}% O2, {target_co2_pct:g}% CO2)"
    else:
        delta_o2_atm = 0.16  # illustrative fallback assuming ~5% internal O2
        delta_co2_atm = 0.05  # illustrative fallback assuming ~5% internal CO2
        grad_source = "illustrative fallback gradient (ΔO2=0.16 atm, ΔCO2=0.05 atm)"

    # Steady-state fluxes (cm³ / day)
    daily_o2_consumption_cm3 = effective_resp_o2 * product_mass_kg * 24.0
    daily_co2_production_cm3 = effective_resp_co2 * product_mass_kg * 24.0
    safe_area = max(surface_area_m2, 0.01)
    estimated_otr_needed = round(daily_o2_consumption_cm3 / (safe_area * delta_o2_atm), 0)
    estimated_co2tr_needed = round(daily_co2_production_cm3 / (safe_area * delta_co2_atm), 0)

    # Worst-case sealed (zero-permeation) headspace O2 depletion time from 20.9% to 3.0% (illustrative hypoxic threshold)
    headspace_cm3 = max(headspace_l, 0.05) * 1000.0
    hourly_o2_cm3 = max(effective_resp_o2 * product_mass_kg, 0.05)
    depletion_hours_sealed = round((headspace_cm3 * (0.209 - 0.03)) / hourly_o2_cm3, 1)

    micro_perf_needed = effective_resp_o2 >= 12.0 or estimated_otr_needed > 18000.0
    if micro_perf_needed:
        mode = "Passive Equilibrium MAP (EMAP) with Micro-Perforated Film"
        film_guidance = (
            "Select laser/needle micro-perforated anti-fog BOPP or PE film. "
            "Standard unperforated polyolefins cannot supply sufficient O2 flux for this respiration rate."
        )
    else:
        mode = "Passive Equilibrium MAP (EMAP) with High-OTR Breathable Film"
        film_guidance = (
            "Use non-perforated breathable EVA/metallocene PE film with anti-fog coating "
            "matched to chilled temperature and product mass."
        )

    o2_range = None
    co2_range = None
    gas_note = (
        "No validated cultivar-specific gas composition range is stored for this exact input. "
        "Do NOT apply a universal gas mixture — determine equilibrium O2/CO2 experimentally at actual storage temperature."
    )
    if has_commodity_gas:
        o2_range = f"{matched_commodity.map_gas_o2_min_pct:g}–{matched_commodity.map_gas_o2_max_pct:g}% O2 (published literature typical)"
        co2_range = f"{matched_commodity.map_gas_co2_min_pct:g}–{matched_commodity.map_gas_co2_max_pct:g}% CO2 (published literature typical)"
        gas_note = matched_commodity.map_notes or "Verify cultivar tolerance and temperature sensitivity before scaling."

    risks = [
        f"In a sealed impermeable pack, headspace O2 would drop from ~21% to ~3% in approximately {depletion_hours_sealed} hours (assuming constant R_O2={effective_resp_o2:g} mL/kg·h, {headspace_l:g} L headspace, {product_mass_kg:g} kg mass).",
        "Anaerobic respiration & ethanol fermentation occur if O2 drops below the commodity's lower oxygen limit (LOL).",
        "Off-flavors, sour/sulfurous odors, and tissue injury occur from excess CO2 accumulation.",
        "Temperature abuse risk: respiration rate typically rises faster (Q10 ≈ 2–3) than polymer film O2 permeability (Q10 ≈ 1.3–1.8).",
    ]
    if storage_temp >= 10.0:
        risks.append(f"Elevated storage temperature ({storage_temp:g}°C) accelerates respiration — verify R_O2 was measured at {storage_temp:g}°C.")
    if rq >= 1.15:
        risks.append(f"Elevated Respiratory Quotient (RQ={rq}) may indicate physiological stress or onset of anaerobic metabolism.")

    validation_status = (
        "ESTIMATE REQUIRING EXPERIMENTAL VALIDATION — missing/defaulted input(s): " + "; ".join(missing_inputs)
        if missing_inputs
        else f"Steady-state mass-balance estimate ({grad_source}) — confirm actual headspace O2/CO2 via gas analyzer during cold-chain trial."
    )

    return {
        "is_fresh_produce": True,
        "map_suitable": True,
        "recommended_mode": mode,
        "gas_composition_note": gas_note,
        "suggested_o2_range_pct": o2_range,
        "suggested_co2_range_pct": co2_range,
        "respiration_rate_used_ml_o2_kg_h": effective_resp_o2,
        "respiration_is_default_estimate": resp_o2 is None,
        "respiratory_quotient": rq,
        "product_mass_kg": product_mass_kg,
        "headspace_volume_l": headspace_l,
        "package_surface_area_m2": surface_area_m2,
        "sealed_o2_depletion_to_3pct_hours": depletion_hours_sealed,
        "daily_o2_demand_cm3": round(daily_o2_consumption_cm3, 1),
        "daily_co2_output_cm3": round(daily_co2_production_cm3, 1),
        "required_film_otr_estimate": f"~{estimated_otr_needed:,.0f} cm³/(m²·day·atm) (Fick's law estimate, ΔO2={delta_o2_atm:g} atm)",
        "required_film_co2tr_estimate": f"~{estimated_co2tr_needed:,.0f} cm³/(m²·day·atm) (Fick's law estimate, ΔCO2={delta_co2_atm:g} atm)",
        "gradient_assumption": grad_source,
        "micro_perforation_needed": micro_perf_needed,
        "breathable_film_guidance": film_guidance,
        "anaerobic_risks": risks,
        "missing_inputs": missing_inputs,
        "validation_status": validation_status,
    }
