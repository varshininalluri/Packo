from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload
from app.database.session import get_db
from app.models.material import PackagingMaterial
from app.schemas.analysis import SustainabilityRequest
from app.services.sustainability_service import evaluate_sustainability

router = APIRouter(prefix="/api/sustainability", tags=["Sustainability Analysis"])


@router.post("/analyze")
def analyze_sustainability(payload: SustainabilityRequest, db: Session = Depends(get_db)):
    q = db.query(PackagingMaterial).options(joinedload(PackagingMaterial.structures))
    if payload.material_ids:
        q = q.filter(PackagingMaterial.id.in_(payload.material_ids))
    materials = q.all()
    results = [evaluate_sustainability(m) for m in materials]
    results.sort(key=lambda x: x["overall_score"], reverse=True)
    return {
        "formula": "0.35×Recyclability + 0.20×Biodegradability + 0.15×Renewable + 0.15×WeightEff + 0.15×Reusability",
        "caveat": "Biodegradability does not guarantee food-contact safety, home compostability, or equivalent barrier protection.",
        "results": results,
    }
