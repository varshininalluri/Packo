"""Phase 5 — Feature 2: Ephemeral One-Input Sensitivity / What-If Analysis Service.

Mandatory guarantees:
1. Ephemeral by default — NEVER mutates `RecommendationSession`, `summary_json`,
   `recommendation_results`, `scoring_snapshot`, or any DB row.
2. Strict allow-list & strict type/domain validation (no silent clamping, rejects
   booleans as numbers, rejects unknown fields/multiple variables, max 5 values).
3. Reuses the exact existing Phase 2 safety gate and `run_hybrid_recommendation`
   pipeline with deep-copied input payloads — zero duplicated scoring logic.
4. For v2 historical sessions, replays the saved `materials_snapshot`, rule
   weights, and active rule codes rather than silently mixing in current catalog
   values; honestly discloses v1 partial or pre-snapshot legacy baselines.
"""

import copy
import math
from typing import Any
from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload
from app.models.food import FoodCommodity
from app.models.material import MaterialProperty, PackagingMaterial
from app.models.recommendation import PackagingCompatibilityRule, RecommendationSession
from app.recommendation.hybrid_engine import run_hybrid_recommendation
from app.services.material_snapshot import hydrate_material_snapshot


# Strict allow-list matching real FoodAnalysisRequest fields used by the engine.
# Deliberately excludes non-scoring text fields (product_description, variety,
# thermal_process_authority, etc.) and unimplemented concepts (e.g., storage atmosphere).
WHAT_IF_VARIABLES: dict[str, dict[str, Any]] = {
    # Storage & Environment
    "storage_temp_c": {
        "key": "storage_temp_c",
        "label": "Storage Temperature",
        "group": "Storage & Environment",
        "data_type": "float",
        "unit": "°C",
        "nullable": False,
        "min_value": -40.0,
        "max_value": 60.0,
        "exclusive_min": False,
        "allowed_values": None,
        "description": "Affects Q10 shelf-life scaling, frozen/low-temp rules (R05), and ML signal.",
        "affects_ml_signal": True,
    },
    "relative_humidity_pct": {
        "key": "relative_humidity_pct",
        "label": "Relative Humidity",
        "group": "Storage & Environment",
        "data_type": "float",
        "unit": "% RH",
        "nullable": False,
        "min_value": 0.0,
        "max_value": 100.0,
        "exclusive_min": False,
        "allowed_values": None,
        "description": "Affects shelf-life assumptions and auxiliary ML demo signal.",
        "affects_ml_signal": True,
    },
    "desired_shelf_life_days": {
        "key": "desired_shelf_life_days",
        "label": "Desired Shelf Life",
        "group": "Storage & Environment",
        "data_type": "int",
        "unit": "days",
        "nullable": False,
        "min_value": 1.0,
        "max_value": 3650.0,
        "exclusive_min": False,
        "allowed_values": None,
        "description": "Affects extended shelf-life rules (R08), fluid milk rule, target feasibility, and ML signal.",
        "affects_ml_signal": True,
    },
    "storage_type": {
        "key": "storage_type",
        "label": "Storage Type",
        "group": "Storage & Environment",
        "data_type": "enum",
        "unit": None,
        "nullable": False,
        "min_value": None,
        "max_value": None,
        "exclusive_min": False,
        "allowed_values": ["ambient", "chilled", "frozen"],
        "description": "Re-evaluates the Phase 2 food-safety gate, R05/R08 rules, and shelf-life baseline.",
        "affects_ml_signal": True,
    },
    "exposure_to_sunlight": {
        "key": "exposure_to_sunlight",
        "label": "Exposure to Sunlight",
        "group": "Storage & Environment",
        "data_type": "bool",
        "unit": None,
        "nullable": False,
        "min_value": None,
        "max_value": None,
        "exclusive_min": False,
        "allowed_values": None,
        "description": "Triggers light/UV barrier rule (R06) when true.",
        "affects_ml_signal": False,
    },
    # Food Properties
    "ph_value": {
        "key": "ph_value",
        "label": "Food pH",
        "group": "Food Properties",
        "data_type": "float",
        "unit": "pH",
        "nullable": False,
        "min_value": 0.0,
        "max_value": 14.0,
        "exclusive_min": False,
        "allowed_values": None,
        "description": "Re-evaluates Phase 2 low-acid safety gate (pH ≥ 4.6), acidic hot-fill rule (R07), and ML signal.",
        "affects_ml_signal": True,
    },
    "water_activity": {
        "key": "water_activity",
        "label": "Water Activity (aw)",
        "group": "Food Properties",
        "data_type": "float",
        "unit": "aw",
        "nullable": True,
        "min_value": 0.0,
        "max_value": 1.0,
        "exclusive_min": False,
        "allowed_values": None,
        "description": "Re-evaluates Phase 2 safety gate (aw ≥ 0.85 or unknown/null conservative policy), R01, and ML signal.",
        "affects_ml_signal": True,
    },
    "moisture_content_pct": {
        "key": "moisture_content_pct",
        "label": "Moisture Content",
        "group": "Food Properties",
        "data_type": "float",
        "unit": "%",
        "nullable": False,
        "min_value": 0.0,
        "max_value": 100.0,
        "exclusive_min": False,
        "allowed_values": None,
        "description": "Affects moisture barrier rule (R01), dried-food unknown-aw safety check, shelf life, and ML signal.",
        "affects_ml_signal": True,
    },
    "fat_content_pct": {
        "key": "fat_content_pct",
        "label": "Oil / Fat Content",
        "group": "Food Properties",
        "data_type": "float",
        "unit": "%",
        "nullable": False,
        "min_value": 0.0,
        "max_value": 100.0,
        "exclusive_min": False,
        "allowed_values": None,
        "description": "Affects lipid oxidation & grease rules (R02, R08), shelf life, and ML signal.",
        "affects_ml_signal": True,
    },
    "respiration_rate_ml_o2_kg_h": {
        "key": "respiration_rate_ml_o2_kg_h",
        "label": "Respiration Rate (O₂)",
        "group": "Food Properties",
        "data_type": "float",
        "unit": "mL O₂/kg·h",
        "nullable": True,
        "min_value": 0.0,
        "max_value": 500.0,
        "exclusive_min": False,
        "allowed_values": None,
        "description": "Relevant for fresh fruits & vegetables; adjusts R04 micro-perforation rule, MAP, and ML signal.",
        "affects_ml_signal": True,
    },
    "microbial_risk": {
        "key": "microbial_risk",
        "label": "Initial Microbial Risk",
        "group": "Food Properties",
        "data_type": "enum",
        "unit": None,
        "nullable": False,
        "min_value": None,
        "max_value": None,
        "exclusive_min": False,
        "allowed_values": ["low", "medium", "high"],
        "description": "Affects R09 hygiene/containment disqualifiers and shelf-life warnings.",
        "affects_ml_signal": False,
    },
    "oxygen_sensitivity": {
        "key": "oxygen_sensitivity",
        "label": "Oxygen Sensitivity",
        "group": "Food Properties",
        "data_type": "enum",
        "unit": None,
        "nullable": False,
        "min_value": None,
        "max_value": None,
        "exclusive_min": False,
        "allowed_values": ["low", "medium", "high"],
        "description": "Affects oxygen barrier rule (R03, R08) and shelf-life multiplier.",
        "affects_ml_signal": False,
    },
    "light_sensitivity": {
        "key": "light_sensitivity",
        "label": "Light Sensitivity",
        "group": "Food Properties",
        "data_type": "enum",
        "unit": None,
        "nullable": False,
        "min_value": None,
        "max_value": None,
        "exclusive_min": False,
        "allowed_values": ["low", "medium", "high"],
        "description": "Affects UV/light barrier rule (R06) and photo-oxidation shelf-life term.",
        "affects_ml_signal": False,
    },
    "moisture_sensitivity": {
        "key": "moisture_sensitivity",
        "label": "Moisture Sensitivity",
        "group": "Food Properties",
        "data_type": "enum",
        "unit": None,
        "nullable": False,
        "min_value": None,
        "max_value": None,
        "exclusive_min": False,
        "allowed_values": ["low", "medium", "high"],
        "description": "Affects WVTR barrier rule (R01) and moisture shelf-life term.",
        "affects_ml_signal": False,
    },
    "oxidation_sensitivity": {
        "key": "oxidation_sensitivity",
        "label": "Oxidation Sensitivity",
        "group": "Food Properties",
        "data_type": "enum",
        "unit": None,
        "nullable": False,
        "min_value": None,
        "max_value": None,
        "exclusive_min": False,
        "allowed_values": ["low", "medium", "high"],
        "description": "Affects lipid oxidation rule (R02) and oxidation shelf-life term.",
        "affects_ml_signal": False,
    },
    # Transportation & Preferences
    "mechanical_handling_intensity": {
        "key": "mechanical_handling_intensity",
        "label": "Mechanical Handling Intensity",
        "group": "Transportation & Preferences",
        "data_type": "enum",
        "unit": None,
        "nullable": False,
        "min_value": None,
        "max_value": None,
        "exclusive_min": False,
        "allowed_values": ["low", "medium", "high"],
        "description": "Affects puncture/drop durability rule (R10).",
        "affects_ml_signal": False,
    },
    "sustainability_preference": {
        "key": "sustainability_preference",
        "label": "Sustainability Priority",
        "group": "Transportation & Preferences",
        "data_type": "enum",
        "unit": None,
        "nullable": False,
        "min_value": None,
        "max_value": None,
        "exclusive_min": False,
        "allowed_values": ["balanced", "high", "performance_first"],
        "description": "Adjusts hybrid weights between rule fit, sustainability, cost, and ML signal.",
        "affects_ml_signal": False,
    },
    "recyclability_requirement": {
        "key": "recyclability_requirement",
        "label": "Require Recyclable Packaging",
        "group": "Transportation & Preferences",
        "data_type": "bool",
        "unit": None,
        "nullable": False,
        "min_value": None,
        "max_value": None,
        "exclusive_min": False,
        "allowed_values": None,
        "description": "Applies −10 point penalty to materials with recyclability score below 60.",
        "affects_ml_signal": False,
    },
    "biodegradable_preference": {
        "key": "biodegradable_preference",
        "label": "Biodegradable Preference",
        "group": "Transportation & Preferences",
        "data_type": "bool",
        "unit": None,
        "nullable": False,
        "min_value": None,
        "max_value": None,
        "exclusive_min": False,
        "allowed_values": None,
        "description": "Adds +5 point rule bonus to biodegradable materials (with barrier caveats).",
        "affects_ml_signal": False,
    },
    "max_packaging_cost_usd": {
        "key": "max_packaging_cost_usd",
        "label": "Max Packaging Cost per Unit",
        "group": "Transportation & Preferences",
        "data_type": "float",
        "unit": "USD/unit",
        "nullable": True,
        "min_value": 0.0,
        "max_value": 50.0,
        "exclusive_min": True,
        "allowed_values": None,
        "description": "Applies −30 cost-score penalty to materials above budget (or null to remove budget cap).",
        "affects_ml_signal": False,
    },
    "packaging_weight_g": {
        "key": "packaging_weight_g",
        "label": "Packaging Unit Weight Override",
        "group": "Transportation & Preferences",
        "data_type": "float",
        "unit": "g/unit",
        "nullable": True,
        "min_value": 0.0,
        "max_value": 2000.0,
        "exclusive_min": True,
        "allowed_values": None,
        "description": "Overrides unit weight for illustrative cost calculations (or null for catalog defaults).",
        "affects_ml_signal": False,
    },
}


def list_what_if_variables() -> list[dict[str, Any]]:
    return list(WHAT_IF_VARIABLES.values())


def _validate_single_value(spec: dict[str, Any], raw: Any) -> Any:
    key = spec["key"]
    dtype = spec["data_type"]

    if raw is None:
        if spec["nullable"]:
            return None
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Variable '{key}' does not allow null values.",
        )

    if dtype == "bool":
        if not isinstance(raw, bool):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Variable '{key}' requires a boolean value (true or false).",
            )
        return raw

    if dtype == "enum":
        if not isinstance(raw, str) or raw not in (spec["allowed_values"] or []):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Variable '{key}' must be one of: {', '.join(spec['allowed_values'] or [])}.",
            )
        return raw

    if dtype == "int":
        # Reject booleans (since bool is a subclass of int in Python), strings, and non-integer floats
        if isinstance(raw, bool) or not isinstance(raw, int):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Variable '{key}' requires an integer value.",
            )
        lo, hi = spec["min_value"], spec["max_value"]
        if (lo is not None and raw < lo) or (hi is not None and raw > hi):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Variable '{key}' value {raw} is outside allowed range [{int(lo)}, {int(hi)}].",
            )
        return raw

    if dtype == "float":
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Variable '{key}' requires a numeric value.",
            )
        val = float(raw)
        if not math.isfinite(val):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Variable '{key}' must be a finite number.",
            )
        lo, hi = spec["min_value"], spec["max_value"]
        excl = bool(spec.get("exclusive_min", False))
        if lo is not None and ((excl and val <= lo) or (not excl and val < lo)):
            op = ">" if excl else ">="
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Variable '{key}' value {val} must be {op} {lo}.",
            )
        if hi is not None and val > hi:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Variable '{key}' value {val} must be <= {hi}.",
            )
        return val

    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail=f"Unsupported variable type for '{key}'.",
    )


def _extract_session_context(db: Session, session: RecommendationSession) -> dict[str, Any]:
    summary = session.summary_json or {}
    snapshot = summary.get("scoring_snapshot")
    snap_version = int(snapshot.get("snapshot_version")) if snapshot and snapshot.get("snapshot_version") else None
    has_materials_snapshot = bool(
        snapshot and snap_version is not None and snap_version >= 2 and isinstance(snapshot.get("materials_snapshot"), list)
    )

    if has_materials_snapshot:
        materials = [hydrate_material_snapshot(d) for d in snapshot["materials_snapshot"]]
        active_rule_codes = set(snapshot.get("active_rule_codes", []))
        rule_weights = {k: float(v) for k, v in snapshot.get("rule_weights", {}).items()}
        ml_signals = dict(snapshot.get("ml_signals_snapshot", {}))
        ml_meta = dict(snapshot.get("ml_metadata", {}))
        repro_status = "exact_historical_snapshot"
        repro_note = (
            "Baseline and scenarios use the immutable v2 session snapshot "
            "(saved material catalog, properties, costs, sustainability, rule weights, and active rules)."
        )
    elif snapshot and snap_version is not None and snap_version >= 1:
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
        active_rule_codes = set(snapshot.get("active_rule_codes", []))
        rule_weights = {k: float(v) for k, v in snapshot.get("rule_weights", {}).items()}
        ml_signals = dict(snapshot.get("ml_signals_snapshot", {}))
        ml_meta = dict(snapshot.get("ml_metadata", {}))
        repro_status = "partial_historical_snapshot"
        repro_note = (
            "Partial historical snapshot (v1): saved rule weights and ML baseline signals are reused, "
            "but material catalog properties, costs, and sustainability reflect the CURRENT catalog."
        )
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
        rules = db.query(PackagingCompatibilityRule).filter_by(is_active=True).all()
        active_rule_codes = {r.rule_code for r in rules}
        rule_weights = {r.rule_code: float(r.weight) for r in rules}
        ml_signals = None
        ml_meta = None
        repro_status = "legacy_session_current_settings"
        repro_note = (
            "Legacy session without saved snapshots (or originally safety-blocked): "
            "scenarios evaluate using current active DB rules, current catalog, and current ML model signals."
        )

    return {
        "materials": materials,
        "active_rule_codes": active_rule_codes,
        "rule_weights": rule_weights,
        "ml_signals": ml_signals,
        "ml_metadata": ml_meta,
        "reproducibility_status": repro_status,
        "snapshot_version": snap_version,
        "reproducibility_note": repro_note,
    }


# Engineering heuristic temperature bands used ONLY for storage_type vs storage_temp_c
# scenario consistency checks. These are NOT universal regulatory or food-storage standards.
STORAGE_CONSISTENCY_BANDS: dict[str, dict[str, Any]] = {
    "frozen": {
        "min_c": None,
        "max_c": -10.0,
        "label": "≤ −10°C (typical commercial deep-freeze ≈ −18°C)",
    },
    "chilled": {
        "min_c": 0.0,
        "max_c": 8.0,
        "label": "0–8°C (high-risk meats/fish often require ≤ 3–4°C)",
    },
    "ambient": {
        "min_c": 15.0,
        "max_c": 30.0,
        "label": "15–30°C (typical conditioned room-temperature range)",
    },
}

CONSISTENCY_ASSUMPTION_NOTE = (
    "Engineering heuristic for single-variable sensitivity checking (NOT a universal regulatory "
    "or food-storage standard). One-input What-If never modifies the second variable automatically."
)


def assess_storage_consistency(food_input: dict[str, Any]) -> dict[str, Any]:
    """Assess whether storage_type and storage_temp_c form a consistent combination.

    Completely independent from the Phase 2 food-safety gate.
    Returns status in {'consistent', 'inconsistent', 'not_assessed'}.
    """
    st = food_input.get("storage_type")
    raw_temp = food_input.get("storage_temp_c")

    if st not in STORAGE_CONSISTENCY_BANDS or raw_temp is None or isinstance(raw_temp, bool):
        return {
            "status": "not_assessed",
            "storage_type": st,
            "storage_temp_c": None,
            "expected_temp_range_c": None,
            "reason": "storage_type or storage_temp_c missing/unrecognized; consistency could not be assessed.",
            "engineering_assumption_note": CONSISTENCY_ASSUMPTION_NOTE,
        }

    try:
        temp_c = float(raw_temp)
    except (TypeError, ValueError):
        return {
            "status": "not_assessed",
            "storage_type": st,
            "storage_temp_c": None,
            "expected_temp_range_c": None,
            "reason": "storage_temp_c is not numeric; consistency could not be assessed.",
            "engineering_assumption_note": CONSISTENCY_ASSUMPTION_NOTE,
        }

    if not math.isfinite(temp_c):
        return {
            "status": "not_assessed",
            "storage_type": st,
            "storage_temp_c": None,
            "expected_temp_range_c": None,
            "reason": "storage_temp_c is not finite; consistency could not be assessed.",
            "engineering_assumption_note": CONSISTENCY_ASSUMPTION_NOTE,
        }

    band = STORAGE_CONSISTENCY_BANDS[st]
    lo, hi = band["min_c"], band["max_c"]
    in_range = (lo is None or temp_c >= lo) and (hi is None or temp_c <= hi)

    if in_range:
        return {
            "status": "consistent",
            "storage_type": st,
            "storage_temp_c": temp_c,
            "expected_temp_range_c": band["label"],
            "reason": f"storage_type='{st}' and storage_temp_c={temp_c:g}°C are consistent with the heuristic band ({band['label']}).",
            "engineering_assumption_note": CONSISTENCY_ASSUMPTION_NOTE,
        }

    return {
        "status": "inconsistent",
        "storage_type": st,
        "storage_temp_c": temp_c,
        "expected_temp_range_c": band["label"],
        "reason": (
            f"CONSISTENCY NOTE: storage_type is '{st}' while storage_temp_c remains {temp_c:g}°C "
            f"(outside heuristic band {band['label']}; only one variable changed). "
            "Ranking is diagnostic-only and NOT a valid representation of that storage condition."
        ),
        "engineering_assumption_note": CONSISTENCY_ASSUMPTION_NOTE,
    }


def _ranking_validity(safety_blocked: bool, consistency_status: str) -> str:
    if safety_blocked:
        return "not_applicable_blocked"
    if consistency_status == "inconsistent":
        return "diagnostic_only_inconsistent"
    if consistency_status == "not_assessed":
        return "diagnostic_only_unassessed"
    return "valid"


def _compact_top5(engine_out: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "rank": r["rank"],
            "material_id": r["material_id"],
            "material_code": r["material_code"],
            "material_name": r["material_name"],
            "compatibility_score": r["compatibility_score"],
            "rule_score": r["rule_score"],
            "sustainability_score": r["sustainability_score"],
            "cost_score": r["cost_score"],
            "estimated_cost_per_1000_usd": r["estimated_cost_per_1000_usd"],
            "has_safety_disqualifier": bool(r.get("has_safety_disqualifier", False)),
        }
        for r in engine_out.get("recommendations", [])
    ]


def _compact_shelf_life(sl: dict[str, Any] | None) -> dict[str, Any] | None:
    if not sl or sl.get("safety_blocked"):
        return None
    return {
        "baseline_shelf_life_days": sl.get("baseline_shelf_life_days"),
        "estimated_min_days": sl.get("estimated_min_days"),
        "estimated_max_days": sl.get("estimated_max_days"),
        "estimated_midpoint_days": sl.get("estimated_midpoint_days"),
        "desired_shelf_life_days": sl.get("desired_shelf_life_days"),
        "meets_target": bool(sl.get("meets_target", False)),
        "phase_boundary_warning": sl.get("phase_boundary_warning"),
        "confidence_note": sl.get("confidence_note"),
    }


def run_what_if_analysis(
    db: Session,
    session: RecommendationSession,
    variable: str,
    raw_values: list[Any],
) -> dict[str, Any]:
    if variable not in WHAT_IF_VARIABLES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"Unsupported What-If variable '{variable}'. "
                f"Allowed variables: {', '.join(sorted(WHAT_IF_VARIABLES.keys()))}."
            ),
        )

    if not raw_values or len(raw_values) > 5:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide between 1 and 5 scenario values per What-If request.",
        )

    spec = WHAT_IF_VARIABLES[variable]
    validated_values = [_validate_single_value(spec, v) for v in raw_values]

    # Deep copy original input so the ORM session object can NEVER be mutated
    base_input = copy.deepcopy(dict(session.input_payload or {}))
    original_value = base_input.get(variable)
    ctx = _extract_session_context(db, session)

    # Evaluate baseline strictly using the exact engine & session snapshot context
    baseline_out = run_hybrid_recommendation(
        db,
        copy.deepcopy(base_input),
        materials_override=ctx["materials"],
        active_rule_codes_override=ctx["active_rule_codes"],
        rule_weights_override=ctx["rule_weights"],
        ml_signals_override=ctx["ml_signals"],
        ml_metadata_override=ctx["ml_metadata"],
        include_all_evaluated=True,
        capture_material_snapshot=False,
    )
    base_summary = baseline_out["summary"]
    base_blocked = bool(base_summary.get("safety_blocked"))
    base_gate = base_summary.get("safety_gate") or {}
    base_consistency = assess_storage_consistency(base_input)
    base_ranking_validity = _ranking_validity(base_blocked, base_consistency["status"])
    base_top5 = [] if base_blocked else _compact_top5(baseline_out)
    base_sl = None if base_blocked else _compact_shelf_life(baseline_out.get("shelf_life_prediction"))

    # Build baseline lookup across ALL evaluated materials for accurate rank/safety diffs
    base_all = baseline_out.get("all_evaluated", []) if not base_blocked else []
    base_rank_map = {m["material_code"]: idx + 1 for idx, m in enumerate(base_all)}
    base_item_map = {m["material_code"]: m for m in base_all}
    base_disq_codes = {m["material_code"] for m in base_all if m.get("has_safety_disqualifier")}

    scenarios: list[dict[str, Any]] = []
    for val in validated_values:
        scenario_input = copy.deepcopy(base_input)
        scenario_input[variable] = val

        # Only reuse baseline ML signals when the changed variable does NOT affect ML features
        reuse_ml = (not spec["affects_ml_signal"]) and (ctx["ml_signals"] is not None)
        scen_out = run_hybrid_recommendation(
            db,
            scenario_input,
            materials_override=ctx["materials"],
            active_rule_codes_override=ctx["active_rule_codes"],
            rule_weights_override=ctx["rule_weights"],
            ml_signals_override=ctx["ml_signals"] if reuse_ml else None,
            ml_metadata_override=ctx["ml_metadata"] if reuse_ml else None,
            include_all_evaluated=True,
            capture_material_snapshot=False,
        )
        scen_summary = scen_out["summary"]
        scen_blocked = bool(scen_summary.get("safety_blocked"))
        scen_gate = scen_summary.get("safety_gate") or {}
        scen_consistency = assess_storage_consistency(scenario_input)
        scen_ranking_validity = _ranking_validity(scen_blocked, scen_consistency["status"])

        if scen_blocked:
            blocked_warnings = list(scen_gate.get("warnings") or [])
            if scen_consistency["status"] == "inconsistent":
                blocked_warnings.append(scen_consistency["reason"])
            scenarios.append({
                "variable": variable,
                "original_value": original_value,
                "scenario_value": val,
                "original_safety_status": base_gate.get("status", "blocked" if base_blocked else "clear"),
                "scenario_safety_status": scen_gate.get("status", "blocked"),
                "safety_blocked": True,
                "safety_gate": scen_gate,
                "consistency": scen_consistency,
                "ranking_validity": scen_ranking_validity,
                "diagnostic_only": False,
                "recommendations": [],
                "newly_disqualified_materials": [],
                "newly_eligible_materials": [],
                "shelf_life_comparison": None,
                "warnings": blocked_warnings,
                "limitations": [
                    scen_gate.get("message")
                    or "Scenario blocked by the Phase 2 food-safety gate; no ordinary recommendations returned."
                ],
                "top_material_changed": bool(base_top5),
                "top_material_code": None,
                "baseline_top_material_code": base_top5[0]["material_code"] if base_top5 else None,
            })
            continue

        scen_all = scen_out.get("all_evaluated", [])
        scen_rank_map = {m["material_code"]: idx + 1 for idx, m in enumerate(scen_all)}
        scen_item_map = {m["material_code"]: m for m in scen_all}
        scen_disq_codes = {m["material_code"] for m in scen_all if m.get("has_safety_disqualifier")}

        newly_disq: list[dict[str, Any]] = []
        newly_eligible: list[dict[str, Any]] = []
        if not base_blocked:
            for code in sorted(scen_disq_codes - base_disq_codes):
                m = scen_item_map[code]
                newly_disq.append({
                    "material_code": code,
                    "material_name": m["material_name"],
                    "baseline_rank": base_rank_map.get(code),
                    "baseline_score": base_item_map[code]["compatibility_score"],
                    "scenario_score": m["compatibility_score"],
                    "reasons": [sd["reason"] for sd in (m.get("safety_disqualifiers") or [])]
                    or ([m["disqualified_warning"]] if m.get("disqualified_warning") else []),
                })
            for code in sorted(base_disq_codes - scen_disq_codes):
                m = scen_item_map[code]
                newly_eligible.append({
                    "material_code": code,
                    "material_name": m["material_name"],
                    "baseline_rank": base_rank_map.get(code),
                    "scenario_rank": scen_rank_map.get(code),
                    "baseline_score": base_item_map[code]["compatibility_score"],
                    "scenario_score": m["compatibility_score"],
                })

        scen_top5_compared: list[dict[str, Any]] = []
        for idx, m in enumerate(scen_all[:5], start=1):
            code = m["material_code"]
            b_item = base_item_map.get(code)
            b_rank = base_rank_map.get(code)
            b_score = b_item["compatibility_score"] if b_item else None
            score_delta = round(m["compatibility_score"] - b_score, 1) if b_score is not None else None
            # Positive rank_change means moved UP (e.g., from #4 to #1 => +3)
            rank_change = (b_rank - idx) if b_rank is not None else None
            cost_delta = (
                round(m["estimated_cost_per_1000_usd"] - b_item["estimated_cost_per_1000_usd"], 2)
                if b_item
                else None
            )
            sust_delta = (
                round(m["sustainability_score"] - b_item["sustainability_score"], 1)
                if b_item
                else None
            )

            if base_blocked:
                change_type = "newly_unblocked"
            elif m.get("has_safety_disqualifier") and code not in base_disq_codes:
                change_type = "newly_safety_disqualified"
            elif code in base_disq_codes and not m.get("has_safety_disqualifier"):
                change_type = "became_eligible_again"
            elif score_delta is not None and abs(score_delta) > 0.05:
                change_type = "score_changed"
            elif rank_change is not None and rank_change != 0:
                change_type = "rank_shifted_by_peers"
            else:
                change_type = "unchanged"

            scen_top5_compared.append({
                "rank": idx,
                "baseline_rank": b_rank,
                "rank_change": rank_change,
                "material_id": m["material_id"],
                "material_code": code,
                "material_name": m["material_name"],
                "baseline_compatibility_score": b_score,
                "compatibility_score": m["compatibility_score"],
                "score_delta": score_delta,
                "rule_score": m["rule_score"],
                "baseline_cost_per_1000_usd": b_item["estimated_cost_per_1000_usd"] if b_item else None,
                "estimated_cost_per_1000_usd": m["estimated_cost_per_1000_usd"],
                "cost_delta_per_1000_usd": cost_delta,
                "baseline_sustainability_score": b_item["sustainability_score"] if b_item else None,
                "sustainability_score": m["sustainability_score"],
                "sustainability_delta": sust_delta,
                "has_safety_disqualifier": bool(m.get("has_safety_disqualifier", False)),
                "change_type": change_type,
            })

        scen_sl = _compact_shelf_life(scen_out.get("shelf_life_prediction"))
        sl_comp = None
        if scen_sl is not None:
            delta_mid = (
                round(scen_sl["estimated_midpoint_days"] - base_sl["estimated_midpoint_days"], 1)
                if base_sl and base_sl.get("estimated_midpoint_days") is not None and scen_sl.get("estimated_midpoint_days") is not None
                else None
            )
            sl_comp = {
                "baseline": base_sl,
                "scenario": scen_sl,
                "midpoint_delta_days": delta_mid,
                "disclaimer": (
                    "Q10 rule-of-thumb estimate blended with synthetic demo ML signal — NOT a validated shelf-life study."
                ),
            }

        scen_warnings = list(dict.fromkeys(
            list(scen_gate.get("warnings") or [])
            + ([scen_sl["phase_boundary_warning"]] if scen_sl and scen_sl.get("phase_boundary_warning") else [])
        ))

        if scen_consistency["status"] == "inconsistent":
            scen_warnings.append(scen_consistency["reason"])

        is_diagnostic_only = scen_consistency["status"] in {"inconsistent", "not_assessed"}

        base_top_code = base_top5[0]["material_code"] if base_top5 else None
        scen_top_code = scen_top5_compared[0]["material_code"] if scen_top5_compared else None

        scenarios.append({
            "variable": variable,
            "original_value": original_value,
            "scenario_value": val,
            "original_safety_status": base_gate.get("status", "blocked" if base_blocked else "clear"),
            "scenario_safety_status": scen_gate.get("status", "clear"),
            "safety_blocked": False,
            "safety_gate": scen_gate,
            "consistency": scen_consistency,
            "ranking_validity": scen_ranking_validity,
            "diagnostic_only": is_diagnostic_only,
            "recommendations": scen_top5_compared,
            "newly_disqualified_materials": newly_disq,
            "newly_eligible_materials": newly_eligible,
            "shelf_life_comparison": sl_comp,
            "warnings": scen_warnings,
            "limitations": list(dict.fromkeys(
                (scen_out["recommendations"][0]["limitations"] if scen_out.get("recommendations") else [])
            )),
            "top_material_changed": base_top_code != scen_top_code,
            "top_material_code": scen_top_code,
            "baseline_top_material_code": base_top_code,
        })

    return {
        "session_id": session.id,
        "ephemeral": True,
        "ephemeral_notice": "Temporary What-If scenario only — the original saved analysis was NOT modified.",
        "reproducibility_status": ctx["reproducibility_status"],
        "snapshot_version": ctx["snapshot_version"],
        "reproducibility_note": ctx["reproducibility_note"],
        "variable": spec,
        "original_value": original_value,
        "baseline": {
            "safety_blocked": base_blocked,
            "safety_status": base_gate.get("status", "blocked" if base_blocked else "clear"),
            "safety_gate": base_gate,
            "consistency": base_consistency,
            "ranking_validity": base_ranking_validity,
            "diagnostic_only": (not base_blocked) and base_consistency["status"] in {"inconsistent", "not_assessed"},
            "recommendations": base_top5,
            "shelf_life": base_sl,
        },
        "scenarios": scenarios,
        "consistency_bands": STORAGE_CONSISTENCY_BANDS,
        "score_disclaimer": (
            "Compatibility scores (0–100) are weighted engineering alignment indices — NOT probabilities of safety, "
            "spoilage, or packaging failure. What-If comparisons are calculated estimates requiring experimental validation."
        ),
    }
