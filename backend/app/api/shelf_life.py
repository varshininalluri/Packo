from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from app.database.session import get_db
from app.models.food import FoodCommodity
from app.models.material import PackagingMaterial
from app.schemas.analysis import ShelfLifeRequest
from app.services.food_matcher import match_food_commodity
from app.services.shelf_life_service import estimate_shelf_life

router = APIRouter(prefix="/api/shelf-life", tags=["Shelf-Life Prediction"])


@router.post("/predict")
def predict_shelf_life(payload: ShelfLifeRequest, db: Session = Depends(get_db)):
    material = None
    if payload.material_id is not None:
        material = (
            db.query(PackagingMaterial)
            .filter(PackagingMaterial.id == payload.material_id)
            .first()
        )
        if not material:
            raise HTTPException(status_code=404, detail="Selected packaging material not found.")

    commodities = db.query(FoodCommodity).options(joinedload(FoodCommodity.properties)).all()
    matched = match_food_commodity(payload.food_name, commodities)

    return estimate_shelf_life(payload.model_dump(), material=material, matched_commodity=matched)
