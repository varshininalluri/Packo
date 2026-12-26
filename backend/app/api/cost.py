from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload
from app.database.session import get_db
from app.models.material import PackagingMaterial
from app.schemas.analysis import CostCompareRequest
from app.services.cost_service import evaluate_cost

router = APIRouter(prefix="/api/cost", tags=["Cost Optimization"])


@router.post("/compare")
def compare_costs(payload: CostCompareRequest, db: Session = Depends(get_db)):
    q = db.query(PackagingMaterial).options(joinedload(PackagingMaterial.costs))
    if payload.material_ids:
        q = q.filter(PackagingMaterial.id.in_(payload.material_ids))
    materials = q.all()
    results = [
        evaluate_cost(
            m,
            max_budget_usd=payload.max_budget_usd,
            unit_weight_override_g=payload.unit_weight_override_g,
        )
        for m in materials
    ]
    results.sort(key=lambda x: x["estimated_unit_cost_usd"])
    return {
        "currency": "USD",
        "disclaimer": "Default values are ILLUSTRATIVE ASSUMPTIONS for relative comparison only unless updated by an administrator with supplier quotes.",
        "max_budget_usd": payload.max_budget_usd,
        "results": results,
    }
