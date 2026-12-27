import { lazy, Suspense, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  FileDown,
  FlaskConical,
  Info,
  Leaf,
  Loader2,
  ShieldAlert,
  Sprout,
  ThermometerSnowflake,
} from 'lucide-react'
import { extractErrorMessage, recommendationsApi } from '../services/api'
import { LoadingSpinner } from '../components/LoadingSpinner'
import { costTierLabel, formatDate, formatLevel, levelBadgeColor } from '../utils/format'
import type { RecommendationSessionDetail } from '../types'

const RecommendationCharts = lazy(() =>
  import('../charts/RecommendationCharts').then((m) => ({ default: m.RecommendationCharts }))
)
const WhyNotMaterialPanel = lazy(() =>
  import('../components/WhyNotMaterialPanel').then((m) => ({ default: m.WhyNotMaterialPanel }))
)
const WhatIfPanel = lazy(() =>
  import('../components/WhatIfPanel').then((m) => ({ default: m.WhatIfPanel }))
)

export function ResultsPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [session, setSession] = useState<RecommendationSessionDetail | null>(null)
  const [selectedRank, setSelectedRank] = useState(1)
  const [loading, setLoading] = useState(true)
  const [downloading, setDownloading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!id) return
    setLoading(true)
    recommendationsApi
      .get(Number(id))
      .then((res) => {
        setSession(res)
        setSelectedRank(1)
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [id])

  const handleDownload = async () => {
    if (!session) return
    setDownloading(true)
    try {
      await recommendationsApi.downloadReport(session.id, session.food_name)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setDownloading(false)
    }
  }

  if (loading) return <LoadingSpinner label="Loading recommendation results..." />
  if (error || !session) {
    return (
      <div className="card-surface p-8 text-center">
        <AlertTriangle className="mx-auto h-8 w-8 text-amber-500" />
        <h2 className="mt-2 text-lg font-bold text-slate-900">Unable to load analysis</h2>
        <p className="mt-1 text-sm text-slate-600">{error || 'Session not found.'}</p>
        <Link to="/app/history" className="mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-[#14532d] hover:underline">
          <ArrowLeft className="h-4 w-4" /> Back to History
        </Link>
      </div>
    )
  }

  const activeRec = session.recommendations.find((r) => r.rank === selectedRank) || session.recommendations[0]
  const sl = session.shelf_life_prediction
  const mapInfo = session.map_analysis
  const why = session.summary.why_recommended
  const safetyGate = session.summary.safety_gate
  const isSafetyBlocked = Boolean(session.summary.safety_blocked)

  if (isSafetyBlocked) {
    return (
      <div className="space-y-6">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <Link to="/app/history" className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-[#14532d] mb-1">
              <ArrowLeft className="h-3.5 w-3.5" /> Back to History
            </Link>
            <h1 className="text-2xl font-bold text-slate-900">{session.food_name} — Safety Gate Blocked</h1>
            <p className="text-xs text-slate-500 mt-0.5">
              Session #{session.id} · {session.food_category} ({session.processing_condition}) · {session.storage_type} ({session.storage_temp_c}°C) · {formatDate(session.created_at)}
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            <button
              type="button"
              onClick={() => navigate('/app/analyze', { state: { presetPayload: session.input_payload } })}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
            >
              <FlaskConical className="h-3.5 w-3.5" />
              Revise Inputs
            </button>
            <button
              type="button"
              onClick={handleDownload}
              disabled={downloading}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#14532d] px-4 py-2 text-xs font-semibold text-white hover:bg-[#166534] disabled:opacity-60 cursor-pointer"
            >
              {downloading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileDown className="h-3.5 w-3.5" />}
              Download PDF Notice
            </button>
          </div>
        </div>

        <section className="rounded-xl border-2 border-red-400 bg-red-50 p-6 space-y-4">
          <div className="flex items-start gap-3">
            <ShieldAlert className="h-7 w-7 shrink-0 text-red-700 mt-0.5" />
            <div>
              <h2 className="text-lg font-extrabold text-red-950">
                {safetyGate?.headline || 'SAFETY BLOCK: Packaging Recommendations Withheld'}
              </h2>
              <p className="mt-1.5 text-sm text-red-900 leading-relaxed">{safetyGate?.message}</p>
            </div>
          </div>

          {safetyGate?.aw_uncertainty_note && (
            <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
              {safetyGate.aw_uncertainty_note}
            </div>
          )}

          {safetyGate?.required_actions && safetyGate.required_actions.length > 0 && (
            <div className="rounded-lg border border-red-200 bg-white p-4">
              <h3 className="text-xs font-bold uppercase tracking-wider text-red-800 mb-2">Required Safety Actions</h3>
              <ul className="space-y-1.5 text-sm text-slate-800 list-disc list-inside">
                {safetyGate.required_actions.map((act) => <li key={act}>{act}</li>)}
              </ul>
            </div>
          )}

          <p className="text-xs text-red-900 font-medium">
            No packaging compatibility ranking, MAP film specification, or shelf-life estimate was generated for this session. This record is preserved in your history for traceability.
          </p>
        </section>

        {/* Allow users to explore safe temporary alternatives without modifying this blocked session */}
        <Suspense fallback={<LoadingSpinner label="Loading What-If sensitivity tool..." />}>
          <WhatIfPanel sessionId={session.id} inputPayload={session.input_payload} />
        </Suspense>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {safetyGate?.status === 'conditional_declaration' && (
        <div className="rounded-xl border-2 border-amber-400 bg-amber-50 p-4 flex items-start gap-3">
          <AlertTriangle className="h-5 w-5 shrink-0 text-amber-700 mt-0.5" />
          <div className="text-xs text-amber-950 space-y-1">
            <div className="font-bold text-sm">{safetyGate.headline || 'Conditional Output — User Declaration Only'}</div>
            <p>{safetyGate.message}</p>
          </div>
        </div>
      )}
      {safetyGate?.aw_uncertainty_note && safetyGate.status === 'clear' && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
          {safetyGate.aw_uncertainty_note}
        </div>
      )}
      {/* Top Action Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <Link to="/app/history" className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-[#14532d] mb-1">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to History
          </Link>
          <h1 className="text-2xl font-bold text-slate-900">{session.food_name} — Packaging Report</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Session #{session.id} · {session.food_category} ({session.processing_condition}) · {session.storage_type} ({session.storage_temp_c}°C, {session.relative_humidity_pct}% RH) · {formatDate(session.created_at)}
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <button
            type="button"
            onClick={() => navigate('/app/analyze', { state: { presetPayload: session.input_payload } })}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
          >
            <FlaskConical className="h-3.5 w-3.5" />
            Reuse Inputs
          </button>
          <button
            type="button"
            onClick={handleDownload}
            disabled={downloading}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#14532d] px-4 py-2 text-xs font-semibold text-white hover:bg-[#166534] disabled:opacity-60 cursor-pointer"
          >
            {downloading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileDown className="h-3.5 w-3.5" />}
            Download PDF Report
          </button>
        </div>
      </div>

      {/* Summary KPI Strip */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="card-surface p-4 bg-[#ecfdf5] border-emerald-200">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#14532d]">Best-Ranked Packaging</div>
          <div className="mt-1 text-lg font-bold text-slate-900">{session.summary.best_material_code}</div>
          <div className="text-xs text-slate-600 truncate">{session.summary.best_material_name}</div>
        </div>
        <div className="card-surface p-4">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">Compatibility Score</div>
          <div className="mt-1 text-2xl font-bold text-[#14532d]">{session.summary.best_compatibility_score.toFixed(1)}<span className="text-sm font-normal text-slate-500">/100</span></div>
          <div className="text-[11px] text-slate-500">Weighted index (not probability)</div>
        </div>
        <div className="card-surface p-4">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">Est. Shelf-Life Range</div>
          <div className="mt-1 text-xl font-bold text-slate-900">
            {sl ? `${sl.estimated_min_days}–${sl.estimated_max_days} d` : '—'}
          </div>
          <div className={`text-[11px] font-semibold ${sl?.meets_target ? 'text-emerald-700' : 'text-amber-700'}`}>
            Target: {session.desired_shelf_life_days} days ({sl?.meets_target ? 'Likely feasible' : 'Gap / validate'})
          </div>
        </div>
        <div className="card-surface p-4">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">ML Model Transparency</div>
          <div className="mt-1 text-sm font-bold text-amber-800">{session.ml_metadata.data_source_type || 'SYNTHETIC_DEMO_DATA'}</div>
          <div className="text-[11px] text-slate-500">Rules dominate (≥56–68% weight)</div>
        </div>
      </div>

      {/* Top 5 Recommendation Cards */}
      <section className="space-y-3">
        <h2 className="text-lg font-bold text-slate-900">Top 5 Ranked Packaging Recommendations</h2>
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-5">
          {session.recommendations.map((rec) => {
            const isSelected = rec.rank === activeRec?.rank
            return (
              <button
                key={rec.id}
                type="button"
                onClick={() => setSelectedRank(rec.rank)}
                className={`text-left rounded-xl border p-4 transition cursor-pointer flex flex-col justify-between ${
                  isSelected
                    ? 'border-[#14532d] bg-[#ecfdf5]/60 ring-2 ring-emerald-200'
                    : 'border-slate-200 bg-white hover:border-slate-300'
                }`}
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-bold ${rec.rank === 1 ? 'bg-[#14532d] text-white' : 'bg-slate-200 text-slate-800'}`}>
                      Rank #{rec.rank}
                    </span>
                    <span className="text-lg font-extrabold text-[#14532d]">{rec.compatibility_score.toFixed(1)}</span>
                  </div>
                  <div className="mt-2.5 text-sm font-bold text-slate-900 leading-snug">{rec.material_name}</div>
                  <div className="mt-1 text-xs text-slate-500">{rec.suggested_structure}</div>
                </div>
                <div className="mt-4 space-y-1.5 border-t border-slate-200/80 pt-3 text-[11px]">
                  <div className="flex justify-between">
                    <span className="text-slate-500">Rule Fit</span>
                    <span className="font-semibold text-slate-800">{rec.rule_score.toFixed(0)}/100</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500">Sustainability</span>
                    <span className="font-semibold text-emerald-700">{rec.sustainability_score.toFixed(0)}/100</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500">Est. / 1,000*</span>
                    <span className="font-semibold text-slate-800">${rec.estimated_cost_per_1000_usd.toFixed(2)}</span>
                  </div>
                </div>
              </button>
            )
          })}
        </div>
      </section>

      {/* Selected Material Detail + Technical Specification Comparison */}
      {activeRec && (
        <section className="card-surface p-6 space-y-5">
          <div className="flex flex-col md:flex-row md:items-start justify-between gap-4 border-b border-slate-100 pb-4">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded bg-[#14532d] px-2 py-0.5 text-xs font-bold text-white">#{activeRec.rank}</span>
                <h3 className="text-lg font-bold text-slate-900">{activeRec.material_name}</h3>
                <span className="rounded-full border border-slate-200 bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                  {activeRec.material_category}
                </span>
              </div>
              <p className="mt-1.5 text-sm text-slate-600">{activeRec.suggested_structure} · Gauge: <strong>{activeRec.suggested_thickness_range}</strong> · Cost Tier: <strong>{costTierLabel(activeRec.cost_category)}</strong></p>
              <p className="mt-1 text-xs text-slate-500">Evidence: {activeRec.confidence_status} · Food contact: {activeRec.food_contact_suitability}</p>
            </div>
            <Link
              to={`/app/materials/${activeRec.material_id}`}
              className="shrink-0 rounded-lg border border-[#14532d] px-3.5 py-1.5 text-xs font-semibold text-[#14532d] hover:bg-emerald-50"
            >
              View Full Material Record
            </Link>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-sm border border-slate-200 rounded-lg overflow-hidden">
              <thead>
                <tr className="bg-slate-100 text-left text-xs font-semibold uppercase tracking-wider text-slate-600">
                  <th className="px-4 py-2.5">Parameter</th>
                  <th className="px-4 py-2.5">Recommended Requirement (Target)</th>
                  <th className="px-4 py-2.5">Selected Material Property</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {activeRec.specifications.map((sp) => (
                  <tr key={sp.parameter_name} className="bg-white">
                    <td className="px-4 py-2.5 font-semibold text-slate-900">{sp.parameter_name}</td>
                    <td className="px-4 py-2.5 text-slate-700">{sp.recommended_requirement}</td>
                    <td className="px-4 py-2.5 text-slate-900 font-medium">{sp.selected_material_value}</td>
                    <td className="px-4 py-2.5">
                      <span className={`inline-flex rounded-full border px-2 py-0.5 text-[11px] font-semibold capitalize ${
                        sp.status === 'meets'
                          ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                          : sp.status === 'caution'
                          ? 'bg-red-50 text-red-800 border-red-200'
                          : 'bg-slate-100 text-slate-700 border-slate-200'
                      }`}>
                        {sp.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-lg border border-emerald-200 bg-emerald-50/50 p-4">
              <h4 className="text-xs font-bold uppercase tracking-wider text-[#14532d] mb-2">Reasons for Recommendation</h4>
              <ul className="space-y-1.5 text-sm text-slate-700">
                {activeRec.reasons.map((r) => (
                  <li key={r} className="flex gap-2">
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-[#14532d] mt-0.5" />
                    <span>{r}</span>
                  </li>
                ))}
              </ul>
            </div>
            <div className="rounded-lg border border-amber-200 bg-amber-50/60 p-4">
              <h4 className="text-xs font-bold uppercase tracking-wider text-amber-800 mb-2">Limitations & Watch-Outs</h4>
              {activeRec.limitations.length ? (
                <ul className="space-y-1.5 text-sm text-slate-700">
                  {activeRec.limitations.map((l) => (
                    <li key={l} className="flex gap-2">
                      <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600 mt-0.5" />
                      <span>{l}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-slate-600">No major material conflicts flagged; still validate per batch.</p>
              )}
            </div>
          </div>

          <div className="flex flex-wrap gap-2 text-xs">
            <span className={`rounded-full border px-2.5 py-0.5 font-medium ${levelBadgeColor(activeRec.oxygen_barrier_level)}`}>
              O₂ Barrier: {formatLevel(activeRec.oxygen_barrier_level)}
            </span>
            <span className={`rounded-full border px-2.5 py-0.5 font-medium ${levelBadgeColor(activeRec.moisture_barrier_level)}`}>
              Moisture Barrier: {formatLevel(activeRec.moisture_barrier_level)}
            </span>
            <span className={`rounded-full border px-2.5 py-0.5 font-medium ${levelBadgeColor(activeRec.light_barrier_level)}`}>
              Light Barrier: {formatLevel(activeRec.light_barrier_level)}
            </span>
            <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 font-medium text-slate-700">
              {activeRec.recyclability_status}
            </span>
          </div>
          {activeRec.sustainability_details.caution_note && (
            <div className="flex items-start gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
              <Leaf className="h-4 w-4 shrink-0 text-[#0f766e] mt-0.5" />
              <span><strong>Sustainability Note:</strong> {activeRec.sustainability_details.caution_note}</span>
            </div>
          )}
        </section>
      )}

      {/* Why is this recommended? */}
      <section className="card-surface p-6">
        <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2">
          <Info className="h-5 w-5 text-[#14532d]" />
          Why Is This Packaging Recommended?
        </h2>
        <p className="mt-2 text-sm text-slate-700">{why.why_winner_won}</p>
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">Influencing Food & Storage Drivers</h4>
            <ul className="space-y-1 text-sm text-slate-700 list-disc list-inside">
              {why.key_food_drivers.map((d) => <li key={d}>{d}</li>)}
            </ul>
          </div>
          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">Triggered Food-Science Rules ({session.triggered_rules.length})</h4>
            <ul className="space-y-1.5 text-xs text-slate-700">
              {session.triggered_rules.map((tr) => (
                <li key={tr.rule_code}>
                  <span className="font-semibold text-[#14532d]">{tr.name}:</span> {tr.rationale}
                </li>
              ))}
            </ul>
          </div>
        </div>
        <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
          <strong>Scoring Disclaimer:</strong> {why.score_disclaimer}
        </div>
      </section>

      {/* MAP & Shelf-Life Modules */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card-surface p-6 space-y-3">
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Sprout className="h-5 w-5 text-[#0f766e]" />
            Modified Atmosphere Packaging (MAP) Analysis
          </h2>
          <div className="text-sm"><span className="text-slate-500">Recommended Mode:</span> <strong className="text-slate-900">{mapInfo.recommended_mode}</strong></div>
          <div className="text-sm"><span className="text-slate-500">OTR Requirement Guidance:</span> <span className="text-slate-800">{mapInfo.required_film_otr_estimate}</span></div>
          {mapInfo.suggested_o2_range_pct && (
            <div className="grid grid-cols-2 gap-2.5 text-xs">
              <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-2.5">
                <div className="text-slate-500">O₂ Range (Lit. Typical)</div>
                <div className="font-bold text-[#14532d]">{mapInfo.suggested_o2_range_pct}</div>
              </div>
              <div className="rounded-lg bg-teal-50 border border-teal-200 p-2.5">
                <div className="text-slate-500">CO₂ Range (Lit. Typical)</div>
                <div className="font-bold text-[#0f766e]">{mapInfo.suggested_co2_range_pct || 'Verify'}</div>
              </div>
            </div>
          )}
          <p className="text-xs text-slate-600">{mapInfo.gas_composition_note}</p>
          <p className="text-xs text-slate-600"><strong>Film Guidance:</strong> {mapInfo.breathable_film_guidance}</p>
          {mapInfo.anaerobic_risks.length > 0 && (
            <div className="rounded-lg border border-red-200 bg-red-50 p-3 space-y-1">
              <div className="text-xs font-bold text-red-800 flex items-center gap-1.5">
                <ShieldAlert className="h-3.5 w-3.5" /> Physiological & Anaerobic Risks
              </div>
              {mapInfo.anaerobic_risks.map((rk) => (
                <p key={rk} className="text-[11px] text-red-900">• {rk}</p>
              ))}
            </div>
          )}
          <div className="text-[11px] italic text-slate-500">{mapInfo.validation_status}</div>
        </section>

        <section className="card-surface p-6 space-y-3">
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <ThermometerSnowflake className="h-5 w-5 text-[#14532d]" />
            Shelf-Life Estimation
          </h2>
          {sl && (
            <>
              <div className="grid grid-cols-3 gap-2.5 text-center">
                <div className="rounded-lg bg-slate-100 p-3">
                  <div className="text-[10px] uppercase font-semibold text-slate-500">Baseline</div>
                  <div className="text-lg font-bold text-slate-800">{sl.baseline_shelf_life_days}d</div>
                </div>
                <div className="rounded-lg bg-[#ecfdf5] border border-emerald-200 p-3">
                  <div className="text-[10px] uppercase font-semibold text-[#14532d]">Recommended</div>
                  <div className="text-lg font-bold text-[#14532d]">{sl.estimated_min_days}–{sl.estimated_max_days}d</div>
                </div>
                <div className="rounded-lg bg-slate-100 p-3">
                  <div className="text-[10px] uppercase font-semibold text-slate-500">Target</div>
                  <div className="text-lg font-bold text-slate-800">{sl.desired_shelf_life_days}d</div>
                </div>
              </div>
              <div className="text-xs text-slate-600"><strong>Method:</strong> {sl.model_method}</div>
              <div>
                <div className="text-xs font-bold text-slate-700 mb-1">Key Factors</div>
                <ul className="space-y-1 text-xs text-slate-600 list-disc list-inside">
                  {sl.factors.map((f) => <li key={f}>{f}</li>)}
                </ul>
              </div>
              <div>
                <div className="text-xs font-bold text-slate-700 mb-1">Assumptions</div>
                <ul className="space-y-1 text-[11px] text-slate-500 list-disc list-inside">
                  {sl.assumptions.map((a) => <li key={a}>{a}</li>)}
                </ul>
              </div>
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-[11px] font-medium text-amber-900">
                {sl.confidence_note}
              </div>
            </>
          )}
        </section>
      </div>

      {/* Visual Analytics Charts */}
      <section className="space-y-3">
        <h2 className="text-lg font-bold text-slate-900">Visual Analytics & Trade-Off Comparison</h2>
        <Suspense fallback={<LoadingSpinner label="Loading charts..." />}>
          <RecommendationCharts
            recommendations={session.recommendations}
            shelfLifeComparison={session.summary.top5_shelf_life_comparison}
            desiredDays={session.desired_shelf_life_days}
          />
        </Suspense>
      </section>

      {/* Phase 5 Feature 1: Why Not This Material? */}
      <Suspense fallback={<LoadingSpinner label="Loading material explanations..." />}>
        <WhyNotMaterialPanel sessionId={session.id} />
      </Suspense>

      {/* Phase 5 Feature 2: One-Input Sensitivity / What-If Analysis */}
      <Suspense fallback={<LoadingSpinner label="Loading What-If sensitivity tool..." />}>
        <WhatIfPanel sessionId={session.id} inputPayload={session.input_payload} />
      </Suspense>
    </div>
  )
}
