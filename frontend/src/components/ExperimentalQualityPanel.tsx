import { useEffect, useState } from 'react'
import { AlertCircle, CheckCircle2, Filter, Loader2, ShieldCheck, Split } from 'lucide-react'
import { experimentalDataApi, extractErrorMessage } from '../services/api'
import type {
  ExperimentalQualitySummary,
  ExperimentalRecordQuality,
  GroupedSplitPreview,
} from '../types'

export function ExperimentalQualityPanel() {
  const [summary, setSummary] = useState<ExperimentalQualitySummary | null>(null)
  const [records, setRecords] = useState<ExperimentalRecordQuality[]>([])
  const [splitProp, setSplitProp] = useState('otr')
  const [testFraction, setTestFraction] = useState(0.2)
  const [splitPreview, setSplitPreview] = useState<GroupedSplitPreview | null>(null)

  const [filterProp, setFilterProp] = useState('')
  const [filterMat, setFilterMat] = useState('')
  const [filterBatch, setFilterBatch] = useState('')
  const [filterReview, setFilterReview] = useState('')
  const [filterElig, setFilterElig] = useState('')

  const [loading, setLoading] = useState(true)
  const [loadingRecords, setLoadingRecords] = useState(false)
  const [loadingSplit, setLoadingSplit] = useState(false)
  const [error, setError] = useState('')

  const loadSummary = async () => {
    setLoading(true)
    setError('')
    try {
      const [s, r] = await Promise.all([
        experimentalDataApi.qualitySummary(),
        experimentalDataApi.qualityRecords(),
      ])
      setSummary(s)
      setRecords(r)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadSummary()
  }, [])

  const applyFilters = async () => {
    setLoadingRecords(true)
    setError('')
    try {
      const params: Record<string, string | number> = {}
      if (filterProp) params.property_name = filterProp
      if (filterMat) params.material_code = filterMat
      if (filterBatch) params.batch_id = Number(filterBatch)
      if (filterReview) params.review_status = filterReview
      if (filterElig) params.eligibility_status = filterElig
      setRecords(await experimentalDataApi.qualityRecords(params))
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoadingRecords(false)
    }
  }

  const runSplitPreview = async () => {
    setLoadingSplit(true)
    setError('')
    try {
      setSplitPreview(await experimentalDataApi.splitPreview(splitProp, testFraction, 42))
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoadingSplit(false)
    }
  }

  if (loading) {
    return (
      <div className="card-surface p-6 flex items-center gap-2 text-xs text-slate-600">
        <Loader2 className="h-4 w-4 animate-spin text-[#14532d]" />
        Evaluating experimental data quality & eligibility...
      </div>
    )
  }

  if (error && !summary) {
    return <div className="card-surface p-5 border-red-200 bg-red-50 text-xs text-red-900">{error}</div>
  }

  if (!summary) return null

  return (
    <div className="space-y-6">
      <div className="rounded-xl border-2 border-amber-300 bg-amber-50 p-4 text-xs text-amber-950 space-y-1">
        <div className="font-bold text-sm flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-amber-700" />
          Data Quality & Training Eligibility (Stage 3B — No Model Training)
        </div>
        <p>{summary.disclaimer}</p>
      </div>

      {error && (
        <div role="alert" className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900">
          <AlertCircle className="h-4 w-4 shrink-0" /> {error}
        </div>
      )}

      {/* KPI Funnel Summary */}
      <div className="grid gap-3 grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 text-xs">
        {[
          ['Total Imported', summary.funnel_counts.imported],
          ['Approved', summary.review_counts.approved],
          ['Rejected', summary.review_counts.rejected],
          ['Invalid', summary.validation_counts.invalid],
          ['Incomplete', summary.validation_counts.valid_incomplete],
          ['Eligible (ML)', summary.eligibility_counts.eligible],
          ['Ineligible', summary.eligibility_counts.ineligible],
          ['Indep. Groups', summary.independent_groups_total],
        ].map(([lbl, val]) => (
          <div key={String(lbl)} className="card-surface p-3 text-center">
            <div className="text-[10px] font-bold uppercase text-slate-500">{lbl}</div>
            <div className="mt-1 text-xl font-bold text-slate-900">{val}</div>
          </div>
        ))}
      </div>

      {/* Distributions & Data Quality Diagnostics */}
      <div className="grid gap-4 md:grid-cols-3 text-xs">
        <div className="card-surface p-4 space-y-2">
          <h3 className="font-bold uppercase tracking-wider text-slate-600">Material-Class Distribution</h3>
          {Object.keys(summary.material_class_distribution).length === 0 ? (
            <p className="text-slate-500">No records imported yet.</p>
          ) : (
            <ul className="space-y-1">
              {Object.entries(summary.material_class_distribution).map(([k, v]) => (
                <li key={k} className="flex justify-between">
                  <span className="font-mono font-semibold text-slate-800">{k}</span>
                  <span>{v}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="card-surface p-4 space-y-2">
          <h3 className="font-bold uppercase tracking-wider text-slate-600">Property Distribution</h3>
          {Object.keys(summary.property_distribution).length === 0 ? (
            <p className="text-slate-500">No records imported yet.</p>
          ) : (
            <ul className="space-y-1">
              {Object.entries(summary.property_distribution).map(([k, v]) => (
                <li key={k} className="flex justify-between">
                  <span className="font-semibold text-slate-800">{k}</span>
                  <span>{v}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="card-surface p-4 space-y-2">
          <h3 className="font-bold uppercase tracking-wider text-slate-600">Duplicates & Missing Conditions</h3>
          <div className="space-y-1 text-slate-700">
            <div>Exact duplicates: <strong>{summary.duplicate_stats.exact_duplicates}</strong></div>
            <div>Near-duplicate flagged: <strong>{summary.duplicate_stats.near_duplicate_records}</strong></div>
            <div>Undocumented independence: <strong>{summary.insufficiently_documented_independence_count}</strong></div>
          </div>
          {Object.keys(summary.missing_condition_warnings).length > 0 && (
            <ul className="pt-2 border-t border-slate-100 space-y-0.5 text-[11px] text-amber-900">
              {Object.entries(summary.missing_condition_warnings).map(([k, v]) => (
                <li key={k}>Missing {k}: <strong>{v}</strong></li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* Per-Property Dataset Eligibility Matrix */}
      <section className="card-surface p-5 space-y-3">
        <h3 className="text-sm font-bold text-slate-900">Dataset Eligibility by Property / Prediction Task</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs border border-slate-200 rounded-lg overflow-hidden">
            <thead>
              <tr className="bg-slate-100 text-left text-[11px] uppercase text-slate-600">
                <th className="px-3 py-2">Property</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Eligible / Floor</th>
                <th className="px-3 py-2">Indep. Groups</th>
                <th className="px-3 py-2">Classes</th>
                <th className="px-3 py-2">Blocking Reasons / Warnings</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 bg-white">
              {summary.property_eligibility.map((pe) => (
                <tr key={pe.property_name}>
                  <td className="px-3 py-2">
                    <div className="font-semibold text-slate-900">{pe.property_name}</div>
                    <div className="text-[10px] text-slate-500">Continuous Regression</div>
                  </td>
                  <td className="px-3 py-2">
                    <span
                      className={`inline-flex rounded-full border px-2 py-0.5 text-[10px] font-bold ${
                        pe.status === 'eligible_preliminary'
                          ? 'bg-emerald-50 text-emerald-900 border-emerald-200'
                          : 'bg-red-50 text-red-900 border-red-200'
                      }`}
                    >
                      {pe.status === 'eligible_preliminary' ? 'Eligible (Preliminary)' : 'Ineligible'}
                    </span>
                  </td>
                  <td className="px-3 py-2 tabular-nums">
                    {pe.counts.eligible_records} / {pe.thresholds.min_eligible_records}
                  </td>
                  <td className="px-3 py-2 tabular-nums">
                    {pe.counts.independent_groups} / {pe.thresholds.min_independent_groups}
                  </td>
                  <td className="px-3 py-2 tabular-nums">
                    {pe.counts.material_classes} / {pe.thresholds.min_material_classes}
                  </td>
                  <td className="px-3 py-2 text-[11px] text-slate-700 space-y-0.5">
                    {pe.blocking_reasons.map((r) => (
                      <div key={r} className="text-red-800">{r}</div>
                    ))}
                    {pe.warnings.map((w) => (
                      <div key={w} className="text-amber-800">{w}</div>
                    ))}
                    {pe.blocking_reasons.length === 0 && pe.warnings.length === 0 && (
                      <span className="text-emerald-800">Passes preliminary numeric floors (still requires scientific validation).</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Grouped Split Feasibility Preview */}
      <section className="card-surface p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Split className="h-4 w-4 text-[#14532d]" />
            Leakage-Safe Grouped Split Preview (Prepared for Stage 3C)
          </h3>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select
              aria-label="Split preview property"
              value={splitProp}
              onChange={(e) => setSplitProp(e.target.value)}
              className="rounded border border-slate-300 px-2.5 py-1.5"
            >
              {summary.property_eligibility.map((p) => (
                <option key={p.property_name} value={p.property_name}>{p.property_name}</option>
              ))}
            </select>
            <input
              type="number"
              min="0.05"
              max="0.5"
              step="0.05"
              aria-label="Test fraction"
              value={testFraction}
              onChange={(e) => setTestFraction(Number(e.target.value))}
              className="w-20 rounded border border-slate-300 px-2 py-1.5"
            />
            <button
              type="button"
              onClick={runSplitPreview}
              disabled={loadingSplit}
              className="rounded bg-[#14532d] px-3 py-1.5 font-semibold text-white disabled:opacity-50 cursor-pointer"
            >
              {loadingSplit ? 'Checking...' : 'Preview Split'}
            </button>
          </div>
        </div>

        {splitPreview && (
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5 text-xs space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                  splitPreview.is_feasible ? 'bg-emerald-100 text-emerald-900' : 'bg-red-100 text-red-900'
                }`}
              >
                {splitPreview.is_feasible ? 'Split Feasible' : 'Split Infeasible'}
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-white border border-slate-300 px-2 py-0.5 text-[10px] font-semibold">
                <CheckCircle2 className="h-3 w-3 text-emerald-700" />
                Leakage Check: {splitPreview.leakage_check.passed ? 'PASSED (0 overlap)' : 'FAILED'}
              </span>
              <span className="rounded-full bg-slate-200 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
                Validation Readiness: {splitPreview.scientific_validation_readiness || 'not_established'}
              </span>
            </div>
            {splitPreview.material_classes_missing_from_test && splitPreview.material_classes_missing_from_test.length > 0 && (
              <div className="text-[11px] text-amber-900">
                Material classes absent from test partition: <strong>{splitPreview.material_classes_missing_from_test.join(', ')}</strong>
              </div>
            )}
            {splitPreview.blocking_reasons.map((br) => (
              <div key={br} className="text-red-800">{br}</div>
            ))}
            {splitPreview.is_feasible && (
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="rounded bg-white border border-slate-200 p-2.5">
                  <div className="font-bold text-slate-900">Train Partition</div>
                  <div>{splitPreview.train.group_count} group(s) · {splitPreview.train.record_count} record(s)</div>
                </div>
                <div className="rounded bg-white border border-slate-200 p-2.5">
                  <div className="font-bold text-slate-900">Test Partition</div>
                  <div>{splitPreview.test.group_count} group(s) · {splitPreview.test.record_count} record(s)</div>
                </div>
              </div>
            )}
          </div>
        )}
      </section>

      {/* Filterable Record Quality Table */}
      <section className="card-surface p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
            <Filter className="h-4 w-4 text-[#14532d]" />
            Record-Level Eligibility Assessments ({records.length})
          </h3>
          <div className="flex flex-wrap gap-2 text-xs">
            <input
              type="text"
              placeholder="Property (e.g. otr)"
              value={filterProp}
              onChange={(e) => setFilterProp(e.target.value)}
              className="w-28 rounded border border-slate-300 px-2 py-1"
            />
            <input
              type="text"
              placeholder="Material (e.g. PET)"
              value={filterMat}
              onChange={(e) => setFilterMat(e.target.value)}
              className="w-28 rounded border border-slate-300 px-2 py-1"
            />
            <input
              type="number"
              placeholder="Batch ID"
              value={filterBatch}
              onChange={(e) => setFilterBatch(e.target.value)}
              className="w-20 rounded border border-slate-300 px-2 py-1"
            />
            <select
              value={filterReview}
              onChange={(e) => setFilterReview(e.target.value)}
              className="rounded border border-slate-300 px-2 py-1"
            >
              <option value="">All reviews</option>
              <option value="approved">approved</option>
              <option value="pending_review">pending_review</option>
              <option value="rejected">rejected</option>
            </select>
            <select
              value={filterElig}
              onChange={(e) => setFilterElig(e.target.value)}
              className="rounded border border-slate-300 px-2 py-1"
            >
              <option value="">All eligibility</option>
              <option value="eligible">eligible</option>
              <option value="ineligible">ineligible</option>
            </select>
            <button
              type="button"
              onClick={applyFilters}
              disabled={loadingRecords}
              className="rounded bg-[#14532d] px-3 py-1 font-semibold text-white cursor-pointer"
            >
              Apply
            </button>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="bg-slate-100 border-b border-slate-200 text-left text-[11px] uppercase text-slate-600">
                <th className="px-3 py-2">Rec</th>
                <th className="px-3 py-2">Material / Prop</th>
                <th className="px-3 py-2">Group / Basis</th>
                <th className="px-3 py-2">Eligibility</th>
                <th className="px-3 py-2">Hard Failures / Reasons</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {records.map((r) => (
                <tr key={r.record_id}>
                  <td className="px-3 py-2 font-mono">#{r.record_id}</td>
                  <td className="px-3 py-2">
                    <strong>{r.material_code || '—'}</strong> · {r.property_name || '—'}
                  </td>
                  <td className="px-3 py-2 text-[11px]">
                    <div>{r.group_key || 'Undocumented'}</div>
                    <div className="text-slate-500">{r.independence_basis}</div>
                  </td>
                  <td className="px-3 py-2">
                    <span
                      className={`inline-flex rounded-full border px-2 py-0.5 text-[10px] font-bold ${
                        r.eligibility_status === 'eligible'
                          ? 'bg-emerald-50 text-emerald-900 border-emerald-200'
                          : 'bg-red-50 text-red-900 border-red-200'
                      }`}
                    >
                      {r.eligibility_status}
                    </span>
                  </td>
                  <td className="px-3 py-2 text-[11px] text-slate-700 space-y-0.5">
                    {r.hard_failures.map((f) => <div key={f} className="text-red-800">{f}</div>)}
                    {r.hard_failures.length === 0 && r.warnings.length > 0 && (
                      <div className="text-amber-800">{r.warnings[0]}</div>
                    )}
                    {r.hard_failures.length === 0 && r.warnings.length === 0 && (
                      <span className="text-emerald-800">Meets Stage 3B record-level criteria.</span>
                    )}
                  </td>
                </tr>
              ))}
              {records.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-3 py-4 text-center text-slate-500">
                    No matching experimental records found.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}
