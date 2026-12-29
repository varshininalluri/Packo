import axios from 'axios'
import { useEffect, useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  Loader2,
  Quote,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  X,
} from 'lucide-react'
import { assistantApi, extractErrorMessage } from '../services/api'
import type { AssistantStatusResponse, ExtractFormResponse } from '../types'

interface FieldMeta {
  label: string
  kind: 'text' | 'number' | 'integer' | 'boolean' | 'select'
  options?: Array<{ value: string; label: string }>
}

const FIELD_METADATA: Record<string, FieldMeta> = {
  food_name: { label: 'Food Commodity Name', kind: 'text' },
  food_category: {
    label: 'Food Category',
    kind: 'select',
    options: [
      'Fruits',
      'Vegetables',
      'Dairy Products',
      'Meat and Poultry',
      'Fish and Seafood',
      'Bakery Products',
      'Cereals and Grains',
      'Nuts and Oilseeds',
      'Processed Foods',
      'Beverages',
    ].map((c) => ({ value: c, label: c })),
  },
  variety: { label: 'Specific Variety', kind: 'text' },
  processing_condition: {
    label: 'Processing Condition',
    kind: 'select',
    options: [
      { value: 'fresh', label: 'Fresh' },
      { value: 'processed', label: 'Processed' },
      { value: 'dried', label: 'Dried' },
      { value: 'frozen', label: 'Frozen' },
      { value: 'ready-to-eat', label: 'Ready-to-eat' },
    ],
  },
  moisture_content_pct: { label: 'Moisture Content (%)', kind: 'number' },
  fat_content_pct: { label: 'Oil / Fat Content (%)', kind: 'number' },
  ph_value: { label: 'pH Value (0–14)', kind: 'number' },
  water_activity: { label: 'Water Activity (aw, 0–1)', kind: 'number' },
  microbial_risk: {
    label: 'Initial Microbial Risk',
    kind: 'select',
    options: [
      { value: 'low', label: 'Low' },
      { value: 'medium', label: 'Medium' },
      { value: 'high', label: 'High' },
    ],
  },
  respiration_rate_ml_o2_kg_h: { label: 'O₂ Resp. Rate (mL/kg·h)', kind: 'number' },
  respiration_rate_ml_co2_kg_h: { label: 'CO₂ Resp. Rate (mL/kg·h)', kind: 'number' },
  oxygen_sensitivity: {
    label: 'Oxygen Sensitivity',
    kind: 'select',
    options: [
      { value: 'low', label: 'Low' },
      { value: 'medium', label: 'Medium' },
      { value: 'high', label: 'High' },
    ],
  },
  light_sensitivity: {
    label: 'Light Sensitivity',
    kind: 'select',
    options: [
      { value: 'low', label: 'Low' },
      { value: 'medium', label: 'Medium' },
      { value: 'high', label: 'High' },
    ],
  },
  moisture_sensitivity: {
    label: 'Moisture Sensitivity',
    kind: 'select',
    options: [
      { value: 'low', label: 'Low' },
      { value: 'medium', label: 'Medium' },
      { value: 'high', label: 'High' },
    ],
  },
  oxidation_sensitivity: {
    label: 'Oxidation Sensitivity',
    kind: 'select',
    options: [
      { value: 'low', label: 'Low' },
      { value: 'medium', label: 'Medium' },
      { value: 'high', label: 'High' },
    ],
  },
  desired_shelf_life_days: { label: 'Desired Shelf Life (days)', kind: 'integer' },
  storage_temp_c: { label: 'Storage Temperature (°C)', kind: 'number' },
  relative_humidity_pct: { label: 'Relative Humidity (%)', kind: 'number' },
  storage_type: {
    label: 'Storage Type',
    kind: 'select',
    options: [
      { value: 'ambient', label: 'Ambient' },
      { value: 'chilled', label: 'Chilled' },
      { value: 'frozen', label: 'Frozen' },
    ],
  },
  exposure_to_sunlight: { label: 'Exposed to Sunlight / Retail Light', kind: 'boolean' },
  transport_duration_hours: { label: 'Transport Duration (hours)', kind: 'number' },
  transport_type: {
    label: 'Transport Type',
    kind: 'select',
    options: [
      { value: 'road_ambient', label: 'Road (Ambient)' },
      { value: 'road_refrigerated', label: 'Road (Refrigerated / Reefer)' },
      { value: 'sea_container', label: 'Sea Freight' },
      { value: 'air_cargo', label: 'Air Cargo' },
      { value: 'local_farm_market', label: 'Local Farm-to-Market' },
    ],
  },
  mechanical_handling_intensity: {
    label: 'Mechanical Handling Intensity',
    kind: 'select',
    options: [
      { value: 'low', label: 'Low' },
      { value: 'medium', label: 'Medium' },
      { value: 'high', label: 'High' },
    ],
  },
  vibration_impact_exposure: {
    label: 'Vibration & Impact Exposure',
    kind: 'select',
    options: [
      { value: 'low', label: 'Low' },
      { value: 'medium', label: 'Medium' },
      { value: 'high', label: 'High' },
    ],
  },
  preferred_packaging_type: {
    label: 'Preferred Packaging Format',
    kind: 'select',
    options: [
      { value: 'pouch', label: 'Flexible Pouch' },
      { value: 'wrap', label: 'Flow-Wrap / Film' },
      { value: 'tray', label: 'Rigid Tray / Clamshell' },
      { value: 'bottle', label: 'Bottle' },
      { value: 'jar', label: 'Glass Jar' },
      { value: 'can', label: 'Metal Can' },
      { value: 'bag', label: 'Bag / Sack' },
    ],
  },
  max_packaging_cost_usd: { label: 'Max Unit Cost (USD / pack)', kind: 'number' },
  sustainability_preference: {
    label: 'Optimization Priority',
    kind: 'select',
    options: [
      { value: 'balanced', label: 'Balanced' },
      { value: 'high', label: 'Sustainability Priority' },
      { value: 'performance_first', label: 'Maximum Barrier Performance' },
    ],
  },
  recyclability_requirement: { label: 'Prioritize Recyclable Materials', kind: 'boolean' },
  biodegradable_preference: { label: 'Consider Biodegradable Options', kind: 'boolean' },
  packaging_weight_g: { label: 'Override Unit Weight (g)', kind: 'number' },
  product_mass_kg: { label: 'Product Mass (kg)', kind: 'number' },
  headspace_volume_l: { label: 'Headspace Volume (L)', kind: 'number' },
  package_surface_area_m2: { label: 'Surface Area (m²)', kind: 'number' },
}

const DEFAULT_PRIVACY_NOTICE =
  "Your product description is sent to Google's Generative Language API (default model gemini-3.1-flash-lite, fallback gemma-4-26b-a4b-it) to extract form fields. Do not enter confidential, proprietary, trade-secret, or personal information."

interface Props {
  onApplyFields: (values: Record<string, unknown>, editedKeys: string[]) => void
}

export function AssistantExtractBox({ onApplyFields }: Props) {
  const [status, setStatus] = useState<AssistantStatusResponse | null>(null)
  const [description, setDescription] = useState('')
  const [loading, setLoading] = useState(false)
  const [retryingHint, setRetryingHint] = useState(false)
  const [error, setError] = useState('')
  const [errorKind, setErrorKind] = useState<'unavailable' | 'timeout' | 'error' | null>(null)
  const [result, setResult] = useState<ExtractFormResponse | null>(null)
  const [selected, setSelected] = useState<Record<string, boolean>>({})
  const [draftValues, setDraftValues] = useState<Record<string, unknown>>({})
  const [editedKeys, setEditedKeys] = useState<Record<string, boolean>>({})
  const [appliedCount, setAppliedCount] = useState<number | null>(null)

  useEffect(() => {
    assistantApi
      .status()
      .then((s) => setStatus(s))
      .catch(() => setStatus(null))
  }, [])

  useEffect(() => {
    if (!loading) {
      setRetryingHint(false)
      return
    }
    const timer = window.setTimeout(() => setRetryingHint(true), 3500)
    return () => window.clearTimeout(timer)
  }, [loading])

  const handleExtract = async () => {
    const trimmed = description.trim()
    if (trimmed.length < 5) {
      setError('Please describe your product in at least 5 characters.')
      setErrorKind('error')
      return
    }
    setError('')
    setErrorKind(null)
    setAppliedCount(null)
    setLoading(true)
    try {
      const data = await assistantApi.extractForm(trimmed)
      setResult(data)
      const nextSelected: Record<string, boolean> = {}
      const nextDraft: Record<string, unknown> = {}
      for (const [k, v] of Object.entries(data.extracted_fields)) {
        nextSelected[k] = true
        nextDraft[k] = v
      }
      setSelected(nextSelected)
      setDraftValues(nextDraft)
      setEditedKeys({})
    } catch (err) {
      const statusCode = axios.isAxiosError(err) ? err.response?.status : undefined
      if (statusCode === 503) {
        setErrorKind('unavailable')
      } else if (statusCode === 504) {
        setErrorKind('timeout')
      } else {
        setErrorKind('error')
      }
      setError(extractErrorMessage(err))
      setResult(null)
    } finally {
      setLoading(false)
    }
  }

  const handleDraftChange = (key: string, value: unknown) => {
    setDraftValues((prev) => ({ ...prev, [key]: value }))
    setEditedKeys((prev) => ({ ...prev, [key]: true }))
  }

  const handleApply = () => {
    const toApply: Record<string, unknown> = {}
    const userEdited: string[] = []
    for (const [key, isChecked] of Object.entries(selected)) {
      if (!isChecked) continue
      const meta = FIELD_METADATA[key]
      const raw = draftValues[key]
      if (meta?.kind === 'number') {
        if (raw === '' || raw === null || raw === undefined) continue
        const n = Number(raw)
        if (Number.isNaN(n)) continue
        toApply[key] = n
      } else if (meta?.kind === 'integer') {
        if (raw === '' || raw === null || raw === undefined) continue
        const n = Number(raw)
        if (!Number.isInteger(n)) continue
        toApply[key] = n
      } else {
        toApply[key] = raw
      }
      if (editedKeys[key]) userEdited.push(key)
    }
    const count = Object.keys(toApply).length
    if (count === 0) return
    onApplyFields(toApply, userEdited)
    setAppliedCount(count)
  }

  const extractedEntries = result ? Object.entries(result.extracted_fields) : []
  const privacyText = status?.privacy_notice || result?.privacy_notice || DEFAULT_PRIVACY_NOTICE
  const unavailable = status !== null && !status.available

  return (
    <section className="card-surface p-5 border-emerald-200 bg-gradient-to-br from-emerald-50/40 via-white to-teal-50/30 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#14532d]/10 text-[#14532d]">
            <Sparkles className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-slate-900">
              Describe Your Product in Plain Words (Optional AI Helper)
            </h2>
            <p className="text-xs text-slate-600">
              Extracts only explicitly stated fields for your review — never guesses missing values or picks materials.
            </p>
          </div>
        </div>
        {status?.model && (
          <span className="inline-flex items-center rounded-full border border-slate-200 bg-white px-2.5 py-0.5 text-[11px] font-medium text-slate-600">
            Model: {status.model}
            {status.fallback_model ? ` · Fallback: ${status.fallback_model}` : ''}
          </span>
        )}
      </div>

      {/* Mandatory Google API privacy warning */}
      <div
        role="note"
        className="flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50/80 px-3 py-2 text-xs text-amber-950"
      >
        <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5 text-amber-700" />
        <span>
          <strong>Privacy notice:</strong> {privacyText}
        </span>
      </div>

      {unavailable && (
        <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700">
          AI extraction is currently unavailable ({status.reason || 'not configured'}). You can fill the Analyze form manually below.
        </div>
      )}

      <div className="space-y-2.5">
        <label htmlFor="ai-product-description" className="block text-xs font-semibold text-slate-700">
          Product description
        </label>
        <textarea
          id="ai-product-description"
          rows={3}
          maxLength={2000}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          disabled={unavailable || loading}
          placeholder="Example: Fresh Alphonso mangoes, moisture 82%, pH 4.2, stored chilled at 8 C and 85% relative humidity for 14 days, shipped by refrigerated road for 18 hours, prioritize recyclable materials."
          className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-[#14532d] focus:outline-none focus:ring-2 focus:ring-emerald-100 disabled:bg-slate-100"
        />
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-[11px] text-slate-500">
            {description.length}/2000 characters · Missing fields stay blank for you to enter.
          </span>
          <div className="flex items-center gap-2">
            {result && (
              <button
                type="button"
                onClick={() => {
                  setResult(null)
                  setAppliedCount(null)
                }}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
              >
                <X className="h-3.5 w-3.5" />
                Dismiss
              </button>
            )}
            <button
              type="button"
              onClick={handleExtract}
              disabled={unavailable || loading || description.trim().length < 5}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#0f766e] px-4 py-1.5 text-xs font-semibold text-white hover:bg-[#115e59] disabled:opacity-50 cursor-pointer transition"
            >
              {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
              {loading ? 'Extracting...' : 'Extract Fields'}
            </button>
          </div>
        </div>
      </div>

      {loading && (
        <div
          role="status"
          aria-live="polite"
          className="flex items-start gap-2 rounded-lg border border-teal-200 bg-teal-50/70 px-3 py-2 text-xs text-teal-900"
        >
          <Loader2 className="h-4 w-4 shrink-0 mt-0.5 animate-spin text-[#0f766e]" />
          <span>
            {retryingHint
              ? 'Still working — if the primary AI model is busy (503/429), Packo is retrying or trying the fallback model within the request deadline.'
              : 'Extracting explicitly stated fields from your product description...'}
          </span>
        </div>
      )}

      {error && (errorKind === 'unavailable' || errorKind === 'timeout' ? (
        <div
          role="alert"
          className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950"
        >
          <div className="flex items-start gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-amber-700" />
            <div className="space-y-0.5">
              <div className="font-semibold">
                {errorKind === 'timeout'
                  ? 'AI assistant timed out'
                  : 'AI assistant temporarily unavailable'}
              </div>
              <p>{error}</p>
              <p className="text-[11px] text-amber-900">
                No values were fabricated or applied. You can retry or complete the Analyze form manually below.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={handleExtract}
            disabled={loading || description.trim().length < 5}
            className="inline-flex items-center justify-center gap-1.5 shrink-0 rounded-lg border border-amber-400 bg-white px-3 py-1.5 text-xs font-semibold text-amber-900 hover:bg-amber-100 disabled:opacity-50 cursor-pointer"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </button>
        </div>
      ) : (
        <div role="alert" className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-800">
          <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      ))}

      {appliedCount !== null && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-2.5 text-xs font-medium text-emerald-900">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" />
          Applied {appliedCount} field(s) to the form below. Review badges showing &ldquo;From description&rdquo; or &ldquo;Edited&rdquo; before submitting.
        </div>
      )}

      {result && (
        <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2.5">
            <div>
              <h3 className="text-sm font-bold text-slate-900">
                Review Extracted Values ({extractedEntries.length} grounded)
              </h3>
              <p className="text-[11px] text-slate-500">
                Uncheck any item you do not want applied. Every value shows the exact supporting words from your text.
              </p>
            </div>
            <span className="inline-flex items-center gap-1.5 text-[11px] text-slate-500">
              {result.fallback_used && (
                <span className="rounded border border-amber-200 bg-amber-50 px-1.5 py-0.5 font-semibold text-amber-800">
                  Fallback used
                </span>
              )}
              {(result.latency_ms / 1000).toFixed(1)}s · {result.model}
              {result.attempts && result.attempts > 1 ? ` · ${result.attempts} attempts` : ''}
            </span>
          </div>

          {result.warnings.length > 0 && (
            <div className="space-y-1.5 rounded-lg border border-amber-200 bg-amber-50/70 p-3 text-xs text-amber-900">
              {result.warnings.map((w, idx) => (
                <div key={idx} className="flex items-start gap-2">
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5 text-amber-700" />
                  <span>{w}</span>
                </div>
              ))}
            </div>
          )}

          {result.dropped_fields.length > 0 && (
            <div className="rounded-lg border border-rose-200 bg-rose-50/70 p-3 text-xs text-rose-900 space-y-1">
              <div className="font-semibold">
                Dropped ungrounded value(s) ({result.dropped_fields.length}):
              </div>
              <ul className="list-disc pl-5 space-y-0.5">
                {result.dropped_fields.map((d) => (
                  <li key={d.field}>
                    <span className="font-medium">{FIELD_METADATA[d.field]?.label || d.field}</span>: {d.reason}
                    {d.evidence_quote ? ` (model cited: "${d.evidence_quote}")` : ''}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {extractedEntries.length > 0 ? (
            <div className="divide-y divide-slate-100">
              {extractedEntries.map(([key]) => {
                const meta = FIELD_METADATA[key] || { label: key, kind: 'text' as const }
                const quote = result.evidence_quotes[key] || ''
                const checked = Boolean(selected[key])
                const val = draftValues[key]
                return (
                  <div key={key} className="py-2.5 flex flex-col sm:flex-row sm:items-center gap-2.5">
                    <label className="flex items-center gap-2 sm:w-64 shrink-0 text-xs font-semibold text-slate-800 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) => setSelected((prev) => ({ ...prev, [key]: e.target.checked }))}
                        className="h-4 w-4 accent-[#14532d]"
                      />
                      <span>{meta.label}</span>
                    </label>

                    <div className="sm:w-52 shrink-0">
                      {meta.kind === 'select' && meta.options ? (
                        <select
                          value={String(val ?? '')}
                          onChange={(e) => handleDraftChange(key, e.target.value)}
                          className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900"
                        >
                          {meta.options.map((opt) => (
                            <option key={opt.value} value={opt.value}>
                              {opt.label}
                            </option>
                          ))}
                        </select>
                      ) : meta.kind === 'boolean' ? (
                        <select
                          value={val ? 'true' : 'false'}
                          onChange={(e) => handleDraftChange(key, e.target.value === 'true')}
                          className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900"
                        >
                          <option value="true">Yes</option>
                          <option value="false">No</option>
                        </select>
                      ) : (
                        <input
                          type={meta.kind === 'text' ? 'text' : 'number'}
                          step={meta.kind === 'integer' ? '1' : 'any'}
                          value={val === undefined || val === null ? '' : String(val)}
                          onChange={(e) => handleDraftChange(key, e.target.value)}
                          className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900"
                        />
                      )}
                    </div>

                    <div className="flex items-start gap-1.5 text-[11px] text-slate-600 min-w-0">
                      <Quote className="h-3 w-3 shrink-0 mt-0.5 text-emerald-700" />
                      <span className="italic break-words">&ldquo;{quote}&rdquo;</span>
                    </div>
                  </div>
                )
              })}
            </div>
          ) : (
            <p className="text-xs text-slate-600">
              No grounded fields were returned. Add more explicit details or enter values directly below.
            </p>
          )}

          {extractedEntries.length > 0 && (
            <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
              <button
                type="button"
                onClick={handleApply}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#14532d] px-4 py-2 text-xs font-semibold text-white hover:bg-[#166534] cursor-pointer"
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                Apply Selected Values to Form
              </button>
            </div>
          )}

          {result.follow_up_questions.length > 0 && (
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700 space-y-1.5">
              <div className="flex items-center gap-1.5 font-semibold text-slate-800">
                <HelpCircle className="h-3.5 w-3.5 text-slate-600" />
                Not mentioned — left empty ({result.missing_fields.length} key field(s)):
              </div>
              <ul className="list-disc pl-5 space-y-0.5 text-[11px] text-slate-600">
                {result.follow_up_questions.slice(0, 6).map((q) => (
                  <li key={q}>{q}</li>
                ))}
                {result.follow_up_questions.length > 6 && (
                  <li>…and {result.follow_up_questions.length - 6} more key field(s) below.</li>
                )}
              </ul>
            </div>
          )}

          <p className="text-[11px] text-slate-500">{result.disclaimer}</p>
        </div>
      )}
    </section>
  )
}
