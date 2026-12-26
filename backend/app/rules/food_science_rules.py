"""Layer A: Modular Food-Science Rule Engine.

Evaluates food commodity physical, chemical, biological, storage, and logistics
attributes against a packaging material's documented properties and configurable
rules loaded from the database.
"""

from dataclasses import dataclass, field
from typing import Any
from app.models.material import PackagingMaterial


LEVEL_RANK = {
    "very_low": 1,
    "low": 2,
    "medium": 3,
    "medium_high": 4,
    "high": 5,
    "very_high": 6,
}


@dataclass
class RuleEvaluationResult:
    score: float  # 0 to 100
    reasons: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    triggered_rules: list[str] = field(default_factory=list)
    target_otr_range: str = "Not critical"
    target_wvtr_range: str = "Not critical"
    target_mechanical: str = "Standard flexible or rigid handling"
    target_sealability: str = "Standard clean heat seal or closure"
    disqualified_warning: str | None = None


def _get_prop_typical(material: PackagingMaterial, prop_name: str) -> float | None:
    for prop in material.properties:
        if prop.property_name == prop_name:
            return prop.typical_value
    return None


def _get_prop_range_str(material: PackagingMaterial, prop_name: str) -> str:
    for prop in material.properties:
        if prop.property_name == prop_name:
            if prop.data_status == "unavailable" or (prop.value_min is None and prop.value_max is None):
                return f"Unavailable / porous ({prop.notes or 'grade dependent'})"
            if prop.value_min is not None and prop.value_max is not None:
                return f"{prop.value_min:g}–{prop.value_max:g} {prop.unit}"
            if prop.typical_value is not None:
                return f"~{prop.typical_value:g} {prop.unit}"
    return "Not specified"


def determine_target_requirements(food_input: dict[str, Any]) -> dict[str, str]:
    cat = food_input.get("food_category", "")
    proc = food_input.get("processing_condition", "fresh")
    is_fresh_produce = proc == "fresh" and cat in {"Fruits", "Vegetables"}
    resp = float(food_input.get("respiration_rate_ml_o2_kg_h") or 0.0)
    moisture_sens = food_input.get("moisture_sensitivity", "medium")
    o2_sens = food_input.get("oxygen_sensitivity", "medium")
    ox_sens = food_input.get("oxidation_sensitivity", "medium")
    fat = float(food_input.get("fat_content_pct", 0.0))
    storage_type = food_input.get("storage_type", "ambient")
    shelf_days = int(food_input.get("desired_shelf_life_days", 30))
    handling = food_input.get("mechanical_handling_intensity", "medium")

    if is_fresh_produce:
        if resp >= 15:
            otr_req = "High breathable / micro-perforated (≈ 5,000–50,000 cm³/m²·day·atm; calibrate to crop & mass)"
        else:
            otr_req = "Moderate–high breathable film (≈ 2,000–15,000 cm³/m²·day·atm)"
    elif o2_sens == "high" or ox_sens == "high" or fat >= 15 or (storage_type == "ambient" and shelf_days >= 180):
        otr_req = "Very high barrier (≤ 5 cm³/m²·day·atm preferred; ≤ 0.5 for extreme oxidation/long ambient life)"
    elif o2_sens == "medium" or fat >= 5:
        otr_req = "Moderate barrier (≈ 5–150 cm³/m²·day·atm)"
    else:
        otr_req = "Standard / low oxygen barrier acceptable (> 500 cm³/m²·day·atm)"

    if moisture_sens == "high" or storage_type == "frozen" or float(food_input.get("moisture_content_pct", 0.0)) <= 12.0:
        wvtr_req = "Low WVTR (≤ 10 g/m²·day at 38°C/90% RH preferred)"
    elif moisture_sens == "medium":
        wvtr_req = "Moderate WVTR (≤ 30 g/m²·day preferred)"
    else:
        wvtr_req = "Flexible / balanced WVTR (depends on product texture)"

    if handling == "high":
        mech_req = "High puncture, tensile, and drop/vibration resistance (rigid, PA-reinforced, or corrugated outer)"
    elif storage_type == "frozen":
        mech_req = "Sub-zero impact toughness and flex-crack resistance (no brittle cold cracking)"
    else:
        mech_req = "Adequate tensile strength and tear resistance for standard distribution"

    if storage_type == "frozen":
        seal_req = "Hermetic low-temperature durable heat seal (moisture/frost tolerant)"
    elif food_input.get("microbial_risk") == "high" and not is_fresh_produce:
        seal_req = "Hermetic leak-proof sanitary seal (seal through minor product residue)"
    elif is_fresh_produce:
        seal_req = "Consistent heat seal with controlled micro-perforation/anti-fog or vented closure"
    else:
        seal_req = "Clean, consistent heat seal, induction foil, or vacuum lug closure"

    return {
        "otr": otr_req,
        "wvtr": wvtr_req,
        "mechanical": mech_req,
        "sealability": seal_req,
    }


def evaluate_material_rules(
    material: PackagingMaterial,
    food_input: dict[str, Any],
    active_rule_codes: set[str] | None = None,
) -> RuleEvaluationResult:
    """Score a single PackagingMaterial (0–100) using modular food-science rules."""
    code = material.code
    cat = food_input.get("food_category", "")
    proc = food_input.get("processing_condition", "fresh")
    moisture = float(food_input.get("moisture_content_pct", 50.0))
    fat = float(food_input.get("fat_content_pct", 0.0))
    ph = float(food_input.get("ph_value", 6.0))
    aw = food_input.get("water_activity")
    resp_o2 = food_input.get("respiration_rate_ml_o2_kg_h")
    microbial_risk = food_input.get("microbial_risk", "medium")
    o2_sens = food_input.get("oxygen_sensitivity", "medium")
    light_sens = food_input.get("light_sensitivity", "medium")
    moisture_sens = food_input.get("moisture_sensitivity", "medium")
    ox_sens = food_input.get("oxidation_sensitivity", "medium")
    storage_type = food_input.get("storage_type", "ambient")
    storage_temp = float(food_input.get("storage_temp_c", 20.0))
    shelf_days = int(food_input.get("desired_shelf_life_days", 30))
    sunlight = bool(food_input.get("exposure_to_sunlight", False))
    handling = food_input.get("mechanical_handling_intensity", "medium")
    pref_type = (food_input.get("preferred_packaging_type") or "").strip().lower()
    biodeg_pref = bool(food_input.get("biodegradable_preference", False))

    is_fresh_produce = proc == "fresh" and cat in {"Fruits", "Vegetables"}
    has_high_resp = is_fresh_produce and (resp_o2 is None or float(resp_o2) >= 12.0)

    otr_lvl = LEVEL_RANK.get(material.oxygen_barrier_level, 2)
    wvtr_lvl = LEVEL_RANK.get(material.moisture_barrier_level, 2)
    light_lvl = LEVEL_RANK.get(material.light_barrier_level, 2)
    wvtr_val = _get_prop_typical(material, "wvtr")
    otr_val = _get_prop_typical(material, "otr")

    def enabled(rule_code: str) -> bool:
        return active_rule_codes is None or rule_code in active_rule_codes

    score = 52.0
    reasons: list[str] = []
    limitations: list[str] = []
    triggered: list[str] = []
    disqualified: str | None = None

    targets = determine_target_requirements(food_input)

    # Rule R04: Fresh respiring fruits & vegetables
    if is_fresh_produce and enabled("R04_FRESH_PRODUCE_RESPIRATION"):
        triggered.append("R04_FRESH_PRODUCE_RESPIRATION")
        if material.breathable_or_perforated:
            score += 34.0
            reasons.append("Breathable / perforated design supports active respiration and prevents anaerobic fermentation.")
            if code == "MICRO_PERF" and has_high_resp:
                score += 8.0
                reasons.append("Micro-perforation is well suited for high respiration rate produce (requires experimental pore tuning).")
            elif code == "BREATHABLE" and not has_high_resp:
                score += 6.0
                reasons.append("Non-perforated breathable film supports passive EMAP for low–moderate respiring produce.")
            elif code == "CORRUGATED":
                score -= 10.0
                limitations.append("Corrugated cardboard is best as a vented secondary transit carton rather than a moisture-retaining primary retail pack.")
            elif code == "PAPER":
                score -= 22.0 if moisture >= 80.0 else 12.0
                limitations.append("Uncoated paper weakens rapidly in chilled/high-humidity fresh produce storage.")
        elif code in {"PET", "PLA", "LDPE", "STARCH_BIO"}:
            score += 10.0
            reasons.append(f"{code} is commonly used for ventilated clamshells or loose produce bags when non-hermetic airflow is maintained.")
            if code == "PET":
                reasons.append("High clarity and rigidity protect delicate fresh fruit (e.g., berries) from crushing.")
            if code == "LDPE":
                limitations.append("Unperforated sealed LDPE can still cause condensation/CO2 buildup; add venting for high respiration.")
        elif code in {"ALU_FOIL", "METAL_CAN", "GLASS", "VACUUM_STRUCT", "MET_FILM", "MULTILAYER"}:
            score -= 42.0
            disqualified = "Risk of anaerobic respiration, ethanol fermentation, off-odors, and tissue injury in living fresh produce."
            limitations.append("Impermeable or vacuum structure is NOT appropriate for fresh respiring produce.")
        elif code == "CHITOSAN":
            score -= 4.0
            limitations.append("Chitosan is primarily an R&D edible coating rather than a standalone primary commercial film.")

    # Rule R01: High-moisture barrier & seal integrity (non-produce or frozen/dried)
    if (moisture_sens == "high" or moisture <= 12.0 or (aw is not None and aw <= 0.45)) and not is_fresh_produce and enabled("R01_HIGH_MOISTURE_BARRIER"):
        triggered.append("R01_HIGH_MOISTURE_BARRIER")
        if wvtr_lvl >= 5 or (wvtr_val is not None and wvtr_val <= 10.0):
            score += 18.0
            reasons.append("Strong water vapor barrier (low WVTR) protects texture, crispness, or moisture retention.")
        elif wvtr_lvl == 4:
            score += 9.0
            reasons.append("Good moisture barrier for moderate protection.")
        elif wvtr_lvl <= 2:
            score -= 22.0
            limitations.append("High WVTR / porous moisture profile risks sogginess, caking, or rapid dehydration.")

    # Rule R02: High-fat / lipid oxidation & grease compatibility
    if (fat >= 10.0 or ox_sens == "high") and not is_fresh_produce and enabled("R02_HIGH_FAT_OXIDATION"):
        triggered.append("R02_HIGH_FAT_OXIDATION")
        if otr_lvl >= 5 or (otr_val is not None and otr_val <= 10.0):
            score += 20.0
            reasons.append("High oxygen barrier slows lipid oxidation and rancidity in high-fat or oxidation-sensitive foods.")
        elif otr_lvl == 4:
            score += 6.0
        elif otr_lvl <= 2:
            score -= 20.0
            limitations.append("Poor oxygen barrier exposes fats/oils to accelerated rancidity.")
        if code == "PVC":
            score -= 18.0
            limitations.append("PVC poses plasticizer migration risk in fatty foods and poor recycling performance.")
        if code == "LDPE" and fat >= 15.0:
            score -= 8.0
            limitations.append("LDPE exhibits low grease/oil resistance and can swell with high-fat foods.")
        if code == "PAPER":
            score -= 12.0
            limitations.append("Uncoated paper absorbs oils/grease and offers negligible oxygen barrier.")

    # Rule R03: Oxygen-sensitive foods
    if o2_sens == "high" and not is_fresh_produce and enabled("R03_OXYGEN_SENSITIVE"):
        triggered.append("R03_OXYGEN_SENSITIVE")
        if otr_lvl >= 5:
            score += 17.0
            reasons.append("Very strong oxygen barrier aligns with high oxygen sensitivity.")
        elif otr_lvl == 4:
            score += 7.0
        else:
            score -= 18.0
            limitations.append("Insufficient oxygen barrier may cause discoloration, flavor staling, or vitamin degradation.")

    # Rule R06: Light / UV sensitivity
    if (light_sens == "high" or sunlight) and enabled("R06_LIGHT_SENSITIVE"):
        triggered.append("R06_LIGHT_SENSITIVE")
        if light_lvl >= 5:
            score += 13.0
            reasons.append("Opaque / UV-blocking structure prevents light-induced oxidation and color/vitamin loss.")
        elif light_lvl <= 2 and not is_fresh_produce:
            score -= 10.0
            limitations.append("Transparent/low light barrier — consider pigmentation, UV masterbatch, printed sleeve, or opaque outer carton.")

    # Rule R05: Frozen storage
    if (storage_type == "frozen" or storage_temp <= -10.0) and enabled("R05_FROZEN_LOW_TEMP"):
        triggered.append("R05_FROZEN_LOW_TEMP")
        if material.low_temp_suitable and wvtr_lvl >= 4:
            score += 16.0
            reasons.append("Maintains low-temperature flexibility and vapor barrier to help prevent freezer burn.")
        elif not material.low_temp_suitable:
            score -= 26.0
            limitations.append("Not recommended for deep-freeze storage due to cold brittleness or moisture degradation.")
        if code == "VACUUM_STRUCT":
            score += 10.0
            reasons.append("Vacuum structure minimizes ice crystal sublimation (freezer burn) and withstands frozen handling.")
        if code == "LDPE":
            score += 6.0
            reasons.append("LDPE offers strong cost-effective cold flexibility for frozen vegetables/liners.")
        if code == "GLASS":
            score -= 14.0
            limitations.append("Glass carries thermal shock and breakage risks under frozen storage expansion.")

    # Rule R07: High-acid / hot-fill / retort processed foods
    if ph <= 4.2 and proc == "processed" and enabled("R07_HIGH_ACID_HOT_FILL"):
        triggered.append("R07_HIGH_ACID_HOT_FILL")
        if code in {"GLASS", "METAL_CAN", "PP", "MULTILAYER"}:
            score += 12.0
            reasons.append("Chemically compatible and suitable for acidic/processed food filling conditions (verify metal lacquer/sealant grade).")
        if code == "ALU_FOIL":
            limitations.append("Acidic foods require polymer-coated contact layer to prevent aluminum corrosion.")
        if code == "PLA":
            score -= 18.0
            limitations.append("PLA deforms above ~55°C and is unsuitable for hot-fill acidic products.")

    # Rule R08: Extended ambient shelf life (>=120 days)
    if storage_type == "ambient" and shelf_days >= 120 and enabled("R08_EXTENDED_SHELF_LIFE"):
        triggered.append("R08_EXTENDED_SHELF_LIFE")
        if otr_lvl >= 5 and wvtr_lvl >= 5:
            score += 14.0
            reasons.append(f"High dual O2/WVTR barrier supports long ambient shelf-life target ({shelf_days} days).")
        elif wvtr_lvl >= 5 and o2_sens != "high" and fat < 5.0:
            score += 10.0
            reasons.append("Strong moisture barrier suits long-term ambient storage of low-fat dry staples.")
        elif otr_lvl <= 2 or wvtr_lvl <= 2:
            score -= 16.0
            limitations.append(f"Limited barrier makes achieving {shelf_days} days ambient shelf life unlikely without extra barrier layers.")

    # Rule R09: High microbial risk perishables (non-produce)
    if microbial_risk == "high" and not is_fresh_produce and enabled("R09_HIGH_MICROBIAL_RISK_CHILLED"):
        triggered.append("R09_HIGH_MICROBIAL_RISK_CHILLED")
        if code in {"PAPER", "CORRUGATED", "CHITOSAN", "STARCH_BIO"}:
            score -= 22.0
            limitations.append("Porous/moisture-sensitive material is unsuitable for primary containment of high-risk wet perishables.")
        if material.vacuum_suitable or material.map_suitable:
            score += 10.0
            reasons.append("Supports hygienic hermetic sealing with optional MAP/vacuum extension under strict cold-chain control.")
        if cat in {"Fish and Seafood", "Meat and Poultry"} and code == "VACUUM_STRUCT":
            limitations.append("Food safety note: Reduced-O2/vacuum fish & meat require strict ≤3–4°C cold chain (C. botulinum control).")

    # Rule R10: Mechanical handling intensity
    if handling == "high" and enabled("R10_HEAVY_TRANSPORT_PROTECTION"):
        triggered.append("R10_HEAVY_TRANSPORT_PROTECTION")
        if code in {"MULTILAYER", "VACUUM_STRUCT", "METAL_CAN", "HDPE", "PET", "CORRUGATED"}:
            score += 8.0
            reasons.append("Good puncture, drop, or stacking durability for demanding transport handling.")
        elif code == "GLASS":
            score -= 10.0
            limitations.append("High breakage risk under severe vibration/impact without protective dividers/secondary board.")
        elif code in {"ALU_FOIL"}:
            score -= 4.0
            limitations.append("Thin foil is prone to flex-cracking/pinholes unless laminated to PET/PA.")

    # Category-specific food-technology alignments
    food_name_l = food_input.get("food_name", "").lower()
    if cat == "Beverages":
        is_carbonated = "carbonat" in food_name_l or "sparkling" in food_name_l or "soda" in food_name_l
        if code == "PET":
            score += 18.0
            reasons.append("PET is industry-preferred for lightweight, shatter-resistant beverage bottles with good CO2 retention.")
        elif code in {"GLASS", "METAL_CAN"}:
            score += 16.0
            reasons.append("Excellent inert barrier and pressure/carbonation retention for beverages.")
        elif code in {"PAPER", "CORRUGATED", "LDPE", "BOPP", "MICRO_PERF", "BREATHABLE", "STARCH_BIO", "CHITOSAN"}:
            score -= 26.0
            limitations.append("Unsuitable as primary standalone liquid beverage container.")
        elif is_carbonated and code in {"MET_FILM", "ALU_FOIL", "MULTILAYER", "VACUUM_STRUCT", "PP", "HDPE"}:
            score -= 28.0
            limitations.append("Flexible films and non-pressure-rated polymers cannot safely withstand internal carbonation pressure (~3–4 bar CO2).")
    elif cat == "Cereals and Grains" and proc == "dried":
        if code in {"HDPE", "BOPP", "PP", "LDPE", "PAPER"}:
            score += 10.0
            if code == "PAPER":
                limitations.append("Add moisture/pest-resistant liner in humid climates (>65% RH).")
    elif cat == "Bakery Products" and proc == "dried":
        if code in {"BOPP", "MET_FILM", "ALU_FOIL"}:
            score += 18.0
            reasons.append("Superior moisture barrier preserves crisp texture in dry biscuits/crackers.")
        if code == "VACUUM_STRUCT":
            score -= 24.0
            limitations.append("Vacuum sealing crushes fragile crisp biscuits/crackers — use nitrogen-flushed pillow pouches instead.")
    elif cat == "Bakery Products" and proc in {"fresh", "ready-to-eat"}:
        if code in {"LDPE", "BOPP", "PAPER"}:
            score += 12.0
    elif cat == "Nuts and Oilseeds":
        if code in {"MET_FILM", "ALU_FOIL", "VACUUM_STRUCT", "MULTILAYER", "METAL_CAN", "GLASS"}:
            score += 12.0
    elif cat == "Dairy Products" and "milk" in food_name_l and proc != "dried":
        if code == "HDPE":
            score += 42.0 if storage_type == "chilled" and shelf_days <= 30 else 22.0
            reasons.append("Pigmented thick-wall HDPE jug (400–1,200 µm) is an industry standard for recyclable, UV-blocking chilled pasteurized milk.")
        elif code in {"GLASS", "PET"}:
            score += 22.0
            reasons.append("Inert rigid container widely used for fluid dairy (use amber/opaque sleeve for UV protection).")
        elif code in {"PAPER", "CORRUGATED", "LDPE", "BOPP", "MICRO_PERF", "BREATHABLE"}:
            score = min(score - 22.0, 40.0)
            limitations.append("Unsuitable as primary standalone container for pasteurized fluid milk (aseptic cartons require laminated paperboard/foil).")
        elif code in {"VACUUM_STRUCT", "MET_FILM", "ALU_FOIL"}:
            score = min(score - 24.0, 48.0)
            limitations.append("Standard flexible barrier/vacuum pouches are not typical retail formats for pasteurized fluid milk (use rigid HDPE/PET/glass or aseptic brick cartons).")

    # Critical food-safety check: high-moisture low-acid ambient foods
    aw_val = float(aw) if aw is not None else (0.95 if moisture >= 40.0 else 0.50)
    if storage_type == "ambient" and proc != "dried" and aw_val >= 0.85 and ph >= 4.6 and not is_fresh_produce:
        limitations.append(
            "CRITICAL FOOD SAFETY WARNING: Low-acid, high-moisture ambient foods (pH ≥ 4.6, aw ≥ 0.85) require validated "
            "thermal sterilization (retort) or refrigeration — barrier packaging alone cannot prevent C. botulinum or pathogen growth."
        )

    # User explicit preferences
    if pref_type and pref_type not in {"any", "none", "no preference"}:
        if pref_type in code.lower() or pref_type in material.name.lower() or pref_type in material.category.lower():
            score += 8.0
            reasons.append("Matches user's preferred packaging type.")
        elif any(pref_type in st.format_type.lower() for st in material.structures):
            score += 6.0
            reasons.append(f"Available in requested '{pref_type}' packaging format.")

    if biodeg_pref and material.biodegradable:
        score += 5.0
        reasons.append("Meets biodegradable material preference (note barrier & composting infrastructure caveats).")

    # General PVC sustainability/regulatory caution
    if code == "PVC":
        score -= 8.0
        if "PVC" not in " ".join(limitations):
            limitations.append("Environmental/recycling concern: #3 PVC contaminates PET streams and is being phased out by many food brands.")

    # Emerging R&D material caution
    if code == "CHITOSAN":
        score -= 10.0
        limitations.append("Commercial availability and regulatory clearance are still limited compared to established packaging polymers.")

    # Rule-based score should reflect packaging barrier suitability in addition to user preferences
    if is_fresh_produce and code == "PP":
        score -= 12.0
        limitations.append("Unperforated PP restricts gas exchange for living fresh produce unless vented/perforated.")

    if not reasons:
        reasons.append("General packaging material profile; verify barrier and food-contact suitability experimentally.")

    clamped = max(0.0, min(100.0, round(score, 1)))
    return RuleEvaluationResult(
        score=clamped,
        reasons=list(dict.fromkeys(reasons))[:5],
        limitations=list(dict.fromkeys(limitations))[:4],
        triggered_rules=list(dict.fromkeys(triggered)),
        target_otr_range=targets["otr"],
        target_wvtr_range=targets["wvtr"],
        target_mechanical=targets["mechanical"],
        target_sealability=targets["sealability"],
        disqualified_warning=disqualified,
    )
