import { useEffect, useMemo, useState } from 'react'
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  Info,
  Loader2,
  Minus,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
  X,
} from 'lucide-react'
import { extractErrorMessage, recommendationsApi } from '../services/api'
import type { WhatIfResponse, WhatIfTop5Item, WhatIfVariableSpec } from '../types'

interface WhatIfPanelProps {
  sessionId: number
  inputPayload: Record<string, unknown>
}

function formatVal(val: unknown, unit?: string | null): string {
  if (val === null || val === undefined) return 'Unknown / None'
  if (typeof val === 'boolean') return val ? 'Yes' : 'No'
  if (typeof val === 'string') return val.replace(/_/g, ' ')
  return unit ? `${val} ${unit}` : String(val)
}

function changeBadge(changeType?: WhatIfTop5Item['change_type']) {
  switch (changeType) {
    case 'newly_safety_disqualified':
      return { label: 'Safety Disqualified', cls: 'bg-red-100 text-red-900 border-red-300' }
    case 'became_eligible_again':
      return { label: 'Became Eligible', cls: 'bg-emerald-100 text-emerald-900 border-emerald-300' }
    case 'newly_unblocked':
      return { label: 'Unblocked', cls: 'bg-emerald-100 text-emerald-900 border-emerald-300' }
    case 'score_changed':
      return { label: 'Score Changed', cls: 'bg-sky-50 text-sky-900 border-sky-200' }
    case 'rank_shifted_by_peers':
      return { label: 'Shifted by Peers', cls: 'bg-amber-50 text-amber-900 border-amber-200' }
    default:
      return { label: 'Unchanged', cls: 'bg-slate-100 text-slate-600 border-slate-200' }
  }
}

export function WhatIfPanel({ sessionId, inputPayload }: WhatIfPanelProps) {
  const [variables, setVariables] = useState<WhatIfVariableSpec[]>([])
  const [selectedKey, setSelectedKey] = useState<string>('storage_temp_c')
  const [values, setValues] = useState<unknown[]>([])
  const [numDraft, setNumDraft] = useState<string>('')
  const [loadingVars, setLoadingVars] = useState(true)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<WhatIfResponse | null>(null)

  useEffect(() => {
    let active = true
    setLoadingVars(true)
    recommendationsApi
      .whatIfVariables()
      .then((list) => {
        if (!active) return
        setVariables(list)
        if (list.length > 0 && !list.some((v) => v.key === selectedKey)) {
          setSelectedKey(list[0].key)
        }
      })
      .catch((err) => {
        if (!active) return
        setError(extractErrorMessage(err))
      })
      .finally(() => {
        if (active) setLoadingVars(false)
      })
    return () => {
      active = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId])

  const selectedSpec = useMemo(
    () => variables.find((v) => v.key === selectedKey) || null,
    [variables, selectedKey]
  )

  const groupedVars = useMemo(() => {
    const groups: Record<string, WhatIfVariableSpec[]> = {}
    for (const v of variables) {
      groups[v.group] = groups[v.group] || []
      groups[v.group].push(v)
    }
    return groups
  }, [variables])

  const handleVariableChange = (key: string) => {
    setSelectedKey(key)
    setValues([])
    setNumDraft('')
    setError('')
    setResult(null)
  }

  const addNumericValue = () => {
    if (!selectedSpec) return
    setError('')
    if (values.length >= 5) {
      setError('Maximum of 5 scenario values allowed per What-If run.')
      return
    }
    const trimmed = numDraft.trim()
    if (!trimmed) {
      setError('Enter a numeric value first.')
      return
    }
    const parsed = Number(trimmed)
    if (!Number.isFinite(parsed)) {
      setError(`Please enter a valid number for ${selectedSpec.label}.`)
      return
    }
    if (selectedSpec.data_type === 'int' && !Number.isInteger(parsed)) {
      setError(`${selectedSpec.label} must be a whole integer.`)
      return
    }
    const lo = selectedSpec.min_value
    const hi = selectedSpec.max_value
    if (lo !== null && lo !== undefined) {
      if (selectedSpec.exclusive_min ? parsed <= lo : parsed < lo) {
        setError(`${selectedSpec.label} must be ${selectedSpec.exclusive_min ? '>' : '≥'} ${lo}.`)
        return
      }
    }
    if (hi !== null && hi !== undefined && parsed > hi) {
      setError(`${selectedSpec.label} must be ≤ ${hi}.`)
      return
    }
    setValues((prev) => [...prev, parsed])
    setNumDraft('')
  }

  const addNullValue = () => {
    setError('')
    if (values.length >= 5) {
      setError('Maximum of 5 scenario values allowed per What-If run.')
      return
    }
    if (values.includes(null)) return
    setValues((prev) => [...prev, null])
  }

  const toggleDiscreteValue = (val: string | boolean) => {
    setError('')
    setValues((prev) => {
      if (prev.includes(val)) return prev.filter((item) => item !== val)
      if (prev.length >= 5) {
        setError('Maximum of 5 scenario values allowed per What-If run.')
        return prev
      }
      return [...prev, val]
    })
  }

  const removeValueAt = (idx: number) => {
    setValues((prev) => prev.filter((_, i) => i !== idx))
  }

  const handleRun = async () => {
    if (!selectedSpec) return
    if (values.length === 0) {
      setError('Add at least 1 scenario value (up to 5) before running What-If analysis.')
      return
    }
    setRunning(true)
    setError('')
    try {
      const res = await recommendationsApi.runWhatIf(sessionId, selectedSpec.key, values)
      setResult(res)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setRunning(false)
    }
  }

  const originalVal = selectedSpec ? inputPayload[selectedSpec.key] : undefined

  if (loadingVars) {
    return (
      <section className="card-surface p-6 flex items-center gap-2 text-sm text-slate-600">
        <Loader2 className="h-4 w-4 animate-spin text-[#14532d]" />
        Loading What-If sensitivity controls...
      </section>
    )
  }

  return (
    <section className="card-surface p-6 space-y-5" aria-labelledby="what-if-heading">
      <div className="flex flex-col md:flex-row md:items-start justify-between gap-3 border-b border-slate-100 pb-4">
        <div>
          <h2 id="what-if-heading" className="text-lg font-bold text-slate-900 flex items-center gap-2">
            <SlidersHorizontal className="h-5 w-5 text-[#14532d]" />
            One-Input Sensitivity / What-If Analysis
          </h2>
          <p className="mt-1 text-xs text-slate-600">
            Change <strong>exactly one</strong> supported input at a time (up to 5 test values) to see how food safety, rankings, scores, cost, sustainability, and shelf-life estimates respond.
          </p>
        </div>
        <div className="shrink-0 rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-[11px] font-semibold text-amber-950">
          Temporary Scenario — Does Not Modify Saved Analysis
        </div>
      </div>

      {/* Controls */}
      <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-4">
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label htmlFor="what-if-variable" className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1.5">
              Select One Input Variable
            </label>
            <select
              id="what-if-variable"
              value={selectedKey}
              onChange={(e) => handleVariableChange(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-[#14532d] focus:outline-none focus:ring-2 focus:ring-emerald-200"
            >
              {Object.entries(groupedVars).map(([group, items]) => (
                <optgroup key={group} label={group}>
                  {items.map((item) => (
                    <option key={item.key} value={item.key}>
                      {item.label}
                      {item.unit ? ` (${item.unit})` : ''}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
            {selectedSpec && (
              <p className="mt-1.5 text-[11px] text-slate-600">
                {selectedSpec.description} Original value:{' '}
                <strong className="text-slate-900">{formatVal(originalVal, selectedSpec.unit)}</strong>
              </p>
            )}
          </div>

          {selectedSpec && (
            <div>
              <div className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1.5">
                Scenario Values ({values.length}/5)
                {selectedSpec.unit ? ` · ${selectedSpec.unit}` : ''}
              </div>

              {(selectedSpec.data_type === 'float' || selectedSpec.data_type === 'int') && (
                <div className="space-y-2">
                  <div className="flex flex-wrap gap-2">
                    <input
                      type="number"
                      step={selectedSpec.data_type === 'int' ? '1' : 'any'}
                      aria-label={`Enter value for ${selectedSpec.label}`}
                      value={numDraft}
                      onChange={(e) => setNumDraft(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') {
                          e.preventDefault()
                          addNumericValue()
                        }
                      }}
                      placeholder={`Range ${selectedSpec.exclusive_min ? '>' : ''}${selectedSpec.min_value} to ${selectedSpec.max_value}`}
                      className="flex-1 min-w-[160px] rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-[#14532d] focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={addNumericValue}
                      className="rounded-lg border border-[#14532d] bg-white px-3 py-2 text-xs font-semibold text-[#14532d] hover:bg-emerald-50 cursor-pointer"
                    >
                      Add Value
                    </button>
                    {selectedSpec.nullable && (
                      <button
                        type="button"
                        onClick={addNullValue}
                        className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 cursor-pointer"
                      >
                        Add Unknown (null)
                      </button>
                    )}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    Allowed bounds: {selectedSpec.exclusive_min ? '>' : '≥'} {selectedSpec.min_value} and ≤ {selectedSpec.max_value}
                    {selectedSpec.unit ? ` ${selectedSpec.unit}` : ''}
                    {selectedSpec.nullable ? ' (or Unknown / null)' : ''}.
                  </div>
                </div>
              )}

              {selectedSpec.data_type === 'enum' && selectedSpec.allowed_values && (
                <div className="flex flex-wrap gap-2">
                  {selectedSpec.allowed_values.map((opt) => {
                    const active = values.includes(opt)
                    return (
                      <button
                        key={opt}
                        type="button"
                        onClick={() => toggleDiscreteValue(opt)}
                        className={`rounded-lg border px-3 py-1.5 text-xs font-semibold capitalize transition cursor-pointer ${
                          active
                            ? 'border-[#14532d] bg-[#14532d] text-white'
                            : 'border-slate-300 bg-white text-slate-700 hover:border-[#14532d]'
                        }`}
                      >
                        {opt.replace(/_/g, ' ')}
                      </button>
                    )
                  })}
                </div>
              )}

              {selectedSpec.data_type === 'bool' && (
                <div className="flex gap-2">
                  {[true, false].map((opt) => {
                    const active = values.includes(opt)
                    return (
                      <button
                        key={String(opt)}
                        type="button"
                        onClick={() => toggleDiscreteValue(opt)}
                        className={`rounded-lg border px-4 py-1.5 text-xs font-semibold transition cursor-pointer ${
                          active
                            ? 'border-[#14532d] bg-[#14532d] text-white'
                            : 'border-slate-300 bg-white text-slate-700 hover:border-[#14532d]'
                        }`}
                      >
                        {opt ? 'Yes (true)' : 'No (false)'}
                      </button>
                    )
                  })}
                </div>
              )}

              {values.length > 0 && (
                <div className="mt-2.5 flex flex-wrap gap-1.5">
                  {values.map((val, idx) => (
                    <span
                      key={`${String(val)}-${idx}`}
                      className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-[#14532d]"
                    >
                      {formatVal(val, selectedSpec.unit)}
                      <button
                        type="button"
                        aria-label={`Remove ${formatVal(val, selectedSpec.unit)}`}
                        onClick={() => removeValueAt(idx)}
                        className="hover:text-red-700 cursor-pointer"
                      >
                        <X className="h-3 w-3" />
                      </button>
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {error && (
          <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-xs font-medium text-red-900">
            {error}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="text-[11px] text-slate-500 flex items-center gap-1.5">
            <Info className="h-3.5 w-3.5 shrink-0" />
            All other inputs stay fixed at your original session values.
          </div>
          <button
            type="button"
            onClick={handleRun}
            disabled={running || values.length === 0}
            className="inline-flex items-center gap-2 rounded-lg bg-[#14532d] px-4 py-2 text-xs font-semibold text-white hover:bg-[#166534] disabled:opacity-50 cursor-pointer"
          >
            {running ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <SlidersHorizontal className="h-3.5 w-3.5" />}
            {running ? 'Running Scenarios...' : 'Run What-If Analysis'}
          </button>
        </div>
      </div>

      {/* Results */}
      {!result && !running && (
        <div className="rounded-lg border border-dashed border-slate-300 bg-white p-6 text-center text-xs text-slate-500">
          Pick one variable, add 1–5 scenario values, and click <strong>Run What-If Analysis</strong> to compare against your saved baseline.
        </div>
      )}

      {result && (
        <div className="space-y-4">
          <div
            className={`rounded-lg border p-3 text-xs flex flex-wrap items-center justify-between gap-2 ${
              result.reproducibility_status === 'exact_historical_snapshot'
                ? 'border-emerald-200 bg-emerald-50 text-emerald-950'
                : result.reproducibility_status === 'partial_historical_snapshot'
                ? 'border-sky-200 bg-sky-50 text-sky-950'
                : 'border-amber-300 bg-amber-50 text-amber-950'
            }`}
          >
            <span>
              <strong>Baseline Source:</strong> {result.reproducibility_note}{' '}
              <span className="ml-1 inline-flex rounded-full border border-slate-300 bg-white px-2 py-0.5 text-[10px] font-bold">
                Baseline Consistency: {result.baseline.consistency.status.replace('_', ' ')}
              </span>
            </span>
            <span className="font-semibold">
              {result.ephemeral_notice}
            </span>
          </div>

          {result.baseline.consistency.status === 'inconsistent' && (
            <div className="rounded-lg border border-purple-300 bg-purple-50 p-3 text-xs text-purple-950">
              <strong>Baseline Consistency Notice:</strong> {result.baseline.consistency.reason}
            </div>
          )}

          {result.scenarios.map((scen, idx) => (
            <div
              key={`${scen.variable}-${String(scen.scenario_value)}-${idx}`}
              className={`rounded-xl border p-4 space-y-3 ${
                scen.safety_blocked
                  ? 'border-red-400 bg-red-50/70'
                  : scen.consistency.status === 'inconsistent'
                  ? 'border-purple-400 bg-purple-50/40'
                  : 'border-slate-200 bg-white'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2.5">
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  <span className="font-bold text-slate-900">{result.variable.label}:</span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-mono text-slate-700">
                    {formatVal(scen.original_value, result.variable.unit)}
                  </span>
                  <span className="text-slate-400">→</span>
                  <span className="rounded bg-emerald-100 px-2 py-0.5 text-xs font-mono font-bold text-[#14532d]">
                    {formatVal(scen.scenario_value, result.variable.unit)}
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-1.5">
                  <span
                    className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${
                      scen.consistency.status === 'consistent'
                        ? 'border-emerald-200 bg-white text-emerald-900'
                        : scen.consistency.status === 'inconsistent'
                        ? 'border-purple-400 bg-purple-100 text-purple-950'
                        : 'border-slate-300 bg-slate-100 text-slate-700'
                    }`}
                  >
                    {scen.consistency.status === 'consistent'
                      ? 'Consistent'
                      : scen.consistency.status === 'inconsistent'
                      ? 'Inconsistent (Diagnostic Only)'
                      : 'Consistency Not Assessed'}
                  </span>
                  <span
                    className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${
                      scen.safety_blocked
                        ? 'border-red-400 bg-red-100 text-red-900'
                        : scen.scenario_safety_status === 'conditional_declaration'
                        ? 'border-amber-300 bg-amber-100 text-amber-950'
                        : 'border-emerald-200 bg-emerald-50 text-emerald-900'
                    }`}
                  >
                    {scen.safety_blocked ? <ShieldAlert className="h-3.5 w-3.5" /> : <ShieldCheck className="h-3.5 w-3.5" />}
                    {scen.safety_blocked
                      ? 'Safety Blocked'
                      : scen.scenario_safety_status === 'conditional_declaration'
                      ? 'Conditional Declaration'
                      : 'Safety Gate Clear'}
                  </span>
                </div>
              </div>

              {scen.consistency.status === 'inconsistent' && (
                <div className="rounded-lg border-2 border-purple-300 bg-purple-50 p-3 text-xs text-purple-950 space-y-1">
                  <div className="font-bold">
                    DIAGNOSTIC ONLY — Not Suitable for Decision-Making
                  </div>
                  <p>{scen.consistency.reason}</p>
                  <p className="text-[11px] text-purple-900">
                    {scen.consistency.engineering_assumption_note} (Note: Scenario consistency is evaluated separately from the food-safety gate.)
                  </p>
                </div>
              )}

              {scen.safety_blocked ? (
                <div className="space-y-2 text-xs text-red-950">
                  <div className="font-bold">
                    {scen.safety_gate.headline || 'SAFETY BLOCK: Ordinary recommendations withheld for this scenario.'}
                  </div>
                  <p>{scen.safety_gate.message}</p>
                  {scen.safety_gate.required_actions?.length > 0 && (
                    <ul className="list-disc list-inside space-y-0.5 text-red-900">
                      {scen.safety_gate.required_actions.map((act) => (
                        <li key={act}>{act}</li>
                      ))}
                    </ul>
                  )}
                </div>
              ) : (
                <>
                  {/* Shelf life comparison */}
                  {scen.shelf_life_comparison && (
                    <div className="grid gap-2 sm:grid-cols-3 text-xs">
                      <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                        <div className="text-[10px] font-bold uppercase text-slate-500">Baseline Est. Shelf Life</div>
                        <div className="font-bold text-slate-900 tabular-nums">
                          {scen.shelf_life_comparison.baseline
                            ? `${scen.shelf_life_comparison.baseline.estimated_min_days}–${scen.shelf_life_comparison.baseline.estimated_max_days} days`
                            : 'N/A (baseline blocked)'}
                        </div>
                      </div>
                      <div className="rounded-lg border border-emerald-200 bg-emerald-50/60 p-2.5">
                        <div className="text-[10px] font-bold uppercase text-[#14532d]">Scenario Est. Shelf Life</div>
                        <div className="font-bold text-[#14532d] tabular-nums">
                          {scen.shelf_life_comparison.scenario.estimated_min_days}–{scen.shelf_life_comparison.scenario.estimated_max_days} days
                        </div>
                      </div>
                      <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                        <div className="text-[10px] font-bold uppercase text-slate-500">Midpoint Change (Est.)</div>
                        <div className="font-bold text-slate-900 tabular-nums">
                          {scen.shelf_life_comparison.midpoint_delta_days != null
                            ? `${scen.shelf_life_comparison.midpoint_delta_days >= 0 ? '+' : ''}${scen.shelf_life_comparison.midpoint_delta_days} days`
                            : '—'}
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Newly disqualified / newly eligible callouts */}
                  {scen.newly_disqualified_materials.length > 0 && (
                    <div className="rounded-lg border border-red-300 bg-red-50 p-3 text-xs space-y-1">
                      <div className="font-bold text-red-900 flex items-center gap-1.5">
                        <ShieldAlert className="h-3.5 w-3.5" />
                        Newly Safety-Disqualified ({scen.newly_disqualified_materials.length})
                      </div>
                      {scen.newly_disqualified_materials.map((m) => (
                        <div key={m.material_code} className="text-red-950">
                          <strong>{m.material_code}</strong> ({m.material_name}): {m.reasons[0] || 'Safety disqualifier triggered.'}
                        </div>
                      ))}
                    </div>
                  )}

                  {scen.newly_eligible_materials.length > 0 && (
                    <div className="rounded-lg border border-emerald-300 bg-emerald-50 p-3 text-xs space-y-1">
                      <div className="font-bold text-emerald-900 flex items-center gap-1.5">
                        <ShieldCheck className="h-3.5 w-3.5" />
                        Became Eligible Again ({scen.newly_eligible_materials.length})
                      </div>
                      {scen.newly_eligible_materials.map((m) => (
                        <div key={m.material_code} className="text-emerald-950">
                          <strong>{m.material_code}</strong> ({m.material_name}) — now #{m.scenario_rank} ({m.scenario_score.toFixed(1)}/100)
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Top 5 Comparison Table */}
                  <div className="overflow-x-auto">
                    {scen.diagnostic_only && (
                      <div className="mb-1.5 text-[11px] font-semibold text-purple-900">
                        Diagnostic-only ranking below (do not treat as a valid recommendation for the selected storage condition):
                      </div>
                    )}
                    <table className={`w-full text-xs border rounded-lg overflow-hidden ${scen.diagnostic_only ? 'border-purple-300' : 'border-slate-200'}`}>
                      <thead>
                        <tr className="bg-slate-100 text-left text-[11px] font-semibold uppercase tracking-wider text-slate-600">
                          <th className="px-3 py-2">Rank</th>
                          <th className="px-3 py-2">Material</th>
                          <th className="px-3 py-2">Score (Δ)</th>
                          <th className="px-3 py-2">Est. Cost / 1,000 (Δ)</th>
                          <th className="px-3 py-2">Sust. (Δ)</th>
                          <th className="px-3 py-2">Change Type</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-200 bg-white">
                        {scen.recommendations.map((rec) => {
                          const badge = changeBadge(rec.change_type)
                          return (
                            <tr key={rec.material_code}>
                              <td className="px-3 py-2 font-bold tabular-nums">
                                <span className="inline-flex items-center gap-1">
                                  #{rec.rank}
                                  {rec.rank_change != null && rec.rank_change > 0 && (
                                    <span className="text-emerald-700 inline-flex items-center text-[10px]">
                                      <ArrowUp className="h-3 w-3" />
                                      {rec.rank_change}
                                    </span>
                                  )}
                                  {rec.rank_change != null && rec.rank_change < 0 && (
                                    <span className="text-red-700 inline-flex items-center text-[10px]">
                                      <ArrowDown className="h-3 w-3" />
                                      {Math.abs(rec.rank_change)}
                                    </span>
                                  )}
                                  {rec.rank_change === 0 && (
                                    <Minus className="h-3 w-3 text-slate-400" />
                                  )}
                                </span>
                              </td>
                              <td className="px-3 py-2">
                                <div className="font-semibold text-slate-900">{rec.material_code}</div>
                                <div className="text-[11px] text-slate-500">{rec.material_name}</div>
                              </td>
                              <td className="px-3 py-2 tabular-nums">
                                <strong>{rec.compatibility_score.toFixed(1)}</strong>
                                {rec.score_delta != null && (
                                  <span className={`ml-1 text-[11px] ${rec.score_delta > 0 ? 'text-emerald-700' : rec.score_delta < 0 ? 'text-red-700' : 'text-slate-400'}`}>
                                    ({rec.score_delta >= 0 ? '+' : ''}
                                    {rec.score_delta.toFixed(1)})
                                  </span>
                                )}
                              </td>
                              <td className="px-3 py-2 tabular-nums">
                                ${rec.estimated_cost_per_1000_usd.toFixed(2)}
                                {rec.cost_delta_per_1000_usd != null && Math.abs(rec.cost_delta_per_1000_usd) > 0.005 && (
                                  <span className="ml-1 text-[11px] text-slate-500">
                                    ({rec.cost_delta_per_1000_usd >= 0 ? '+' : ''}
                                    ${rec.cost_delta_per_1000_usd.toFixed(2)})
                                  </span>
                                )}
                              </td>
                              <td className="px-3 py-2 tabular-nums">
                                {rec.sustainability_score.toFixed(1)}
                                {rec.sustainability_delta != null && Math.abs(rec.sustainability_delta) > 0.05 && (
                                  <span className="ml-1 text-[11px] text-slate-500">
                                    ({rec.sustainability_delta >= 0 ? '+' : ''}
                                    {rec.sustainability_delta.toFixed(1)})
                                  </span>
                                )}
                              </td>
                              <td className="px-3 py-2">
                                <span className={`inline-flex rounded-full border px-2 py-0.5 text-[10px] font-semibold ${badge.cls}`}>
                                  {badge.label}
                                </span>
                              </td>
                            </tr>
                          )
                        })}
                      </tbody>
                    </table>
                  </div>

                  {scen.warnings.length > 0 && (
                    <div className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-[11px] text-amber-950 space-y-0.5">
                      {scen.warnings.map((w) => (
                        <div key={w} className="flex items-start gap-1.5">
                          <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-600 mt-0.5" />
                          <span>{w}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </>
              )}
            </div>
          ))}

          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-[11px] text-slate-600">
            <strong>Disclaimer:</strong> {result.score_disclaimer}
          </div>
        </div>
      )}
    </section>
  )
}
