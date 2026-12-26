from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class ScientificReferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    citation_key: str
    title: str
    authors: str
    publication_year: Optional[int]
    source_type: str
    publisher_or_journal: Optional[str]
    url_or_doi: Optional[str]
    notes: Optional[str]


class TestConditionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    condition_name: str
    temperature_c: Optional[float]
    relative_humidity_pct: Optional[float]
    reference_thickness_um: Optional[float]
    test_standard: Optional[str]
    notes: Optional[str]


class MaterialPropertyResponse(BaseModel):
    id: int
    property_name: str
    display_label: str
    value_min: Optional[float]
    value_max: Optional[float]
    typical_value: Optional[float]
    unit: str
    data_status: str
    notes: Optional[str]
    test_condition: Optional[TestConditionResponse] = None
    reference: Optional[ScientificReferenceResponse] = None


class PackagingStructureResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    structure_name: str
    format_type: str
    layer_description: str
    thickness_min_um: Optional[float]
    thickness_max_um: Optional[float]
    typical_unit_weight_g: float
    is_default: bool
    seal_method: str
    notes: Optional[str]


class PackagingCostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    currency: str
    cost_per_kg_usd: float
    estimated_unit_cost_usd: float
    cost_per_1000_units_usd: float
    assumed_unit_weight_g: float
    cost_basis: str
    notes: Optional[str]


class PackagingMaterialSummary(BaseModel):
    id: int
    code: str
    name: str
    category: str
    composition: str
    is_multilayer: bool
    moisture_barrier_level: str
    oxygen_barrier_level: str
    light_barrier_level: str
    recyclability_status: str
    recyclability_score: float
    biodegradable: bool
    renewable_content_pct: float
    relative_cost_tier: str
    breathable_or_perforated: bool
    map_suitable: bool
    vacuum_suitable: bool
    data_source_status: str
    otr_summary: str
    wvtr_summary: str
    estimated_unit_cost_usd: Optional[float] = None


class PackagingMaterialDetail(PackagingMaterialSummary):
    description: str
    gas_permeability_profile: str
    sealability: str
    optical_properties: str
    thermal_properties: str
    chemical_compatibility: str
    food_contact_suitability: str
    low_temp_suitable: bool
    high_temp_suitable: bool
    biodegradability_note: str
    compostability_type: str
    reusable: bool
    end_of_life_pathway: str
    typical_waste_rating: str
    typical_applications: list[str]
    advantages: list[str]
    limitations: list[str]
    structures: list[PackagingStructureResponse]
    properties: list[MaterialPropertyResponse]
    costs: list[PackagingCostResponse]


class PackagingMaterialCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=160)
    category: str = Field(min_length=2, max_length=80)
    composition: str = Field(min_length=2, max_length=255)
    is_multilayer: bool = False
    description: str = ""
    moisture_barrier_level: str = "medium"
    oxygen_barrier_level: str = "medium"
    light_barrier_level: str = "low"
    gas_permeability_profile: str = "Moderate"
    sealability: str = "Standard heat seal"
    optical_properties: str = "Clear"
    thermal_properties: str = "Ambient to chilled"
    chemical_compatibility: str = "Standard food-contact"
    food_contact_suitability: str = "Verify supplier compliance certificates"
    low_temp_suitable: bool = True
    high_temp_suitable: bool = False
    breathable_or_perforated: bool = False
    map_suitable: bool = False
    vacuum_suitable: bool = False
    recyclability_status: str = "Depends on local stream"
    recyclability_score: float = Field(default=50.0, ge=0, le=100)
    biodegradable: bool = False
    biodegradability_note: str = ""
    compostability_type: str = "not_compostable"
    renewable_content_pct: float = Field(default=0.0, ge=0, le=100)
    reusable: bool = False
    end_of_life_pathway: str = ""
    typical_waste_rating: str = "medium"
    relative_cost_tier: str = "medium"
    typical_applications: list[str] = Field(default_factory=list)
    advantages: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    data_source_status: str = "estimated_range"
    cost_per_kg_usd: Optional[float] = Field(default=3.0, ge=0)
    assumed_unit_weight_g: Optional[float] = Field(default=12.0, gt=0)


class PackagingMaterialUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    composition: Optional[str] = None
    description: Optional[str] = None
    moisture_barrier_level: Optional[str] = None
    oxygen_barrier_level: Optional[str] = None
    light_barrier_level: Optional[str] = None
    sealability: Optional[str] = None
    recyclability_status: Optional[str] = None
    recyclability_score: Optional[float] = Field(default=None, ge=0, le=100)
    biodegradable: Optional[bool] = None
    biodegradability_note: Optional[str] = None
    renewable_content_pct: Optional[float] = Field(default=None, ge=0, le=100)
    relative_cost_tier: Optional[str] = None
    end_of_life_pathway: Optional[str] = None
    cost_per_kg_usd: Optional[float] = Field(default=None, ge=0)
    assumed_unit_weight_g: Optional[float] = Field(default=None, gt=0)
    cost_basis: Optional[str] = None
    cost_notes: Optional[str] = None
