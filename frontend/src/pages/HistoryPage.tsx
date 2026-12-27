import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AlertCircle, Eye, FileDown, GitCompare, RotateCcw, Trash2 } from 'lucide-react'
import { extractErrorMessage, recommendationsApi } from '../services/api'
import { LoadingSpinner } from '../components/LoadingSpinner'
import { formatDate } from '../utils/format'
import type { RecommendationListItem } from '../types'

export function HistoryPage() {
  const navigate = useNavigate()
  const [items, setItems] = useState<RecommendationListItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState<number[]>([])

  const load = () => {
    setLoading(true)
    recommendationsApi
      .list()
      .then(setItems)
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    load()
  }, [])

  const toggleSelect = (id: number) => {
    setSelected((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 4 ? [...prev, id] : prev
    )
  }

  const handleDelete = async (id: number) => {
    if (!window.confirm('Delete this recommendation session permanently?')) return
    try {
      await recommendationsApi.delete(id)
      setSelected((prev) => prev.filter((x) => x !== id))
      load()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleReuse = async (id: number) => {
    try {
      const detail = await recommendationsApi.get(id)
      navigate('/app/analyze', { state: { presetPayload: detail.input_payload } })
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  if (loading) return <LoadingSpinner label="Loading recommendation history..." />

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Recommendation History & Reports</h1>
          <p className="text-sm text-slate-600">Inspect previous analyses, download PDF reports, reuse inputs, or compare up to 4 sessions.</p>
        </div>
        {selected.length >= 2 && (
          <button
            type="button"
            onClick={() => navigate('/app/compare', { state: { sessionIds: selected } })}
            className="inline-flex items-center gap-2 rounded-lg bg-[#0f766e] px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 cursor-pointer"
          >
            <GitCompare className="h-4 w-4" />
            Compare Selected ({selected.length})
          </button>
        )}
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          <AlertCircle className="h-4 w-4" /> {error}
        </div>
      )}

      {items.length === 0 ? (
        <div className="card-surface p-10 text-center">
          <p className="text-sm font-medium text-slate-700">No saved recommendations yet.</p>
          <Link to="/app/analyze" className="mt-3 inline-block rounded-lg bg-[#14532d] px-4 py-2 text-xs font-semibold text-white">
            Start First Analysis
          </Link>
        </div>
      ) : (
        <div className="card-surface overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-slate-100 text-left text-xs font-semibold uppercase tracking-wider text-slate-600 border-b border-slate-200">
                  <th className="px-4 py-3 w-10">Cmp</th>
                  <th className="px-4 py-3">Food Product</th>
                  <th className="px-4 py-3">Storage</th>
                  <th className="px-4 py-3">Top Material</th>
                  <th className="px-4 py-3">Score</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <input
                        type="checkbox"
                        checked={selected.includes(item.id)}
                        onChange={() => toggleSelect(item.id)}
                        className="h-4 w-4 accent-[#14532d] cursor-pointer"
                        aria-label={`Select session ${item.id}`}
                      />
                    </td>
                    <td className="px-4 py-3">
                      <Link to={`/app/results/${item.id}`} className="font-semibold text-[#14532d] hover:underline">
                        {item.food_name}
                      </Link>
                      <div className="text-xs text-slate-500">{item.food_category} · {item.processing_condition}</div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-700 capitalize">
                      {item.storage_type} ({item.storage_temp_c}°C)<br />
                      <span className="text-slate-400">Target: {item.desired_shelf_life_days}d</span>
                    </td>
                    <td className="px-4 py-3">
                      {item.top_material_code ? (
                        <span className="rounded bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-xs font-semibold text-[#14532d]">
                          {item.top_material_code}
                        </span>
                      ) : (
                        <span className="rounded bg-red-100 border border-red-300 px-2 py-0.5 text-xs font-bold text-red-800">
                          BLOCKED
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 font-bold text-slate-900 whitespace-nowrap">
                      {item.top_material_code ? item.top_compatibility_score.toFixed(1) : '—'}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">{formatDate(item.created_at)}</td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <div className="flex items-center justify-end gap-1.5">
                        <Link
                          to={`/app/results/${item.id}`}
                          className="rounded p-1.5 text-slate-500 hover:bg-slate-100 hover:text-[#14532d]"
                          title="View Results"
                        >
                          <Eye className="h-4 w-4" />
                        </Link>
                        <button
                          type="button"
                          onClick={() => recommendationsApi.downloadReport(item.id, item.food_name)}
                          className="rounded p-1.5 text-slate-500 hover:bg-slate-100 hover:text-[#14532d] cursor-pointer"
                          title="Download PDF"
                        >
                          <FileDown className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleReuse(item.id)}
                          className="rounded p-1.5 text-slate-500 hover:bg-slate-100 hover:text-[#0f766e] cursor-pointer"
                          title="Reuse Inputs"
                        >
                          <RotateCcw className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDelete(item.id)}
                          className="rounded p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600 cursor-pointer"
                          title="Delete"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
