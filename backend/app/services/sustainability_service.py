"""Sustainability Evaluation Service.

Scores materials transparently across 5 explicit criteria (0–100):
- Recyclability (35%)
- Biodegradability / Compostability (20%) — WITH end-of-life infrastructure caveat
- Renewable Material Content (15%)
- Weight / Material Efficiency (15%)
- Reusability (15%)

Never assumes biodegradable = food-safe, home-compostable, or universally better.
"""

from app.models.material import PackagingMaterial


def _weight_efficiency_score(unit_weight_g: float) -> float:
    if unit_weight_g <= 8:
        return 95.0
    if unit_weight_g <= 15:
        return 84.0
    if unit_weight_g <= 25:
        return 70.0
    if unit_weight_g <= 50:
        return 55.0
    if unit_weight_g <= 150:
        return 35.0
    return 20.0


def evaluate_sustainability(material: PackagingMaterial) -> dict:
    default_struct = next((s for s in material.structures if s.is_default), None) or (
        material.structures[0] if material.structures else None
    )
    unit_weight_g = default_struct.typical_unit_weight_g if default_struct else 15.0

    rec_score = float(material.recyclability_score)
    if material.biodegradable:
        if "home" in (material.compostability_type or ""):
            bio_score = 88.0
        elif "industrial" in (material.compostability_type or ""):
            bio_score = 68.0
        else:
            bio_score = 60.0
    else:
        bio_score = 15.0

    renewable_score = min(100.0, max(0.0, float(material.renewable_content_pct)))
    weight_score = _weight_efficiency_score(unit_weight_g)
    reuse_score = 90.0 if material.reusable else 20.0

    overall = round(
        rec_score * 0.35
        + bio_score * 0.20
        + renewable_score * 0.15
        + weight_score * 0.15
        + reuse_score * 0.15,
        1,
    )

    caution = None
    if material.biodegradable:
        caution = (
            "Biodegradable/compostable does NOT automatically mean food-safe, home-compostable, or barrier-equivalent. "
            f"{material.biodegradability_note}"
        )
    elif material.is_multilayer:
        caution = (
            "Mixed multilayer structures often lack municipal recycling infrastructure; "
            "consider mono-material PE/PP barrier alternatives where shelf-life requirements permit."
        )
    elif material.code == "GLASS":
        caution = (
            "Glass excels in recyclability/reusability, but its heavy mass (~260 g/unit assumed) increases transport emissions."
        )
    elif material.code == "PVC":
        caution = "PVC (#3) contaminates PET recycling streams and raises end-of-life disposal concerns."

    return {
        "material_id": material.id,
        "material_code": material.code,
        "material_name": material.name,
        "overall_score": overall,
        "recyclability_component": round(rec_score, 1),
        "biodegradability_component": round(bio_score, 1),
        "renewable_component": round(renewable_score, 1),
        "weight_efficiency_component": round(weight_score, 1),
        "reusability_component": round(reuse_score, 1),
        "assumed_unit_weight_g": unit_weight_g,
        "recyclability_status": material.recyclability_status,
        "biodegradable": material.biodegradable,
        "compostability_type": material.compostability_type,
        "renewable_content_pct": material.renewable_content_pct,
        "reusable": material.reusable,
        "end_of_life_note": material.end_of_life_pathway,
        "caution_note": caution,
        "lca_disclaimer": (
            "Screening index only (NOT an ISO 14040/14044 Life Cycle Assessment). "
            "Recyclability component reflects technical recyclability rather than actual local post-consumer recovery rates."
        ),
        "weights_formula": "0.35×Recyclability + 0.20×Biodegradability + 0.15×Renewable + 0.15×WeightEff + 0.15×Reusability",
    }
