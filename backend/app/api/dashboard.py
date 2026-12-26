from collections import Counter
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.food import FoodCommodity, SavedProduct
from app.models.material import PackagingMaterial
from app.models.recommendation import GeneratedReport, RecommendationSession
from app.models.user import User

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/summary")
def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sessions = (
        db.query(RecommendationSession)
        .filter(RecommendationSession.user_id == current_user.id)
        .order_by(RecommendationSession.created_at.desc())
        .all()
    )
    saved_products = (
        db.query(SavedProduct)
        .filter(SavedProduct.user_id == current_user.id)
        .order_by(SavedProduct.created_at.desc())
        .all()
    )
    reports = (
        db.query(GeneratedReport)
        .filter(GeneratedReport.user_id == current_user.id)
        .order_by(GeneratedReport.created_at.desc())
        .limit(5)
        .all()
    )

    mat_counter: Counter[str] = Counter()
    cat_counter: Counter[str] = Counter()
    for s in sessions:
        code = s.summary_json.get("best_material_code")
        if code:
            mat_counter[code] += 1
        cat_counter[s.food_category] += 1

    recent_sessions = [
        {
            "id": s.id,
            "food_name": s.food_name,
            "food_category": s.food_category,
            "storage_type": s.storage_type,
            "desired_shelf_life_days": s.desired_shelf_life_days,
            "best_material_code": s.summary_json.get("best_material_code"),
            "best_compatibility_score": s.top_compatibility_score,
            "created_at": s.created_at.isoformat(),
        }
        for s in sessions[:6]
    ]

    return {
        "total_recommendations": len(sessions),
        "total_saved_products": len(saved_products),
        "total_reports_generated": db.query(GeneratedReport).filter_by(user_id=current_user.id).count(),
        "catalog_materials_count": db.query(PackagingMaterial).count(),
        "catalog_foods_count": db.query(FoodCommodity).count(),
        "most_recommended_materials": [
            {"code": code, "count": cnt} for code, cnt in mat_counter.most_common(5)
        ],
        "analyzed_categories": [
            {"category": cat, "count": cnt} for cat, cnt in cat_counter.most_common(6)
        ],
        "recent_sessions": recent_sessions,
        "recent_reports": [
            {
                "id": r.id,
                "session_id": r.session_id,
                "file_name": r.file_name,
                "file_size_bytes": r.file_size_bytes,
                "created_at": r.created_at.isoformat(),
            }
            for r in reports
        ],
        "saved_products": [
            {
                "id": sp.id,
                "name": sp.name,
                "category_name": sp.category_name,
                "payload_json": sp.payload_json,
                "created_at": sp.created_at.isoformat(),
            }
            for sp in saved_products[:6]
        ],
    }
