"""Strict Pydantic schemas for the Packo Gemma API AI assistant (Feature 1).

Scope boundary:
- Extracts ONLY explicitly stated form-input values for the Analyze form.
- Explicitly forbids material selection, ranking, OTR/WVTR targets, shelf-life
  claims, food-safety decisions, and thermal-process user declarations.
- Every extracted field MUST carry an exact verbatim evidence quote from the
  user's description; ungrounded fields are dropped deterministically.
"""

from typing import Any, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

FoodCategoryName = Literal[
    "Fruits",
    "Vegetables",
    "Dairy Products",
    "Meat and Poultry",
    "Fish and Seafood",
    "Bakery Products",
    "Cereals and Grains",
    "Nuts and Oilseeds",
    "Processed Foods",
    "Beverages",
]
ProcessingConditionName = Literal["fresh", "processed", "dried", "frozen", "ready-to-eat"]
SensitivityName = Literal["low", "medium", "high"]
StorageTypeName = Literal["ambient", "chilled", "frozen"]
TransportTypeName = Literal[
    "road_ambient",
    "road_refrigerated",
    "sea_container",
    "air_cargo",
    "local_farm_market",
]
PreferredPackagingTypeName = Literal["pouch", "wrap", "tray", "bottle", "jar", "can", "bag"]
SustainabilityPreferenceName = Literal["balanced", "high", "performance_first"]

# Fields explicitly excluded from AI extraction (safety declarations & derived outputs)
FORBIDDEN_EXTRACTION_FIELDS = frozenset(
    {
        "thermal_process_confirmed",
        "thermal_process_type",
        "thermal_process_authority",
        "thermal_process_details",
        "save_product",
        "recommended_material",
        "material_code",
        "material_id",
        "rank",
        "compatibility_score",
        "rule_score",
        "otr",
        "wvtr",
        "co2tr",
        "safety_status",
        "safety_blocked",
        "shelf_life_days",
        "estimated_shelf_life_days",
    }
)


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ExtractedStr(_StrictModel):
    value: str = Field(min_length=1, max_length=180)
    evidence_quote: str = Field(min_length=1, max_length=400)


class ExtractedFoodName(_StrictModel):
    value: str = Field(min_length=2, max_length=180)
    evidence_quote: str = Field(min_length=1, max_length=400)


class ExtractedVariety(_StrictModel):
    value: str = Field(min_length=1, max_length=120)
    evidence_quote: str = Field(min_length=1, max_length=400)


class ExtractedCategory(_StrictModel):
    value: FoodCategoryName
    evidence_quote: str = Field(min_length=1, max_length=400)


class ExtractedProcessingCondition(_StrictModel):
    value: ProcessingConditionName
    evidence_quote: str = Field(min_length=1, max_length=400)


class ExtractedSensitivity(_StrictModel):
    value: SensitivityName
    evidence_quote: str = Field(min_length=1, max_length=400)


class ExtractedStorageType(_StrictModel):
    value: StorageTypeName
    evidence_quote: str = Field(min_length=1, max_length=400)


class ExtractedTransportType(_StrictModel):
    value: TransportTypeName
    evidence_quote: str = Field(min_length=1, max_length=400)


class ExtractedPreferredPackagingType(_StrictModel):
    value: PreferredPackagingTypeName
    evidence_quote: str = Field(min_length=1, max_length=400)


class ExtractedSustainabilityPreference(_StrictModel):
    value: SustainabilityPreferenceName
    evidence_quote: str = Field(min_length=1, max_length=400)


class ExtractedBool(_StrictModel):
    value: bool
    evidence_quote: str = Field(min_length=1, max_length=400)

    @field_validator("value", mode="before")
    @classmethod
    def require_actual_bool(cls, v: Any) -> Any:
        if not isinstance(v, bool):
            raise ValueError("Expected boolean true or false.")
        return v


class _StrictFloatBase(_StrictModel):
    evidence_quote: str = Field(min_length=1, max_length=400)

    @field_validator("value", mode="before", check_fields=False)
    @classmethod
    def reject_bool_or_non_numeric(cls, v: Any) -> Any:
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError("Expected a numeric value.")
        return v


class ExtractedPct(_StrictFloatBase):
    value: float = Field(ge=0, le=100)


class ExtractedPh(_StrictFloatBase):
    value: float = Field(ge=0, le=14)


class ExtractedAw(_StrictFloatBase):
    value: float = Field(ge=0, le=1)


class ExtractedRespiration(_StrictFloatBase):
    value: float = Field(ge=0, le=500)


class ExtractedShelfLifeDays(_StrictModel):
    value: int = Field(ge=1, le=3650)
    evidence_quote: str = Field(min_length=1, max_length=400)

    @field_validator("value", mode="before")
    @classmethod
    def require_exact_int(cls, v: Any) -> Any:
        if isinstance(v, bool) or not isinstance(v, int):
            raise ValueError("Expected an integer number of days.")
        return v


class ExtractedTempC(_StrictFloatBase):
    value: float = Field(ge=-40, le=60)


class ExtractedTransportHours(_StrictFloatBase):
    value: float = Field(ge=0, le=2000)


class ExtractedCostUsd(_StrictFloatBase):
    value: float = Field(gt=0, le=50)


class ExtractedPackagingWeightG(_StrictFloatBase):
    value: float = Field(gt=0, le=2000)


class ExtractedProductMassKg(_StrictFloatBase):
    value: float = Field(gt=0, le=100)


class ExtractedHeadspaceL(_StrictFloatBase):
    value: float = Field(gt=0, le=100)


class ExtractedSurfaceAreaM2(_StrictFloatBase):
    value: float = Field(gt=0, le=10)


class RawModelExtractionPayload(_StrictModel):
    """Exact allow-listed schema accepted from the Gemma model.

    Any unexpected key (e.g., recommended_material, otr, wvtr, safety_status,
    thermal_process_confirmed) fails validation immediately.
    """

    food_name: Optional[ExtractedFoodName] = None
    food_category: Optional[ExtractedCategory] = None
    variety: Optional[ExtractedVariety] = None
    processing_condition: Optional[ExtractedProcessingCondition] = None
    moisture_content_pct: Optional[ExtractedPct] = None
    fat_content_pct: Optional[ExtractedPct] = None
    ph_value: Optional[ExtractedPh] = None
    water_activity: Optional[ExtractedAw] = None
    microbial_risk: Optional[ExtractedSensitivity] = None
    respiration_rate_ml_o2_kg_h: Optional[ExtractedRespiration] = None
    respiration_rate_ml_co2_kg_h: Optional[ExtractedRespiration] = None
    oxygen_sensitivity: Optional[ExtractedSensitivity] = None
    light_sensitivity: Optional[ExtractedSensitivity] = None
    moisture_sensitivity: Optional[ExtractedSensitivity] = None
    oxidation_sensitivity: Optional[ExtractedSensitivity] = None
    desired_shelf_life_days: Optional[ExtractedShelfLifeDays] = None
    storage_temp_c: Optional[ExtractedTempC] = None
    relative_humidity_pct: Optional[ExtractedPct] = None
    storage_type: Optional[ExtractedStorageType] = None
    exposure_to_sunlight: Optional[ExtractedBool] = None
    transport_duration_hours: Optional[ExtractedTransportHours] = None
    transport_type: Optional[ExtractedTransportType] = None
    mechanical_handling_intensity: Optional[ExtractedSensitivity] = None
    vibration_impact_exposure: Optional[ExtractedSensitivity] = None
    preferred_packaging_type: Optional[ExtractedPreferredPackagingType] = None
    max_packaging_cost_usd: Optional[ExtractedCostUsd] = None
    sustainability_preference: Optional[ExtractedSustainabilityPreference] = None
    recyclability_requirement: Optional[ExtractedBool] = None
    biodegradable_preference: Optional[ExtractedBool] = None
    packaging_weight_g: Optional[ExtractedPackagingWeightG] = None
    product_mass_kg: Optional[ExtractedProductMassKg] = None
    headspace_volume_l: Optional[ExtractedHeadspaceL] = None
    package_surface_area_m2: Optional[ExtractedSurfaceAreaM2] = None


class RawExtractedItem(_StrictModel):
    field: str = Field(min_length=1, max_length=80)
    value: Any
    evidence_quote: str = Field(min_length=1, max_length=400)


class RawModelExtractionItemsPayload(_StrictModel):
    """Compact wire format returned by Gemma 4 to avoid grammar state-space limits."""

    items: list[RawExtractedItem] = Field(default_factory=list, max_length=50)


class ExtractFormRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str = Field(
        min_length=5,
        max_length=2000,
        description="Plain-language description of the food product, storage, logistics, and packaging preferences.",
    )

    @field_validator("description")
    @classmethod
    def strip_and_check_non_blank(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 5:
            raise ValueError("Please enter at least 5 characters describing the product.")
        return cleaned


class DroppedFieldInfo(BaseModel):
    field: str
    reason: str
    evidence_quote: Optional[str] = None


class ExtractFormResponse(BaseModel):
    model: str
    fallback_used: bool = False
    attempts: int = 1
    extracted_fields: dict[str, Any]
    evidence_quotes: dict[str, str]
    dropped_fields: list[DroppedFieldInfo]
    missing_fields: list[str]
    follow_up_questions: list[str]
    warnings: list[str]
    privacy_notice: str
    disclaimer: str
    latency_ms: int


class AssistantStatusResponse(BaseModel):
    available: bool
    model: str
    fallback_model: Optional[str] = None
    privacy_notice: str
    reason: Optional[str] = None
