"""Cost Comparison Service.

IMPORTANT: Uses clearly labeled ILLUSTRATIVE COST ASSUMPTIONS stored in the
`packaging_costs` table unless an administrator updates them with actual supplier quotes.
"""

from app.models.material import PackagingMaterial


def evaluate_cost(
    material: PackagingMaterial,
    max_budget_usd: float | None = None,
    unit_weight_override_g: float | None = None,
    compatibility_score: float | None = None,
) -> dict:
    cost_rec = material.costs[0] if material.costs else None
    cost_per_kg = float(cost_rec.cost_per_kg_usd) if cost_rec else 3.0
    assumed_weight_g = (
        float(unit_weight_override_g)
        if unit_weight_override_g is not None and unit_weight_override_g > 0
        else (float(cost_rec.assumed_unit_weight_g) if cost_rec else 12.0)
    )
    cost_basis = cost_rec.cost_basis if cost_rec else "illustrative_assumption"
    notes = (
        cost_rec.notes
        if cost_rec and cost_rec.notes
        else "Illustrative cost assumption for relative comparison — not a live supplier quote."
    )

    unit_cost = round((cost_per_kg * assumed_weight_g) / 1000.0, 4)
    cost_per_1000 = round(unit_cost * 1000.0, 2)

    within_budget = True
    if max_budget_usd is not None and max_budget_usd > 0:
        within_budget = unit_cost <= max_budget_usd

    # Cost score (0–100): lower unit cost scores higher, penalized if above user budget
    if unit_cost <= 0.025:
        cost_score = 96.0
    elif unit_cost <= 0.045:
        cost_score = 84.0
    elif unit_cost <= 0.075:
        cost_score = 70.0
    elif unit_cost <= 0.14:
        cost_score = 54.0
    elif unit_cost <= 0.25:
        cost_score = 38.0
    else:
        cost_score = 22.0

    if not within_budget:
        cost_score = max(5.0, cost_score - 30.0)

    perf_to_cost = None
    if compatibility_score is not None:
        perf_to_cost = round(compatibility_score / max(unit_cost * 100.0, 0.5), 2)

    return {
        "material_id": material.id,
        "material_code": material.code,
        "material_name": material.name,
        "currency": "USD",
        "cost_per_kg_usd": round(cost_per_kg, 2),
        "assumed_unit_weight_g": round(assumed_weight_g, 1),
        "estimated_unit_cost_usd": unit_cost,
        "cost_per_1000_units_usd": cost_per_1000,
        "relative_cost_tier": material.relative_cost_tier,
        "cost_score": round(cost_score, 1),
        "within_budget": within_budget,
        "performance_to_cost_ratio": perf_to_cost,
        "cost_basis": cost_basis,
        "cost_basis_label": (
            "Illustrative Assumption (Not Live Market Price)"
            if cost_basis == "illustrative_assumption"
            else cost_basis.replace("_", " ").title()
        ),
        "notes": notes,
    }
