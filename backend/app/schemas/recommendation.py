from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

SensitivityLevel = Literal["low", "medium", "high"]
StorageType = Literal["ambient", "chilled", "frozen"]
ProcessingCondition = Literal["fresh", "processed", "dried", "frozen", "ready-to-eat"]


class FoodAnalysisRequest(BaseModel):
    # A. Food Identification
    food_name: str = Field(min_length=2, max_length=180)
    food_category: str = Field(min_length=2, max_length=100)
    variety: Optional[str] = Field(default=None, max_length=120)
    processing_condition: ProcessingCondition = "fresh"
    product_description: Optional[str] = Field(default=None, max_length=1000)

    # B. Food Properties
    moisture_content_pct: float = Field(ge=0, le=100)
    fat_content_pct: float = Field(default=0.0, ge=0, le=100)
    ph_value: float = Field(default=6.0, ge=0, le=14)
    water_activity: Optional[float] = Field(default=None, ge=0, le=1)
    microbial_risk: SensitivityLevel = "medium"
    respiration_rate_ml_o2_kg_h: Optional[float] = Field(default=None, ge=0, le=500)
    respiration_rate_ml_co2_kg_h: Optional[float] = Field(default=None, ge=0, le=500)
    oxygen_sensitivity: SensitivityLevel = "medium"
    light_sensitivity: SensitivityLevel = "medium"
    moisture_sensitivity: SensitivityLevel = "medium"
    oxidation_sensitivity: SensitivityLevel = "medium"

    # C. Storage Requirements
    desired_shelf_life_days: int = Field(ge=1, le=3650)
    storage_temp_c: float = Field(ge=-40, le=60)
    relative_humidity_pct: float = Field(default=60.0, ge=0, le=100)
    storage_type: StorageType = "ambient"
    storage_duration_days: Optional[int] = Field(default=None, ge=1, le=3650)
    exposure_to_sunlight: bool = False

    # D. Transportation Conditions
    transport_duration_hours: float = Field(default=24.0, ge=0, le=2000)
    transport_temperature_c: Optional[float] = Field(default=None, ge=-40, le=60)
    transport_humidity_pct: Optional[float] = Field(default=None, ge=0, le=100)
    transport_type: str = Field(default="road_ambient", max_length=80)
    mechanical_handling_intensity: SensitivityLevel = "medium"
    vibration_impact_exposure: SensitivityLevel = "medium"

    # E. Packaging Preferences & Optional MAP geometry
    preferred_packaging_type: Optional[str] = Field(default=None, max_length=80)
    max_packaging_cost_usd: Optional[float] = Field(default=None, gt=0, le=50)
    sustainability_preference: Literal["balanced", "high", "performance_first"] = "balanced"
    recyclability_requirement: bool = False
    biodegradable_preference: bool = False
    packaging_weight_g: Optional[float] = Field(default=None, gt=0, le=2000)
    product_mass_kg: Optional[float] = Field(default=None, gt=0, le=100)
    headspace_volume_l: Optional[float] = Field(default=None, gt=0, le=100)
    package_surface_area_m2: Optional[float] = Field(default=None, gt=0, le=10)

    # F. Optional thermal-process user declaration (NOT proof of validation!)
    thermal_process_confirmed: bool = False
    thermal_process_type: Optional[Literal["retort", "aseptic", "uht", "other_validated"]] = None
    thermal_process_authority: Optional[str] = Field(default=None, max_length=160)
    thermal_process_details: Optional[str] = Field(default=None, max_length=1000)
    save_product: bool = False


class CompareSessionsRequest(BaseModel):
    session_ids: list[int] = Field(min_length=2, max_length=4)


class RecommendationSessionListItem(BaseModel):
    id: int
    food_name: str
    food_category: str
    processing_condition: str
    storage_type: str
    storage_temp_c: float
    desired_shelf_life_days: int
    top_material_code: Optional[str] = None
    top_material_name: Optional[str] = None
    top_compatibility_score: float
    created_at: datetime


class RecommendationSessionDetail(BaseModel):
    id: int
    food_name: str
    food_category: str
    variety: Optional[str]
    processing_condition: str
    storage_type: str
    storage_temp_c: float
    relative_humidity_pct: float
    desired_shelf_life_days: int
    input_payload: dict[str, Any]
    summary: dict[str, Any]
    recommendations: list[dict[str, Any]]
    map_analysis: dict[str, Any]
    shelf_life_prediction: Optional[dict[str, Any]]
    triggered_rules: list[dict[str, Any]]
    ml_metadata: dict[str, Any]
    created_at: datetime
