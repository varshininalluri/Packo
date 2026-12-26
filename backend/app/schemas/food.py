from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field


class FoodCategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str
    primary_spoilage_risks: list[str]
    typical_storage_type: str


class FoodPropertySchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    moisture_content_pct: float = Field(ge=0, le=100)
    fat_content_pct: float = Field(default=0.0, ge=0, le=100)
    ph_value: float = Field(default=6.0, ge=0, le=14)
    water_activity: Optional[float] = Field(default=None, ge=0, le=1)
    microbial_risk: str = Field(default="medium")
    respiration_rate_ml_o2_kg_h: Optional[float] = Field(default=None, ge=0)
    respiration_rate_ml_co2_kg_h: Optional[float] = Field(default=None, ge=0)
    respiration_class: str = Field(default="none")
    oxygen_sensitivity: str = Field(default="medium")
    light_sensitivity: str = Field(default="medium")
    moisture_sensitivity: str = Field(default="medium")
    oxidation_sensitivity: str = Field(default="medium")
    ethylene_sensitive: bool = False
    q10_factor: Optional[float] = Field(default=None, ge=1.0, le=5.0)
    data_status: str = Field(default="sourced_typical")


class FoodCommodityCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    variety: Optional[str] = Field(default=None, max_length=120)
    category_id: int
    processing_condition: str = Field(default="fresh")
    description: str = Field(default="")
    default_storage_type: str = Field(default="ambient")
    default_storage_temp_c: float = Field(default=20.0, ge=-40, le=60)
    default_relative_humidity_pct: float = Field(default=60.0, ge=0, le=100)
    typical_shelf_life_days: int = Field(default=30, ge=1, le=3650)
    map_gas_o2_min_pct: Optional[float] = Field(default=None, ge=0, le=100)
    map_gas_o2_max_pct: Optional[float] = Field(default=None, ge=0, le=100)
    map_gas_co2_min_pct: Optional[float] = Field(default=None, ge=0, le=100)
    map_gas_co2_max_pct: Optional[float] = Field(default=None, ge=0, le=100)
    map_notes: Optional[str] = None
    properties: FoodPropertySchema


class FoodCommodityUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    variety: Optional[str] = Field(default=None, max_length=120)
    category_id: Optional[int] = None
    processing_condition: Optional[str] = None
    description: Optional[str] = None
    default_storage_type: Optional[str] = None
    default_storage_temp_c: Optional[float] = Field(default=None, ge=-40, le=60)
    default_relative_humidity_pct: Optional[float] = Field(default=None, ge=0, le=100)
    typical_shelf_life_days: Optional[int] = Field(default=None, ge=1, le=3650)
    map_notes: Optional[str] = None
    properties: Optional[FoodPropertySchema] = None


class FoodCommodityResponse(BaseModel):
    id: int
    name: str
    variety: Optional[str]
    category_id: int
    category_name: str
    processing_condition: str
    description: str
    default_storage_type: str
    default_storage_temp_c: float
    default_relative_humidity_pct: float
    typical_shelf_life_days: int
    map_gas_o2_min_pct: Optional[float]
    map_gas_o2_max_pct: Optional[float]
    map_gas_co2_min_pct: Optional[float]
    map_gas_co2_max_pct: Optional[float]
    map_notes: Optional[str]
    data_source_status: str
    reference_note: Optional[str]
    properties: Optional[FoodPropertySchema]


class SavedProductCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    category_name: str = Field(min_length=2, max_length=100)
    payload_json: dict[str, Any]
    notes: Optional[str] = None


class SavedProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category_name: str
    payload_json: dict[str, Any]
    notes: Optional[str]
    created_at: datetime
