"""Hybrid 3-Layer Packaging Recommendation Engine.

Combines:
- Layer A: Food-science rule-based compatibility engine (weight 60%–70%)
- Layer B: Scikit-learn RandomForest signal (weight 15%, explicitly labeled synthetic demo data)
- Layer C: Cost & sustainability optimization weighted by user preferences
"""

from datetime import datetime, timezone
from typing import Any
from sqlalchemy.orm import Session, joinedload
from app.ml.model_manager import ml_manager
from app.models.food import FoodCommodity
from app.models.material import MaterialProperty, PackagingMaterial
from app.models.recommendation import PackagingCompatibilityRule
from app.rules.food_safety_gate import cap_preserving_critical, evaluate_food_safety_gate
from app.rules.food_science_rules import _get_prop_range_str, evaluate_material_rules
from app.rules.map_analyzer import analyze_map
from app.services.cost_service import evaluate_cost
from app.services.food_matcher import match_food_commodity
from app.services.material_snapshot import MATERIAL_SNAPSHOT_SCHEMA_VERSION, snapshot_material
from app.services.shelf_life_service import estimate_shelf_life
from app.services.sustainability_service import evaluate_sustainability


def _format_thickness_range(material: PackagingMaterial) -> str:
    default_struct = next((s for s in material.structures if s.is_default), None) or (
        material.structures[0] if material.structures else None
    )
    if not default_struct:
        return "Application-dependent"
    if default_struct.thickness_min_um and default_struct.thickness_max_um:
        return f"{default_struct.thickness_min_um:g}–{default_struct.thickness_max_um:g} µm"
    return "Standard commercial gauge"


def _map_status_for_material(material: PackagingMaterial, map_result: dict[str, Any]) -> str:
    if not map_result.get("map_suitable"):
        return "Not typically required"
    if map_result.get("is_fresh_produce"):
        if material.breathable_or_perforated:
            if map_result.get("micro_perforation_needed") and material.code == "MICRO_PERF":
                return "Highly suitable (Passive EMAP)"
            return "Suitable (Breathable EMAP)"
        if material.code in {"PET", "PLA", "LDPE"}:
            return "Suitable only if vented/perforated"
        return "Unsuitable (Anaerobic risk)"
    if material.map_suitable or material.vacuum_suitable:
        return "Suitable (Gas-flush / Vacuum)"
    return "Limited suitability"


def run_hybrid_recommendation(
    db: Session,
    food_input: dict[str, Any],
    *,
    materials_override: list[Any] | None = None,
    active_rule_codes_override: set[str] | None = None,
    rule_weights_override: dict[str, float] | None = None,
    ml_signals_override: dict[str, float] | None = None,
    ml_metadata_override: dict[str, Any] | None = None,
    include_all_evaluated: bool = False,
    capture_material_snapshot: bool = True,
) -> dict[str, Any]:
    if materials_override is not None:
        materials = materials_override
    else:
        materials = (
            db.query(PackagingMaterial)
            .options(
                joinedload(PackagingMaterial.properties).joinedload(MaterialProperty.test_condition),
                joinedload(PackagingMaterial.properties).joinedload(MaterialProperty.reference),
                joinedload(PackagingMaterial.structures),
                joinedload(PackagingMaterial.costs),
            )
            .all()
        )

    if active_rule_codes_override is not None and rule_weights_override is not None:
        active_rules = db.query(PackagingCompatibilityRule).filter(
            PackagingCompatibilityRule.rule_code.in_(active_rule_codes_override)
        ).all() if active_rule_codes_override else []
        active_rule_codes = set(active_rule_codes_override)
        rule_weights = dict(rule_weights_override)
    else:
        active_rules = db.query(PackagingCompatibilityRule).filter_by(is_active=True).all()
        active_rule_codes = {r.rule_code for r in active_rules}
        rule_weights = {r.rule_code: float(r.weight) for r in active_rules}

    # Exact / alias / singular-plural matching (no unsafe substring matching)
    food_name = (food_input.get("food_name") or "").strip()
    matched_commodity = None
    if food_name:
        commodities = db.query(FoodCommodity).options(joinedload(FoodCommodity.properties)).all()
        matched_commodity = match_food_commodity(food_name, commodities)

    # Food Safety Gate — check BEFORE ranking or shelf-life estimation
    safety_gate = evaluate_food_safety_gate(food_input, matched_commodity=matched_commodity)
    if safety_gate.is_blocked:
        blocked_map = {
            "is_fresh_produce": False,
            "map_suitable": False,
            "recommended_mode": "Blocked — Food-Safety Requirement Not Met",
            "gas_composition_note": safety_gate.message or "",
            "suggested_o2_range_pct": None,
            "suggested_co2_range_pct": None,
            "required_film_otr_estimate": "Not generated while blocked by food-safety gate",
            "micro_perforation_needed": False,
            "breathable_film_guidance": "Resolve food-safety condition before selecting packaging.",
            "anaerobic_risks": safety_gate.warnings,
            "missing_inputs": [],
            "validation_status": safety_gate.headline or "Blocked pending safety resolution.",
        }
        blocked_summary = {
            "food_name": food_input.get("food_name"),
            "food_category": food_input.get("food_category"),
            "processing_condition": food_input.get("processing_condition"),
            "storage_type": food_input.get("storage_type"),
            "storage_temp_c": food_input.get("storage_temp_c"),
            "relative_humidity_pct": food_input.get("relative_humidity_pct"),
            "desired_shelf_life_days": food_input.get("desired_shelf_life_days"),
            "safety_blocked": True,
            "safety_gate": safety_gate.to_dict(),
            "best_material_code": None,
            "best_material_name": None,
            "best_compatibility_score": 0.0,
            "shelf_life_meets_target": False,
            "why_recommended": {
                "key_food_drivers": [
                    f"Category & state: {food_input.get('food_category')} ({food_input.get('processing_condition')})",
                    f"pH {food_input.get('ph_value')}, aw={safety_gate.aw_used if safety_gate.aw_used is not None else 'UNKNOWN (conservative policy)'}, storage={food_input.get('storage_type')}",
                ],
                "why_winner_won": safety_gate.message or "",
                "winning_reasons": [],
                "remaining_limitations": safety_gate.warnings,
                "weights_used": {},
                "score_disclaimer": "No packaging ranking or shelf-life estimate was generated because food-safety prerequisites are not established.",
            },
            "top5_shelf_life_comparison": [],
        }
        return {
            "summary": blocked_summary,
            "recommendations": [],
            "map_analysis": blocked_map,
            "shelf_life_prediction": None,
            "triggered_rules": [],
            "ml_metadata": {
                "algorithm": "Not executed (blocked by food-safety gate)",
                "data_source_type": "NOT_APPLICABLE",
                "scientific_validation_status": safety_gate.headline,
                "training_samples": 0,
            },
            "top_material_id": None,
            "top_compatibility_score": 0.0,
        }

    # Layer B: ML relative signals (synthetic demo data)
    if ml_signals_override is not None:
        ml_signals = dict(ml_signals_override)
        ml_meta = dict(ml_metadata_override or ml_manager.get_model_info())
    else:
        ml_signals = ml_manager.predict_material_signals(food_input)
        ml_meta = ml_manager.get_model_info()

    # Dedicated MAP analysis
    map_result = analyze_map(food_input, matched_commodity=matched_commodity)

    # User priority weights
    sust_pref = (food_input.get("sustainability_preference") or "balanced").lower()
    recyc_req = bool(food_input.get("recyclability_requirement", False))
    max_budget = food_input.get("max_packaging_cost_usd")
    unit_weight_override = food_input.get("packaging_weight_g")

    if sust_pref == "high":
        w_rule, w_ml, w_sust, w_cost = 0.56, 0.12, 0.22, 0.10
    elif sust_pref == "performance_first":
        w_rule, w_ml, w_sust, w_cost = 0.68, 0.14, 0.06, 0.12
    else:
        w_rule, w_ml, w_sust, w_cost = 0.62, 0.13, 0.13, 0.12

    evaluated: list[dict[str, Any]] = []
    all_triggered_rules: set[str] = set()

    for mat in materials:
        rule_res = evaluate_material_rules(
            mat,
            food_input,
            active_rule_codes=active_rule_codes,
            rule_weights=rule_weights,
        )
        all_triggered_rules.update(rule_res.triggered_rules)
        ml_sig = ml_signals.get(mat.code)

        sust_eval = evaluate_sustainability(mat)
        cost_eval = evaluate_cost(
            mat,
            max_budget_usd=max_budget,
            unit_weight_override_g=unit_weight_override,
        )

        # Blend scores honestly: drop ML weight and re-normalize when material is untrained
        sust_score = sust_eval["overall_score"]
        cost_score = cost_eval["cost_score"]

        if ml_sig is not None:
            eff_w_rule, eff_w_ml, eff_w_sust, eff_w_cost = w_rule, w_ml, w_sust, w_cost
            raw_compat = (
                rule_res.score * eff_w_rule
                + float(ml_sig) * eff_w_ml
                + sust_score * eff_w_sust
                + cost_score * eff_w_cost
            )
        else:
            denom = w_rule + w_sust + w_cost
            eff_w_rule = w_rule / denom
            eff_w_ml = 0.0
            eff_w_sust = w_sust / denom
            eff_w_cost = w_cost / denom
            raw_compat = (
                rule_res.score * eff_w_rule
                + sust_score * eff_w_sust
                + cost_score * eff_w_cost
            )

        compat = raw_compat
        recyc_penalty = 0.0
        if recyc_req and mat.recyclability_score < 60:
            compat -= 10.0
            recyc_penalty = -10.0
            rule_res.limitations.append("Lower recyclability than requested recyclable preference.")

        disq_cap_delta = 0.0
        if rule_res.disqualified_warning and compat > 32.0:
            disq_cap_delta = round(32.0 - compat, 2)
            compat = 32.0

        # Propagate any conditional declaration / aw uncertainty warnings without truncation
        combined_limitations = cap_preserving_critical(
            safety_gate.warnings + rule_res.limitations, max_regular=4
        )

        compat = max(0.0, min(100.0, round(compat, 1)))
        cost_eval["performance_to_cost_ratio"] = round(
            compat / max(cost_eval["estimated_unit_cost_usd"] * 100.0, 0.5), 2
        )

        default_struct = next((s for s in mat.structures if s.is_default), None) or (
            mat.structures[0] if mat.structures else None
        )
        struct_name = default_struct.structure_name if default_struct else mat.name
        thickness_range = _format_thickness_range(mat)
        otr_str = _get_prop_range_str(mat, "otr")
        wvtr_str = _get_prop_range_str(mat, "wvtr")
        tensile_str = _get_prop_range_str(mat, "tensile_strength")
        map_status = _map_status_for_material(mat, map_result)

        # Confidence status reflecting data provenance honestly
        prop_statuses = {p.data_status for p in mat.properties}
        if "experimentally_verified" in prop_statuses:
            conf_status = "Experimentally Verified Properties"
        elif "estimated_range" in prop_statuses or mat.data_source_status == "estimated_range":
            conf_status = "Literature Estimate (Validate Experimentally)"
        else:
            conf_status = "Sourced Typical Ranges (Hybrid + Demo ML)"

        # Specification comparison table
        specs = [
            {
                "parameter_name": "OTR (Oxygen Transmission Rate)",
                "recommended_requirement": rule_res.target_otr_range,
                "selected_material_value": otr_str,
                "status": "meets" if rule_res.score >= 70 else ("caution" if rule_res.disqualified_warning else "partial"),
                "notes": "Compare film thickness & RH test conditions before final procurement.",
            },
            {
                "parameter_name": "WVTR (Water Vapor Transmission Rate)",
                "recommended_requirement": rule_res.target_wvtr_range,
                "selected_material_value": wvtr_str,
                "status": "meets" if mat.moisture_barrier_level in {"medium_high", "high", "very_high"} or map_result.get("is_fresh_produce") else "partial",
                "notes": "Reported typically at 38°C / 90% RH (ASTM F1249) unless noted.",
            },
            {
                "parameter_name": "Thickness / Gauge",
                "recommended_requirement": "Sufficient for target barrier & seal integrity",
                "selected_material_value": thickness_range,
                "status": "info",
                "notes": default_struct.layer_description if default_struct else mat.composition,
            },
            {
                "parameter_name": "Sealability",
                "recommended_requirement": rule_res.target_sealability,
                "selected_material_value": mat.sealability,
                "status": "meets",
                "notes": default_struct.seal_method if default_struct else "Standard sealing",
            },
            {
                "parameter_name": "Mechanical Strength",
                "recommended_requirement": rule_res.target_mechanical,
                "selected_material_value": tensile_str,
                "status": "meets" if mat.code in {"MULTILAYER", "VACUUM_STRUCT", "PET", "BOPP", "METAL_CAN", "HDPE", "CORRUGATED"} else "info",
                "notes": "Tensile strength alone does not capture puncture/drop performance.",
            },
            {
                "parameter_name": "MAP Suitability",
                "recommended_requirement": "Suitable" if map_result.get("map_suitable") else "Not critical",
                "selected_material_value": map_status,
                "status": "caution" if "Unsuitable" in map_status else "meets",
                "notes": map_result.get("recommended_mode", ""),
            },
        ]

        evaluated.append({
            "material": mat,
            "material_id": mat.id,
            "material_code": mat.code,
            "material_name": mat.name,
            "material_category": mat.category,
            "composition": mat.composition,
            "is_multilayer": mat.is_multilayer,
            "compatibility_score": compat,
            "rule_score": rule_res.score,
            "ml_signal_score": ml_sig,
            "ml_trained_for_material": ml_sig is not None,
            "ml_weight_applied": round(eff_w_ml, 4),
            "weights_applied": {
                "food_science_rules": round(eff_w_rule, 4),
                "ml_demo_signal": round(eff_w_ml, 4),
                "sustainability": round(eff_w_sust, 4),
                "cost": round(eff_w_cost, 4),
            },
            "cost_score": cost_eval["cost_score"],
            "sustainability_score": sust_eval["overall_score"],
            "suggested_structure": struct_name,
            "suggested_thickness_range": thickness_range,
            "otr_display": otr_str,
            "wvtr_display": wvtr_str,
            "otr_typical": next((p.typical_value for p in mat.properties if p.property_name == "otr"), None),
            "wvtr_typical": next((p.typical_value for p in mat.properties if p.property_name == "wvtr"), None),
            "map_suitability": map_status,
            "estimated_cost_per_unit_usd": cost_eval["estimated_unit_cost_usd"],
            "estimated_cost_per_1000_usd": cost_eval["cost_per_1000_units_usd"],
            "cost_category": mat.relative_cost_tier,
            "cost_details": cost_eval,
            "sustainability_details": sust_eval,
            "confidence_status": conf_status,
            "reasons": rule_res.reasons,
            "limitations": combined_limitations,
            "has_safety_disqualifier": bool(rule_res.disqualified_warning or rule_res.safety_disqualifiers),
            "safety_disqualifiers": rule_res.safety_disqualifiers,
            "disqualified_warning": rule_res.disqualified_warning,
            "specifications": specs,
            "recyclability_status": mat.recyclability_status,
            "biodegradable": mat.biodegradable,
            "within_budget": cost_eval["within_budget"],
            "sealability": mat.sealability,
            "optical_properties": mat.optical_properties,
            "food_contact_suitability": mat.food_contact_suitability,
            "light_barrier_level": mat.light_barrier_level,
            "oxygen_barrier_level": mat.oxygen_barrier_level,
            "moisture_barrier_level": mat.moisture_barrier_level,
        })

    # Sort descending by hybrid compatibility score
    evaluated.sort(key=lambda x: x["compatibility_score"], reverse=True)
    top5 = evaluated[:5]

    for idx, item in enumerate(top5, start=1):
        item["rank"] = idx
        ml_note = (
            f"ML demo signal weight: {item['ml_weight_applied']*100:.0f}%."
            if item["ml_trained_for_material"]
            else "ML excluded (material not in training classes; remaining weights re-normalized)."
        )
        if idx == 1:
            runner_up = top5[1] if len(top5) > 1 else None
            if runner_up:
                gap = round(item["compatibility_score"] - runner_up["compatibility_score"], 1)
                item["ranking_explanation"] = (
                    f"Ranked #1 (+{gap} pts ahead of {runner_up['material_code']}) due to stronger combined "
                    f"food-science rule fit ({item['rule_score']}/100), sustainability ({item['sustainability_score']}/100), "
                    f"and cost efficiency ({item['cost_score']}/100). {ml_note}"
                )
            else:
                item["ranking_explanation"] = f"Top-ranked material matching food-science and user preference criteria. {ml_note}"
        else:
            leader = top5[0]
            gap = round(leader["compatibility_score"] - item["compatibility_score"], 1)
            item["ranking_explanation"] = (
                f"Ranked #{idx} (−{gap} pts vs {leader['material_code']}). "
                f"Rule fit: {item['rule_score']}/100, Sustainability: {item['sustainability_score']}/100, "
                f"Cost score: {item['cost_score']}/100. {ml_note}"
            )

    best_mat = top5[0]["material"] if top5 else None
    shelf_life = estimate_shelf_life(food_input, material=best_mat, matched_commodity=matched_commodity)

    # Also compute shelf life comparison for all top 5
    top5_shelf_lives = []
    for item in top5:
        sl = estimate_shelf_life(food_input, material=item["material"], matched_commodity=matched_commodity)
        top5_shelf_lives.append({
            "material_code": item["material_code"],
            "material_name": item["material_name"],
            "baseline_days": sl["baseline_shelf_life_days"],
            "estimated_midpoint_days": sl["estimated_midpoint_days"],
            "estimated_min_days": sl["estimated_min_days"],
            "estimated_max_days": sl["estimated_max_days"],
            "desired_days": sl["desired_shelf_life_days"],
        })

    # Clean non-serializable ORM ref before returning
    clean_top5 = []
    for item in top5:
        c = {k: v for k, v in item.items() if k != "material"}
        clean_top5.append(c)

    why_explanation = {
        "key_food_drivers": [
            f"Category & state: {food_input.get('food_category')} ({food_input.get('processing_condition')})",
            f"Moisture / Fat: {food_input.get('moisture_content_pct')}% moisture, {food_input.get('fat_content_pct')}% fat, pH {food_input.get('ph_value')}",
            f"Sensitivities: O2={food_input.get('oxygen_sensitivity')}, Moisture={food_input.get('moisture_sensitivity')}, Light={food_input.get('light_sensitivity')}, Oxidation={food_input.get('oxidation_sensitivity')}",
            f"Storage target: {food_input.get('storage_type')} at {food_input.get('storage_temp_c')}°C / {food_input.get('relative_humidity_pct')}% RH for {food_input.get('desired_shelf_life_days')} days",
        ],
        "why_winner_won": clean_top5[0]["ranking_explanation"] if clean_top5 else "",
        "winning_reasons": clean_top5[0]["reasons"] if clean_top5 else [],
        "remaining_limitations": clean_top5[0]["limitations"] if clean_top5 else [],
        "weights_used": {
            "food_science_rules": w_rule,
            "ml_demo_signal": w_ml,
            "sustainability": w_sust,
            "cost": w_cost,
        },
        "score_disclaimer": (
            "Compatibility scores (0–100) reflect weighted engineering alignment, NOT calibrated scientific probabilities. "
            "Validate shortlisted packaging through lab barrier tests, migration checks, and real shelf-life trials."
        ),
    }

    triggered_rule_details = [
        {"rule_code": r.rule_code, "name": r.name, "rationale": r.scientific_rationale}
        for r in active_rules
        if r.rule_code in all_triggered_rules
    ]

    # Immutable scoring + full material catalog snapshot persisted in summary_json
    # for exact historical scoring and provenance reproducibility (schema version 2).
    scoring_snapshot = {
        "snapshot_version": MATERIAL_SNAPSHOT_SCHEMA_VERSION,
        "snapshot_created_at_utc": datetime.now(timezone.utc).isoformat(),
        "active_rule_codes": sorted(active_rule_codes),
        "rule_weights": rule_weights,
        "preference_weights": {
            "food_science_rules": w_rule,
            "ml_demo_signal": w_ml,
            "sustainability": w_sust,
            "cost": w_cost,
        },
        "ml_signals_snapshot": ml_signals,
        "ml_metadata": {
            "algorithm": ml_meta.get("algorithm_classifier"),
            "data_source_type": ml_meta.get("data_source_type"),
            "scientific_validation_status": ml_meta.get("scientific_validation_status"),
            "training_samples": ml_meta.get("training_samples"),
            "trained_at_utc": ml_meta.get("trained_at_utc"),
        },
        "sustainability_preference": sust_pref,
        "recyclability_requirement": recyc_req,
        "max_packaging_cost_usd": max_budget,
        "packaging_weight_g": unit_weight_override,
        "materials_snapshot": (
            [snapshot_material(m) for m in materials]
            if capture_material_snapshot and materials_override is None
            else []
        ),
    }

    summary = {
        "food_name": food_input.get("food_name"),
        "food_category": food_input.get("food_category"),
        "processing_condition": food_input.get("processing_condition"),
        "storage_type": food_input.get("storage_type"),
        "storage_temp_c": food_input.get("storage_temp_c"),
        "relative_humidity_pct": food_input.get("relative_humidity_pct"),
        "desired_shelf_life_days": food_input.get("desired_shelf_life_days"),
        "best_material_code": clean_top5[0]["material_code"] if clean_top5 else None,
        "best_material_name": clean_top5[0]["material_name"] if clean_top5 else None,
        "best_compatibility_score": clean_top5[0]["compatibility_score"] if clean_top5 else 0.0,
        "safety_blocked": False,
        "safety_gate": safety_gate.to_dict(),
        "shelf_life_meets_target": shelf_life["meets_target"] if shelf_life else False,
        "why_recommended": why_explanation,
        "top5_shelf_life_comparison": top5_shelf_lives,
        "scoring_snapshot": scoring_snapshot,
    }

    out = {
        "summary": summary,
        "recommendations": clean_top5,
        "map_analysis": map_result,
        "shelf_life_prediction": shelf_life,
        "triggered_rules": triggered_rule_details,
        "ml_metadata": {
            "algorithm": ml_meta.get("algorithm_classifier"),
            "data_source_type": ml_meta.get("data_source_type"),
            "scientific_validation_status": ml_meta.get("scientific_validation_status"),
            "training_samples": ml_meta.get("training_samples"),
        },
        "top_material_id": clean_top5[0]["material_id"] if clean_top5 else None,
        "top_compatibility_score": clean_top5[0]["compatibility_score"] if clean_top5 else 0.0,
    }
    if include_all_evaluated:
        out["all_evaluated"] = [{k: v for k, v in item.items() if k != "material"} for item in evaluated]
    return out
