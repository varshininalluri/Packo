import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { AlertCircle, GitCompare } from 'lucide-react'
import { extractErrorMessage, recommendationsApi } from '../services/api'
import { LoadingSpinner } from '../components/LoadingSpinner'
import type { RecommendationListItem, RecommendationSessionDetail } from '../types'

export function ComparePage() {
  const location = useLocation()
  const preselected = (location.state as { sessionIds?: number[] } | null)?.sessionIds || []

  const [sessions, setSessions] = useState<RecommendationListItem[]>([])
  const [selectedIds, setSelectedIds] = useState<number[]>(preselected)
  const [compared, setCompared] = useState<RecommendationSessionDetail[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    recommendationsApi
      .list()
      .then((list) => {
        setSessions(list)
        if (preselected.length >= 2) {
          return recommendationsApi.compare(preselected).then(setCompared)
        }
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const runCompare = async () => {
    if (selectedIds.length < 2) {
      setError('Select at least 2 sessions to compare.')
      return
    }
    setError('')
    try {
      const res = await recommendationsApi.compare(selectedIds)
      setCompared(res)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const toggle = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 4 ? [...prev, id] : prev
    )
  }

  if (loading) return <LoadingSpinner label="Loading sessions..." />

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Compare Packaging Analyses</h1>
        <p className="text-sm text-slate-600">Select 2 to 4 saved recommendation sessions to evaluate trade-offs side by side.</p>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          <AlertCircle className="h-4 w-4" /> {error}
        </div>
      )}

      <div className="card-surface p-5">
        <div className="flex flex-wrap gap-2 mb-4">
          {sessions.length === 0 ? (
            <p className="text-sm text-slate-500">Run at least two food analyses to use comparison.</p>
          ) : (
            sessions.map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => toggle(s.id)}
                className={`rounded-lg border px-3 py-1.5 text-xs font-medium cursor-pointer transition ${
                  selectedIds.includes(s.id)
                    ? 'border-[#14532d] bg-[#ecfdf5] text-[#14532d]'
                    : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
                }`}
              >
                #{s.id} {s.food_name} ({s.top_material_code})
              </button>
            ))
          )}
        </div>
        <button
          type="button"
          onClick={runCompare}
          disabled={selectedIds.length < 2}
          className="inline-flex items-center gap-2 rounded-lg bg-[#14532d] px-4 py-2 text-xs font-semibold text-white disabled:opacity-50 cursor-pointer"
        >
          <GitCompare className="h-4 w-4" /> Compare ({selectedIds.length})
        </button>
      </div>

      {compared.length >= 2 && (
        <div className="card-surface overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-slate-100 border-b border-slate-200 text-left text-xs font-semibold uppercase tracking-wider text-slate-600">
                <th className="px-4 py-3">Metric</th>
                {compared.map((c) => (
                  <th key={c.id} className="px-4 py-3">#{c.id} {c.food_name}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 bg-white text-xs">
              <tr>
                <td className="px-4 py-2.5 font-semibold text-slate-700">Category / State</td>
                {compared.map((c) => <td key={c.id} className="px-4 py-2.5">{c.food_category} ({c.processing_condition})</td>)}
              </tr>
              <tr>
                <td className="px-4 py-2.5 font-semibold text-slate-700">Storage Condition</td>
                {compared.map((c) => <td key={c.id} className="px-4 py-2.5 capitalize">{c.storage_type} · {c.storage_temp_c}°C / {c.relative_humidity_pct}% RH</td>)}
              </tr>
              <tr>
                <td className="px-4 py-2.5 font-semibold text-slate-700">Top Recommended Material</td>
                {compared.map((c) => <td key={c.id} className="px-4 py-2.5 font-bold text-[#14532d]">{c.summary.best_material_name}</td>)}
              </tr>
              <tr>
                <td className="px-4 py-2.5 font-semibold text-slate-700">Compatibility Score</td>
                {compared.map((c) => <td key={c.id} className="px-4 py-2.5 font-bold">{c.summary.best_compatibility_score.toFixed(1)}/100</td>)}
              </tr>
              <tr>
                <td className="px-4 py-2.5 font-semibold text-slate-700">Est. Shelf-Life Range</td>
                {compared.map((c) => (
                  <td key={c.id} className="px-4 py-2.5">
                    {c.shelf_life_prediction ? `${c.shelf_life_prediction.estimated_min_days}–${c.shelf_life_prediction.estimated_max_days} days` : '—'} (Target {c.desired_shelf_life_days}d)
                  </td>
                ))}
              </tr>
              <tr>
                <td className="px-4 py-2.5 font-semibold text-slate-700">MAP Mode</td>
                {compared.map((c) => <td key={c.id} className="px-4 py-2.5">{c.map_analysis.recommended_mode}</td>)}
              </tr>
              <tr>
                <td className="px-4 py-2.5 font-semibold text-slate-700">Top Cost / 1,000* (USD)</td>
                {compared.map((c) => <td key={c.id} className="px-4 py-2.5">${c.recommendations[0]?.estimated_cost_per_1000_usd.toFixed(2)}</td>)}
              </tr>
              <tr>
                <td className="px-4 py-2.5 font-semibold text-slate-700">Sustainability Score</td>
                {compared.map((c) => <td key={c.id} className="px-4 py-2.5">{c.recommendations[0]?.sustainability_score.toFixed(1)}/100</td>)}
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
