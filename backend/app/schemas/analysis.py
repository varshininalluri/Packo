from typing import Optional
from pydantic import BaseModel, Field


class ShelfLifeRequest(BaseModel):
    food_name: str = Field(default="Food Product")
    food_category: str = Field(default="Processed Foods")
    processing_condition: str = Field(default="processed")
    moisture_content_pct: float = Field(default=50.0, ge=0, le=100)
    fat_content_pct: float = Field(default=5.0, ge=0, le=100)
    ph_value: float = Field(default=6.0, ge=0, le=14)
    water_activity: Optional[float] = Field(default=None, ge=0, le=1)
    oxygen_sensitivity: str = "medium"
    moisture_sensitivity: str = "medium"
    oxidation_sensitivity: str = "medium"
    light_sensitivity: str = "medium"
    microbial_risk: str = "medium"
    storage_type: str = "ambient"
    storage_temp_c: float = Field(default=20.0, ge=-40, le=60)
    relative_humidity_pct: float = Field(default=60.0, ge=0, le=100)
    desired_shelf_life_days: int = Field(default=30, ge=1, le=3650)
    material_id: Optional[int] = None
    thermal_process_confirmed: bool = False
    thermal_process_type: Optional[str] = None
    thermal_process_authority: Optional[str] = None
    thermal_process_details: Optional[str] = None


class SustainabilityRequest(BaseModel):
    material_ids: Optional[list[int]] = None


class CostCompareRequest(BaseModel):
    material_ids: Optional[list[int]] = None
    max_budget_usd: Optional[float] = Field(default=None, gt=0)
    unit_weight_override_g: Optional[float] = Field(default=None, gt=0)


class RuleUpdateRequest(BaseModel):
    is_active: Optional[bool] = None
    weight: Optional[float] = Field(default=None, ge=0, le=100)
    description: Optional[str] = None
