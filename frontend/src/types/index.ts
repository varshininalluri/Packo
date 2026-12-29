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

export interface SafetyGateInfo {
  is_blocked: boolean
  status: 'clear' | 'blocked' | 'conditional_declaration'
  aw_basis: 'measured_input' | 'commodity_literature_reference' | 'unknown_conservative_assumption'
  aw_used?: number | null
  aw_uncertainty_note?: string | null
  reason_code?: string | null
  headline?: string | null
  message?: string | null
  process_declaration_status?: string | null
  required_actions: string[]
  warnings: string[]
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
    best_material_code: string | null
    best_material_name: string | null
    best_compatibility_score: number
    safety_blocked?: boolean
    safety_gate?: SafetyGateInfo | null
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

export interface RuleTraceEntry {
  rule_code: string
  delta: number
  weight_scale: number
  outcome: 'bonus' | 'penalty' | 'neutral' | 'safety_disqualifier'
  reason: string
  source_property: string
  is_safety_disqualifier: boolean
}

export interface PropertyProvenanceEntry {
  property_name: string
  display_label: string
  value_display: string
  unit: string
  data_status: string
  is_verified_experimental: boolean
  test_condition?: {
    condition_name: string
    temperature_c?: number | null
    relative_humidity_pct?: number | null
    reference_thickness_um?: number | null
    test_standard?: string | null
  } | null
  reference?: {
    citation_key: string
    authors: string
    publication_year?: number | null
    title: string
    publisher_or_journal?: string | null
    url_or_doi?: string | null
  } | null
  notes?: string | null
}

export interface CandidateSummaryItem {
  material_id: number
  material_code: string
  material_name: string
  material_category: string
  rank_of_all: number
  candidate_status: 'recommended_top5' | 'alternative_ranked' | 'safety_disqualified'
  compatibility_score: number
  score_gap_vs_top: number
  rule_score: number
  raw_unclamped_rule_score: number
  ml_trained_for_material: boolean
  has_safety_disqualifier: boolean
  catalog_differs_from_snapshot?: boolean | null
  primary_issue?: string | null
}

export interface CurrentCatalogInfo {
  source_for_this_explanation: 'historical_snapshot' | 'current_catalog'
  exists_in_current_catalog: boolean
  differs_from_snapshot?: boolean | null
  changed_fields: string[]
  current_updated_at?: string | null
  current_recyclability_score?: number | null
  current_cost_per_kg_usd?: number | null
  current_assumed_unit_weight_g?: number | null
  current_otr_display?: string | null
  current_wvtr_display?: string | null
  current_data_source_status?: string | null
}

export interface SessionCandidatesResponse {
  session_id: number
  safety_blocked: boolean
  safety_gate?: SafetyGateInfo | null
  reproducibility_status:
    | 'exact_historical_snapshot'
    | 'partial_historical_snapshot'
    | 'legacy_session_current_settings'
    | 'safety_blocked_session'
  scoring_reproducibility?:
    | 'exact_snapshot'
    | 'partial_snapshot_current_catalog'
    | 'current_settings_and_catalog'
    | 'not_applicable_blocked'
  provenance_reproducibility?: 'exact_snapshot' | 'current_catalog' | 'not_applicable_blocked'
  snapshot_version?: number | null
  reproducibility_note: string
  weights_differ_from_current?: boolean
  catalog_differs_from_current?: boolean | null
  catalog_drift_material_codes?: string[]
  total_materials_evaluated?: number
  candidates: CandidateSummaryItem[]
  safety_disqualified_candidates: CandidateSummaryItem[]
}

export interface CandidateExplanationResponse {
  session_id: number
  safety_blocked: boolean
  safety_gate?: SafetyGateInfo | null
  reproducibility_status:
    | 'exact_historical_snapshot'
    | 'partial_historical_snapshot'
    | 'legacy_session_current_settings'
    | 'safety_blocked_session'
  scoring_reproducibility?:
    | 'exact_snapshot'
    | 'partial_snapshot_current_catalog'
    | 'current_settings_and_catalog'
    | 'not_applicable_blocked'
  provenance_reproducibility?: 'exact_snapshot' | 'current_catalog' | 'not_applicable_blocked'
  snapshot_version?: number | null
  reproducibility_note: string
  weights_differ_from_current?: boolean
  catalog_differs_from_current?: boolean | null
  rule_weights_used?: Record<string, number>
  ml_metadata_used?: Record<string, unknown>
  current_catalog_info?: CurrentCatalogInfo
  top_material?: {
    material_id: number
    material_code: string
    material_name: string
    compatibility_score: number
    rule_score: number
  }
  material?: {
    material_id: number
    material_code: string
    material_name: string
    material_category: string
    composition: string
    rank_of_all: number
    candidate_status: 'recommended_top5' | 'alternative_ranked' | 'safety_disqualified'
    compatibility_score: number
    rule_score: number
    base_rule_score: number
    raw_unclamped_rule_score: number
    rule_clamped_delta: number
    rule_was_clamped: boolean
    clamp_explanation?: string | null
    ml_signal_score?: number | null
    ml_trained_for_material: boolean
    sustainability_score: number
    cost_score: number
    estimated_cost_per_1000_usd: number
    raw_weighted_score: number
    compat_clamp_delta: number
    weights_applied: Record<string, number>
    component_contributions: {
      rule_points: number
      ml_points?: number | null
      sustainability_points: number
      cost_points: number
      recyclability_penalty: number
      disqualified_cap_delta: number
    }
    rule_trace: RuleTraceEntry[]
    bonuses: RuleTraceEntry[]
    ranking_penalties: RuleTraceEntry[]
    safety_disqualifiers: Array<{
      rule_code: string
      reason: string
      source_property: string
    }>
    has_safety_disqualifier: boolean
    disqualified_warning?: string | null
    reasons: string[]
    limitations: string[]
    property_provenance: PropertyProvenanceEntry[]
    provenance_warnings: string[]
  }
  deltas_vs_top?: {
    compatibility_score_delta: number
    rule_score_delta: number
    sustainability_score_delta: number
    cost_score_delta: number
    ml_signal_delta?: number | null
  }
  barrier_gaps?: Array<{
    parameter: string
    target_requirement: string
    material_value: string
    barrier_level: string
  }>
  math_consistency_check?: {
    base_rule_score: number
    sum_of_rule_deltas: number
    raw_unclamped_rule_score: number
    final_clamped_rule_score: number
    clamped_delta: number
  }
}

export interface WhatIfVariableSpec {
  key: string
  label: string
  group: string
  data_type: 'float' | 'int' | 'enum' | 'bool'
  unit?: string | null
  nullable: boolean
  min_value?: number | null
  max_value?: number | null
  exclusive_min: boolean
  allowed_values?: string[] | null
  description: string
  affects_ml_signal: boolean
}

export interface WhatIfTop5Item {
  rank: number
  baseline_rank?: number | null
  rank_change?: number | null
  material_id: number
  material_code: string
  material_name: string
  baseline_compatibility_score?: number | null
  compatibility_score: number
  score_delta?: number | null
  rule_score: number
  baseline_cost_per_1000_usd?: number | null
  estimated_cost_per_1000_usd: number
  cost_delta_per_1000_usd?: number | null
  baseline_sustainability_score?: number | null
  sustainability_score: number
  sustainability_delta?: number | null
  has_safety_disqualifier: boolean
  change_type?:
    | 'newly_unblocked'
    | 'newly_safety_disqualified'
    | 'became_eligible_again'
    | 'score_changed'
    | 'rank_shifted_by_peers'
    | 'unchanged'
}

export interface WhatIfShelfLifeSummary {
  baseline_shelf_life_days?: number | null
  estimated_min_days?: number | null
  estimated_max_days?: number | null
  estimated_midpoint_days?: number | null
  desired_shelf_life_days?: number | null
  meets_target: boolean
  phase_boundary_warning?: string | null
  confidence_note?: string | null
}

export interface ScenarioConsistency {
  status: 'consistent' | 'inconsistent' | 'not_assessed'
  storage_type?: string | null
  storage_temp_c?: number | null
  expected_temp_range_c?: string | null
  reason: string
  engineering_assumption_note: string
}

export type RankingValidity =
  | 'valid'
  | 'diagnostic_only_inconsistent'
  | 'diagnostic_only_unassessed'
  | 'not_applicable_blocked'

export interface WhatIfScenarioResult {
  variable: string
  original_value: unknown
  scenario_value: unknown
  original_safety_status: string
  scenario_safety_status: string
  safety_blocked: boolean
  safety_gate: SafetyGateInfo
  consistency: ScenarioConsistency
  ranking_validity: RankingValidity
  diagnostic_only: boolean
  recommendations: WhatIfTop5Item[]
  newly_disqualified_materials: Array<{
    material_code: string
    material_name: string
    baseline_rank?: number | null
    baseline_score: number
    scenario_score: number
    reasons: string[]
  }>
  newly_eligible_materials: Array<{
    material_code: string
    material_name: string
    baseline_rank?: number | null
    scenario_rank?: number | null
    baseline_score: number
    scenario_score: number
  }>
  shelf_life_comparison?: {
    baseline?: WhatIfShelfLifeSummary | null
    scenario: WhatIfShelfLifeSummary
    midpoint_delta_days?: number | null
    disclaimer: string
  } | null
  warnings: string[]
  limitations: string[]
  top_material_changed: boolean
  top_material_code?: string | null
  baseline_top_material_code?: string | null
}

export interface WhatIfResponse {
  session_id: number
  ephemeral: boolean
  ephemeral_notice: string
  reproducibility_status:
    | 'exact_historical_snapshot'
    | 'partial_historical_snapshot'
    | 'legacy_session_current_settings'
  snapshot_version?: number | null
  reproducibility_note: string
  variable: WhatIfVariableSpec
  original_value: unknown
  baseline: {
    safety_blocked: boolean
    safety_status: string
    safety_gate: SafetyGateInfo
    consistency: ScenarioConsistency
    ranking_validity: RankingValidity
    diagnostic_only: boolean
    recommendations: WhatIfTop5Item[]
    shelf_life?: WhatIfShelfLifeSummary | null
  }
  scenarios: WhatIfScenarioResult[]
  score_disclaimer: string
}

export interface ExperimentalImportBatch {
  id: number
  batch_code: string
  original_filename: string
  content_format: 'csv' | 'json'
  content_sha256: string
  file_size_bytes: number
  uploaded_by_user_id?: number | null
  source_organization?: string | null
  source_reference?: string | null
  status: string
  total_rows: number
  valid_complete_rows: number
  valid_incomplete_rows: number
  invalid_rows: number
  duplicate_rows: number
  approved_rows: number
  rejected_rows: number
  notes?: string | null
  created_at: string
  updated_at: string
  review_disclaimer: string
}

export interface ExperimentalDataRecord {
  id: number
  batch_id: number
  row_number: number
  material_id?: number | null
  material_code?: string | null
  material_name?: string | null
  food_category?: string | null
  property_name?: string | null
  raw_payload_json: Record<string, unknown>
  normalized_value?: number | null
  normalized_unit?: string | null
  conversion_factor_applied?: number | null
  test_standard?: string | null
  test_temperature_c?: number | null
  test_relative_humidity_pct?: number | null
  thickness_um?: number | null
  sample_id?: string | null
  experiment_group_id?: string | null
  replicate_id?: string | null
  measurement_date?: string | null
  lab_organization?: string | null
  source_reference?: string | null
  measurement_uncertainty?: string | null
  notes?: string | null
  data_origin: string
  is_duplicate: boolean
  duplicate_of_record_id?: number | null
  validation_status: 'invalid' | 'valid_incomplete' | 'valid_for_review'
  validation_errors: string[]
  validation_warnings: string[]
  missing_fields: string[]
  eligibility_note?: string | null
  review_status: 'pending_review' | 'approved' | 'rejected'
  reviewed_by_user_id?: number | null
  reviewed_at?: string | null
  review_reason?: string | null
  created_at: string
  updated_at: string
}

export interface DataAuditLogEntry {
  id: number
  entity_type: string
  entity_id: number
  batch_id?: number | null
  action: string
  actor_user_id?: number | null
  reason?: string | null
  before_json?: Record<string, unknown> | null
  after_json?: Record<string, unknown> | null
  created_at: string
}

export interface PropertyEligibilityItem {
  property_name: string
  display_label: string
  canonical_unit: string
  task_type?: 'continuous_regression'
  material_coverage_note?: string
  status: 'eligible_preliminary' | 'ineligible'
  preliminary_eligibility_status?: 'eligible_preliminary' | 'ineligible'
  scientific_validation_readiness?: 'not_established'
  thresholds: {
    min_eligible_records: number
    min_independent_groups: number
    min_material_classes: number
    min_groups_per_class: number
    max_imbalance_ratio_warning: number
    max_duplicate_rate_warning: number
  }
  counts: {
    total_records: number
    approved_records: number
    eligible_records: number
    ineligible_records: number
    independent_groups: number
    material_classes: number
    classes_with_min_groups: number
    duplicate_or_near_duplicate_approved: number
  }
  duplicate_rate: number
  class_distribution: Record<string, number>
  groups_per_class: Record<string, number>
  imbalance_ratio?: number | null
  units_present: string[]
  test_condition_coverage: Record<string, number>
  blocking_reasons: string[]
  warnings: string[]
  disclaimer: string
}

export interface ExperimentalQualitySummary {
  total_batches: number
  funnel_counts: {
    imported: number
    schema_valid: number
    admin_approved: number
    scientifically_reviewable: number
    ml_task_eligible: number
  }
  review_counts: { pending_review: number; approved: number; rejected: number }
  validation_counts: { valid_for_review: number; valid_incomplete: number; invalid: number }
  eligibility_counts: { eligible: number; ineligible: number }
  duplicate_stats: { exact_duplicates: number; near_duplicate_records: number }
  independent_groups_total: number
  insufficiently_documented_independence_count: number
  material_class_distribution: Record<string, number>
  property_distribution: Record<string, number>
  missing_condition_warnings: Record<string, number>
  property_eligibility: PropertyEligibilityItem[]
  disclaimer: string
}

export interface ExperimentalRecordQuality {
  record_id: number
  batch_id: number
  row_number: number
  material_code?: string | null
  property_name?: string | null
  normalized_value?: number | null
  normalized_unit?: string | null
  validation_status: string
  review_status: string
  is_duplicate: boolean
  near_duplicate_record_ids: number[]
  group_key?: string | null
  independence_basis: string
  is_independent_documented: boolean
  eligibility_status: 'eligible' | 'ineligible'
  hard_failures: string[]
  warnings: string[]
  missing_fields: string[]
}

export interface GroupedSplitPreview {
  property_name?: string
  is_feasible: boolean
  split_feasibility_status?: 'feasible' | 'infeasible'
  scientific_validation_readiness?: 'not_established'
  meets_preliminary_group_floor: boolean
  test_fraction_requested: number
  actual_test_record_fraction?: number
  seed: number
  atomic_unit_count?: number
  total_independent_groups?: number
  blocking_reasons: string[]
  material_classes_missing_from_test?: string[]
  material_classes_missing_from_train?: string[]
  train: {
    group_count: number
    record_count: number
    class_distribution: Record<string, number>
    group_keys: string[]
  }
  test: {
    group_count: number
    record_count: number
    class_distribution: Record<string, number>
    group_keys: string[]
  }
  leakage_check: {
    overlapping_group_keys: number
    overlapping_sample_identities?: number
    overlapping_near_dup_clusters?: number
    overlapping_near_dup_pairs: number
    overlapping_atomic_units: number
    passed: boolean
  }
  disclaimer: string
}

export interface ExperimentalTrainingReadinessItem {
  property_name: string
  display_label: string
  canonical_unit: string
  task_type: 'continuous_regression'
  training_status: 'ready_preliminary' | 'not_trainable'
  preliminary_eligibility_status: string
  split_feasibility_status: string
  scientific_validation_readiness: 'not_established'
  eligible_records: number
  independent_groups: number
  atomic_unit_count: number
  material_classes: number
  blocking_reasons: string[]
  warnings: string[]
}

export interface ExperimentalTrainingRunSummary {
  run_id: string
  property_name: string
  target_unit: string
  selected_algorithm: string
  beats_baseline_test: boolean
  test_metrics: { mae: number; rmse: number; r2: number | null; n_samples: number }
  baseline_test_metrics: { mae: number; rmse: number; r2: number | null; n_samples: number }
  is_active: false
  scientific_validation_readiness: 'not_established'
  created_at_utc: string
}

export interface ExperimentalTrainingReport {
  run_id: string
  property_name: string
  display_label: string
  target_unit: string
  task_type: 'continuous_regression'
  data_source_type: string
  is_active: false
  activation_status: string
  scientific_validation_readiness: string
  selected_model: {
    algorithm_key: string
    algorithm_label: string
    hyperparameters: Record<string, unknown>
    beats_baseline_cv: boolean
    beats_baseline_test: boolean
    improvement_note: string
  }
  cv_comparison: Array<{
    algorithm_key: string
    algorithm_label: string
    cv_folds: number
    mean_cv_mae: number
    std_cv_mae: number
    mean_cv_rmse: number
    std_cv_rmse: number
    mean_cv_r2: number | null
  }>
  test_metrics: { mae: number; rmse: number; r2: number | null; n_samples: number }
  baseline_test_metrics: { mae: number; rmse: number; r2: number | null; n_samples: number }
  mae_improvement_vs_baseline: number
  rmse_improvement_vs_baseline: number
  residual_diagnostics: {
    mean_residual: number
    std_residual: number
    median_residual: number
    min_residual: number
    max_residual: number
    p90_abs_error: number
  }
  slice_metrics_by_material: Record<string, { mae: number; rmse: number; r2: number | null; n_samples: number; small_sample_warning: boolean }>
  slice_metrics_by_lab: Record<string, { mae: number; rmse: number; r2: number | null; n_samples: number; small_sample_warning: boolean }>
  partition_summary: {
    original_independent_groups: number
    final_atomic_unit_count: number
    train_record_count: number
    train_group_count: number
    train_atomic_unit_count: number
    test_record_count: number
    test_group_count: number
    test_atomic_unit_count: number
  }
  disclaimer: string
}

export type FieldOrigin = 'default' | 'ai_extracted' | 'user_edited' | 'preset' | 'confirmed'

export interface AssistantStatusResponse {
  available: boolean
  model: string
  fallback_model?: string | null
  privacy_notice: string
  reason?: string | null
}

export interface DroppedFieldInfo {
  field: string
  reason: string
  evidence_quote?: string | null
}

export interface ExtractFormResponse {
  model: string
  fallback_used?: boolean
  attempts?: number
  extracted_fields: Record<string, unknown>
  evidence_quotes: Record<string, string>
  dropped_fields: DroppedFieldInfo[]
  missing_fields: string[]
  follow_up_questions: string[]
  warnings: string[]
  privacy_notice: string
  disclaimer: string
  latency_ms: number
}
