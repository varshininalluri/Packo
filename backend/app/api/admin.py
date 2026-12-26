from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session, joinedload
from app.api.deps import require_admin
from app.api.materials import get_material, list_materials, update_material
from app.core.config import settings
from app.database.session import get_db
from app.ml.model_manager import ml_manager
from app.models.food import FoodCommodity
from app.models.material import PackagingMaterial, ScientificReference
from app.models.recommendation import (
    GeneratedReport,
    PackagingCompatibilityRule,
    RecommendationSession,
)
from app.models.user import User
from app.schemas.analysis import RuleUpdateRequest
from app.schemas.material import PackagingMaterialUpdate

router = APIRouter(prefix="/api/admin", tags=["Administration"])


@router.get("/statistics")
def get_admin_statistics(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return {
        "total_users": db.query(User).count(),
        "total_food_commodities": db.query(FoodCommodity).count(),
        "total_packaging_materials": db.query(PackagingMaterial).count(),
        "total_recommendations": db.query(RecommendationSession).count(),
        "total_reports_generated": db.query(GeneratedReport).count(),
        "total_references": db.query(ScientificReference).count(),
        "active_rules": db.query(PackagingCompatibilityRule).filter_by(is_active=True).count(),
        "total_rules": db.query(PackagingCompatibilityRule).count(),
    }


@router.get("/materials")
def admin_list_materials(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return list_materials(search=None, category=None, biodegradable=None, map_suitable=None, db=db)


@router.put("/materials/{material_id}")
def admin_update_material(
    material_id: int,
    payload: PackagingMaterialUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return update_material(material_id, payload, admin_user, db)


@router.get("/rules")
def admin_list_rules(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rules = db.query(PackagingCompatibilityRule).order_by(PackagingCompatibilityRule.rule_code).all()
    return [
        {
            "id": r.id,
            "rule_code": r.rule_code,
            "name": r.name,
            "description": r.description,
            "category": r.category,
            "weight": r.weight,
            "is_active": r.is_active,
            "scientific_rationale": r.scientific_rationale,
        }
        for r in rules
    ]


@router.put("/rules/{rule_id}")
def admin_update_rule(
    rule_id: int,
    payload: RuleUpdateRequest,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rule = db.query(PackagingCompatibilityRule).filter_by(id=rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Compatibility rule not found.")
    if payload.is_active is not None:
        rule.is_active = payload.is_active
    if payload.weight is not None:
        rule.weight = payload.weight
    if payload.description is not None:
        rule.description = payload.description
    db.commit()
    db.refresh(rule)
    return {
        "id": rule.id,
        "rule_code": rule.rule_code,
        "name": rule.name,
        "is_active": rule.is_active,
        "weight": rule.weight,
        "description": rule.description,
    }


@router.get("/ml-info")
def admin_ml_info(_: User = Depends(require_admin)):
    return ml_manager.get_model_info()


@router.post("/ml-retrain")
def admin_ml_retrain(_: User = Depends(require_admin)):
    return ml_manager.train_and_save()


@router.get("/users")
def admin_list_users(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    users = db.query(User).options(joinedload(User.role)).order_by(User.created_at.desc()).all()
    return [
        {
            "id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "organization": u.organization,
            "role": u.role.name if u.role else "user",
            "is_active": u.is_active,
            "created_at": u.created_at.isoformat(),
        }
        for u in users
    ]


@router.get("/health")
def admin_health(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    dialect = "PostgreSQL" if "postgresql" in settings.DATABASE_URL else "SQLite (local dev)"
    return {
        "status": "healthy" if db_ok else "degraded",
        "database_connected": db_ok,
        "database_dialect": dialect,
        "environment": settings.ENVIRONMENT,
        "app_version": settings.APP_VERSION,
        "ml_data_source": ml_manager.get_model_info().get("data_source_type"),
    }


@router.get("/references")
def admin_references(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return db.query(ScientificReference).order_by(ScientificReference.publication_year.desc()).all()
