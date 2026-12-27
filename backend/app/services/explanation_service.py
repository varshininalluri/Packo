"""Phase 5 — Feature 1: 'Why Not This Material?' Explanation Service.

Evaluates all catalog materials on demand WITHOUT adding extra rows to
`recommendation_results`, cleanly separating three reproducibility dimensions:

1. Historical scoring reproducibility:
   - `exact_snapshot` (snapshot_version >= 2 with `materials_snapshot`): replays
     exact saved rule weights, preference weights, ML signals, and material inputs.
   - `partial_snapshot_current_catalog` (snapshot_version == 1): replays saved rule
     weights, preference weights, and ML signals, but reads material properties,
     costs, and sustainability from the CURRENT catalog.
   - `current_settings_and_catalog` (no snapshot / legacy session): uses current
     DB rules, ML model signals, and current catalog.

2. Historical property / provenance reproducibility:
   - `exact_snapshot` (v2): values, provenance statuses, test conditions, and
     scientific references come strictly from the saved session snapshot.
   - `current_catalog` (v1 or legacy): read from current catalog and flagged.

3. Current catalog information:
   - Surfaced separately in `current_catalog_info` so users can see whether live
     catalog values have drifted since the session without silently altering the
     historical explanation.
"""

from typing import Any
from sqlalchemy.orm import Session, joinedload
from app.ml.model_manager import ml_manager
from app.models.food import FoodCommodity
from app.models.material import MaterialProperty, PackagingMaterial
from app.models.recommendation import PackagingCompatibilityRule, RecommendationSession
from app.rules.food_safety_gate import cap_preserving_critical, evaluate_food_safety_gate
from app.rules.food_science_rules import _get_prop_range_str, evaluate_material_rules
from app.services.cost_service import evaluate_cost
from app.services.food_matcher import match_food_commodity
from app.services.material_snapshot import detect_material_catalog_drift, hydrate_material_snapshot
from app.services.sustainability_service import evaluate_sustainability


def _build_property_provenance(material: Any) -> tuple[list[dict[str, Any]], list[str]]:
    provenance: list[dict[str, Any]] = []
    warnings: list[str] = []

    for prop in material.properties:
        cond = prop.test_condition
        ref = prop.reference
        status = prop.data_status or "unavailable"
        is_verified = status in {"experimentally_verified", "experimentally_measured"}

        if status == "unavailable" or (prop.value_min is None and prop.value_max is None and prop.typical_value is None):
            val_display = "Unavailable"
            warnings.append(f"{prop.display_label}: unavailable (porous or grade-dependent; do not treat as measured).")
        elif prop.value_min is not None and prop.value_max is not None:
            val_display = f"{prop.value_min:g}–{prop.value_max:g} {prop.unit}"
        else:
            val_display = f"~{prop.typical_value:g} {prop.unit}"

        if status in {"estimated_range", "estimated_value"}:
            warnings.append(f"{prop.display_label}: estimated range (validate experimentally per supplier grade).")
        elif status in {"sourced_typical", "published_literature"}:
            warnings.append(f"{prop.display_label}: published literature typical value (not a lot-specific measurement).")

        provenance.append({
            "property_name": prop.property_name,
            "display_label": prop.display_label,
            "value_display": val_display,
            "unit": prop.unit,
            "data_status": status,
            "is_verified_experimental": is_verified,
            "test_condition": {
                "condition_name": cond.condition_name,
                "temperature_c": cond.temperature_c,
                "relative_humidity_pct": cond.relative_humidity_pct,
                "reference_thickness_um": cond.reference_thickness_um,
                "test_standard": cond.test_standard,
            } if cond else None,
            "reference": {
                "citation_key": ref.citation_key,
                "authors": ref.authors,
                "publication_year": ref.publication_year,
                "title": ref.title,
                "publisher_or_journal": ref.publisher_or_journal,
                "url_or_doi": ref.url_or_doi,
            } if ref else None,
            "notes": prop.notes,
        })

    return provenance, list(dict.fromkeys(warnings))


def _load_live_materials(db: Session) -> list[PackagingMaterial]:
    return (
        db.query(PackagingMaterial)
        .options(
            joinedload(PackagingMaterial.properties).joinedload(MaterialProperty.test_condition),
            joinedload(PackagingMaterial.properties).joinedload(MaterialProperty.reference),
            joinedload(PackagingMaterial.structures),
            joinedload(PackagingMaterial.costs),
        )
        .all()
    )


def _evaluate_all_from_session(
    db: Session,
    session: RecommendationSession,
) -> dict[str, Any]:
    summary = session.summary_json or {}
    food_input = dict(session.input_payload or {})

    if summary.get("safety_blocked"):
        return {
            "safety_blocked": True,
            "safety_gate": summary.get("safety_gate"),
            "reproducibility_status": "safety_blocked_session",
            "scoring_reproducibility": "not_applicable_blocked",
            "provenance_reproducibility": "not_applicable_blocked",
            "snapshot_version": None,
            "reproducibility_note": "Session was blocked by the Phase 2 food-safety gate; no material ranking exists.",
            "candidates": [],
        }

    snapshot = summary.get("scoring_snapshot")
    snap_version = int(snapshot.get("snapshot_version")) if snapshot and snapshot.get("snapshot_version") else None
    has_materials_snapshot = bool(
        snapshot and snap_version is not None and snap_version >= 2 and isinstance(snapshot.get("materials_snapshot"), list)
    )

    current_active_rules = db.query(PackagingCompatibilityRule).filter_by(is_active=True).all()
    current_weights = {r.rule_code: float(r.weight) for r in current_active_rules}

    live_materials = _load_live_materials(db)
    live_by_id = {m.id: m for m in live_materials}
    live_by_code = {m.code: m for m in live_materials}

    if snapshot and snap_version is not None and snap_version >= 1:
        active_rule_codes = set(snapshot.get("active_rule_codes", []))
        rule_weights = {k: float(v) for k, v in snapshot.get("rule_weights", {}).items()}
        pref_w = snapshot.get("preference_weights", {})
        w_rule = float(pref_w.get("food_science_rules", 0.62))
        w_ml = float(pref_w.get("ml_demo_signal", 0.13))
        w_sust = float(pref_w.get("sustainability", 0.13))
        w_cost = float(pref_w.get("cost", 0.12))
        ml_signals = dict(snapshot.get("ml_signals_snapshot", {}))
        ml_meta = dict(snapshot.get("ml_metadata", {}))
        recyc_req = bool(snapshot.get("recyclability_requirement", False))
        max_budget = snapshot.get("max_packaging_cost_usd")
        unit_weight_override = snapshot.get("packaging_weight_g")
        weights_differ_from_current = (
            set(rule_weights.keys()) != set(current_weights.keys())
            or any(abs(rule_weights[k] - current_weights[k]) > 1e-6 for k in rule_weights)
        )

        if has_materials_snapshot:
            repro_status = "exact_historical_snapshot"
            scoring_repro = "exact_snapshot"
            provenance_repro = "exact_snapshot"
            repro_note = (
                "Reproduced strictly from the immutable version 2 session snapshot "
                "(rule weights, preference weights, ML signals, material properties, cost, "
                "sustainability, test conditions, and references)."
            )
            snap_mats_raw = snapshot["materials_snapshot"]
            materials_to_eval = [hydrate_material_snapshot(d) for d in snap_mats_raw]
            snap_dict_by_id = {d["id"]: d for d in snap_mats_raw}
        else:
            repro_status = "partial_historical_snapshot"
            scoring_repro = "partial_snapshot_current_catalog"
            provenance_repro = "current_catalog"
            repro_note = (
                "Partial historical snapshot (v1): rule weights, preference weights, and ML signals "
                "are replayed from the saved session snapshot, but material properties, cost, sustainability, "
                "and provenance were not snapshotted in v1 and reflect the CURRENT catalog."
            )
            materials_to_eval = live_materials
            snap_dict_by_id = {}
    else:
        repro_status = "legacy_session_current_settings"
        scoring_repro = "current_settings_and_catalog"
        provenance_repro = "current_catalog"
        repro_note = (
            "Legacy session created before scoring/material snapshots were saved. Current active DB rule weights, "
            "current ML model signals, and current catalog properties/provenance were used; historical outputs may differ."
        )
        active_rule_codes = {r.rule_code for r in current_active_rules}
        rule_weights = current_weights
        sust_pref = (food_input.get("sustainability_preference") or "balanced").lower()
        if sust_pref == "high":
            w_rule, w_ml, w_sust, w_cost = 0.56, 0.12, 0.22, 0.10
        elif sust_pref == "performance_first":
            w_rule, w_ml, w_sust, w_cost = 0.68, 0.14, 0.06, 0.12
        else:
            w_rule, w_ml, w_sust, w_cost = 0.62, 0.13, 0.13, 0.12
        ml_signals = ml_manager.predict_material_signals(food_input)
        ml_meta = ml_manager.get_model_info()
        recyc_req = bool(food_input.get("recyclability_requirement", False))
        max_budget = food_input.get("max_packaging_cost_usd")
        unit_weight_override = food_input.get("packaging_weight_g")
        weights_differ_from_current = False
        materials_to_eval = live_materials
        snap_dict_by_id = {}

    # Prefer saved safety_gate snapshot for v2 sessions to avoid food-commodity catalog drift
    if has_materials_snapshot and isinstance(summary.get("safety_gate"), dict):
        safety_gate_dict = summary["safety_gate"]
        safety_gate_warnings = list(safety_gate_dict.get("warnings") or [])
    else:
        commodities = db.query(FoodCommodity).options(joinedload(FoodCommodity.properties)).all()
        matched = match_food_commodity(food_input.get("food_name", ""), commodities)
        safety_gate_obj = evaluate_food_safety_gate(food_input, matched_commodity=matched)
        safety_gate_dict = safety_gate_obj.to_dict()
        safety_gate_warnings = list(safety_gate_obj.warnings)

    evaluated: list[dict[str, Any]] = []
    any_catalog_drift = False
    catalog_drift_codes: list[str] = []

    for mat in materials_to_eval:
        rule_res = evaluate_material_rules(
            mat,
            food_input,
            active_rule_codes=active_rule_codes,
            rule_weights=rule_weights,
        )
        ml_sig = ml_signals.get(mat.code)
        sust_eval = evaluate_sustainability(mat)
        cost_eval = evaluate_cost(
            mat,
            max_budget_usd=max_budget,
            unit_weight_override_g=unit_weight_override,
        )
        sust_score = sust_eval["overall_score"]
        cost_score = cost_eval["cost_score"]

        if ml_sig is not None:
            eff_w_rule, eff_w_ml, eff_w_sust, eff_w_cost = w_rule, w_ml, w_sust, w_cost
            raw_compat_exact = (
                rule_res.score * eff_w_rule
                + float(ml_sig) * eff_w_ml
                + sust_score * eff_w_sust
                + cost_score * eff_w_cost
            )
            ml_points = round(float(ml_sig) * eff_w_ml, 2)
        else:
            denom = w_rule + w_sust + w_cost
            eff_w_rule = w_rule / denom
            eff_w_ml = 0.0
            eff_w_sust = w_sust / denom
            eff_w_cost = w_cost / denom
            raw_compat_exact = (
                rule_res.score * eff_w_rule
                + sust_score * eff_w_sust
                + cost_score * eff_w_cost
            )
            ml_points = None

        rule_points = round(rule_res.score * eff_w_rule, 2)
        sust_points = round(sust_score * eff_w_sust, 2)
        cost_points = round(cost_score * eff_w_cost, 2)
        raw_compat = round(raw_compat_exact, 2)

        compat = raw_compat_exact
        recyc_penalty = 0.0
        if recyc_req and mat.recyclability_score < 60:
            compat -= 10.0
            recyc_penalty = -10.0
            rule_res.limitations.append("Lower recyclability than requested recyclable preference.")

        disq_cap_delta = 0.0
        if rule_res.disqualified_warning and compat > 32.0:
            disq_cap_delta = round(32.0 - compat, 2)
            compat = 32.0

        final_compat = max(0.0, min(100.0, round(compat, 1)))
        compat_clamp_delta = round(final_compat - round(compat, 2), 2)

        has_safety_disq = bool(rule_res.disqualified_warning or rule_res.safety_disqualifiers)
        ranking_penalties = [e for e in rule_res.rule_trace if e["delta"] < 0 and not e["is_safety_disqualifier"]]
        rule_bonuses = [e for e in rule_res.rule_trace if e["delta"] > 0]
        safety_disq_entries = [e for e in rule_res.rule_trace if e["is_safety_disqualifier"]]

        clamp_note = None
        if rule_res.was_clamped:
            clamp_note = (
                f"Rule score was clamped from {rule_res.raw_unclamped_score:g} to {rule_res.score:g} "
                f"(adjustment {rule_res.clamped_delta:+g}) to stay within the 0–100 scale."
            )

        provenance, prov_warnings = _build_property_provenance(mat)
        combined_limitations = cap_preserving_critical(
            safety_gate_warnings + rule_res.limitations, max_regular=4
        )

        # Keep current catalog drift metadata strictly separate from historical values
        live_mat = live_by_id.get(mat.id) or live_by_code.get(mat.code)
        if has_materials_snapshot:
            snap_raw = snap_dict_by_id.get(mat.id)
            differs, changed_fields = detect_material_catalog_drift(snap_raw, live_mat) if snap_raw else (False, [])
            if differs:
                any_catalog_drift = True
                catalog_drift_codes.append(mat.code)
        else:
            differs = False
            changed_fields = []

        live_cost_rec = live_mat.costs[0] if live_mat and live_mat.costs else None
        current_catalog_info = {
            "source_for_this_explanation": "historical_snapshot" if has_materials_snapshot else "current_catalog",
            "exists_in_current_catalog": live_mat is not None,
            "differs_from_snapshot": differs if has_materials_snapshot else None,
            "changed_fields": changed_fields,
            "current_updated_at": live_mat.updated_at.isoformat() if live_mat and live_mat.updated_at else None,
            "current_recyclability_score": float(live_mat.recyclability_score) if live_mat else None,
            "current_cost_per_kg_usd": float(live_cost_rec.cost_per_kg_usd) if live_cost_rec else None,
            "current_assumed_unit_weight_g": float(live_cost_rec.assumed_unit_weight_g) if live_cost_rec else None,
            "current_otr_display": _get_prop_range_str(live_mat, "otr") if live_mat else None,
            "current_wvtr_display": _get_prop_range_str(live_mat, "wvtr") if live_mat else None,
            "current_data_source_status": live_mat.data_source_status if live_mat else None,
        }

        evaluated.append({
            "material_id": mat.id,
            "material_code": mat.code,
            "material_name": mat.name,
            "material_category": mat.category,
            "composition": mat.composition,
            "compatibility_score": final_compat,
            "rule_score": rule_res.score,
            "base_rule_score": rule_res.base_score,
            "raw_unclamped_rule_score": rule_res.raw_unclamped_score,
            "rule_clamped_delta": rule_res.clamped_delta,
            "rule_was_clamped": rule_res.was_clamped,
            "clamp_explanation": clamp_note,
            "ml_signal_score": ml_sig,
            "ml_trained_for_material": ml_sig is not None,
            "sustainability_score": sust_score,
            "sustainability_details": sust_eval,
            "cost_score": cost_score,
            "cost_details": cost_eval,
            "estimated_cost_per_1000_usd": cost_eval["cost_per_1000_units_usd"],
            "raw_weighted_score": raw_compat,
            "compat_clamp_delta": compat_clamp_delta,
            "weights_applied": {
                "food_science_rules": round(eff_w_rule, 4),
                "ml_demo_signal": round(eff_w_ml, 4),
                "sustainability": round(eff_w_sust, 4),
                "cost": round(eff_w_cost, 4),
            },
            "component_contributions": {
                "rule_points": rule_points,
                "ml_points": ml_points,
                "sustainability_points": sust_points,
                "cost_points": cost_points,
                "recyclability_penalty": recyc_penalty,
                "disqualified_cap_delta": disq_cap_delta,
            },
            "rule_trace": rule_res.rule_trace,
            "bonuses": rule_bonuses,
            "ranking_penalties": ranking_penalties,
            "safety_disqualifiers": rule_res.safety_disqualifiers or safety_disq_entries,
            "has_safety_disqualifier": has_safety_disq,
            "disqualified_warning": rule_res.disqualified_warning,
            "target_requirements": {
                "otr": rule_res.target_otr_range,
                "wvtr": rule_res.target_wvtr_range,
                "mechanical": rule_res.target_mechanical,
                "sealability": rule_res.target_sealability,
            },
            "actual_properties": {
                "otr": _get_prop_range_str(mat, "otr"),
                "wvtr": _get_prop_range_str(mat, "wvtr"),
                "tensile_strength": _get_prop_range_str(mat, "tensile_strength"),
                "oxygen_barrier_level": mat.oxygen_barrier_level,
                "moisture_barrier_level": mat.moisture_barrier_level,
                "light_barrier_level": mat.light_barrier_level,
                "sealability": mat.sealability,
                "low_temp_suitable": mat.low_temp_suitable,
                "breathable_or_perforated": mat.breathable_or_perforated,
            },
            "reasons": rule_res.reasons,
            "limitations": combined_limitations,
            "property_provenance": provenance,
            "provenance_warnings": prov_warnings,
            "current_catalog_info": current_catalog_info,
        })

    # Safety-disqualified materials are separated conceptually, sorted after safe candidates
    evaluated.sort(
        key=lambda x: (x["has_safety_disqualifier"], -x["compatibility_score"]),
    )
    for idx, item in enumerate(evaluated, start=1):
        item["rank_of_all"] = idx
        if item["has_safety_disqualifier"]:
            item["candidate_status"] = "safety_disqualified"
        elif idx <= 5:
            item["candidate_status"] = "recommended_top5"
        else:
            item["candidate_status"] = "alternative_ranked"

    return {
        "safety_blocked": False,
        "safety_gate": safety_gate_dict,
        "reproducibility_status": repro_status,
        "scoring_reproducibility": scoring_repro,
        "provenance_reproducibility": provenance_repro,
        "snapshot_version": snap_version,
        "reproducibility_note": repro_note,
        "weights_differ_from_current": weights_differ_from_current,
        "catalog_differs_from_current": any_catalog_drift if has_materials_snapshot else None,
        "catalog_drift_material_codes": sorted(set(catalog_drift_codes)),
        "rule_weights_used": rule_weights,
        "ml_metadata_used": ml_meta,
        "candidates": evaluated,
    }


def list_all_candidates(db: Session, session: RecommendationSession) -> dict[str, Any]:
    bundle = _evaluate_all_from_session(db, session)
    if bundle["safety_blocked"]:
        return {
            "session_id": session.id,
            "safety_blocked": True,
            "safety_gate": bundle["safety_gate"],
            "reproducibility_status": bundle["reproducibility_status"],
            "scoring_reproducibility": bundle["scoring_reproducibility"],
            "provenance_reproducibility": bundle["provenance_reproducibility"],
            "snapshot_version": bundle["snapshot_version"],
            "reproducibility_note": bundle["reproducibility_note"],
            "candidates": [],
            "safety_disqualified_candidates": [],
        }

    top_score = bundle["candidates"][0]["compatibility_score"] if bundle["candidates"] else 0.0
    compact_safe = []
    compact_disq = []
    for c in bundle["candidates"]:
        row = {
            "material_id": c["material_id"],
            "material_code": c["material_code"],
            "material_name": c["material_name"],
            "material_category": c["material_category"],
            "rank_of_all": c["rank_of_all"],
            "candidate_status": c["candidate_status"],
            "compatibility_score": c["compatibility_score"],
            "score_gap_vs_top": round(c["compatibility_score"] - top_score, 1),
            "rule_score": c["rule_score"],
            "raw_unclamped_rule_score": c["raw_unclamped_rule_score"],
            "ml_trained_for_material": c["ml_trained_for_material"],
            "has_safety_disqualifier": c["has_safety_disqualifier"],
            "catalog_differs_from_snapshot": c["current_catalog_info"]["differs_from_snapshot"],
            "primary_issue": (
                c["safety_disqualifiers"][0]["reason"]
                if c["safety_disqualifiers"]
                else (c["ranking_penalties"][0]["reason"] if c["ranking_penalties"] else None)
            ),
        }
        if c["has_safety_disqualifier"]:
            compact_disq.append(row)
        else:
            compact_safe.append(row)

    return {
        "session_id": session.id,
        "safety_blocked": False,
        "safety_gate": bundle["safety_gate"],
        "reproducibility_status": bundle["reproducibility_status"],
        "scoring_reproducibility": bundle["scoring_reproducibility"],
        "provenance_reproducibility": bundle["provenance_reproducibility"],
        "snapshot_version": bundle["snapshot_version"],
        "reproducibility_note": bundle["reproducibility_note"],
        "weights_differ_from_current": bundle["weights_differ_from_current"],
        "catalog_differs_from_current": bundle["catalog_differs_from_current"],
        "catalog_drift_material_codes": bundle["catalog_drift_material_codes"],
        "total_materials_evaluated": len(bundle["candidates"]),
        "candidates": compact_safe,
        "safety_disqualified_candidates": compact_disq,
    }


def explain_candidate(
    db: Session,
    session: RecommendationSession,
    material_id: int,
) -> dict[str, Any] | None:
    bundle = _evaluate_all_from_session(db, session)
    if bundle["safety_blocked"]:
        return {
            "session_id": session.id,
            "material_id": material_id,
            "safety_blocked": True,
            "safety_gate": bundle["safety_gate"],
            "reproducibility_status": bundle["reproducibility_status"],
            "scoring_reproducibility": bundle["scoring_reproducibility"],
            "provenance_reproducibility": bundle["provenance_reproducibility"],
            "snapshot_version": bundle["snapshot_version"],
            "reproducibility_note": bundle["reproducibility_note"],
        }

    target = next((c for c in bundle["candidates"] if c["material_id"] == material_id), None)
    if target is None:
        return None

    leader = bundle["candidates"][0]
    deltas_vs_top = {
        "compatibility_score_delta": round(target["compatibility_score"] - leader["compatibility_score"], 1),
        "rule_score_delta": round(target["rule_score"] - leader["rule_score"], 1),
        "sustainability_score_delta": round(target["sustainability_score"] - leader["sustainability_score"], 1),
        "cost_score_delta": round(target["cost_score"] - leader["cost_score"], 1),
        "ml_signal_delta": (
            round(target["ml_signal_score"] - leader["ml_signal_score"], 1)
            if target["ml_signal_score"] is not None and leader["ml_signal_score"] is not None
            else None
        ),
    }

    barrier_gaps = [
        {
            "parameter": "Oxygen Transmission Rate (OTR)",
            "target_requirement": target["target_requirements"]["otr"],
            "material_value": target["actual_properties"]["otr"],
            "barrier_level": target["actual_properties"]["oxygen_barrier_level"],
        },
        {
            "parameter": "Water Vapor Transmission Rate (WVTR)",
            "target_requirement": target["target_requirements"]["wvtr"],
            "material_value": target["actual_properties"]["wvtr"],
            "barrier_level": target["actual_properties"]["moisture_barrier_level"],
        },
        {
            "parameter": "Mechanical / Tensile Strength",
            "target_requirement": target["target_requirements"]["mechanical"],
            "material_value": target["actual_properties"]["tensile_strength"],
            "barrier_level": "low_temp_ok" if target["actual_properties"]["low_temp_suitable"] else "not_for_deep_freeze",
        },
        {
            "parameter": "Sealability",
            "target_requirement": target["target_requirements"]["sealability"],
            "material_value": target["actual_properties"]["sealability"],
            "barrier_level": "sealability_profile",
        },
        {
            "parameter": "Light / UV Barrier",
            "target_requirement": "High/opaque if light-sensitive or UV-exposed; otherwise standard",
            "material_value": target["actual_properties"]["light_barrier_level"].replace("_", " ").title(),
            "barrier_level": target["actual_properties"]["light_barrier_level"],
        },
    ]

    material_out = {k: v for k, v in target.items() if k != "current_catalog_info"}

    return {
        "session_id": session.id,
        "safety_blocked": False,
        "safety_gate": bundle["safety_gate"],
        "reproducibility_status": bundle["reproducibility_status"],
        "scoring_reproducibility": bundle["scoring_reproducibility"],
        "provenance_reproducibility": bundle["provenance_reproducibility"],
        "snapshot_version": bundle["snapshot_version"],
        "reproducibility_note": bundle["reproducibility_note"],
        "weights_differ_from_current": bundle["weights_differ_from_current"],
        "catalog_differs_from_current": bundle["catalog_differs_from_current"],
        "rule_weights_used": bundle["rule_weights_used"],
        "ml_metadata_used": bundle["ml_metadata_used"],
        "top_material": {
            "material_id": leader["material_id"],
            "material_code": leader["material_code"],
            "material_name": leader["material_name"],
            "compatibility_score": leader["compatibility_score"],
            "rule_score": leader["rule_score"],
        },
        "material": material_out,
        "current_catalog_info": target["current_catalog_info"],
        "deltas_vs_top": deltas_vs_top,
        "barrier_gaps": barrier_gaps,
        "math_consistency_check": {
            "base_rule_score": target["base_rule_score"],
            "sum_of_rule_deltas": round(sum(e["delta"] for e in target["rule_trace"]), 2),
            "raw_unclamped_rule_score": target["raw_unclamped_rule_score"],
            "final_clamped_rule_score": target["rule_score"],
            "clamped_delta": target["rule_clamped_delta"],
        },
    }
