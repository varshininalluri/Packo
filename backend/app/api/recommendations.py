from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload
from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.food import SavedProduct
from app.models.material import PackagingMaterial
from app.models.recommendation import (
    RecommendationResult,
    RecommendationSession,
    RecommendationSpecification,
    ShelfLifePrediction,
    SustainabilityAssessment,
)
from app.models.user import User
from app.recommendation.hybrid_engine import run_hybrid_recommendation
from app.schemas.recommendation import (
    CompareSessionsRequest,
    FoodAnalysisRequest,
    RecommendationSessionDetail,
    RecommendationSessionListItem,
)
from app.schemas.what_if import WhatIfRequest, WhatIfVariableSpec
from app.services.explanation_service import explain_candidate, list_all_candidates
from app.services.what_if_service import list_what_if_variables, run_what_if_analysis

router = APIRouter(prefix="/api/recommendations", tags=["Recommendations"])


def _serialize_session(session: RecommendationSession) -> RecommendationSessionDetail:
    recs = []
    for r in sorted(session.results, key=lambda x: x.rank):
        mat = r.material
        sd = next((s for s in session.sustainability_assessments if s.material_id == r.material_id), None)
        recs.append(
            {
                "id": r.id,
                "rank": r.rank,
                "material_id": r.material_id,
                "material_code": mat.code if mat else "",
                "material_name": mat.name if mat else "",
                "material_category": mat.category if mat else "",
                "composition": mat.composition if mat else "",
                "is_multilayer": mat.is_multilayer if mat else False,
                "compatibility_score": r.compatibility_score,
                "rule_score": r.rule_score,
                "ml_signal_score": r.ml_signal_score,
                "cost_score": r.cost_score,
                "sustainability_score": r.sustainability_score,
                "suggested_structure": r.suggested_structure,
                "suggested_thickness_range": r.suggested_thickness_range,
                "map_suitability": r.map_suitability,
                "estimated_cost_per_unit_usd": r.estimated_cost_per_unit_usd,
                "estimated_cost_per_1000_usd": r.estimated_cost_per_1000_usd,
                "cost_category": r.cost_category,
                "confidence_status": r.confidence_status,
                "reasons": r.reasons_json or [],
                "limitations": r.limitations_json or [],
                "ranking_explanation": r.ranking_explanation,
                "recyclability_status": mat.recyclability_status if mat else "",
                "biodegradable": mat.biodegradable if mat else False,
                "light_barrier_level": mat.light_barrier_level if mat else "",
                "oxygen_barrier_level": mat.oxygen_barrier_level if mat else "",
                "moisture_barrier_level": mat.moisture_barrier_level if mat else "",
                "sealability": mat.sealability if mat else "",
                "food_contact_suitability": mat.food_contact_suitability if mat else "",
                "specifications": [
                    {
                        "parameter_name": sp.parameter_name,
                        "recommended_requirement": sp.recommended_requirement,
                        "selected_material_value": sp.selected_material_value,
                        "status": sp.status,
                        "notes": sp.notes,
                    }
                    for sp in r.specifications
                ],
                "sustainability_details": {
                    "overall_score": sd.overall_score if sd else r.sustainability_score,
                    "recyclability_component": sd.recyclability_component if sd else None,
                    "biodegradability_component": sd.biodegradability_component if sd else None,
                    "renewable_component": sd.renewable_component if sd else None,
                    "weight_efficiency_component": sd.weight_efficiency_component if sd else None,
                    "reusability_component": sd.reusability_component if sd else None,
                    "end_of_life_note": sd.end_of_life_note if sd else (mat.end_of_life_pathway if mat else ""),
                    "caution_note": sd.caution_note if sd else None,
                },
            }
        )

    sl_rec = session.shelf_life_predictions[0] if session.shelf_life_predictions else None
    sl_dict = None
    if sl_rec:
        sl_dict = {
            "id": sl_rec.id,
            "food_name": sl_rec.food_name,
            "material_id": sl_rec.material_id,
            "baseline_shelf_life_days": sl_rec.baseline_shelf_life_days,
            "estimated_min_days": sl_rec.estimated_min_days,
            "estimated_max_days": sl_rec.estimated_max_days,
            "estimated_midpoint_days": sl_rec.estimated_midpoint_days,
            "desired_shelf_life_days": sl_rec.desired_shelf_life_days,
            "meets_target": sl_rec.meets_target,
            "model_method": sl_rec.model_method,
            "confidence_note": sl_rec.confidence_note,
            "assumptions": sl_rec.assumptions_json or [],
            "factors": sl_rec.factors_json or [],
        }

    return RecommendationSessionDetail(
        id=session.id,
        food_name=session.food_name,
        food_category=session.food_category,
        variety=session.variety,
        processing_condition=session.processing_condition,
        storage_type=session.storage_type,
        storage_temp_c=session.storage_temp_c,
        relative_humidity_pct=session.relative_humidity_pct,
        desired_shelf_life_days=session.desired_shelf_life_days,
        input_payload=session.input_payload,
        summary=session.summary_json,
        recommendations=recs,
        map_analysis=session.map_analysis_json,
        shelf_life_prediction=sl_dict,
        triggered_rules=session.triggered_rules_json or [],
        ml_metadata=session.ml_metadata_json or {},
        created_at=session.created_at,
    )


@router.post("/analyze", response_model=RecommendationSessionDetail, status_code=status.HTTP_201_CREATED)
def analyze_and_recommend(
    payload: FoodAnalysisRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    food_input = payload.model_dump()
    engine_out = run_hybrid_recommendation(db, food_input)

    session = RecommendationSession(
        user_id=current_user.id,
        food_name=payload.food_name.strip(),
        food_category=payload.food_category.strip(),
        variety=payload.variety,
        processing_condition=payload.processing_condition,
        storage_type=payload.storage_type,
        desired_shelf_life_days=payload.desired_shelf_life_days,
        storage_temp_c=payload.storage_temp_c,
        relative_humidity_pct=payload.relative_humidity_pct,
        input_payload=food_input,
        summary_json=engine_out["summary"],
        map_analysis_json=engine_out["map_analysis"],
        ml_metadata_json=engine_out["ml_metadata"],
        triggered_rules_json=engine_out["triggered_rules"],
        top_material_id=engine_out["top_material_id"],
        top_compatibility_score=engine_out["top_compatibility_score"],
    )
    db.add(session)
    db.flush()

    for rec in engine_out["recommendations"]:
        rr = RecommendationResult(
            session_id=session.id,
            material_id=rec["material_id"],
            rank=rec["rank"],
            compatibility_score=rec["compatibility_score"],
            rule_score=rec["rule_score"],
            ml_signal_score=rec["ml_signal_score"],
            cost_score=rec["cost_score"],
            sustainability_score=rec["sustainability_score"],
            suggested_structure=rec["suggested_structure"],
            suggested_thickness_range=rec["suggested_thickness_range"],
            map_suitability=rec["map_suitability"],
            estimated_cost_per_unit_usd=rec["estimated_cost_per_unit_usd"],
            estimated_cost_per_1000_usd=rec["estimated_cost_per_1000_usd"],
            cost_category=rec["cost_category"],
            confidence_status=rec["confidence_status"],
            reasons_json=rec["reasons"],
            limitations_json=rec["limitations"],
            ranking_explanation=rec["ranking_explanation"],
        )
        db.add(rr)
        db.flush()

        for sp in rec["specifications"]:
            db.add(
                RecommendationSpecification(
                    result_id=rr.id,
                    parameter_name=sp["parameter_name"],
                    recommended_requirement=sp["recommended_requirement"],
                    selected_material_value=sp["selected_material_value"],
                    status=sp["status"],
                    notes=sp.get("notes"),
                )
            )

        sd = rec["sustainability_details"]
        db.add(
            SustainabilityAssessment(
                session_id=session.id,
                material_id=rec["material_id"],
                overall_score=sd["overall_score"],
                recyclability_component=sd["recyclability_component"],
                biodegradability_component=sd["biodegradability_component"],
                renewable_component=sd["renewable_component"],
                weight_efficiency_component=sd["weight_efficiency_component"],
                reusability_component=sd["reusability_component"],
                end_of_life_note=sd["end_of_life_note"],
                caution_note=sd.get("caution_note"),
            )
        )

    sl = engine_out["shelf_life_prediction"]
    if sl is not None:
        db.add(
            ShelfLifePrediction(
                session_id=session.id,
                material_id=sl.get("material_id"),
                food_name=sl["food_name"],
                baseline_shelf_life_days=sl["baseline_shelf_life_days"],
                estimated_min_days=sl["estimated_min_days"],
                estimated_max_days=sl["estimated_max_days"],
                estimated_midpoint_days=sl["estimated_midpoint_days"],
                desired_shelf_life_days=sl["desired_shelf_life_days"],
                meets_target=sl["meets_target"],
                model_method=sl["model_method"],
                confidence_note=sl["confidence_note"],
                assumptions_json=sl["assumptions"],
                factors_json=sl["factors"],
            )
        )

    if payload.save_product:
        db.add(
            SavedProduct(
                user_id=current_user.id,
                name=payload.food_name.strip(),
                category_name=payload.food_category.strip(),
                payload_json=food_input,
                notes="Saved from recommendation analysis.",
            )
        )

    db.commit()
    return get_recommendation(session.id, current_user, db)


@router.get("", response_model=list[RecommendationSessionListItem])
def list_recommendations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sessions = (
        db.query(RecommendationSession)
        .filter(RecommendationSession.user_id == current_user.id)
        .order_by(RecommendationSession.created_at.desc())
        .all()
    )
    mat_ids = {s.top_material_id for s in sessions if s.top_material_id}
    mat_map = {m.id: m for m in db.query(PackagingMaterial).filter(PackagingMaterial.id.in_(mat_ids)).all()} if mat_ids else {}

    out = []
    for s in sessions:
        m = mat_map.get(s.top_material_id)
        out.append(
            RecommendationSessionListItem(
                id=s.id,
                food_name=s.food_name,
                food_category=s.food_category,
                processing_condition=s.processing_condition,
                storage_type=s.storage_type,
                storage_temp_c=s.storage_temp_c,
                desired_shelf_life_days=s.desired_shelf_life_days,
                top_material_code=m.code if m else s.summary_json.get("best_material_code"),
                top_material_name=m.name if m else s.summary_json.get("best_material_name"),
                top_compatibility_score=s.top_compatibility_score,
                created_at=s.created_at,
            )
        )
    return out


@router.post("/compare", response_model=list[RecommendationSessionDetail])
def compare_recommendations(
    payload: CompareSessionsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sessions = (
        db.query(RecommendationSession)
        .options(
            joinedload(RecommendationSession.results).joinedload(RecommendationResult.material),
            joinedload(RecommendationSession.results).joinedload(RecommendationResult.specifications),
            joinedload(RecommendationSession.shelf_life_predictions),
            joinedload(RecommendationSession.sustainability_assessments),
        )
        .filter(
            RecommendationSession.id.in_(payload.session_ids),
            RecommendationSession.user_id == current_user.id,
        )
        .all()
    )
    if len(sessions) < 2:
        raise HTTPException(
            status_code=404,
            detail="Please select at least two of your own recommendation sessions to compare.",
        )
    return [_serialize_session(s) for s in sessions]


@router.get("/what-if/variables", response_model=list[WhatIfVariableSpec])
def get_what_if_variables(
    _: User = Depends(get_current_user),
):
    """Return the strict allow-list of supported One-Input What-If variables."""
    return list_what_if_variables()


@router.get("/{session_id}", response_model=RecommendationSessionDetail)
def get_recommendation(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(RecommendationSession)
        .options(
            joinedload(RecommendationSession.results).joinedload(RecommendationResult.material),
            joinedload(RecommendationSession.results).joinedload(RecommendationResult.specifications),
            joinedload(RecommendationSession.shelf_life_predictions),
            joinedload(RecommendationSession.sustainability_assessments),
        )
        .filter(RecommendationSession.id == session_id)
    )
    if not current_user.role or current_user.role.name != "admin":
        query = query.filter(RecommendationSession.user_id == current_user.id)
    session = query.first()
    if not session:
        raise HTTPException(status_code=404, detail="Recommendation session not found.")
    return _serialize_session(session)


@router.get("/{session_id}/candidates")
def get_session_candidates(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(RecommendationSession).filter(RecommendationSession.id == session_id)
    if not current_user.role or current_user.role.name != "admin":
        query = query.filter(RecommendationSession.user_id == current_user.id)
    session = query.first()
    if not session:
        raise HTTPException(status_code=404, detail="Recommendation session not found.")
    return list_all_candidates(db, session)


@router.get("/{session_id}/explain/{material_id}")
def get_candidate_explanation(
    session_id: int,
    material_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(RecommendationSession).filter(RecommendationSession.id == session_id)
    if not current_user.role or current_user.role.name != "admin":
        query = query.filter(RecommendationSession.user_id == current_user.id)
    session = query.first()
    if not session:
        raise HTTPException(status_code=404, detail="Recommendation session not found.")
    result = explain_candidate(db, session, material_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Packaging material not found.")
    return result


@router.post("/{session_id}/what-if")
def run_session_what_if(
    session_id: int,
    payload: WhatIfRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Run ephemeral One-Input Sensitivity / What-If scenarios against a saved session.

    Never modifies the original session, snapshot, safety gate, or recommendation rows.
    """
    query = db.query(RecommendationSession).filter(RecommendationSession.id == session_id)
    if not current_user.role or current_user.role.name != "admin":
        query = query.filter(RecommendationSession.user_id == current_user.id)
    session = query.first()
    if not session:
        raise HTTPException(status_code=404, detail="Recommendation session not found.")
    return run_what_if_analysis(db, session, payload.variable, payload.values)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recommendation(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = (
        db.query(RecommendationSession)
        .filter(
            RecommendationSession.id == session_id,
            RecommendationSession.user_id == current_user.id,
        )
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Recommendation session not found.")
    db.delete(session)
    db.commit()
