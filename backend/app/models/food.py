from datetime import datetime, timezone
from sqlalchemy import (
    CheckConstraint,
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


class FoodCategory(Base):
    __tablename__ = "food_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    primary_spoilage_risks: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    typical_storage_type: Mapped[str] = mapped_column(String(40), nullable=False, default="ambient")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    commodities: Mapped[list["FoodCommodity"]] = relationship("FoodCommodity", back_populates="category")


class FoodCommodity(Base):
    __tablename__ = "food_commodities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    variety: Mapped[str | None] = mapped_column(String(120), nullable=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("food_categories.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    processing_condition: Mapped[str] = mapped_column(
        String(50), nullable=False, default="fresh"
    )  # fresh, processed, dried, frozen, ready-to-eat
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    default_storage_type: Mapped[str] = mapped_column(String(40), nullable=False, default="ambient")
    default_storage_temp_c: Mapped[float] = mapped_column(Float, nullable=False, default=20.0)
    default_relative_humidity_pct: Mapped[float] = mapped_column(Float, nullable=False, default=60.0)
    typical_shelf_life_days: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    map_gas_o2_min_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    map_gas_o2_max_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    map_gas_co2_min_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    map_gas_co2_max_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    map_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    data_source_status: Mapped[str] = mapped_column(String(40), nullable=False, default="sourced_typical")
    reference_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    category: Mapped["FoodCategory"] = relationship("FoodCategory", back_populates="commodities")
    properties: Mapped["FoodProperty | None"] = relationship(
        "FoodProperty", back_populates="commodity", uselist=False, cascade="all, delete-orphan"
    )


class FoodProperty(Base):
    __tablename__ = "food_properties"
    __table_args__ = (
        CheckConstraint("moisture_content_pct >= 0 AND moisture_content_pct <= 100", name="ck_moisture_range"),
        CheckConstraint("fat_content_pct >= 0 AND fat_content_pct <= 100", name="ck_fat_range"),
        CheckConstraint("ph_value >= 0 AND ph_value <= 14", name="ck_ph_range"),
        CheckConstraint("water_activity IS NULL OR (water_activity >= 0 AND water_activity <= 1)", name="ck_aw_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    commodity_id: Mapped[int] = mapped_column(
        ForeignKey("food_commodities.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    moisture_content_pct: Mapped[float] = mapped_column(Float, nullable=False)
    fat_content_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    ph_value: Mapped[float] = mapped_column(Float, nullable=False, default=6.5)
    water_activity: Mapped[float | None] = mapped_column(Float, nullable=True)
    microbial_risk: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")  # low, medium, high
    respiration_rate_ml_o2_kg_h: Mapped[float | None] = mapped_column(Float, nullable=True)
    respiration_rate_ml_co2_kg_h: Mapped[float | None] = mapped_column(Float, nullable=True)
    respiration_class: Mapped[str] = mapped_column(String(30), nullable=False, default="none")
    oxygen_sensitivity: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    light_sensitivity: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    moisture_sensitivity: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    oxidation_sensitivity: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    ethylene_sensitive: Mapped[bool] = mapped_column(default=False, nullable=False)
    q10_factor: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_status: Mapped[str] = mapped_column(String(40), nullable=False, default="sourced_typical")

    commodity: Mapped["FoodCommodity"] = relationship("FoodCommodity", back_populates="properties")


class SavedProduct(Base):
    __tablename__ = "saved_products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category_name: Mapped[str] = mapped_column(String(100), nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user: Mapped["User"] = relationship("User", back_populates="saved_products")
