from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload
from app.api.deps import get_current_user, require_admin
from app.database.session import get_db
from app.models.food import FoodCategory, FoodCommodity, FoodProperty, SavedProduct
from app.models.user import User
from app.schemas.food import (
    FoodCategoryResponse,
    FoodCommodityCreate,
    FoodCommodityResponse,
    FoodCommodityUpdate,
    FoodPropertySchema,
    SavedProductCreate,
    SavedProductResponse,
)

router = APIRouter(prefix="/api/foods", tags=["Food Commodities"])


def _serialize_commodity(c: FoodCommodity) -> FoodCommodityResponse:
    prop = FoodPropertySchema.model_validate(c.properties) if c.properties else None
    return FoodCommodityResponse(
        id=c.id,
        name=c.name,
        variety=c.variety,
        category_id=c.category_id,
        category_name=c.category.name if c.category else "",
        processing_condition=c.processing_condition,
        description=c.description,
        default_storage_type=c.default_storage_type,
        default_storage_temp_c=c.default_storage_temp_c,
        default_relative_humidity_pct=c.default_relative_humidity_pct,
        typical_shelf_life_days=c.typical_shelf_life_days,
        map_gas_o2_min_pct=c.map_gas_o2_min_pct,
        map_gas_o2_max_pct=c.map_gas_o2_max_pct,
        map_gas_co2_min_pct=c.map_gas_co2_min_pct,
        map_gas_co2_max_pct=c.map_gas_co2_max_pct,
        map_notes=c.map_notes,
        data_source_status=c.data_source_status,
        reference_note=c.reference_note,
        properties=prop,
    )


@router.get("/categories", response_model=list[FoodCategoryResponse])
def list_categories(db: Session = Depends(get_db)):
    return db.query(FoodCategory).order_by(FoodCategory.name).all()


@router.get("/saved/list", response_model=list[SavedProductResponse])
def list_saved_products(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(SavedProduct)
        .filter(SavedProduct.user_id == current_user.id)
        .order_by(SavedProduct.created_at.desc())
        .all()
    )


@router.post("/saved", response_model=SavedProductResponse, status_code=status.HTTP_201_CREATED)
def create_saved_product(
    payload: SavedProductCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sp = SavedProduct(
        user_id=current_user.id,
        name=payload.name.strip(),
        category_name=payload.category_name.strip(),
        payload_json=payload.payload_json,
        notes=payload.notes,
    )
    db.add(sp)
    db.commit()
    db.refresh(sp)
    return sp


@router.delete("/saved/{saved_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_saved_product(
    saved_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sp = (
        db.query(SavedProduct)
        .filter(SavedProduct.id == saved_id, SavedProduct.user_id == current_user.id)
        .first()
    )
    if not sp:
        raise HTTPException(status_code=404, detail="Saved product not found.")
    db.delete(sp)
    db.commit()


@router.get("", response_model=list[FoodCommodityResponse])
def list_foods(
    search: str | None = Query(default=None),
    category_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(FoodCommodity).options(
        joinedload(FoodCommodity.category), joinedload(FoodCommodity.properties)
    )
    if category_id:
        q = q.filter(FoodCommodity.category_id == category_id)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(FoodCommodity.name.ilike(like))
    items = q.order_by(FoodCommodity.name).all()
    return [_serialize_commodity(c) for c in items]


@router.get("/{food_id}", response_model=FoodCommodityResponse)
def get_food(food_id: int, db: Session = Depends(get_db)):
    c = (
        db.query(FoodCommodity)
        .options(joinedload(FoodCommodity.category), joinedload(FoodCommodity.properties))
        .filter(FoodCommodity.id == food_id)
        .first()
    )
    if not c:
        raise HTTPException(status_code=404, detail="Food commodity not found.")
    return _serialize_commodity(c)


@router.post("", response_model=FoodCommodityResponse, status_code=status.HTTP_201_CREATED)
def create_food(
    payload: FoodCommodityCreate,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    cat = db.query(FoodCategory).filter(FoodCategory.id == payload.category_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Food category not found.")
    data = payload.model_dump(exclude={"properties"})
    commodity = FoodCommodity(**data)
    db.add(commodity)
    db.flush()
    prop = FoodProperty(commodity_id=commodity.id, **payload.properties.model_dump())
    db.add(prop)
    db.commit()
    commodity = (
        db.query(FoodCommodity)
        .options(joinedload(FoodCommodity.category), joinedload(FoodCommodity.properties))
        .filter(FoodCommodity.id == commodity.id)
        .first()
    )
    return _serialize_commodity(commodity)


@router.put("/{food_id}", response_model=FoodCommodityResponse)
def update_food(
    food_id: int,
    payload: FoodCommodityUpdate,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    c = (
        db.query(FoodCommodity)
        .options(joinedload(FoodCommodity.properties), joinedload(FoodCommodity.category))
        .filter(FoodCommodity.id == food_id)
        .first()
    )
    if not c:
        raise HTTPException(status_code=404, detail="Food commodity not found.")
    for k, v in payload.model_dump(exclude_unset=True, exclude={"properties"}).items():
        setattr(c, k, v)
    if payload.properties is not None and c.properties is not None:
        for k, v in payload.properties.model_dump().items():
            setattr(c.properties, k, v)
    db.commit()
    c = (
        db.query(FoodCommodity)
        .options(joinedload(FoodCommodity.category), joinedload(FoodCommodity.properties))
        .filter(FoodCommodity.id == food_id)
        .first()
    )
    return _serialize_commodity(c)


@router.delete("/{food_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_food(
    food_id: int,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    c = db.query(FoodCommodity).filter(FoodCommodity.id == food_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Food commodity not found.")
    db.delete(c)
    db.commit()
