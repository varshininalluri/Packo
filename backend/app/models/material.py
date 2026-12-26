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


class ScientificReference(Base):
    __tablename__ = "scientific_references"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    citation_key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    authors: Mapped[str] = mapped_column(String(300), nullable=False)
    publication_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_type: Mapped[str] = mapped_column(String(60), nullable=False, default="textbook")
    publisher_or_journal: Mapped[str | None] = mapped_column(String(200), nullable=True)
    url_or_doi: Mapped[str | None] = mapped_column(String(300), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    material_properties: Mapped[list["MaterialProperty"]] = relationship(
        "MaterialProperty", back_populates="reference"
    )


class PackagingMaterial(Base):
    __tablename__ = "packaging_materials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    category: Mapped[str] = mapped_column(
        String(80), nullable=False, index=True
    )  # Polyolefin, Polyester, Barrier Foil, Cellulosic/Bio-based, Rigid, Multilayer, Specialty Film
    composition: Mapped[str] = mapped_column(String(255), nullable=False)
    is_multilayer: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # Qualitative/ordinal engineering profile (clearly labeled alongside measured ranges)
    moisture_barrier_level: Mapped[str] = mapped_column(String(30), nullable=False)  # very_low..very_high
    oxygen_barrier_level: Mapped[str] = mapped_column(String(30), nullable=False)
    light_barrier_level: Mapped[str] = mapped_column(String(30), nullable=False)
    gas_permeability_profile: Mapped[str] = mapped_column(String(60), nullable=False)
    sealability: Mapped[str] = mapped_column(String(80), nullable=False)
    optical_properties: Mapped[str] = mapped_column(String(80), nullable=False)
    thermal_properties: Mapped[str] = mapped_column(String(160), nullable=False)
    chemical_compatibility: Mapped[str] = mapped_column(String(160), nullable=False)
    food_contact_suitability: Mapped[str] = mapped_column(String(200), nullable=False)
    low_temp_suitable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    high_temp_suitable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    breathable_or_perforated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    map_suitable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    vacuum_suitable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Sustainability indicators
    recyclability_status: Mapped[str] = mapped_column(String(60), nullable=False)
    recyclability_score: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    biodegradable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    biodegradability_note: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    compostability_type: Mapped[str] = mapped_column(String(80), nullable=False, default="not_compostable")
    renewable_content_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    reusable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    end_of_life_pathway: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    typical_waste_rating: Mapped[str] = mapped_column(String(40), nullable=False, default="medium")

    relative_cost_tier: Mapped[str] = mapped_column(String(30), nullable=False, default="medium")  # very_low..very_high
    typical_applications: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    advantages: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    limitations: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    data_source_status: Mapped[str] = mapped_column(String(40), nullable=False, default="sourced_typical")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    structures: Mapped[list["PackagingStructure"]] = relationship(
        "PackagingStructure", back_populates="material", cascade="all, delete-orphan"
    )
    properties: Mapped[list["MaterialProperty"]] = relationship(
        "MaterialProperty", back_populates="material", cascade="all, delete-orphan"
    )
    costs: Mapped[list["PackagingCost"]] = relationship(
        "PackagingCost", back_populates="material", cascade="all, delete-orphan"
    )


class PackagingStructure(Base):
    __tablename__ = "packaging_structures"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    material_id: Mapped[int] = mapped_column(
        ForeignKey("packaging_materials.id", ondelete="CASCADE"), nullable=False, index=True
    )
    structure_name: Mapped[str] = mapped_column(String(180), nullable=False)
    format_type: Mapped[str] = mapped_column(String(80), nullable=False)  # pouch, tray, bottle, can, jar, wrap, box
    layer_description: Mapped[str] = mapped_column(String(255), nullable=False)
    thickness_min_um: Mapped[float | None] = mapped_column(Float, nullable=True)
    thickness_max_um: Mapped[float | None] = mapped_column(Float, nullable=True)
    typical_unit_weight_g: Mapped[float] = mapped_column(Float, nullable=False, default=12.0)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    seal_method: Mapped[str] = mapped_column(String(120), nullable=False, default="Heat seal")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    material: Mapped["PackagingMaterial"] = relationship("PackagingMaterial", back_populates="structures")


class MaterialTestCondition(Base):
    __tablename__ = "material_test_conditions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    condition_name: Mapped[str] = mapped_column(String(140), unique=True, nullable=False)
    temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    relative_humidity_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    reference_thickness_um: Mapped[float | None] = mapped_column(Float, nullable=True)
    test_standard: Mapped[str | None] = mapped_column(String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)

    properties: Mapped[list["MaterialProperty"]] = relationship(
        "MaterialProperty", back_populates="test_condition"
    )


class MaterialProperty(Base):
    __tablename__ = "material_properties"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    material_id: Mapped[int] = mapped_column(
        ForeignKey("packaging_materials.id", ondelete="CASCADE"), nullable=False, index=True
    )
    property_name: Mapped[str] = mapped_column(
        String(80), nullable=False, index=True
    )  # otr, wvtr, thickness, tensile_strength, puncture_resistance, co2tr, seal_temp, density
    display_label: Mapped[str] = mapped_column(String(120), nullable=False)
    value_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    value_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    typical_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str] = mapped_column(String(80), nullable=False)
    data_status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="sourced_typical"
    )  # experimentally_verified, sourced_typical, estimated_range, unavailable
    test_condition_id: Mapped[int | None] = mapped_column(
        ForeignKey("material_test_conditions.id", ondelete="SET NULL"), nullable=True
    )
    reference_id: Mapped[int | None] = mapped_column(
        ForeignKey("scientific_references.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    material: Mapped["PackagingMaterial"] = relationship("PackagingMaterial", back_populates="properties")
    test_condition: Mapped["MaterialTestCondition | None"] = relationship(
        "MaterialTestCondition", back_populates="properties"
    )
    reference: Mapped["ScientificReference | None"] = relationship(
        "ScientificReference", back_populates="material_properties"
    )


class PackagingCost(Base):
    __tablename__ = "packaging_costs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    material_id: Mapped[int] = mapped_column(
        ForeignKey("packaging_materials.id", ondelete="CASCADE"), nullable=False, index=True
    )
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    cost_per_kg_usd: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_unit_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    cost_per_1000_units_usd: Mapped[float] = mapped_column(Float, nullable=False)
    assumed_unit_weight_g: Mapped[float] = mapped_column(Float, nullable=False, default=12.0)
    cost_basis: Mapped[str] = mapped_column(
        String(60), nullable=False, default="illustrative_assumption"
    )  # illustrative_assumption, supplier_quote, market_index
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    material: Mapped["PackagingMaterial"] = relationship("PackagingMaterial", back_populates="costs")
