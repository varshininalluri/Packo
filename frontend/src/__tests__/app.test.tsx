import { describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { BrowserRouter, MemoryRouter, Route, Routes } from 'react-router-dom'
import { AuthProvider } from '../context/AuthContext'
import { LandingPage } from '../pages/LandingPage'
import { LoginPage } from '../pages/LoginPage'
import { ResultsPage } from '../pages/ResultsPage'
import { AssistantExtractBox } from '../components/AssistantExtractBox'
import { AnalyzePage, checkStorageTempConsistency } from '../pages/AnalyzePage'
import { ExperimentalDataSection } from '../components/ExperimentalDataSection'
import { ExperimentalQualityPanel } from '../components/ExperimentalQualityPanel'
import { ExperimentalTrainingPanel } from '../components/ExperimentalTrainingPanel'
import { WhatIfPanel } from '../components/WhatIfPanel'
import { WhyNotMaterialPanel } from '../components/WhyNotMaterialPanel'
import { assistantApi, experimentalDataApi, foodsApi, recommendationsApi } from '../services/api'
import { formatBytes, formatLevel } from '../utils/format'

describe('Packo Frontend Smoke Tests', () => {
  it('renders LandingPage headline and key CTAs', () => {
    render(
      <AuthProvider>
        <BrowserRouter>
          <LandingPage />
        </BrowserRouter>
      </AuthProvider>
    )
    expect(screen.getByText(/Intelligent/i)).toBeInTheDocument()
    expect(screen.getByText(/Start Free Analysis/i)).toBeInTheDocument()
    expect(screen.getByText(/Modified Atmosphere Packaging/i)).toBeInTheDocument()
  })

  it('renders LoginPage with form fields and demo credentials in dev mode', () => {
    render(
      <AuthProvider>
        <BrowserRouter>
          <LoginPage />
        </BrowserRouter>
      </AuthProvider>
    )
    expect(screen.getByLabelText(/Email address/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/Password/i)).toBeInTheDocument()
    expect(screen.getByText(/researcher@packsense\.ai/i)).toBeInTheDocument()
  })

  it('hides demo credentials on LoginPage outside development mode', async () => {
    vi.stubEnv('DEV', false)
    try {
      render(
        <AuthProvider>
          <BrowserRouter>
            <LoginPage />
          </BrowserRouter>
        </AuthProvider>
      )
      expect(screen.queryByText(/researcher@packsense\.ai/i)).not.toBeInTheDocument()
      expect(screen.queryByText(/User@PackSense2026!/i)).not.toBeInTheDocument()
    } finally {
      vi.unstubAllEnvs()
    }
  })

  it('renders safety-block banner on ResultsPage when safety_blocked is true', async () => {
    vi.spyOn(recommendationsApi, 'get').mockResolvedValueOnce({
      id: 99,
      food_name: 'Ambient Cooked Curry',
      food_category: 'Processed Foods',
      processing_condition: 'ready-to-eat',
      storage_type: 'ambient',
      storage_temp_c: 24,
      relative_humidity_pct: 60,
      desired_shelf_life_days: 30,
      input_payload: {},
      summary: {
        food_name: 'Ambient Cooked Curry',
        food_category: 'Processed Foods',
        processing_condition: 'ready-to-eat',
        storage_type: 'ambient',
        storage_temp_c: 24,
        relative_humidity_pct: 60,
        desired_shelf_life_days: 30,
        best_material_code: null,
        best_material_name: null,
        best_compatibility_score: 0,
        safety_blocked: true,
        safety_gate: {
          is_blocked: true,
          status: 'blocked',
          aw_basis: 'measured_input',
          aw_used: 0.96,
          headline: 'SAFETY BLOCK: Ambient Storage Unsafe for Low-Acid High-aw Food',
          message: 'Clostridium botulinum risk prevents ambient packaging recommendations.',
          required_actions: ['Switch storage type to Chilled or Frozen.'],
          warnings: ['CRITICAL SAFETY BLOCK'],
        },
        shelf_life_meets_target: false,
        why_recommended: {
          key_food_drivers: [],
          why_winner_won: '',
          winning_reasons: [],
          remaining_limitations: [],
          weights_used: {},
          score_disclaimer: '',
        },
        top5_shelf_life_comparison: [],
      },
      recommendations: [],
      map_analysis: {
        is_fresh_produce: false,
        map_suitable: false,
        recommended_mode: 'Blocked',
        gas_composition_note: '',
        required_film_otr_estimate: '',
        micro_perforation_needed: false,
        breathable_film_guidance: '',
        anaerobic_risks: [],
        missing_inputs: [],
        validation_status: 'Blocked',
      },
      shelf_life_prediction: null,
      triggered_rules: [],
      ml_metadata: {},
      created_at: new Date().toISOString(),
    })

    render(
      <MemoryRouter initialEntries={['/app/results/99']}>
        <Routes>
          <Route path="/app/results/:id" element={<ResultsPage />} />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText(/Safety Gate Blocked/i)).toBeInTheDocument()
      expect(screen.getByText(/Clostridium botulinum risk/i)).toBeInTheDocument()
      expect(screen.getByText(/Switch storage type to Chilled or Frozen/i)).toBeInTheDocument()
    })
    vi.restoreAllMocks()
  })

  it('renders WhyNotMaterialPanel with safety-disqualified separation, clamping math, and provenance badges', async () => {
    vi.spyOn(recommendationsApi, 'candidates').mockResolvedValueOnce({
      session_id: 42,
      safety_blocked: false,
      reproducibility_status: 'exact_historical_snapshot',
      scoring_reproducibility: 'exact_snapshot',
      provenance_reproducibility: 'exact_snapshot',
      snapshot_version: 2,
      reproducibility_note: 'Reproduced from immutable snapshot.',
      weights_differ_from_current: true,
      catalog_differs_from_current: true,
      catalog_drift_material_codes: ['ALU_FOIL'],
      total_materials_evaluated: 20,
      candidates: [
        {
          material_id: 1,
          material_code: 'MICRO_PERF',
          material_name: 'Micro-Perforated Film',
          material_category: 'Active / Breathable Films',
          rank_of_all: 1,
          candidate_status: 'recommended_top5',
          compatibility_score: 88.2,
          score_gap_vs_top: 0,
          rule_score: 94.0,
          raw_unclamped_rule_score: 94.0,
          ml_trained_for_material: true,
          has_safety_disqualifier: false,
          primary_issue: null,
        },
      ],
      safety_disqualified_candidates: [
        {
          material_id: 7,
          material_code: 'ALU_FOIL',
          material_name: 'Aluminum Foil',
          material_category: 'Metal & Barrier Foils',
          rank_of_all: 20,
          candidate_status: 'safety_disqualified',
          compatibility_score: 21.5,
          score_gap_vs_top: -66.7,
          rule_score: 10.0,
          raw_unclamped_rule_score: -5.0,
          ml_trained_for_material: true,
          has_safety_disqualifier: true,
          primary_issue: 'Risk of anaerobic respiration in living fresh produce.',
        },
      ],
    })

    vi.spyOn(recommendationsApi, 'explain').mockResolvedValueOnce({
      session_id: 42,
      safety_blocked: false,
      reproducibility_status: 'exact_historical_snapshot',
      scoring_reproducibility: 'exact_snapshot',
      provenance_reproducibility: 'exact_snapshot',
      snapshot_version: 2,
      reproducibility_note: 'Reproduced from immutable snapshot.',
      weights_differ_from_current: true,
      catalog_differs_from_current: true,
      current_catalog_info: {
        source_for_this_explanation: 'historical_snapshot',
        exists_in_current_catalog: true,
        differs_from_snapshot: true,
        changed_fields: ['recyclability_score', 'property:otr'],
        current_recyclability_score: 40,
        current_cost_per_kg_usd: 9.5,
        current_otr_display: '0–0.1 cm³/m²·day·atm',
        current_wvtr_display: '0–0.1 g/m²·day',
      },
      top_material: {
        material_id: 1,
        material_code: 'MICRO_PERF',
        material_name: 'Micro-Perforated Film',
        compatibility_score: 88.2,
        rule_score: 94.0,
      },
      material: {
        material_id: 7,
        material_code: 'ALU_FOIL',
        material_name: 'Aluminum Foil',
        material_category: 'Metal & Barrier Foils',
        composition: 'Annealed aluminum alloy',
        rank_of_all: 20,
        candidate_status: 'safety_disqualified',
        compatibility_score: 21.5,
        rule_score: 0.0,
        base_rule_score: 52.0,
        raw_unclamped_rule_score: -5.0,
        rule_clamped_delta: 5.0,
        rule_was_clamped: true,
        clamp_explanation: 'Rule score was clamped from -5 to 0 (adjustment +5) to stay within the 0–100 scale.',
        ml_signal_score: 20.0,
        ml_trained_for_material: true,
        sustainability_score: 60.0,
        cost_score: 48.0,
        estimated_cost_per_1000_usd: 42.0,
        raw_weighted_score: 21.5,
        compat_clamp_delta: 0.0,
        weights_applied: {
          food_science_rules: 0.62,
          ml_demo_signal: 0.13,
          sustainability: 0.13,
          cost: 0.12,
        },
        component_contributions: {
          rule_points: 0.0,
          ml_points: 2.6,
          sustainability_points: 7.8,
          cost_points: 5.76,
          recyclability_penalty: 0.0,
          disqualified_cap_delta: 0.0,
        },
        rule_trace: [
          {
            rule_code: 'R04_FRESH_PRODUCE_RESPIRATION',
            delta: -42.0,
            weight_scale: 1.0,
            outcome: 'safety_disqualifier',
            reason: 'Impermeable structure is NOT appropriate for fresh respiring produce.',
            source_property: 'code=ALU_FOIL, breathable_or_perforated=false',
            is_safety_disqualifier: true,
          },
        ],
        bonuses: [],
        ranking_penalties: [],
        safety_disqualifiers: [
          {
            rule_code: 'R04_FRESH_PRODUCE_RESPIRATION',
            reason: 'Risk of anaerobic respiration, ethanol fermentation, off-odors, and tissue injury.',
            source_property: 'code=ALU_FOIL',
          },
        ],
        has_safety_disqualifier: true,
        reasons: [],
        limitations: [],
        property_provenance: [
          {
            property_name: 'otr',
            display_label: 'OTR',
            value_display: '0–0.05 cm³/m²·day·atm',
            unit: 'cm³/m²·day·atm',
            data_status: 'sourced_typical',
            is_verified_experimental: false,
            test_condition: {
              condition_name: 'Standard',
              temperature_c: 23,
              relative_humidity_pct: 0,
              reference_thickness_um: 12,
              test_standard: 'ASTM D3985',
            },
            reference: {
              citation_key: 'REF1',
              authors: 'Robertson, G. L.',
              publication_year: 2016,
              title: 'Food Packaging Principles',
            },
          },
        ],
        provenance_warnings: [],
      },
      deltas_vs_top: {
        compatibility_score_delta: -66.7,
        rule_score_delta: -94.0,
        sustainability_score_delta: -10.0,
        cost_score_delta: -12.0,
      },
      barrier_gaps: [
        {
          parameter: 'Sealability',
          target_requirement: 'Vented heat seal',
          material_value: 'Requires polymer heat-seal coating',
          barrier_level: 'sealability_profile',
        },
      ],
      math_consistency_check: {
        base_rule_score: 52.0,
        sum_of_rule_deltas: -57.0,
        raw_unclamped_rule_score: -5.0,
        final_clamped_rule_score: 0.0,
        clamped_delta: 5.0,
      },
    })

    render(<WhyNotMaterialPanel sessionId={42} />)

    await waitFor(() => {
      expect(screen.getByText(/Why Not This Material\?/i)).toBeInTheDocument()
      expect(screen.getByText(/Exact Historical Snapshot \(v2\)/i)).toBeInTheDocument()
      expect(screen.getByText(/Exact \(Weights \+ ML \+ Catalog\)/i)).toBeInTheDocument()
      expect(screen.getByText(/Immutable Session Snapshot/i)).toBeInTheDocument()
      expect(screen.getByText(/Historical Lock Active/i)).toBeInTheDocument()
      expect(screen.getByText(/Current Catalog Info \(Updated Since This Session/i)).toBeInTheDocument()
      expect(screen.getByText(/recyclability_score, property:otr/i)).toBeInTheDocument()
      expect(screen.getByText(/Safety Disqualified \(Not an Ordinary Alternative\)/i)).toBeInTheDocument()
      expect(screen.getByText(/Risk of anaerobic respiration, ethanol fermentation/i)).toBeInTheDocument()
      expect(screen.getByText(/Rule score was clamped from -5 to 0/i)).toBeInTheDocument()
      expect(screen.getByText(/Literature Typical \(Unverified Lot\)/i)).toBeInTheDocument()
      expect(screen.getByText(/Requires polymer heat-seal coating/i)).toBeInTheDocument()
    })
    vi.restoreAllMocks()
  })

  it('renders WhatIfPanel validation, comparison table, safety-blocked scenario, and error handling', async () => {
    vi.spyOn(recommendationsApi, 'whatIfVariables').mockResolvedValue([
      {
        key: 'storage_temp_c',
        label: 'Storage Temperature',
        group: 'Storage & Environment',
        data_type: 'float',
        unit: '°C',
        nullable: false,
        min_value: -40,
        max_value: 60,
        exclusive_min: false,
        allowed_values: null,
        description: 'Affects Q10 shelf-life scaling.',
        affects_ml_signal: true,
      },
      {
        key: 'storage_type',
        label: 'Storage Type',
        group: 'Storage & Environment',
        data_type: 'enum',
        unit: null,
        nullable: false,
        min_value: null,
        max_value: null,
        exclusive_min: false,
        allowed_values: ['ambient', 'chilled', 'frozen'],
        description: 'Re-evaluates the Phase 2 food-safety gate.',
        affects_ml_signal: true,
      },
    ])

    vi.spyOn(recommendationsApi, 'runWhatIf').mockResolvedValueOnce({
      session_id: 42,
      ephemeral: true,
      ephemeral_notice: 'Temporary What-If scenario only — the original saved analysis was NOT modified.',
      reproducibility_status: 'exact_historical_snapshot',
      snapshot_version: 2,
      reproducibility_note: 'Baseline uses immutable v2 snapshot.',
      variable: {
        key: 'storage_type',
        label: 'Storage Type',
        group: 'Storage & Environment',
        data_type: 'enum',
        unit: null,
        nullable: false,
        min_value: null,
        max_value: null,
        exclusive_min: false,
        allowed_values: ['ambient', 'chilled', 'frozen'],
        description: 'Re-evaluates the Phase 2 food-safety gate.',
        affects_ml_signal: true,
      },
      original_value: 'chilled',
      baseline: {
        safety_blocked: false,
        safety_status: 'clear',
        safety_gate: {
          is_blocked: false,
          status: 'clear',
          aw_basis: 'measured_input',
          required_actions: [],
          warnings: [],
        },
        consistency: {
          status: 'consistent',
          storage_type: 'chilled',
          storage_temp_c: 4,
          expected_temp_range_c: '0–8°C',
          reason: 'Consistent.',
          engineering_assumption_note: 'Engineering heuristic.',
        },
        ranking_validity: 'valid',
        diagnostic_only: false,
        recommendations: [],
        shelf_life: null,
      },
      scenarios: [
        {
          variable: 'storage_type',
          original_value: 'chilled',
          scenario_value: 'ambient',
          original_safety_status: 'clear',
          scenario_safety_status: 'blocked',
          safety_blocked: true,
          safety_gate: {
            is_blocked: true,
            status: 'blocked',
            aw_basis: 'measured_input',
            headline: 'SAFETY BLOCK: Ambient Storage Unsafe',
            message: 'Low-acid high-aw food requires refrigeration or validated sterilization.',
            required_actions: ['Keep chilled at ≤4°C.'],
            warnings: ['CRITICAL SAFETY BLOCK'],
          },
          consistency: {
            status: 'inconsistent',
            storage_type: 'ambient',
            storage_temp_c: 4,
            expected_temp_range_c: '15–30°C',
            reason: 'ambient at 4°C is outside heuristic band 15–30°C.',
            engineering_assumption_note: 'Engineering heuristic only.',
          },
          ranking_validity: 'not_applicable_blocked',
          diagnostic_only: false,
          recommendations: [],
          newly_disqualified_materials: [],
          newly_eligible_materials: [],
          shelf_life_comparison: null,
          warnings: [],
          limitations: [],
          top_material_changed: true,
          top_material_code: null,
          baseline_top_material_code: 'HDPE',
        },
        {
          variable: 'storage_type',
          original_value: 'chilled',
          scenario_value: 'frozen',
          original_safety_status: 'clear',
          scenario_safety_status: 'clear',
          safety_blocked: false,
          safety_gate: {
            is_blocked: false,
            status: 'clear',
            aw_basis: 'measured_input',
            required_actions: [],
            warnings: [],
          },
          consistency: {
            status: 'inconsistent',
            storage_type: 'frozen',
            storage_temp_c: 4,
            expected_temp_range_c: '≤ −10°C',
            reason: 'frozen at 4°C is outside heuristic band ≤ −10°C.',
            engineering_assumption_note: 'Engineering heuristic only.',
          },
          ranking_validity: 'diagnostic_only_inconsistent',
          diagnostic_only: true,
          recommendations: [
            {
              rank: 1,
              baseline_rank: 2,
              rank_change: 1,
              material_id: 3,
              material_code: 'VACUUM_STRUCT',
              material_name: 'Vacuum Pouch Structure',
              baseline_compatibility_score: 76.0,
              compatibility_score: 86.5,
              score_delta: 10.5,
              rule_score: 90.0,
              baseline_cost_per_1000_usd: 45.0,
              estimated_cost_per_1000_usd: 45.0,
              cost_delta_per_1000_usd: 0.0,
              baseline_sustainability_score: 52.0,
              sustainability_score: 52.0,
              sustainability_delta: 0.0,
              has_safety_disqualifier: false,
              change_type: 'score_changed',
            },
          ],
          newly_disqualified_materials: [],
          newly_eligible_materials: [],
          shelf_life_comparison: {
            baseline: { estimated_min_days: 10, estimated_max_days: 14, estimated_midpoint_days: 12, meets_target: true },
            scenario: { estimated_min_days: 80, estimated_max_days: 120, estimated_midpoint_days: 100, meets_target: true },
            midpoint_delta_days: 88,
            disclaimer: 'Estimate only.',
          },
          warnings: [],
          limitations: [],
          top_material_changed: true,
          top_material_code: 'VACUUM_STRUCT',
          baseline_top_material_code: 'HDPE',
        },
      ],
      score_disclaimer: 'Compatibility scores are not probabilities of safety, spoilage, or packaging failure.',
    })

    render(<WhatIfPanel sessionId={42} inputPayload={{ storage_temp_c: 4, storage_type: 'chilled' }} />)

    await waitFor(() => {
      expect(screen.getByText(/One-Input Sensitivity \/ What-If Analysis/i)).toBeInTheDocument()
      expect(screen.getByText(/Temporary Scenario — Does Not Modify Saved Analysis/i)).toBeInTheDocument()
    })

    // Client-side validation: out-of-range temperature rejected
    fireEvent.change(screen.getByLabelText(/Enter value for Storage Temperature/i), { target: { value: '120' } })
    fireEvent.click(screen.getByRole('button', { name: /Add Value/i }))
    expect(screen.getByRole('alert')).toHaveTextContent(/≤ 60/i)

    // Switch to Storage Type enum, select ambient & frozen, run
    fireEvent.change(screen.getByLabelText(/Select One Input Variable/i), { target: { value: 'storage_type' } })
    fireEvent.click(screen.getByRole('button', { name: /ambient/i }))
    fireEvent.click(screen.getByRole('button', { name: /frozen/i }))
    fireEvent.click(screen.getByRole('button', { name: /Run What-If Analysis/i }))

    await waitFor(() => {
      expect(screen.getByText(/SAFETY BLOCK: Ambient Storage Unsafe/i)).toBeInTheDocument()
      expect(screen.getByText(/Baseline Consistency: consistent/i)).toBeInTheDocument()
      expect(screen.getAllByText(/DIAGNOSTIC ONLY — Not Suitable for Decision-Making/i)).toHaveLength(2)
      expect(screen.getByText(/frozen at 4°C is outside heuristic band/i)).toBeInTheDocument()
      expect(screen.getByText(/VACUUM_STRUCT/i)).toBeInTheDocument()
      expect(screen.getByText(/\+10\.5/i)).toBeInTheDocument()
      expect(screen.getByText(/Score Changed/i)).toBeInTheDocument()
      expect(screen.getByText(/\+88 days/i)).toBeInTheDocument()
      expect(screen.getByText(/NOT probabilities of safety/i)).toBeInTheDocument()
    })

    vi.restoreAllMocks()
  })

  it('renders ExperimentalDataSection with governance notice, batch summary, validation, inspection, and audit log', async () => {
    vi.spyOn(experimentalDataApi, 'batches').mockResolvedValueOnce([
      {
        id: 1,
        batch_code: 'EXP-20261227-ABC123',
        original_filename: 'otr_lab_run.csv',
        content_format: 'csv',
        content_sha256: 'deadbeef1234',
        file_size_bytes: 512,
        status: 'import_has_invalid_rows',
        total_rows: 2,
        valid_complete_rows: 1,
        valid_incomplete_rows: 0,
        invalid_rows: 1,
        duplicate_rows: 0,
        approved_rows: 0,
        rejected_rows: 0,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
        review_disclaimer: 'Human approval does not imply ML readiness.',
      },
    ])
    vi.spyOn(experimentalDataApi, 'batchDetail').mockResolvedValueOnce({
      batch: {
        id: 1,
        batch_code: 'EXP-20261227-ABC123',
        original_filename: 'otr_lab_run.csv',
        content_format: 'csv',
        content_sha256: 'deadbeef1234',
        file_size_bytes: 512,
        status: 'import_has_invalid_rows',
        total_rows: 2,
        valid_complete_rows: 1,
        valid_incomplete_rows: 0,
        invalid_rows: 1,
        duplicate_rows: 0,
        approved_rows: 0,
        rejected_rows: 0,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
        review_disclaimer: 'Human approval does not imply ML readiness.',
      },
      records: [
        {
          id: 10,
          batch_id: 1,
          row_number: 1,
          material_code: 'PET',
          material_name: 'PET',
          property_name: 'otr',
          raw_payload_json: { measured_value: '2.0', unit: 'cm3/100in2_day' },
          normalized_value: 31.0,
          normalized_unit: 'cm3/m2_day_atm',
          test_standard: 'ASTM D3985',
          data_origin: 'imported_experimental',
          is_duplicate: false,
          validation_status: 'valid_for_review',
          validation_errors: [],
          validation_warnings: [],
          missing_fields: [],
          eligibility_note: 'Passed review schema checks.',
          review_status: 'pending_review',
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        },
        {
          id: 11,
          batch_id: 1,
          row_number: 2,
          material_code: 'LDPE',
          material_name: 'LDPE',
          property_name: 'otr',
          raw_payload_json: { measured_value: '5.0', unit: 'bad_unit' },
          data_origin: 'imported_experimental',
          is_duplicate: false,
          validation_status: 'invalid',
          validation_errors: ['Unit bad_unit is incompatible with OTR.'],
          validation_warnings: [],
          missing_fields: [],
          review_status: 'pending_review',
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        },
      ],
      audit_logs: [
        {
          id: 100,
          entity_type: 'import_batch',
          entity_id: 1,
          batch_id: 1,
          action: 'batch_imported',
          reason: 'Imported 2 rows from otr_lab_run.csv.',
          created_at: new Date().toISOString(),
        },
      ],
    })

    render(<ExperimentalDataSection />)

    await waitFor(() => {
      expect(screen.getByText(/Experimental Data Foundation \(Stage 3A/i)).toBeInTheDocument()
      expect(screen.getByText(/ML training readiness/i)).toBeInTheDocument()
      expect(screen.getAllByText(/EXP-20261227-ABC123/i).length).toBeGreaterThanOrEqual(1)
      expect(screen.getByText(/Unit bad_unit is incompatible/i)).toBeInTheDocument()
      expect(screen.getByText(/batch_imported/i)).toBeInTheDocument()
    })

    fireEvent.click(screen.getAllByRole('button', { name: /Inspect/i })[0])
    await waitFor(() => {
      expect(screen.getByText(/Original Raw Payload \(Immutable\)/i)).toBeInTheDocument()
      expect(screen.getByText(/cm3\/100in2_day/i)).toBeInTheDocument()
    })

    vi.restoreAllMocks()
  })

  it('renders ExperimentalQualityPanel with funnel counts, eligibility reasons, and split preview', async () => {
    vi.spyOn(experimentalDataApi, 'qualitySummary').mockResolvedValueOnce({
      total_batches: 1,
      funnel_counts: {
        imported: 10,
        schema_valid: 9,
        admin_approved: 6,
        scientifically_reviewable: 4,
        ml_task_eligible: 3,
      },
      review_counts: { pending_review: 3, approved: 6, rejected: 1 },
      validation_counts: { valid_for_review: 5, valid_incomplete: 4, invalid: 1 },
      eligibility_counts: { eligible: 3, ineligible: 7 },
      duplicate_stats: { exact_duplicates: 1, near_duplicate_records: 2 },
      independent_groups_total: 2,
      insufficiently_documented_independence_count: 1,
      material_class_distribution: { PET: 6, LDPE: 4 },
      property_distribution: { otr: 10 },
      missing_condition_warnings: { test_relative_humidity_pct: 2 },
      property_eligibility: [
        {
          property_name: 'otr',
          display_label: 'Oxygen Transmission Rate (OTR)',
          canonical_unit: 'cm3/m2_day_atm',
          status: 'ineligible',
          thresholds: {
            min_eligible_records: 100,
            min_independent_groups: 10,
            min_material_classes: 3,
            min_groups_per_class: 2,
            max_imbalance_ratio_warning: 10,
            max_duplicate_rate_warning: 0.05,
          },
          counts: {
            total_records: 10,
            approved_records: 6,
            eligible_records: 3,
            ineligible_records: 7,
            independent_groups: 2,
            material_classes: 2,
            classes_with_min_groups: 1,
            duplicate_or_near_duplicate_approved: 1,
          },
          duplicate_rate: 0.167,
          class_distribution: { PET: 2, LDPE: 1 },
          groups_per_class: { PET: 1, LDPE: 1 },
          imbalance_ratio: 2.0,
          units_present: ['cm3/m2_day_atm'],
          test_condition_coverage: { test_standard: 1.0 },
          blocking_reasons: ['Only 3 eligible record(s) for otr; preliminary floor is 100.'],
          warnings: ['Duplicate rate exceeds 5%.'],
          disclaimer: 'Preliminary floors only.',
        },
      ],
      disclaimer: 'Human approval does NOT automatically imply ML training eligibility.',
    })
    vi.spyOn(experimentalDataApi, 'qualityRecords').mockResolvedValueOnce([
      {
        record_id: 1,
        batch_id: 1,
        row_number: 1,
        material_code: 'PET',
        property_name: 'otr',
        normalized_value: 30,
        normalized_unit: 'cm3/m2_day_atm',
        validation_status: 'valid_for_review',
        review_status: 'approved',
        is_duplicate: false,
        near_duplicate_record_ids: [],
        group_key: 'exp_grp::lab::g1',
        independence_basis: 'explicit_experiment_group',
        is_independent_documented: true,
        eligibility_status: 'eligible',
        hard_failures: [],
        warnings: [],
        missing_fields: [],
      },
    ])
    vi.spyOn(experimentalDataApi, 'splitPreview').mockResolvedValueOnce({
      property_name: 'otr',
      is_feasible: false,
      meets_preliminary_group_floor: false,
      test_fraction_requested: 0.2,
      seed: 42,
      blocking_reasons: ['Only 2 independent atomic group(s) available.'],
      train: { group_count: 0, record_count: 0, class_distribution: {}, group_keys: [] },
      test: { group_count: 0, record_count: 0, class_distribution: {}, group_keys: [] },
      leakage_check: {
        overlapping_group_keys: 0,
        overlapping_near_dup_pairs: 0,
        overlapping_atomic_units: 0,
        passed: true,
      },
      disclaimer: 'Preview only.',
    })

    render(<ExperimentalQualityPanel />)

    await waitFor(() => {
      expect(screen.getByText(/Data Quality & Training Eligibility \(Stage 3B/i)).toBeInTheDocument()
      expect(screen.getByText(/Only 3 eligible record\(s\) for otr/i)).toBeInTheDocument()
      expect(screen.getByText(/exp_grp::lab::g1/i)).toBeInTheDocument()
    })

    fireEvent.click(screen.getByRole('button', { name: /Preview Split/i }))
    await waitFor(() => {
      expect(screen.getByText(/Split Infeasible/i)).toBeInTheDocument()
      expect(screen.getByText(/PASSED \(0 overlap\)/i)).toBeInTheDocument()
    })

    vi.restoreAllMocks()
  })

  it('renders ExperimentalTrainingPanel with not-trainable readiness and inactive isolation notice', async () => {
    vi.spyOn(experimentalDataApi, 'trainingReadiness').mockResolvedValueOnce([
      {
        property_name: 'otr',
        display_label: 'Oxygen Transmission Rate (OTR)',
        canonical_unit: 'cm3/m2_day_atm',
        task_type: 'continuous_regression',
        training_status: 'not_trainable',
        preliminary_eligibility_status: 'ineligible',
        split_feasibility_status: 'infeasible',
        scientific_validation_readiness: 'not_established',
        eligible_records: 0,
        independent_groups: 0,
        atomic_unit_count: 0,
        material_classes: 0,
        blocking_reasons: ['Only 0 eligible record(s) for otr; preliminary floor is 100.'],
        warnings: [],
      },
    ])
    vi.spyOn(experimentalDataApi, 'trainingRuns').mockResolvedValueOnce([])

    render(<ExperimentalTrainingPanel />)

    await waitFor(() => {
      expect(screen.getByText(/Experimental Model Training & Evaluation \(Stage 3C/i)).toBeInTheDocument()
      expect(screen.getByText(/Not Trainable/i)).toBeInTheDocument()
      expect(screen.getByText(/Only 0 eligible record\(s\) for otr/i)).toBeInTheDocument()
      expect(screen.getByRole('button', { name: /Train/i })).toBeDisabled()
      expect(screen.getByText(/is_active=false/i)).toBeInTheDocument()
    })

    vi.restoreAllMocks()
  })

  it('formats engineering levels and file sizes cleanly', () => {
    expect(formatLevel('very_high')).toBe('Very High')
    expect(formatBytes(2048)).toBe('2.0 KB')
  })

  it('renders AssistantExtractBox privacy notice, evidence quotes, dropped fields, and applies checked fields only', async () => {
    vi.spyOn(assistantApi, 'status').mockResolvedValueOnce({
      available: true,
      model: 'gemma-4-31b-it',
      privacy_notice:
        "Your product description is sent to Google's Gemini/Gemma API. Do not enter confidential details.",
    })
    vi.spyOn(assistantApi, 'extractForm').mockResolvedValueOnce({
      model: 'gemma-4-31b-it',
      extracted_fields: {
        food_name: 'Strawberries',
        storage_temp_c: 4,
      },
      evidence_quotes: {
        food_name: 'Fresh strawberries',
        storage_temp_c: 'at 4 C',
      },
      dropped_fields: [
        {
          field: 'ph_value',
          reason: 'Dropped because the supporting words were not found verbatim in your description.',
          evidence_quote: 'pH 3.4',
        },
      ],
      missing_fields: ['water_activity', 'desired_shelf_life_days'],
      follow_up_questions: ['What is the measured water activity (aw, 0–1)?'],
      warnings: ['1 extracted value(s) were automatically dropped.'],
      privacy_notice: "Your product description is sent to Google's Gemini/Gemma API.",
      disclaimer: 'AI extraction only pre-fills editable inputs.',
      latency_ms: 1400,
    })

    const onApply = vi.fn()
    render(<AssistantExtractBox onApplyFields={onApply} />)

    await waitFor(() => {
      expect(screen.getByText(/sent to Google's Gemini\/Gemma API/i)).toBeInTheDocument()
      expect(screen.getByText(/Do not enter confidential details/i)).toBeInTheDocument()
    })

    fireEvent.change(screen.getByLabelText(/Product description/i), {
      target: { value: 'Fresh strawberries stored chilled at 4 C.' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Extract Fields/i }))

    await waitFor(() => {
      expect(screen.getByText(/Review Extracted Values \(2 grounded\)/i)).toBeInTheDocument()
      expect(screen.getByText('“Fresh strawberries”')).toBeInTheDocument()
      expect(screen.getByText('“at 4 C”')).toBeInTheDocument()
      expect(screen.getByText(/Dropped ungrounded value\(s\) \(1\)/i)).toBeInTheDocument()
    })

    // Uncheck storage_temp_c so only food_name is applied
    fireEvent.click(screen.getByLabelText(/Storage Temperature/i))
    fireEvent.click(screen.getByRole('button', { name: /Apply Selected Values to Form/i }))

    expect(onApply).toHaveBeenCalledTimes(1)
    expect(onApply).toHaveBeenCalledWith({ food_name: 'Strawberries' }, [])
    vi.restoreAllMocks()
  })

  it('tracks Default, From description, and Edited origin badges on AnalyzePage', async () => {
    vi.spyOn(foodsApi, 'categories').mockResolvedValueOnce([])
    vi.spyOn(foodsApi, 'list').mockResolvedValueOnce([])
    vi.spyOn(assistantApi, 'status').mockResolvedValueOnce({
      available: true,
      model: 'gemma-4-31b-it',
      privacy_notice: "Your product description is sent to Google's API. Do not enter confidential details.",
    })
    vi.spyOn(assistantApi, 'extractForm').mockResolvedValueOnce({
      model: 'gemma-4-31b-it',
      extracted_fields: {
        food_name: 'Blueberries',
        storage_temp_c: 2,
      },
      evidence_quotes: {
        food_name: 'fresh blueberries',
        storage_temp_c: 'at 2 C',
      },
      dropped_fields: [],
      missing_fields: ['ph_value'],
      follow_up_questions: ['What is the measured pH value (0–14)?'],
      warnings: [],
      privacy_notice: "Your product description is sent to Google's API.",
      disclaimer: 'AI extraction only pre-fills editable inputs.',
      latency_ms: 900,
    })

    render(
      <MemoryRouter initialEntries={['/app/analyze']}>
        <AnalyzePage />
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText(/Field source legend/i)).toBeInTheDocument()
      expect(screen.getAllByText('Default').length).toBeGreaterThan(5)
    })

    fireEvent.change(screen.getByLabelText(/Product description/i), {
      target: { value: 'fresh blueberries kept at 2 C.' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Extract Fields/i }))

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Apply Selected Values to Form/i })).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Apply Selected Values to Form/i }))

    await waitFor(() => {
      expect(screen.getAllByText('From description').length).toBeGreaterThanOrEqual(3) // legend + 2 fields
    })

    // User manually edits food_name -> origin updates to Edited
    fireEvent.change(screen.getByPlaceholderText(/e\.g\., Strawberries, Roasted Almonds/i), {
      target: { value: 'Organic Blueberries' },
    })
    await waitFor(() => {
      expect(screen.getAllByText('Edited').length).toBeGreaterThanOrEqual(2) // legend + food_name
    })
    vi.restoreAllMocks()
  })

  it('shows unavailable state with Retry button and keeps Analyze form enabled on 503', async () => {
    vi.spyOn(foodsApi, 'categories').mockResolvedValueOnce([])
    vi.spyOn(foodsApi, 'list').mockResolvedValueOnce([])
    vi.spyOn(assistantApi, 'status').mockResolvedValueOnce({
      available: true,
      model: 'gemma-4-26b-a4b-it',
      fallback_model: 'gemma-4-31b-it',
      privacy_notice: "Your product description is sent to Google's API.",
    })
    const err503 = Object.assign(new Error('Service Unavailable'), {
      isAxiosError: true,
      response: {
        status: 503,
        data: { detail: 'Both the primary and fallback Gemma models are temporarily unavailable.' },
      },
    })
    vi.spyOn(assistantApi, 'extractForm').mockRejectedValueOnce(err503)

    render(
      <MemoryRouter initialEntries={['/app/analyze']}>
        <AnalyzePage />
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText(/Fallback: gemma-4-31b-it/i)).toBeInTheDocument()
    })

    fireEvent.change(screen.getByLabelText(/Product description/i), {
      target: { value: 'Fresh strawberries stored chilled at 4 C.' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Extract Fields/i }))

    await waitFor(() => {
      expect(screen.getByText(/AI assistant temporarily unavailable/i)).toBeInTheDocument()
      expect(screen.getByText(/No values were fabricated/i)).toBeInTheDocument()
      expect(screen.getByRole('button', { name: /Retry/i })).toBeEnabled()
      expect(screen.getByRole('button', { name: /Generate Packaging Recommendations/i })).toBeEnabled()
    })
    vi.restoreAllMocks()
  })

  it('shows loading state and fallback-used badge on AssistantExtractBox', async () => {
    vi.spyOn(assistantApi, 'status').mockResolvedValueOnce({
      available: true,
      model: 'gemma-4-26b-a4b-it',
      fallback_model: 'gemma-4-31b-it',
      privacy_notice: "Your product description is sent to Google's API.",
    })
    let resolveFn!: (v: unknown) => void
    const pending = new Promise((res) => {
      resolveFn = res
    })
    vi.spyOn(assistantApi, 'extractForm').mockReturnValueOnce(pending as Promise<never>)

    render(<AssistantExtractBox onApplyFields={vi.fn()} />)
    fireEvent.change(screen.getByLabelText(/Product description/i), {
      target: { value: 'Fresh blueberries stored chilled at 2 C.' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Extract Fields/i }))

    await waitFor(() => {
      expect(screen.getByRole('status')).toHaveTextContent(/Extracting explicitly stated fields/i)
    })

    resolveFn({
      model: 'gemma-4-31b-it',
      fallback_used: true,
      attempts: 3,
      extracted_fields: { food_name: 'Blueberries' },
      evidence_quotes: { food_name: 'Fresh blueberries' },
      dropped_fields: [],
      missing_fields: [],
      follow_up_questions: [],
      warnings: ['Primary model was temporarily unavailable; extraction completed using fallback model gemma-4-31b-it.'],
      privacy_notice: "Your product description is sent to Google's API.",
      disclaimer: 'AI extraction only pre-fills editable inputs.',
      latency_ms: 4200,
    })

    await waitFor(() => {
      expect(screen.getByText('Fallback used')).toBeInTheDocument()
      expect(screen.getByText(/3 attempts/i)).toBeInTheDocument()
    })
    vi.restoreAllMocks()
  })

  it('shows retrying hint after prolonged loading delay', async () => {
    vi.useFakeTimers()
    try {
      vi.spyOn(assistantApi, 'status').mockResolvedValueOnce({
        available: true,
        model: 'gemini-3.1-flash-lite',
        fallback_model: 'gemma-4-26b-a4b-it',
        privacy_notice: "Your product description is sent to Google's Generative Language API.",
      })
      let resolveFn!: (v: unknown) => void
      const pending = new Promise((res) => {
        resolveFn = res
      })
      vi.spyOn(assistantApi, 'extractForm').mockReturnValueOnce(pending as Promise<never>)

      await act(async () => {
        render(<AssistantExtractBox onApplyFields={vi.fn()} />)
      })
      await act(async () => {
        fireEvent.change(screen.getByLabelText(/Product description/i), {
          target: { value: 'Fresh cherries kept cold at 2 C.' },
        })
      })
      await act(async () => {
        fireEvent.click(screen.getByRole('button', { name: /Extract Fields/i }))
      })
      expect(screen.getByRole('status')).toHaveTextContent(/Extracting explicitly stated fields/i)

      await act(async () => {
        await vi.advanceTimersByTimeAsync(3600)
      })
      expect(screen.getByRole('status')).toHaveTextContent(/retrying or trying the fallback model/i)

      await act(async () => {
        resolveFn({
          model: 'gemini-3.1-flash-lite',
          fallback_used: false,
          attempts: 2,
          extracted_fields: { food_name: 'Cherries' },
          evidence_quotes: { food_name: 'Fresh cherries' },
          dropped_fields: [],
          missing_fields: [],
          follow_up_questions: [],
          warnings: [],
          privacy_notice: "Your product description is sent to Google's Generative Language API.",
          disclaimer: 'AI extraction only pre-fills editable inputs.',
          latency_ms: 4000,
        })
      })
    } finally {
      vi.useRealTimers()
      vi.restoreAllMocks()
    }
  })

  it('blocks AnalyzePage submission until required defaults are confirmed', async () => {
    vi.spyOn(foodsApi, 'categories').mockResolvedValueOnce([])
    vi.spyOn(foodsApi, 'list').mockResolvedValueOnce([])
    vi.spyOn(assistantApi, 'status').mockResolvedValueOnce({
      available: false,
      model: 'gemini-3.1-flash-lite',
      fallback_model: 'gemma-4-26b-a4b-it',
      privacy_notice: "Your product description is sent to Google's Generative Language API.",
      reason: 'Not configured.',
    })
    const analyzeSpy = vi.spyOn(recommendationsApi, 'analyze').mockResolvedValueOnce({ id: 123 } as never)

    render(
      <MemoryRouter initialEntries={['/app/analyze']}>
        <AnalyzePage />
      </MemoryRouter>
    )

    fireEvent.change(screen.getByPlaceholderText(/e\.g\., Strawberries, Roasted Almonds/i), {
      target: { value: 'Fresh Strawberries' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Generate Packaging Recommendations/i }))

    await waitFor(() => {
      expect(screen.getByText(/Please choose or confirm these product-specific defaults/i)).toBeInTheDocument()
      expect(analyzeSpy).not.toHaveBeenCalled()
    })

    fireEvent.click(screen.getByRole('button', { name: /Confirm defaults/i }))
    fireEvent.click(screen.getByRole('button', { name: /Generate Packaging Recommendations/i }))

    await waitFor(() => {
      expect(analyzeSpy).toHaveBeenCalledTimes(1)
    })
    vi.restoreAllMocks()
  })

  it('warns and blocks mismatched storage temperature vs storage type on AnalyzePage', async () => {
    expect(checkStorageTempConsistency('chilled', 30).consistent).toBe(false)
    expect(checkStorageTempConsistency('frozen', 5).consistent).toBe(false)
    expect(checkStorageTempConsistency('ambient', 2).consistent).toBe(false)
    expect(checkStorageTempConsistency('chilled', 4).consistent).toBe(true)
    expect(checkStorageTempConsistency('frozen', -18).consistent).toBe(true)
    expect(checkStorageTempConsistency('ambient', 22).consistent).toBe(true)

    vi.spyOn(foodsApi, 'categories').mockResolvedValueOnce([])
    vi.spyOn(foodsApi, 'list').mockResolvedValueOnce([])
    vi.spyOn(assistantApi, 'status').mockResolvedValueOnce({
      available: false,
      model: 'gemini-3.1-flash-lite',
      fallback_model: 'gemma-4-26b-a4b-it',
      privacy_notice: "Your product description is sent to Google's Generative Language API.",
      reason: 'Not configured.',
    })
    const analyzeSpy = vi.spyOn(recommendationsApi, 'analyze').mockResolvedValueOnce({ id: 124 } as never)

    render(
      <MemoryRouter initialEntries={['/app/analyze']}>
        <AnalyzePage />
      </MemoryRouter>
    )

    fireEvent.change(screen.getByPlaceholderText(/e\.g\., Strawberries, Roasted Almonds/i), {
      target: { value: 'Fresh Berries' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Confirm defaults/i }))
    const tempInput = screen.getByDisplayValue('4')
    fireEvent.change(tempInput, { target: { value: '30' } })

    await waitFor(() => {
      expect(screen.getByText(/Storage mismatch: 'chilled'/i)).toBeInTheDocument()
    })

    fireEvent.click(screen.getByRole('button', { name: /Generate Packaging Recommendations/i }))
    await waitFor(() => {
      expect(analyzeSpy).not.toHaveBeenCalled()
    })
    vi.restoreAllMocks()
  })

  it('keeps Analyze form usable when AI assistant is unavailable', async () => {
    vi.spyOn(foodsApi, 'categories').mockResolvedValueOnce([])
    vi.spyOn(foodsApi, 'list').mockResolvedValueOnce([])
    vi.spyOn(assistantApi, 'status').mockResolvedValueOnce({
      available: false,
      model: 'gemma-4-31b-it',
      privacy_notice: "Your product description is sent to Google's API.",
      reason: 'GEMMA_API_KEY is not configured.',
    })

    render(
      <MemoryRouter initialEntries={['/app/analyze']}>
        <AnalyzePage />
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText(/AI extraction is currently unavailable/i)).toBeInTheDocument()
      expect(screen.getByRole('button', { name: /Generate Packaging Recommendations/i })).toBeEnabled()
    })
    vi.restoreAllMocks()
  })
})
