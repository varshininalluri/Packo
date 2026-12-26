from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload
from app.api.deps import require_admin
from app.database.session import get_db
from app.models.material import (
    MaterialProperty,
    PackagingCost,
    PackagingMaterial,
    ScientificReference,
)
from app.models.user import User
from app.rules.food_science_rules import _get_prop_range_str
from app.schemas.material import (
    MaterialPropertyResponse,
    PackagingCostResponse,
    PackagingMaterialCreate,
    PackagingMaterialDetail,
    PackagingMaterialSummary,
    PackagingMaterialUpdate,
    PackagingStructureResponse,
    ScientificReferenceResponse,
    TestConditionResponse,
)

router = APIRouter(prefix="/api/materials", tags=["Packaging Materials"])


def _to_summary(m: PackagingMaterial) -> PackagingMaterialSummary:
    cost = m.costs[0].estimated_unit_cost_usd if m.costs else None
    return PackagingMaterialSummary(
        id=m.id,
        code=m.code,
        name=m.name,
        category=m.category,
        composition=m.composition,
        is_multilayer=m.is_multilayer,
        moisture_barrier_level=m.moisture_barrier_level,
        oxygen_barrier_level=m.oxygen_barrier_level,
        light_barrier_level=m.light_barrier_level,
        recyclability_status=m.recyclability_status,
        recyclability_score=m.recyclability_score,
        biodegradable=m.biodegradable,
        renewable_content_pct=m.renewable_content_pct,
        relative_cost_tier=m.relative_cost_tier,
        breathable_or_perforated=m.breathable_or_perforated,
        map_suitable=m.map_suitable,
        vacuum_suitable=m.vacuum_suitable,
        data_source_status=m.data_source_status,
        otr_summary=_get_prop_range_str(m, "otr"),
        wvtr_summary=_get_prop_range_str(m, "wvtr"),
        estimated_unit_cost_usd=cost,
    )


def _to_detail(m: PackagingMaterial) -> PackagingMaterialDetail:
    base = _to_summary(m).model_dump()
    props = [
        MaterialPropertyResponse(
            id=p.id,
            property_name=p.property_name,
            display_label=p.display_label,
            value_min=p.value_min,
            value_max=p.value_max,
            typical_value=p.typical_value,
            unit=p.unit,
            data_status=p.data_status,
            notes=p.notes,
            test_condition=TestConditionResponse.model_validate(p.test_condition) if p.test_condition else None,
            reference=ScientificReferenceResponse.model_validate(p.reference) if p.reference else None,
        )
        for p in m.properties
    ]
    return PackagingMaterialDetail(
        **base,
        description=m.description,
        gas_permeability_profile=m.gas_permeability_profile,
        sealability=m.sealability,
        optical_properties=m.optical_properties,
        thermal_properties=m.thermal_properties,
        chemical_compatibility=m.chemical_compatibility,
        food_contact_suitability=m.food_contact_suitability,
        low_temp_suitable=m.low_temp_suitable,
        high_temp_suitable=m.high_temp_suitable,
        biodegradability_note=m.biodegradability_note,
        compostability_type=m.compostability_type,
        reusable=m.reusable,
        end_of_life_pathway=m.end_of_life_pathway,
        typical_waste_rating=m.typical_waste_rating,
        typical_applications=m.typical_applications or [],
        advantages=m.advantages or [],
        limitations=m.limitations or [],
        structures=[PackagingStructureResponse.model_validate(s) for s in m.structures],
        properties=props,
        costs=[PackagingCostResponse.model_validate(c) for c in m.costs],
    )


@router.get("/references", response_model=list[ScientificReferenceResponse])
def list_references(db: Session = Depends(get_db)):
    return db.query(ScientificReference).order_by(ScientificReference.publication_year.desc()).all()


@router.get("", response_model=list[PackagingMaterialSummary])
def list_materials(
    search: str | None = Query(default=None),
    category: str | None = Query(default=None),
    biodegradable: bool | None = Query(default=None),
    map_suitable: bool | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(PackagingMaterial).options(
        joinedload(PackagingMaterial.properties),
        joinedload(PackagingMaterial.costs),
    )
    if category and category.lower() != "all":
        q = q.filter(PackagingMaterial.category == category)
    if biodegradable is not None:
        q = q.filter(PackagingMaterial.biodegradable == biodegradable)
    if map_suitable is not None:
        q = q.filter(PackagingMaterial.map_suitable == map_suitable)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            (PackagingMaterial.name.ilike(like))
            | (PackagingMaterial.code.ilike(like))
            | (PackagingMaterial.composition.ilike(like))
        )
    items = q.order_by(PackagingMaterial.id).all()
    return [_to_summary(m) for m in items]


@router.get("/{material_id}", response_model=PackagingMaterialDetail)
def get_material(material_id: int, db: Session = Depends(get_db)):
    m = (
        db.query(PackagingMaterial)
        .options(
            joinedload(PackagingMaterial.properties).joinedload(MaterialProperty.test_condition),
            joinedload(PackagingMaterial.properties).joinedload(MaterialProperty.reference),
            joinedload(PackagingMaterial.structures),
            joinedload(PackagingMaterial.costs),
        )
        .filter(PackagingMaterial.id == material_id)
        .first()
    )
    if not m:
        raise HTTPException(status_code=404, detail="Packaging material not found.")
    return _to_detail(m)


@router.post("", response_model=PackagingMaterialDetail, status_code=status.HTTP_201_CREATED)
def create_material(
    payload: PackagingMaterialCreate,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    code = payload.code.upper().strip()
    if db.query(PackagingMaterial).filter_by(code=code).first():
        raise HTTPException(status_code=409, detail=f"Material code '{code}' already exists.")
    data = payload.model_dump(exclude={"cost_per_kg_usd", "assumed_unit_weight_g"})
    data["code"] = code
    mat = PackagingMaterial(**data)
    db.add(mat)
    db.flush()

    cpk = payload.cost_per_kg_usd or 3.0
    wt = payload.assumed_unit_weight_g or 12.0
    unit_cost = round((cpk * wt) / 1000.0, 4)
    db.add(
        PackagingCost(
            material_id=mat.id,
            currency="USD",
            cost_per_kg_usd=cpk,
            assumed_unit_weight_g=wt,
            estimated_unit_cost_usd=unit_cost,
            cost_per_1000_units_usd=round(unit_cost * 1000.0, 2),
            cost_basis="illustrative_assumption",
            notes="Added by administrator.",
        )
    )
    db.commit()
    return get_material(mat.id, db)


@router.put("/{material_id}", response_model=PackagingMaterialDetail)
def update_material(
    material_id: int,
    payload: PackagingMaterialUpdate,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    m = (
        db.query(PackagingMaterial)
        .options(joinedload(PackagingMaterial.costs))
        .filter(PackagingMaterial.id == material_id)
        .first()
    )
    if not m:
        raise HTTPException(status_code=404, detail="Packaging material not found.")
    updates = payload.model_dump(
        exclude_unset=True,
        exclude={"cost_per_kg_usd", "assumed_unit_weight_g", "cost_basis", "cost_notes"},
    )
    for k, v in updates.items():
        setattr(m, k, v)

    if any(
        getattr(payload, f) is not None
        for f in ("cost_per_kg_usd", "assumed_unit_weight_g", "cost_basis", "cost_notes")
    ):
        cost = m.costs[0] if m.costs else None
        if not cost:
            cost = PackagingCost(
                material_id=m.id,
                currency="USD",
                cost_per_kg_usd=3.0,
                assumed_unit_weight_g=12.0,
                estimated_unit_cost_usd=0.036,
                cost_per_1000_units_usd=36.0,
            )
            db.add(cost)
        if payload.cost_per_kg_usd is not None:
            cost.cost_per_kg_usd = payload.cost_per_kg_usd
        if payload.assumed_unit_weight_g is not None:
            cost.assumed_unit_weight_g = payload.assumed_unit_weight_g
        if payload.cost_basis is not None:
            cost.cost_basis = payload.cost_basis
        if payload.cost_notes is not None:
            cost.notes = payload.cost_notes
        cost.estimated_unit_cost_usd = round((cost.cost_per_kg_usd * cost.assumed_unit_weight_g) / 1000.0, 4)
        cost.cost_per_1000_units_usd = round(cost.estimated_unit_cost_usd * 1000.0, 2)

    db.commit()
    return get_material(material_id, db)


@router.delete("/{material_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_material(
    material_id: int,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    m = db.query(PackagingMaterial).filter(PackagingMaterial.id == material_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Packaging material not found.")
    db.delete(m)
    db.commit()
