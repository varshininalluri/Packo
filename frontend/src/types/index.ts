export interface User {
  id: number
  full_name: string
  email: string
  organization?: string | null
  job_title?: string | null
  role: 'user' | 'admin'
  is_active: boolean
  created_at: string
}

export interface AuthResponse {
  access_token: string
  token_type: string
  user: User
}

export interface FoodCategory {
  id: number
  name: string
  slug: string
  description: string
  primary_spoilage_risks: string[]
  typical_storage_type: string
}

export interface FoodProperty {
  moisture_content_pct: number
  fat_content_pct: number
  ph_value: number
  water_activity?: number | null
  microbial_risk: 'low' | 'medium' | 'high'
  respiration_rate_ml_o2_kg_h?: number | null
  respiration_rate_ml_co2_kg_h?: number | null
  respiration_class: string
  oxygen_sensitivity: 'low' | 'medium' | 'high'
  light_sensitivity: 'low' | 'medium' | 'high'
  moisture_sensitivity: 'low' | 'medium' | 'high'
  oxidation_sensitivity: 'low' | 'medium' | 'high'
  ethylene_sensitive: boolean
  q10_factor?: number | null
  data_status: string
}

export interface FoodCommodity {
  id: number
  name: string
  variety?: string | null
  category_id: number
  category_name: string
  processing_condition: 'fresh' | 'processed' | 'dried' | 'frozen' | 'ready-to-eat'
  description: string
  default_storage_type: 'ambient' | 'chilled' | 'frozen'
  default_storage_temp_c: number
  default_relative_humidity_pct: number
  typical_shelf_life_days: number
  map_gas_o2_min_pct?: number | null
  map_gas_o2_max_pct?: number | null
  map_gas_co2_min_pct?: number | null
  map_gas_co2_max_pct?: number | null
  map_notes?: string | null
  data_source_status: string
  reference_note?: string | null
  properties?: FoodProperty | null
}

export interface ScientificReference {
  id: number
  citation_key: string
  title: string
  authors: string
  publication_year?: number | null
  source_type: string
  publisher_or_journal?: string | null
  url_or_doi?: string | null
  notes?: string | null
}

export interface MaterialPropertyItem {
  id: number
  property_name: string
  display_label: string
  value_min?: number | null
  value_max?: number | null
  typical_value?: number | null
  unit: string
  data_status: string
  notes?: string | null
  test_condition?: {
    id: number
    condition_name: string
    temperature_c?: number | null
    relative_humidity_pct?: number | null
    reference_thickness_um?: number | null
    test_standard?: string | null
    notes?: string | null
  } | null
  reference?: ScientificReference | null
}

export interface PackagingStructure {
  id: number
  structure_name: string
  format_type: string
  layer_description: string
  thickness_min_um?: number | null
  thickness_max_um?: number | null
  typical_unit_weight_g: number
  is_default: boolean
  seal_method: string
  notes?: string | null
}

export interface PackagingCost {
  id: number
  currency: string
  cost_per_kg_usd: number
  estimated_unit_cost_usd: number
  cost_per_1000_units_usd: number
  assumed_unit_weight_g: number
  cost_basis: string
  notes?: string | null
}

export interface MaterialSummary {
  id: number
  code: string
  name: string
  category: string
  composition: string
  is_multilayer: boolean
  moisture_barrier_level: string
  oxygen_barrier_level: string
  light_barrier_level: string
  recyclability_status: string
  recyclability_score: number
  biodegradable: boolean
  renewable_content_pct: number
  relative_cost_tier: string
  breathable_or_perforated: boolean
  map_suitable: boolean
  vacuum_suitable: boolean
  data_source_status: string
  otr_summary: string
  wvtr_summary: string
  estimated_unit_cost_usd?: number | null
}

export interface MaterialDetail extends MaterialSummary {
  description: string
  gas_permeability_profile: string
  sealability: string
  optical_properties: string
  thermal_properties: string
  chemical_compatibility: string
  food_contact_suitability: string
  low_temp_suitable: boolean
  high_temp_suitable: boolean
  biodegradability_note: string
  compostability_type: string
  reusable: boolean
  end_of_life_pathway: string
  typical_waste_rating: string
  typical_applications: string[]
  advantages: string[]
  limitations: string[]
  structures: PackagingStructure[]
  properties: MaterialPropertyItem[]
  costs: PackagingCost[]
}

export interface RecommendationSpec {
  parameter_name: string
  recommended_requirement: string
  selected_material_value: string
  status: string
  notes?: string | null
}

export interface RecommendationItem {
  id: number
  rank: number
  material_id: number
  material_code: string
  material_name: string
  material_category: string
  composition: string
  is_multilayer: boolean
  compatibility_score: number
  rule_score: number
  ml_signal_score?: number | null
  cost_score: number
  sustainability_score: number
  suggested_structure: string
  suggested_thickness_range: string
  map_suitability: string
  estimated_cost_per_unit_usd: number
  estimated_cost_per_1000_usd: number
  cost_category: string
  confidence_status: string
  reasons: string[]
  limitations: string[]
  ranking_explanation: string
  recyclability_status: string
  biodegradable: boolean
  light_barrier_level: string
  oxygen_barrier_level: string
  moisture_barrier_level: string
  sealability: string
  food_contact_suitability: string
  specifications: RecommendationSpec[]
  sustainability_details: {
    overall_score: number
    recyclability_component?: number | null
    biodegradability_component?: number | null
    renewable_component?: number | null
    weight_efficiency_component?: number | null
    reusability_component?: number | null
    end_of_life_note: string
    caution_note?: string | null
  }
}

export interface MapAnalysis {
  is_fresh_produce: boolean
  map_suitable: boolean
  recommended_mode: string
  gas_composition_note: string
  suggested_o2_range_pct?: string | null
  suggested_co2_range_pct?: string | null
  respiration_rate_used_ml_o2_kg_h?: number
  respiratory_quotient?: number
  daily_o2_demand_cm3?: number
  required_film_otr_estimate: string
  required_film_co2tr_estimate?: string
  micro_perforation_needed: boolean
  breathable_film_guidance: string
  anaerobic_risks: string[]
  missing_inputs: string[]
  validation_status: string
}

export interface ShelfLifePrediction {
  id?: number
  food_name: string
  material_id?: number | null
  baseline_shelf_life_days: number
  estimated_min_days: number
  estimated_max_days: number
  estimated_midpoint_days: number
  desired_shelf_life_days: number
  meets_target: boolean
  model_method: string
  confidence_note: string
  assumptions: string[]
  factors: string[]
}

export interface RecommendationSessionDetail {
  id: number
  food_name: string
  food_category: string
  variety?: string | null
  processing_condition: string
  storage_type: string
  storage_temp_c: number
  relative_humidity_pct: number
  desired_shelf_life_days: number
  input_payload: Record<string, unknown>
  summary: {
    food_name: string
    food_category: string
    processing_condition: string
    storage_type: string
    storage_temp_c: number
    relative_humidity_pct: number
    desired_shelf_life_days: number
    best_material_code: string
    best_material_name: string
    best_compatibility_score: number
    shelf_life_meets_target: boolean
    why_recommended: {
      key_food_drivers: string[]
      why_winner_won: string
      winning_reasons: string[]
      remaining_limitations: string[]
      weights_used: Record<string, number>
      score_disclaimer: string
    }
    top5_shelf_life_comparison: Array<{
      material_code: string
      material_name: string
      baseline_days: number
      estimated_midpoint_days: number
      estimated_min_days: number
      estimated_max_days: number
      desired_days: number
    }>
  }
  recommendations: RecommendationItem[]
  map_analysis: MapAnalysis
  shelf_life_prediction?: ShelfLifePrediction | null
  triggered_rules: Array<{ rule_code: string; name: string; rationale: string }>
  ml_metadata: {
    algorithm?: string
    data_source_type?: string
    scientific_validation_status?: string
    training_samples?: number
  }
  created_at: string
}

export interface RecommendationListItem {
  id: number
  food_name: string
  food_category: string
  processing_condition: string
  storage_type: string
  storage_temp_c: number
  desired_shelf_life_days: number
  top_material_code?: string | null
  top_material_name?: string | null
  top_compatibility_score: number
  created_at: string
}

export interface DashboardSummary {
  total_recommendations: number
  total_saved_products: number
  total_reports_generated: number
  catalog_materials_count: number
  catalog_foods_count: number
  most_recommended_materials: Array<{ code: string; count: number }>
  analyzed_categories: Array<{ category: string; count: number }>
  recent_sessions: Array<{
    id: number
    food_name: string
    food_category: string
    storage_type: string
    desired_shelf_life_days: number
    best_material_code: string
    best_compatibility_score: number
    created_at: string
  }>
  recent_reports: Array<{
    id: number
    session_id: number
    file_name: string
    file_size_bytes: number
    created_at: string
  }>
  saved_products: Array<{
    id: number
    name: string
    category_name: string
    payload_json: Record<string, unknown>
    created_at: string
  }>
}
