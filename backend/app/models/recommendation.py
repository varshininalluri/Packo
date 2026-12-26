from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PackagingCompatibilityRule(Base):
    __tablename__ = "packaging_compatibility_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    rule_code: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    condition_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    action_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    weight: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    scientific_rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class RecommendationSession(Base):
    __tablename__ = "recommendation_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    food_name: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    food_category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    variety: Mapped[str | None] = mapped_column(String(120), nullable=True)
    processing_condition: Mapped[str] = mapped_column(String(50), nullable=False)
    storage_type: Mapped[str] = mapped_column(String(40), nullable=False)
    desired_shelf_life_days: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_temp_c: Mapped[float] = mapped_column(Float, nullable=False)
    relative_humidity_pct: Mapped[float] = mapped_column(Float, nullable=False)

    input_payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    summary_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    map_analysis_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    ml_metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    triggered_rules_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)

    top_material_id: Mapped[int | None] = mapped_column(
        ForeignKey("packaging_materials.id", ondelete="SET NULL"), nullable=True
    )
    top_compatibility_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    user: Mapped["User"] = relationship("User", back_populates="recommendation_sessions")
    results: Mapped[list["RecommendationResult"]] = relationship(
        "RecommendationResult",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="RecommendationResult.rank",
    )
    shelf_life_predictions: Mapped[list["ShelfLifePrediction"]] = relationship(
        "ShelfLifePrediction", back_populates="session", cascade="all, delete-orphan"
    )
    sustainability_assessments: Mapped[list["SustainabilityAssessment"]] = relationship(
        "SustainabilityAssessment", back_populates="session", cascade="all, delete-orphan"
    )
    reports: Mapped[list["GeneratedReport"]] = relationship(
        "GeneratedReport", back_populates="session", cascade="all, delete-orphan"
    )


class RecommendationResult(Base):
    __tablename__ = "recommendation_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("recommendation_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    material_id: Mapped[int] = mapped_column(
        ForeignKey("packaging_materials.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    compatibility_score: Mapped[float] = mapped_column(Float, nullable=False)
    rule_score: Mapped[float] = mapped_column(Float, nullable=False)
    ml_signal_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    cost_score: Mapped[float] = mapped_column(Float, nullable=False)
    sustainability_score: Mapped[float] = mapped_column(Float, nullable=False)
    suggested_structure: Mapped[str] = mapped_column(String(220), nullable=False)
    suggested_thickness_range: Mapped[str] = mapped_column(String(120), nullable=False)
    map_suitability: Mapped[str] = mapped_column(String(100), nullable=False)
    estimated_cost_per_unit_usd: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_cost_per_1000_usd: Mapped[float] = mapped_column(Float, nullable=False)
    cost_category: Mapped[str] = mapped_column(String(40), nullable=False)
    confidence_status: Mapped[str] = mapped_column(String(80), nullable=False)
    reasons_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    limitations_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    ranking_explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")

    session: Mapped["RecommendationSession"] = relationship("RecommendationSession", back_populates="results")
    material: Mapped["PackagingMaterial"] = relationship("PackagingMaterial")
    specifications: Mapped[list["RecommendationSpecification"]] = relationship(
        "RecommendationSpecification", back_populates="result", cascade="all, delete-orphan"
    )


class RecommendationSpecification(Base):
    __tablename__ = "recommendation_specifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    result_id: Mapped[int] = mapped_column(
        ForeignKey("recommendation_results.id", ondelete="CASCADE"), nullable=False, index=True
    )
    parameter_name: Mapped[str] = mapped_column(String(100), nullable=False)
    recommended_requirement: Mapped[str] = mapped_column(String(200), nullable=False)
    selected_material_value: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="meets")  # meets, partial, caution, info
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    result: Mapped["RecommendationResult"] = relationship("RecommendationResult", back_populates="specifications")


class ShelfLifePrediction(Base):
    __tablename__ = "shelf_life_predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int | None] = mapped_column(
        ForeignKey("recommendation_sessions.id", ondelete="CASCADE"), nullable=True, index=True
    )
    material_id: Mapped[int | None] = mapped_column(
        ForeignKey("packaging_materials.id", ondelete="SET NULL"), nullable=True
    )
    food_name: Mapped[str] = mapped_column(String(180), nullable=False)
    baseline_shelf_life_days: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_min_days: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_max_days: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_midpoint_days: Mapped[float] = mapped_column(Float, nullable=False)
    desired_shelf_life_days: Mapped[int] = mapped_column(Integer, nullable=False)
    meets_target: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    model_method: Mapped[str] = mapped_column(String(120), nullable=False)
    confidence_note: Mapped[str] = mapped_column(Text, nullable=False)
    assumptions_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    factors_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    session: Mapped["RecommendationSession | None"] = relationship(
        "RecommendationSession", back_populates="shelf_life_predictions"
    )


class SustainabilityAssessment(Base):
    __tablename__ = "sustainability_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int | None] = mapped_column(
        ForeignKey("recommendation_sessions.id", ondelete="CASCADE"), nullable=True, index=True
    )
    material_id: Mapped[int] = mapped_column(
        ForeignKey("packaging_materials.id", ondelete="CASCADE"), nullable=False, index=True
    )
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    recyclability_component: Mapped[float] = mapped_column(Float, nullable=False)
    biodegradability_component: Mapped[float] = mapped_column(Float, nullable=False)
    renewable_component: Mapped[float] = mapped_column(Float, nullable=False)
    weight_efficiency_component: Mapped[float] = mapped_column(Float, nullable=False)
    reusability_component: Mapped[float] = mapped_column(Float, nullable=False)
    end_of_life_note: Mapped[str] = mapped_column(Text, nullable=False)
    caution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    session: Mapped["RecommendationSession | None"] = relationship(
        "RecommendationSession", back_populates="sustainability_assessments"
    )


class GeneratedReport(Base):
    __tablename__ = "generated_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("recommendation_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    session: Mapped["RecommendationSession"] = relationship("RecommendationSession", back_populates="reports")
