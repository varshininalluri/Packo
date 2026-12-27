"""Layer A: Modular Food-Science Rule Engine with Exact Rule Tracing.

Evaluates food commodity physical, chemical, biological, storage, and logistics
attributes against a packaging material's documented properties and configurable
rules loaded from the database.

Every score adjustment flows through `apply_delta()` so that:
    raw_unclamped_score == base_score + sum(e["delta"] for e in rule_trace)
    score == clamp(round(raw_unclamped_score, 1), 0.0, 100.0)
holds mathematically for every material.
"""

from dataclasses import dataclass, field
from typing import Any
from app.models.material import PackagingMaterial
from app.rules.food_safety_gate import cap_preserving_critical


LEVEL_RANK = {
    "very_low": 1,
    "low": 2,
    "medium": 3,
    "medium_high": 4,
    "high": 5,
    "very_high": 6,
}

BASE_RULE_SCORE = 52.0


@dataclass
class RuleEvaluationResult:
    score: float  # 0 to 100 (clamped)
    reasons: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    triggered_rules: list[str] = field(default_factory=list)
    target_otr_range: str = "Not critical"
    target_wvtr_range: str = "Not critical"
    target_mechanical: str = "Standard flexible or rigid handling"
    target_sealability: str = "Standard clean heat seal or closure"
    disqualified_warning: str | None = None
    # Exact transparency / traceability fields (Phase 5 Feature 1)
    base_score: float = BASE_RULE_SCORE
    raw_unclamped_score: float = BASE_RULE_SCORE
    clamped_delta: float = 0.0
    was_clamped: bool = False
    rule_trace: list[dict[str, Any]] = field(default_factory=list)
    safety_disqualifiers: list[dict[str, str]] = field(default_factory=list)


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


# Default seeded rule weights (match seed/seed_data.py exactly so baseline scores stay unchanged)
DEFAULT_RULE_WEIGHTS: dict[str, float] = {
    "R01_HIGH_MOISTURE_BARRIER": 18.0,
    "R02_HIGH_FAT_OXIDATION": 20.0,
    "R03_OXYGEN_SENSITIVE": 18.0,
    "R04_FRESH_PRODUCE_RESPIRATION": 28.0,
    "R05_FROZEN_LOW_TEMP": 20.0,
    "R06_LIGHT_SENSITIVE": 14.0,
    "R07_HIGH_ACID_HOT_FILL": 12.0,
    "R08_EXTENDED_SHELF_LIFE": 14.0,
    "R09_HIGH_MICROBIAL_RISK_CHILLED": 16.0,
    "R10_HEAVY_TRANSPORT_PROTECTION": 10.0,
}


def evaluate_material_rules(
    material: PackagingMaterial,
    food_input: dict[str, Any],
    active_rule_codes: set[str] | None = None,
    rule_weights: dict[str, float] | None = None,
) -> RuleEvaluationResult:
    """Score a single PackagingMaterial (0–100) with full mathematical rule tracing."""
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

    def rw(rule_code: str) -> float:
        if not rule_weights or rule_code not in rule_weights:
            return 1.0
        default_w = DEFAULT_RULE_WEIGHTS.get(rule_code, 10.0)
        if default_w <= 0:
            return 1.0
        return max(0.0, float(rule_weights[rule_code]) / default_w)

    score = BASE_RULE_SCORE
    reasons: list[str] = []
    limitations: list[str] = []
    triggered: list[str] = []
    rule_trace: list[dict[str, Any]] = []
    safety_disqualifiers: list[dict[str, str]] = []
    disqualified: str | None = None

    def apply_delta(
        rule_code: str,
        delta: float,
        weight_scale: float,
        reason: str,
        source_property: str,
        is_safety_disqualifier: bool = False,
        safety_reason: str | None = None,
    ) -> None:
        nonlocal score
        delta_r = round(float(delta), 4)
        score += delta_r
        outcome = "bonus" if delta_r > 0 else ("penalty" if delta_r < 0 else "neutral")
        if is_safety_disqualifier:
            outcome = "safety_disqualifier"
            safety_disqualifiers.append({
                "rule_code": rule_code,
                "reason": safety_reason or reason,
                "source_property": source_property,
            })
        rule_trace.append({
            "rule_code": rule_code,
            "delta": delta_r,
            "weight_scale": round(float(weight_scale), 4),
            "outcome": outcome,
            "reason": reason,
            "source_property": source_property,
            "is_safety_disqualifier": is_safety_disqualifier,
        })

    def cap_score_max(rule_code: str, cap_val: float, reason: str, source_property: str) -> None:
        nonlocal score
        if score > cap_val:
            apply_delta(rule_code, cap_val - score, 1.0, reason, source_property, is_safety_disqualifier=False)

    targets = determine_target_requirements(food_input)

    # Rule R04: Fresh respiring fruits & vegetables
    if is_fresh_produce and enabled("R04_FRESH_PRODUCE_RESPIRATION"):
        triggered.append("R04_FRESH_PRODUCE_RESPIRATION")
        s04 = rw("R04_FRESH_PRODUCE_RESPIRATION")
        if material.breathable_or_perforated:
            msg = "Breathable / perforated design supports active respiration and prevents anaerobic fermentation."
            apply_delta("R04_FRESH_PRODUCE_RESPIRATION", 34.0 * s04, s04, msg, "breathable_or_perforated=true")
            reasons.append(msg)
            if code == "MICRO_PERF" and has_high_resp:
                m2 = "Micro-perforation is well suited for high respiration rate produce (requires experimental pore tuning)."
                apply_delta("R04_FRESH_PRODUCE_RESPIRATION", 8.0 * s04, s04, m2, f"code=MICRO_PERF, respiration_rate_ml_o2_kg_h={resp_o2}")
                reasons.append(m2)
            elif code == "BREATHABLE" and not has_high_resp:
                m2 = "Non-perforated breathable film supports passive EMAP for low–moderate respiring produce."
                apply_delta("R04_FRESH_PRODUCE_RESPIRATION", 6.0 * s04, s04, m2, f"code=BREATHABLE, respiration_rate_ml_o2_kg_h={resp_o2}")
                reasons.append(m2)
            elif code == "CORRUGATED":
                m2 = "Corrugated cardboard is best as a vented secondary transit carton rather than a moisture-retaining primary retail pack."
                apply_delta("R04_FRESH_PRODUCE_RESPIRATION", -10.0 * s04, s04, m2, "code=CORRUGATED (porous secondary carton)")
                limitations.append(m2)
            elif code == "PAPER":
                m2 = "Uncoated paper weakens rapidly in chilled/high-humidity fresh produce storage."
                apply_delta("R04_FRESH_PRODUCE_RESPIRATION", -(22.0 if moisture >= 80.0 else 12.0) * s04, s04, m2, f"code=PAPER, moisture_content_pct={moisture}")
                limitations.append(m2)
        elif code in {"PET", "PLA", "LDPE", "STARCH_BIO"}:
            m2 = f"{code} is commonly used for ventilated clamshells or loose produce bags when non-hermetic airflow is maintained."
            apply_delta("R04_FRESH_PRODUCE_RESPIRATION", 10.0 * s04, s04, m2, f"code={code} (vented produce format)")
            reasons.append(m2)
            if code == "PET":
                reasons.append("High clarity and rigidity protect delicate fresh fruit (e.g., berries) from crushing.")
            if code == "LDPE":
                limitations.append("Unperforated sealed LDPE can still cause condensation/CO2 buildup; add venting for high respiration.")
        elif code in {"ALU_FOIL", "METAL_CAN", "GLASS", "VACUUM_STRUCT", "MET_FILM", "MULTILAYER"}:
            disqualified = "Risk of anaerobic respiration, ethanol fermentation, off-odors, and tissue injury in living fresh produce."
            m2 = "Impermeable or vacuum structure is NOT appropriate for fresh respiring produce."
            apply_delta(
                "R04_FRESH_PRODUCE_RESPIRATION",
                -42.0 * s04,
                s04,
                m2,
                f"code={code}, breathable_or_perforated=false, oxygen_barrier_level={material.oxygen_barrier_level}",
                is_safety_disqualifier=True,
                safety_reason=disqualified,
            )
            limitations.append(m2)
        elif code == "CHITOSAN":
            m2 = "Chitosan is primarily an R&D edible coating rather than a standalone primary commercial film."
            apply_delta("R04_FRESH_PRODUCE_RESPIRATION", -4.0 * s04, s04, m2, "code=CHITOSAN (R&D film)")
            limitations.append(m2)

    # Rule R01: High-moisture barrier & seal integrity (non-produce or frozen/dried)
    if (moisture_sens == "high" or moisture <= 12.0 or (aw is not None and aw <= 0.45)) and not is_fresh_produce and enabled("R01_HIGH_MOISTURE_BARRIER"):
        triggered.append("R01_HIGH_MOISTURE_BARRIER")
        s01 = rw("R01_HIGH_MOISTURE_BARRIER")
        if wvtr_lvl >= 5 or (wvtr_val is not None and wvtr_val <= 10.0):
            m2 = "Strong water vapor barrier (low WVTR) protects texture, crispness, or moisture retention."
            apply_delta("R01_HIGH_MOISTURE_BARRIER", 18.0 * s01, s01, m2, f"moisture_barrier_level={material.moisture_barrier_level}, wvtr_typical={wvtr_val}")
            reasons.append(m2)
        elif wvtr_lvl == 4:
            m2 = "Good moisture barrier for moderate protection."
            apply_delta("R01_HIGH_MOISTURE_BARRIER", 9.0 * s01, s01, m2, f"moisture_barrier_level={material.moisture_barrier_level}")
            reasons.append(m2)
        elif wvtr_lvl <= 2:
            m2 = "High WVTR / porous moisture profile risks sogginess, caking, or rapid dehydration."
            apply_delta("R01_HIGH_MOISTURE_BARRIER", -22.0 * s01, s01, m2, f"moisture_barrier_level={material.moisture_barrier_level}, wvtr_typical={wvtr_val}")
            limitations.append(m2)

    # Rule R02: High-fat / lipid oxidation & grease compatibility
    if (fat >= 10.0 or ox_sens == "high") and not is_fresh_produce and enabled("R02_HIGH_FAT_OXIDATION"):
        triggered.append("R02_HIGH_FAT_OXIDATION")
        s02 = rw("R02_HIGH_FAT_OXIDATION")
        if otr_lvl >= 5 or (otr_val is not None and otr_val <= 10.0):
            m2 = "High oxygen barrier slows lipid oxidation and rancidity in high-fat or oxidation-sensitive foods."
            apply_delta("R02_HIGH_FAT_OXIDATION", 20.0 * s02, s02, m2, f"oxygen_barrier_level={material.oxygen_barrier_level}, otr_typical={otr_val}")
            reasons.append(m2)
        elif otr_lvl == 4:
            apply_delta("R02_HIGH_FAT_OXIDATION", 6.0 * s02, s02, "Moderate-high oxygen barrier slows oxidation modestly.", f"oxygen_barrier_level={material.oxygen_barrier_level}")
        elif otr_lvl <= 2:
            m2 = "Poor oxygen barrier exposes fats/oils to accelerated rancidity."
            apply_delta("R02_HIGH_FAT_OXIDATION", -20.0 * s02, s02, m2, f"oxygen_barrier_level={material.oxygen_barrier_level}, otr_typical={otr_val}")
            limitations.append(m2)
        if code == "PVC":
            m2 = "PVC poses plasticizer migration risk in fatty foods and poor recycling performance."
            apply_delta("R02_HIGH_FAT_OXIDATION", -18.0 * s02, s02, m2, "code=PVC (plasticizer migration risk with lipids)", is_safety_disqualifier=True)
            limitations.append(m2)
        if code == "LDPE" and fat >= 15.0:
            m2 = "LDPE exhibits low grease/oil resistance and can swell with high-fat foods."
            apply_delta("R02_HIGH_FAT_OXIDATION", -8.0 * s02, s02, m2, f"code=LDPE, fat_content_pct={fat}")
            limitations.append(m2)
        if code == "PAPER":
            m2 = "Uncoated paper absorbs oils/grease and offers negligible oxygen barrier."
            apply_delta("R02_HIGH_FAT_OXIDATION", -12.0 * s02, s02, m2, "code=PAPER (porous fiber absorbs lipid)")
            limitations.append(m2)

    # Rule R03: Oxygen-sensitive foods
    if o2_sens == "high" and not is_fresh_produce and enabled("R03_OXYGEN_SENSITIVE"):
        triggered.append("R03_OXYGEN_SENSITIVE")
        s03 = rw("R03_OXYGEN_SENSITIVE")
        if otr_lvl >= 5:
            m2 = "Very strong oxygen barrier aligns with high oxygen sensitivity."
            apply_delta("R03_OXYGEN_SENSITIVE", 17.0 * s03, s03, m2, f"oxygen_barrier_level={material.oxygen_barrier_level}")
            reasons.append(m2)
        elif otr_lvl == 4:
            apply_delta("R03_OXYGEN_SENSITIVE", 7.0 * s03, s03, "Moderate-high oxygen barrier provides partial protection.", f"oxygen_barrier_level={material.oxygen_barrier_level}")
        else:
            m2 = "Insufficient oxygen barrier may cause discoloration, flavor staling, or vitamin degradation."
            apply_delta("R03_OXYGEN_SENSITIVE", -18.0 * s03, s03, m2, f"oxygen_barrier_level={material.oxygen_barrier_level}")
            limitations.append(m2)

    # Rule R06: Light / UV sensitivity
    if (light_sens == "high" or sunlight) and enabled("R06_LIGHT_SENSITIVE"):
        triggered.append("R06_LIGHT_SENSITIVE")
        s06 = rw("R06_LIGHT_SENSITIVE")
        if light_lvl >= 5:
            m2 = "Opaque / UV-blocking structure prevents light-induced oxidation and color/vitamin loss."
            apply_delta("R06_LIGHT_SENSITIVE", 13.0 * s06, s06, m2, f"light_barrier_level={material.light_barrier_level}")
            reasons.append(m2)
        elif light_lvl <= 2 and not is_fresh_produce:
            m2 = "Transparent/low light barrier — consider pigmentation, UV masterbatch, printed sleeve, or opaque outer carton."
            apply_delta("R06_LIGHT_SENSITIVE", -10.0 * s06, s06, m2, f"light_barrier_level={material.light_barrier_level}")
            limitations.append(m2)

    # Rule R05: Frozen storage
    if (storage_type == "frozen" or storage_temp <= -10.0) and enabled("R05_FROZEN_LOW_TEMP"):
        triggered.append("R05_FROZEN_LOW_TEMP")
        s05 = rw("R05_FROZEN_LOW_TEMP")
        if material.low_temp_suitable and wvtr_lvl >= 4:
            m2 = "Maintains low-temperature flexibility and vapor barrier to help prevent freezer burn."
            apply_delta("R05_FROZEN_LOW_TEMP", 16.0 * s05, s05, m2, f"low_temp_suitable=true, moisture_barrier_level={material.moisture_barrier_level}")
            reasons.append(m2)
        elif not material.low_temp_suitable:
            m2 = "Not recommended for deep-freeze storage due to cold brittleness or moisture degradation."
            apply_delta("R05_FROZEN_LOW_TEMP", -26.0 * s05, s05, m2, "low_temp_suitable=false")
            limitations.append(m2)
        if code == "VACUUM_STRUCT":
            m2 = "Vacuum structure minimizes ice crystal sublimation (freezer burn) and withstands frozen handling."
            apply_delta("R05_FROZEN_LOW_TEMP", 10.0 * s05, s05, m2, "code=VACUUM_STRUCT")
            reasons.append(m2)
        if code == "LDPE":
            m2 = "LDPE offers strong cost-effective cold flexibility for frozen vegetables/liners."
            apply_delta("R05_FROZEN_LOW_TEMP", 6.0 * s05, s05, m2, "code=LDPE")
            reasons.append(m2)
        if code == "GLASS":
            m2 = "Glass carries thermal shock and breakage risks under frozen storage expansion."
            apply_delta("R05_FROZEN_LOW_TEMP", -14.0 * s05, s05, m2, "code=GLASS (thermal shock risk)", is_safety_disqualifier=True)
            limitations.append(m2)

    # Rule R07: High-acid / hot-fill / retort processed foods
    if ph <= 4.2 and proc == "processed" and enabled("R07_HIGH_ACID_HOT_FILL"):
        triggered.append("R07_HIGH_ACID_HOT_FILL")
        s07 = rw("R07_HIGH_ACID_HOT_FILL")
        if code in {"GLASS", "METAL_CAN", "PP", "MULTILAYER"}:
            m2 = "Chemically compatible and suitable for acidic/processed food filling conditions (verify metal lacquer/sealant grade)."
            apply_delta("R07_HIGH_ACID_HOT_FILL", 12.0 * s07, s07, m2, f"code={code}, ph_value={ph}")
            reasons.append(m2)
        if code == "ALU_FOIL":
            limitations.append("Acidic foods require polymer-coated contact layer to prevent aluminum corrosion.")
        if code == "PLA":
            m2 = "PLA deforms above ~55°C and is unsuitable for hot-fill acidic products."
            apply_delta("R07_HIGH_ACID_HOT_FILL", -18.0 * s07, s07, m2, "code=PLA (low Tg ~55°C)")
            limitations.append(m2)

    # Rule R08: Extended ambient shelf life (>=120 days)
    if storage_type == "ambient" and shelf_days >= 120 and enabled("R08_EXTENDED_SHELF_LIFE"):
        triggered.append("R08_EXTENDED_SHELF_LIFE")
        s08 = rw("R08_EXTENDED_SHELF_LIFE")
        if otr_lvl >= 5 and wvtr_lvl >= 5:
            m2 = f"High dual O2/WVTR barrier supports long ambient shelf-life target ({shelf_days} days)."
            apply_delta("R08_EXTENDED_SHELF_LIFE", 14.0 * s08, s08, m2, f"oxygen_barrier_level={material.oxygen_barrier_level}, moisture_barrier_level={material.moisture_barrier_level}")
            reasons.append(m2)
        elif wvtr_lvl >= 5 and o2_sens != "high" and fat < 5.0:
            m2 = "Strong moisture barrier suits long-term ambient storage of low-fat dry staples."
            apply_delta("R08_EXTENDED_SHELF_LIFE", 10.0 * s08, s08, m2, f"moisture_barrier_level={material.moisture_barrier_level}")
            reasons.append(m2)
        elif otr_lvl <= 2 or wvtr_lvl <= 2:
            m2 = f"Limited barrier makes achieving {shelf_days} days ambient shelf life unlikely without extra barrier layers."
            apply_delta("R08_EXTENDED_SHELF_LIFE", -16.0 * s08, s08, m2, f"oxygen_barrier_level={material.oxygen_barrier_level}, moisture_barrier_level={material.moisture_barrier_level}")
            limitations.append(m2)

    # Rule R09: High microbial risk perishables (non-produce)
    if microbial_risk == "high" and not is_fresh_produce and enabled("R09_HIGH_MICROBIAL_RISK_CHILLED"):
        triggered.append("R09_HIGH_MICROBIAL_RISK_CHILLED")
        s09 = rw("R09_HIGH_MICROBIAL_RISK_CHILLED")
        if code in {"PAPER", "CORRUGATED", "CHITOSAN", "STARCH_BIO"}:
            m2 = "Porous/moisture-sensitive material is unsuitable for primary containment of high-risk wet perishables."
            apply_delta("R09_HIGH_MICROBIAL_RISK_CHILLED", -22.0 * s09, s09, m2, f"code={code} (porous/moisture-sensitive)", is_safety_disqualifier=True)
            limitations.append(m2)
        if material.vacuum_suitable or material.map_suitable:
            m2 = "Supports hygienic hermetic sealing with optional MAP/vacuum extension under strict cold-chain control."
            apply_delta("R09_HIGH_MICROBIAL_RISK_CHILLED", 10.0 * s09, s09, m2, f"vacuum_suitable={material.vacuum_suitable}, map_suitable={material.map_suitable}")
            reasons.append(m2)
        if cat in {"Fish and Seafood", "Meat and Poultry"} and code == "VACUUM_STRUCT":
            limitations.append("Food safety note: Reduced-O2/vacuum fish & meat require strict ≤3–4°C cold chain (C. botulinum control).")

    # Rule R10: Mechanical handling intensity
    if handling == "high" and enabled("R10_HEAVY_TRANSPORT_PROTECTION"):
        triggered.append("R10_HEAVY_TRANSPORT_PROTECTION")
        s10 = rw("R10_HEAVY_TRANSPORT_PROTECTION")
        if code in {"MULTILAYER", "VACUUM_STRUCT", "METAL_CAN", "HDPE", "PET", "CORRUGATED"}:
            m2 = "Good puncture, drop, or stacking durability for demanding transport handling."
            apply_delta("R10_HEAVY_TRANSPORT_PROTECTION", 8.0 * s10, s10, m2, f"code={code} (durable structure)")
            reasons.append(m2)
        elif code == "GLASS":
            m2 = "High breakage risk under severe vibration/impact without protective dividers/secondary board."
            apply_delta("R10_HEAVY_TRANSPORT_PROTECTION", -10.0 * s10, s10, m2, "code=GLASS (fragile)")
            limitations.append(m2)
        elif code in {"ALU_FOIL"}:
            m2 = "Thin foil is prone to flex-cracking/pinholes unless laminated to PET/PA."
            apply_delta("R10_HEAVY_TRANSPORT_PROTECTION", -4.0 * s10, s10, m2, "code=ALU_FOIL (flex-crack sensitivity)")
            limitations.append(m2)

    # Category-specific food-technology alignments
    food_name_l = food_input.get("food_name", "").lower()
    if cat == "Beverages":
        is_carbonated = "carbonat" in food_name_l or "sparkling" in food_name_l or "soda" in food_name_l
        if code == "PET":
            m2 = "PET is industry-preferred for lightweight, shatter-resistant beverage bottles with good CO2 retention."
            apply_delta("CAT_BEVERAGES", 18.0, 1.0, m2, "category=Beverages, code=PET")
            reasons.append(m2)
        elif code in {"GLASS", "METAL_CAN"}:
            m2 = "Excellent inert barrier and pressure/carbonation retention for beverages."
            apply_delta("CAT_BEVERAGES", 16.0, 1.0, m2, f"category=Beverages, code={code}")
            reasons.append(m2)
        elif code in {"PAPER", "CORRUGATED", "LDPE", "BOPP", "MICRO_PERF", "BREATHABLE", "STARCH_BIO", "CHITOSAN"}:
            m2 = "Unsuitable as primary standalone liquid beverage container."
            apply_delta("CAT_BEVERAGES", -26.0, 1.0, m2, f"category=Beverages, code={code}", is_safety_disqualifier=True)
            limitations.append(m2)
        elif is_carbonated and code in {"MET_FILM", "ALU_FOIL", "MULTILAYER", "VACUUM_STRUCT", "PP", "HDPE"}:
            m2 = "Flexible films and non-pressure-rated polymers cannot safely withstand internal carbonation pressure (~3–4 bar CO2)."
            apply_delta("CAT_BEVERAGES_CARBONATED", -28.0, 1.0, m2, f"carbonated=true, code={code}", is_safety_disqualifier=True)
            limitations.append(m2)
    elif cat == "Cereals and Grains" and proc == "dried":
        if code in {"HDPE", "BOPP", "PP", "LDPE", "PAPER"}:
            apply_delta("CAT_CEREALS_DRIED", 10.0, 1.0, "Common dry-staple grain/cereal packaging material.", f"category=Cereals and Grains, code={code}")
            if code == "PAPER":
                limitations.append("Add moisture/pest-resistant liner in humid climates (>65% RH).")
    elif cat == "Bakery Products" and proc == "dried":
        if code in {"BOPP", "MET_FILM", "ALU_FOIL"}:
            m2 = "Superior moisture barrier preserves crisp texture in dry biscuits/crackers."
            apply_delta("CAT_BAKERY_DRIED", 18.0, 1.0, m2, f"category=Bakery Products, proc=dried, code={code}")
            reasons.append(m2)
        if code == "VACUUM_STRUCT":
            m2 = "Vacuum sealing crushes fragile crisp biscuits/crackers — use nitrogen-flushed pillow pouches instead."
            apply_delta("CAT_BAKERY_DRIED", -24.0, 1.0, m2, "category=Bakery Products, proc=dried, code=VACUUM_STRUCT")
            limitations.append(m2)
    elif cat == "Bakery Products" and proc in {"fresh", "ready-to-eat"}:
        if code in {"LDPE", "BOPP", "PAPER"}:
            apply_delta("CAT_BAKERY_FRESH", 12.0, 1.0, "Standard soft bakery wrap/bag format.", f"category=Bakery Products, proc={proc}, code={code}")
    elif cat == "Nuts and Oilseeds":
        if code in {"MET_FILM", "ALU_FOIL", "VACUUM_STRUCT", "MULTILAYER", "METAL_CAN", "GLASS"}:
            apply_delta("CAT_NUTS_OILSEEDS", 12.0, 1.0, "Established high-barrier nut/oilseed format.", f"category=Nuts and Oilseeds, code={code}")
    elif cat == "Dairy Products" and "milk" in food_name_l and proc != "dried":
        if code == "HDPE":
            delta_hdpe = 42.0 if storage_type == "chilled" and shelf_days <= 30 else 22.0
            m2 = "Pigmented thick-wall HDPE jug (400–1,200 µm) is an industry standard for recyclable, UV-blocking chilled pasteurized milk."
            apply_delta("CAT_DAIRY_FLUID_MILK", delta_hdpe, 1.0, m2, f"storage_type={storage_type}, shelf_days={shelf_days}")
            reasons.append(m2)
        elif code in {"GLASS", "PET"}:
            m2 = "Inert rigid container widely used for fluid dairy (use amber/opaque sleeve for UV protection)."
            apply_delta("CAT_DAIRY_FLUID_MILK", 22.0, 1.0, m2, f"code={code}")
            reasons.append(m2)
        elif code in {"PAPER", "CORRUGATED", "LDPE", "BOPP", "MICRO_PERF", "BREATHABLE"}:
            m2 = "Unsuitable as primary standalone container for pasteurized fluid milk (aseptic cartons require laminated paperboard/foil)."
            apply_delta("CAT_DAIRY_FLUID_MILK", -22.0, 1.0, m2, f"code={code}")
            cap_score_max("CAT_DAIRY_FLUID_MILK_CAP", 40.0, "Capped at 40 for unsuitable standalone fluid milk format.", f"code={code}")
            limitations.append(m2)
        elif code in {"VACUUM_STRUCT", "MET_FILM", "ALU_FOIL"}:
            m2 = "Standard flexible barrier/vacuum pouches are not typical retail formats for pasteurized fluid milk (use rigid HDPE/PET/glass or aseptic brick cartons)."
            apply_delta("CAT_DAIRY_FLUID_MILK", -24.0, 1.0, m2, f"code={code}")
            cap_score_max("CAT_DAIRY_FLUID_MILK_CAP", 48.0, "Capped at 48 for non-retail fluid milk flexible pouch.", f"code={code}")
            limitations.append(m2)

    # Critical food-safety check: high-moisture or unknown-aw low-acid ambient foods
    if storage_type == "ambient" and proc != "dried" and ph >= 4.6 and not is_fresh_produce:
        if aw is not None and float(aw) >= 0.85:
            limitations.append(
                "CRITICAL FOOD SAFETY WARNING: Low-acid, high-aw ambient foods (pH ≥ 4.6, aw ≥ 0.85) require validated "
                "thermal sterilization (retort/aseptic) or refrigeration — barrier packaging alone cannot prevent C. botulinum or pathogen growth."
            )
        elif aw is None:
            limitations.append(
                "CRITICAL FOOD SAFETY WARNING: Low-acid ambient food (pH ≥ 4.6) with UNKNOWN water activity (aw). "
                "Moisture content is NOT treated as measured aw; confirm aw < 0.85 or validated thermal sterilization."
            )

    # User explicit preferences
    if pref_type and pref_type not in {"any", "none", "no preference"}:
        if pref_type in code.lower() or pref_type in material.name.lower() or pref_type in material.category.lower():
            m2 = "Matches user's preferred packaging type."
            apply_delta("USER_PREF_TYPE", 8.0, 1.0, m2, f"preferred_packaging_type={pref_type}")
            reasons.append(m2)
        elif any(pref_type in st.format_type.lower() for st in material.structures):
            m2 = f"Available in requested '{pref_type}' packaging format."
            apply_delta("USER_PREF_FORMAT", 6.0, 1.0, m2, f"preferred_packaging_type={pref_type}")
            reasons.append(m2)

    if biodeg_pref and material.biodegradable:
        m2 = "Meets biodegradable material preference (note barrier & composting infrastructure caveats)."
        apply_delta("USER_PREF_BIODEGRADABLE", 5.0, 1.0, m2, "biodegradable_preference=true")
        reasons.append(m2)

    # General PVC sustainability/regulatory caution
    if code == "PVC":
        apply_delta("MATERIAL_PVC_CAUTION", -8.0, 1.0, "Environmental/recycling concern: #3 PVC contaminates PET streams.", "code=PVC")
        if "PVC" not in " ".join(limitations):
            limitations.append("Environmental/recycling concern: #3 PVC contaminates PET streams and is being phased out by many food brands.")

    # Emerging R&D material caution
    if code == "CHITOSAN":
        m2 = "Commercial availability and regulatory clearance are still limited compared to established packaging polymers."
        apply_delta("MATERIAL_CHITOSAN_CAUTION", -10.0, 1.0, m2, "code=CHITOSAN")
        limitations.append(m2)

    if is_fresh_produce and code == "PP":
        m2 = "Unperforated PP restricts gas exchange for living fresh produce unless vented/perforated."
        apply_delta("MATERIAL_PP_PRODUCE", -12.0, 1.0, m2, "code=PP, is_fresh_produce=true")
        limitations.append(m2)

    if not reasons:
        reasons.append("General packaging material profile; verify barrier and food-contact suitability experimentally.")

    raw_unclamped = round(score, 2)
    clamped = max(0.0, min(100.0, round(raw_unclamped, 1)))
    clamped_delta = round(clamped - raw_unclamped, 2)
    was_clamped = abs(clamped_delta) > 0.05

    return RuleEvaluationResult(
        score=clamped,
        reasons=list(dict.fromkeys(reasons))[:5],
        limitations=cap_preserving_critical(limitations, max_regular=4),
        triggered_rules=list(dict.fromkeys(triggered)),
        target_otr_range=targets["otr"],
        target_wvtr_range=targets["wvtr"],
        target_mechanical=targets["mechanical"],
        target_sealability=targets["sealability"],
        disqualified_warning=disqualified,
        base_score=BASE_RULE_SCORE,
        raw_unclamped_score=raw_unclamped,
        clamped_delta=clamped_delta,
        was_clamped=was_clamped,
        rule_trace=rule_trace,
        safety_disqualifiers=safety_disqualifiers,
    )
