import { useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle2, HelpCircle, History, Loader2, ShieldAlert, ShieldCheck } from 'lucide-react'
import { extractErrorMessage, recommendationsApi } from '../services/api'
import type {
  CandidateExplanationResponse,
  CandidateSummaryItem,
  SessionCandidatesResponse,
} from '../types'

interface WhyNotMaterialPanelProps {
  sessionId: number
}

function provenanceBadge(status: string, isVerified: boolean) {
  if (isVerified) {
    return {
      label: 'Experimentally Measured',
      cls: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    }
  }
  if (status === 'sourced_typical' || status === 'published_literature') {
    return {
      label: 'Literature Typical (Unverified Lot)',
      cls: 'bg-sky-50 text-sky-800 border-sky-200',
    }
  }
  if (status === 'estimated_range' || status === 'estimated_value') {
    return {
      label: 'Estimated Range (Validate)',
      cls: 'bg-amber-50 text-amber-800 border-amber-200',
    }
  }
  return {
    label: 'Unavailable / Porous',
    cls: 'bg-slate-100 text-slate-700 border-slate-300',
  }
}

export function WhyNotMaterialPanel({ sessionId }: WhyNotMaterialPanelProps) {
  const [catalog, setCatalog] = useState<SessionCandidatesResponse | null>(null)
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [explanation, setExplanation] = useState<CandidateExplanationResponse | null>(null)
  const [loadingList, setLoadingList] = useState(true)
  const [loadingDetail, setLoadingDetail] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    setLoadingList(true)
    setError('')
    setExplanation(null)
    recommendationsApi
      .candidates(sessionId)
      .then((res) => {
        if (!active) return
        setCatalog(res)
        // Prefer first safety-disqualified or first non-top-5 alternative so the user immediately sees diagnostic value
        const defaultPick =
          res.safety_disqualified_candidates[0] ||
          res.candidates.find((c) => c.candidate_status === 'alternative_ranked') ||
          res.candidates[0]
        if (defaultPick) {
          setSelectedId(defaultPick.material_id)
        }
      })
      .catch((err) => {
        if (!active) return
        setError(extractErrorMessage(err))
      })
      .finally(() => {
        if (active) setLoadingList(false)
      })
    return () => {
      active = false
    }
  }, [sessionId])

  useEffect(() => {
    if (!selectedId) return
    let active = true
    setLoadingDetail(true)
    setError('')
    recommendationsApi
      .explain(sessionId, selectedId)
      .then((res) => {
        if (!active) return
        setExplanation(res)
      })
      .catch((err) => {
        if (!active) return
        setError(extractErrorMessage(err))
      })
      .finally(() => {
        if (active) setLoadingDetail(false)
      })
    return () => {
      active = false
    }
  }, [sessionId, selectedId])

  if (loadingList) {
    return (
      <section className="card-surface p-6 flex items-center gap-2 text-sm text-slate-600">
        <Loader2 className="h-4 w-4 animate-spin text-[#14532d]" />
        Loading all 20 catalog material explanations...
      </section>
    )
  }

  if (error && !catalog) {
    return (
      <section className="card-surface p-6 border-red-200 bg-red-50 text-sm text-red-900">
        {error}
      </section>
    )
  }

  if (!catalog || catalog.safety_blocked) {
    return null
  }

  const top5 = catalog.candidates.filter((c) => c.candidate_status === 'recommended_top5')
  const alternatives = catalog.candidates.filter((c) => c.candidate_status === 'alternative_ranked')
  const disqualified = catalog.safety_disqualified_candidates

  const renderCandidateButton = (item: CandidateSummaryItem, variant: 'top5' | 'alt' | 'disq') => {
    const active = item.material_id === selectedId
    const baseStyle =
      variant === 'disq'
        ? active
          ? 'border-red-600 bg-red-100 text-red-950 ring-1 ring-red-300'
          : 'border-red-200 bg-red-50/70 text-red-900 hover:border-red-400'
        : variant === 'top5'
        ? active
          ? 'border-[#14532d] bg-[#ecfdf5] text-slate-900 ring-1 ring-emerald-300'
          : 'border-emerald-200 bg-white text-slate-800 hover:border-[#14532d]'
        : active
        ? 'border-[#0f766e] bg-teal-50 text-slate-900 ring-1 ring-teal-300'
        : 'border-slate-200 bg-white text-slate-800 hover:border-slate-400'

    return (
      <button
        key={item.material_id}
        type="button"
        onClick={() => setSelectedId(item.material_id)}
        className={`w-full text-left rounded-lg border px-3 py-2 text-xs transition cursor-pointer ${baseStyle}`}
      >
        <div className="flex items-center justify-between gap-2">
          <span className="font-bold truncate">{item.material_code}</span>
          {variant === 'disq' ? (
            <span className="rounded bg-red-700 px-1.5 py-0.5 text-[10px] font-bold uppercase text-white">
              Disq.
            </span>
          ) : (
            <span className="font-semibold tabular-nums">
              #{item.rank_of_all} · {item.compatibility_score.toFixed(1)}
            </span>
          )}
        </div>
        <div className="mt-0.5 text-[11px] opacity-80 truncate">{item.material_name}</div>
      </button>
    )
  }

  const mat = explanation?.material
  const math = explanation?.math_consistency_check

  return (
    <section className="card-surface p-6 space-y-5" aria-labelledby="why-not-heading">
      <div className="flex flex-col md:flex-row md:items-start justify-between gap-3 border-b border-slate-100 pb-4">
        <div>
          <h2 id="why-not-heading" className="text-lg font-bold text-slate-900 flex items-center gap-2">
            <HelpCircle className="h-5 w-5 text-[#0f766e]" />
            Why Not This Material? (All {catalog.total_materials_evaluated || 20} Catalog Materials)
          </h2>
          <p className="mt-1 text-xs text-slate-600">
            Inspect rule-by-rule deductions, clamping, ML inclusion, barrier gaps, and data provenance for any catalog material — without adding extra database result rows.
          </p>
        </div>
        <div
          className={`shrink-0 inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-[11px] font-semibold ${
            catalog.reproducibility_status === 'exact_historical_snapshot'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
              : catalog.reproducibility_status === 'partial_historical_snapshot'
              ? 'border-sky-200 bg-sky-50 text-sky-950'
              : 'border-amber-300 bg-amber-50 text-amber-950'
          }`}
        >
          <History className="h-3.5 w-3.5" />
          {catalog.reproducibility_status === 'exact_historical_snapshot'
            ? `Exact Historical Snapshot${catalog.snapshot_version ? ` (v${catalog.snapshot_version})` : ''}`
            : catalog.reproducibility_status === 'partial_historical_snapshot'
            ? 'Partial Snapshot (v1 — Current Catalog)'
            : 'Legacy Session (Current Settings)'}
        </div>
      </div>

      {/* Three-way reproducibility & current-catalog distinction strip */}
      <div className="grid gap-2.5 sm:grid-cols-3 text-[11px]">
        <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
          <div className="font-bold uppercase tracking-wider text-slate-500">Scoring Reproducibility</div>
          <div className="mt-0.5 font-semibold text-slate-900">
            {catalog.scoring_reproducibility === 'exact_snapshot'
              ? 'Exact (Weights + ML + Catalog)'
              : catalog.scoring_reproducibility === 'partial_snapshot_current_catalog'
              ? 'Partial (Weights + ML Only)'
              : 'Current Settings & Catalog'}
          </div>
        </div>
        <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
          <div className="font-bold uppercase tracking-wider text-slate-500">Property / Provenance Source</div>
          <div className="mt-0.5 font-semibold text-slate-900">
            {catalog.provenance_reproducibility === 'exact_snapshot'
              ? 'Immutable Session Snapshot'
              : 'Live Current Catalog'}
          </div>
        </div>
        <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
          <div className="font-bold uppercase tracking-wider text-slate-500">Current Catalog Status</div>
          <div className="mt-0.5 font-semibold text-slate-900">
            {catalog.weights_differ_from_current || catalog.catalog_differs_from_current
              ? 'Updated Since Session'
              : catalog.catalog_differs_from_current === false
              ? 'Matches Snapshot'
              : 'Live Catalog Used'}
          </div>
        </div>
      </div>

      {catalog.reproducibility_status === 'legacy_session_current_settings' && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
          <strong>Reproducibility Notice:</strong> {catalog.reproducibility_note}
        </div>
      )}

      {catalog.reproducibility_status === 'partial_historical_snapshot' && (
        <div className="rounded-lg border border-sky-300 bg-sky-50 p-3 text-xs text-sky-950">
          <strong>Partial Snapshot Notice (v1):</strong> {catalog.reproducibility_note}
        </div>
      )}

      {(catalog.weights_differ_from_current || catalog.catalog_differs_from_current) && (
        <div className="rounded-lg border border-sky-200 bg-sky-50 p-3 text-xs text-sky-950 space-y-0.5">
          <div>
            <strong>Historical Lock Active:</strong>{' '}
            {catalog.weights_differ_from_current ? 'Rule weights' : ''}
            {catalog.weights_differ_from_current && catalog.catalog_differs_from_current ? ' and ' : ''}
            {catalog.catalog_differs_from_current
              ? `catalog data (${catalog.catalog_drift_material_codes?.length || 0} material(s))`
              : ''}{' '}
            have changed since this session ran.
          </div>
          <div className="text-[11px] text-sky-900">
            Scores, costs, sustainability, properties, and provenance below replay the immutable snapshot saved with this session.
          </div>
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-12">
        {/* Left column: Material selector separated by status */}
        <div className="lg:col-span-4 space-y-4">
          {disqualified.length > 0 && (
            <div className="space-y-1.5">
              <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-red-800">
                <ShieldAlert className="h-3.5 w-3.5" />
                Safety-Disqualified ({disqualified.length})
              </div>
              <p className="text-[11px] text-red-800/80">
                Excluded from normal ranking due to critical safety/containment disqualifiers.
              </p>
              <div className="space-y-1.5">
                {disqualified.map((c) => renderCandidateButton(c, 'disq'))}
              </div>
            </div>
          )}

          <div className="space-y-1.5">
            <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[#14532d]">
              <ShieldCheck className="h-3.5 w-3.5" />
              Recommended Top 5 ({top5.length})
            </div>
            <div className="space-y-1.5">
              {top5.map((c) => renderCandidateButton(c, 'top5'))}
            </div>
          </div>

          {alternatives.length > 0 && (
            <div className="space-y-1.5">
              <div className="text-[11px] font-bold uppercase tracking-wider text-slate-600">
                Other Ranked Alternatives ({alternatives.length})
              </div>
              <div className="space-y-1.5 max-h-64 overflow-y-auto pr-1">
                {alternatives.map((c) => renderCandidateButton(c, 'alt'))}
              </div>
            </div>
          )}
        </div>

        {/* Right column: Selected material diagnostic explanation */}
        <div className="lg:col-span-8">
          {loadingDetail && (
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-8 flex items-center justify-center gap-2 text-sm text-slate-600">
              <Loader2 className="h-4 w-4 animate-spin text-[#14532d]" />
              Calculating transparent rule trace...
            </div>
          )}

          {!loadingDetail && error && (
            <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900">{error}</div>
          )}

          {!loadingDetail && !error && mat && explanation && (
            <div className="space-y-4">
              {/* Header */}
              <div
                className={`rounded-xl border p-4 ${
                  mat.has_safety_disqualifier
                    ? 'border-red-400 bg-red-50'
                    : mat.candidate_status === 'recommended_top5'
                    ? 'border-emerald-200 bg-emerald-50/50'
                    : 'border-slate-200 bg-slate-50'
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold rounded bg-slate-900 text-white px-2 py-0.5">
                        {mat.material_code}
                      </span>
                      <h3 className="text-base font-bold text-slate-900">{mat.material_name}</h3>
                      {mat.has_safety_disqualifier ? (
                        <span className="rounded-full bg-red-700 px-2.5 py-0.5 text-[11px] font-bold text-white">
                          Safety Disqualified (Not an Ordinary Alternative)
                        </span>
                      ) : (
                        <span className="rounded-full bg-slate-200 px-2.5 py-0.5 text-[11px] font-semibold text-slate-800">
                          Rank #{mat.rank_of_all} of {catalog.total_materials_evaluated || 20}
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-xs text-slate-600">{mat.composition}</p>
                  </div>
                  <div className="text-right">
                    <div className="text-2xl font-extrabold text-slate-900 tabular-nums">
                      {mat.compatibility_score.toFixed(1)}
                      <span className="text-xs font-normal text-slate-500">/100</span>
                    </div>
                    {explanation.deltas_vs_top && explanation.top_material && mat.material_id !== explanation.top_material.material_id && (
                      <div className="text-[11px] font-semibold text-slate-600 tabular-nums">
                        {explanation.deltas_vs_top.compatibility_score_delta >= 0 ? '+' : ''}
                        {explanation.deltas_vs_top.compatibility_score_delta.toFixed(1)} pts vs {explanation.top_material.material_code}
                      </div>
                    )}
                  </div>
                </div>
              </div>

              {/* Dedicated Safety Disqualifiers (never mixed with ranking penalties) */}
              {mat.has_safety_disqualifier && mat.safety_disqualifiers.length > 0 && (
                <div className="rounded-xl border-2 border-red-400 bg-red-50 p-4 space-y-2">
                  <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-red-900">
                    <ShieldAlert className="h-4 w-4 text-red-700" />
                    Critical Safety Disqualifiers
                  </div>
                  <ul className="space-y-1.5 text-xs text-red-950">
                    {mat.safety_disqualifiers.map((sd, idx) => (
                      <li key={`${sd.rule_code}-${idx}`} className="rounded border border-red-200 bg-white p-2.5">
                        <div className="font-bold text-red-900">{sd.rule_code}</div>
                        <div>{sd.reason}</div>
                        <div className="mt-0.5 text-[11px] text-slate-500">Evidence attribute: {sd.source_property}</div>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Score Transparency Breakdown */}
              <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-3">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700">
                  Score Transparency & Clamping Breakdown
                </h4>
                <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4 text-xs">
                  <div className="rounded-lg bg-slate-50 border border-slate-200 p-2.5">
                    <div className="text-slate-500">Base Rule Score</div>
                    <div className="font-bold text-slate-900 tabular-nums">{mat.base_rule_score.toFixed(1)}</div>
                  </div>
                  <div className="rounded-lg bg-slate-50 border border-slate-200 p-2.5">
                    <div className="text-slate-500">Raw Unclamped Rule</div>
                    <div className="font-bold text-slate-900 tabular-nums">{mat.raw_unclamped_rule_score.toFixed(2)}</div>
                  </div>
                  <div className="rounded-lg bg-slate-50 border border-slate-200 p-2.5">
                    <div className="text-slate-500">Final Clamped Rule</div>
                    <div className="font-bold text-slate-900 tabular-nums">{mat.rule_score.toFixed(1)}</div>
                  </div>
                  <div className="rounded-lg bg-slate-50 border border-slate-200 p-2.5">
                    <div className="text-slate-500">Clamping Adjustment</div>
                    <div className={`font-bold tabular-nums ${mat.rule_was_clamped ? 'text-amber-700' : 'text-slate-700'}`}>
                      {mat.rule_clamped_delta >= 0 ? '+' : ''}
                      {mat.rule_clamped_delta.toFixed(2)}
                    </div>
                  </div>
                </div>

                {math && (
                  <p className="text-[11px] text-slate-600 font-mono bg-slate-50 border border-slate-200 rounded px-3 py-1.5">
                    {math.base_rule_score.toFixed(1)} (base) {math.sum_of_rule_deltas >= 0 ? '+' : '−'}{' '}
                    {Math.abs(math.sum_of_rule_deltas).toFixed(2)} (rule deltas) = {math.raw_unclamped_rule_score.toFixed(2)} (raw) →{' '}
                    {math.final_clamped_rule_score.toFixed(1)} (clamped 0–100)
                  </p>
                )}

                {mat.clamp_explanation && (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-[11px] text-amber-950">
                    {mat.clamp_explanation}
                  </div>
                )}

                <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4 text-[11px]">
                  <div className="rounded border border-slate-200 p-2">
                    <div className="text-slate-500">Rules ({(mat.weights_applied.food_science_rules * 100).toFixed(1)}%)</div>
                    <div className="font-bold text-slate-900 tabular-nums">+{mat.component_contributions.rule_points.toFixed(2)} pts</div>
                  </div>
                  <div className="rounded border border-slate-200 p-2">
                    <div className="text-slate-500">
                      ML Demo ({(mat.weights_applied.ml_demo_signal * 100).toFixed(1)}%)
                    </div>
                    <div className="font-bold text-slate-900 tabular-nums">
                      {mat.ml_trained_for_material && mat.component_contributions.ml_points !== null && mat.component_contributions.ml_points !== undefined
                        ? `+${mat.component_contributions.ml_points.toFixed(2)} pts`
                        : 'Excluded (untrained)'}
                    </div>
                  </div>
                  <div className="rounded border border-slate-200 p-2">
                    <div className="text-slate-500">Sustainability ({(mat.weights_applied.sustainability * 100).toFixed(1)}%)</div>
                    <div className="font-bold text-slate-900 tabular-nums">+{mat.component_contributions.sustainability_points.toFixed(2)} pts</div>
                  </div>
                  <div className="rounded border border-slate-200 p-2">
                    <div className="text-slate-500">Cost ({(mat.weights_applied.cost * 100).toFixed(1)}%)</div>
                    <div className="font-bold text-slate-900 tabular-nums">+{mat.component_contributions.cost_points.toFixed(2)} pts</div>
                  </div>
                </div>

                {(mat.component_contributions.recyclability_penalty !== 0 ||
                  mat.component_contributions.disqualified_cap_delta !== 0) && (
                  <div className="text-[11px] text-slate-700 flex flex-wrap gap-3">
                    {mat.component_contributions.recyclability_penalty !== 0 && (
                      <span>
                        Recyclability preference penalty: <strong>{mat.component_contributions.recyclability_penalty.toFixed(1)} pts</strong>
                      </span>
                    )}
                    {mat.component_contributions.disqualified_cap_delta !== 0 && (
                      <span className="text-red-800">
                        Safety disqualification cap: <strong>{mat.component_contributions.disqualified_cap_delta.toFixed(2)} pts</strong> (capped at 32.0)
                      </span>
                    )}
                  </div>
                )}
              </div>

              {/* Ordinary Ranking Penalties & Bonuses */}
              <div className="grid gap-3 md:grid-cols-2">
                <div className="rounded-xl border border-amber-200 bg-amber-50/40 p-3.5 space-y-2">
                  <div className="text-xs font-bold uppercase tracking-wider text-amber-900 flex items-center gap-1.5">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    Ordinary Ranking Penalties ({mat.ranking_penalties.length})
                  </div>
                  {mat.ranking_penalties.length ? (
                    <ul className="space-y-1.5 text-xs">
                      {mat.ranking_penalties.map((p, i) => (
                        <li key={`${p.rule_code}-${i}`} className="rounded bg-white border border-amber-200 p-2">
                          <div className="flex justify-between font-semibold text-amber-950">
                            <span>{p.rule_code}</span>
                            <span className="tabular-nums">{p.delta.toFixed(1)}</span>
                          </div>
                          <div className="text-slate-700 mt-0.5">{p.reason}</div>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-xs text-slate-600">No ordinary non-safety penalties triggered.</p>
                  )}
                </div>

                <div className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-3.5 space-y-2">
                  <div className="text-xs font-bold uppercase tracking-wider text-[#14532d] flex items-center gap-1.5">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Positive Rule Bonuses ({mat.bonuses.length})
                  </div>
                  {mat.bonuses.length ? (
                    <ul className="space-y-1.5 text-xs">
                      {mat.bonuses.map((b, i) => (
                        <li key={`${b.rule_code}-${i}`} className="rounded bg-white border border-emerald-200 p-2">
                          <div className="flex justify-between font-semibold text-[#14532d]">
                            <span>{b.rule_code}</span>
                            <span className="tabular-nums">+{b.delta.toFixed(1)}</span>
                          </div>
                          <div className="text-slate-700 mt-0.5">{b.reason}</div>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-xs text-slate-600">No positive rule bonuses triggered.</p>
                  )}
                </div>
              </div>

              {/* Barrier Gaps Table */}
              {explanation.barrier_gaps && (
                <div className="overflow-x-auto">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 mb-2">
                    Target Requirement vs Material Property
                  </h4>
                  <table className="w-full text-xs border border-slate-200 rounded-lg overflow-hidden">
                    <thead>
                      <tr className="bg-slate-100 text-left text-[11px] font-semibold uppercase tracking-wider text-slate-600">
                        <th className="px-3 py-2">Parameter</th>
                        <th className="px-3 py-2">Target Requirement</th>
                        <th className="px-3 py-2">Material Property</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 bg-white">
                      {explanation.barrier_gaps.map((gap) => (
                        <tr key={gap.parameter}>
                          <td className="px-3 py-2 font-semibold text-slate-900">{gap.parameter}</td>
                          <td className="px-3 py-2 text-slate-700">{gap.target_requirement}</td>
                          <td className="px-3 py-2 font-medium text-slate-900">{gap.material_value}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {/* Scientific Property Provenance */}
              <div className="space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700">
                  Scientific Property Provenance
                </h4>
                <p className="text-[11px] text-slate-600">
                  Published literature ranges, estimated values, and unavailable entries are flagged explicitly and must not be treated as experimentally verified lot measurements.
                </p>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs border border-slate-200 rounded-lg overflow-hidden">
                    <thead>
                      <tr className="bg-slate-100 text-left text-[11px] font-semibold uppercase tracking-wider text-slate-600">
                        <th className="px-3 py-2">Property</th>
                        <th className="px-3 py-2">Value</th>
                        <th className="px-3 py-2">Provenance Status</th>
                        <th className="px-3 py-2">Test Conditions</th>
                        <th className="px-3 py-2">Source</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 bg-white">
                      {mat.property_provenance.map((p) => {
                        const badge = provenanceBadge(p.data_status, p.is_verified_experimental)
                        return (
                          <tr key={p.property_name}>
                            <td className="px-3 py-2 font-semibold text-slate-900">{p.display_label}</td>
                            <td className="px-3 py-2 font-mono text-slate-800">{p.value_display}</td>
                            <td className="px-3 py-2">
                              <span className={`inline-flex rounded-full border px-2 py-0.5 text-[10px] font-semibold ${badge.cls}`}>
                                {badge.label}
                              </span>
                            </td>
                            <td className="px-3 py-2 text-slate-600">
                              {p.test_condition ? (
                                <>
                                  {p.test_condition.test_standard || p.test_condition.condition_name}
                                  {p.test_condition.temperature_c != null && ` · ${p.test_condition.temperature_c}°C`}
                                  {p.test_condition.relative_humidity_pct != null && ` / ${p.test_condition.relative_humidity_pct}% RH`}
                                  {p.test_condition.reference_thickness_um != null && ` · ${p.test_condition.reference_thickness_um} µm`}
                                </>
                              ) : (
                                'Not specified'
                              )}
                            </td>
                            <td className="px-3 py-2 text-slate-600">
                              {p.reference ? `${p.reference.authors} (${p.reference.publication_year || 'n.d.'})` : 'None recorded'}
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Separate Current Catalog Drift Info (never mixed into historical deductions) */}
              {explanation.current_catalog_info && explanation.current_catalog_info.differs_from_snapshot && (
                <div className="rounded-xl border border-sky-300 bg-sky-50/70 p-3.5 space-y-2 text-xs">
                  <div className="font-bold uppercase tracking-wider text-sky-950">
                    Current Catalog Info (Updated Since This Session — Read Only)
                  </div>
                  <p className="text-[11px] text-sky-900">
                    Changed catalog fields: <strong>{explanation.current_catalog_info.changed_fields.join(', ')}</strong>. These live values are shown for reference only and did NOT alter the historical explanation above.
                  </p>
                  <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4 text-[11px]">
                    <div className="rounded bg-white border border-sky-200 p-2">
                      <div className="text-slate-500">Current Recyclability</div>
                      <div className="font-semibold text-slate-900">
                        {explanation.current_catalog_info.current_recyclability_score ?? '—'}/100
                      </div>
                    </div>
                    <div className="rounded bg-white border border-sky-200 p-2">
                      <div className="text-slate-500">Current Cost / kg</div>
                      <div className="font-semibold text-slate-900">
                        {explanation.current_catalog_info.current_cost_per_kg_usd != null
                          ? `$${explanation.current_catalog_info.current_cost_per_kg_usd.toFixed(2)}`
                          : '—'}
                      </div>
                    </div>
                    <div className="rounded bg-white border border-sky-200 p-2">
                      <div className="text-slate-500">Current OTR</div>
                      <div className="font-semibold text-slate-900 truncate">
                        {explanation.current_catalog_info.current_otr_display || '—'}
                      </div>
                    </div>
                    <div className="rounded bg-white border border-sky-200 p-2">
                      <div className="text-slate-500">Current WVTR</div>
                      <div className="font-semibold text-slate-900 truncate">
                        {explanation.current_catalog_info.current_wvtr_display || '—'}
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </section>
  )
}
