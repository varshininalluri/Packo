import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  AlertCircle,
  ArrowRight,
  Bookmark,
  Database,
  FileDown,
  FlaskConical,
  History,
  Trash2,
} from 'lucide-react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { dashboardApi, extractErrorMessage, foodsApi, recommendationsApi } from '../services/api'
import { LoadingSpinner } from '../components/LoadingSpinner'
import { formatBytes, formatDate } from '../utils/format'
import type { DashboardSummary } from '../types'

export function DashboardPage() {
  const [data, setData] = useState<DashboardSummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const navigate = useNavigate()

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await dashboardApi.summary()
      setData(res)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const handleDeleteSaved = async (id: number) => {
    try {
      await foodsApi.deleteSaved(id)
      load()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  if (loading) return <LoadingSpinner label="Loading dashboard metrics..." />

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Dashboard</h1>
          <p className="text-sm text-slate-600">Overview of your packaging analyses, saved products, and generated reports.</p>
        </div>
        <Link
          to="/app/analyze"
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-[#14532d] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#166534] transition"
        >
          <FlaskConical className="h-4 w-4" />
          Analyze New Food Product
        </Link>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { label: 'Total Analyses', value: data?.total_recommendations ?? 0, icon: History, sub: 'Saved recommendation sessions' },
          { label: 'Saved Products', value: data?.total_saved_products ?? 0, icon: Bookmark, sub: 'Reusable input profiles' },
          { label: 'PDF Reports', value: data?.total_reports_generated ?? 0, icon: FileDown, sub: 'Generated downloads' },
          { label: 'Material Catalog', value: data?.catalog_materials_count ?? 0, icon: Database, sub: `${data?.catalog_foods_count ?? 0} seeded commodities` },
        ].map((kpi) => {
          const Icon = kpi.icon
          return (
            <div key={kpi.label} className="card-surface p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">{kpi.label}</span>
                <Icon className="h-4.5 w-4.5 text-[#0f766e]" />
              </div>
              <div className="mt-2 text-3xl font-bold text-slate-900">{kpi.value}</div>
              <div className="mt-1 text-xs text-slate-500">{kpi.sub}</div>
            </div>
          )
        })}
      </div>

      {/* Main grid */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Recent Analyses */}
        <div className="card-surface p-5 lg:col-span-7">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-bold text-slate-900">Recently Analyzed Food Products</h2>
            <Link to="/app/history" className="text-xs font-semibold text-[#14532d] hover:underline flex items-center gap-1">
              View all <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {!data?.recent_sessions.length ? (
            <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-8 text-center">
              <FlaskConical className="mx-auto h-7 w-7 text-slate-400" />
              <p className="mt-2 text-sm font-medium text-slate-700">No analyses yet</p>
              <p className="mt-1 text-xs text-slate-500">Submit your first food commodity to get ranked packaging specifications.</p>
              <Link
                to="/app/analyze"
                className="mt-4 inline-flex items-center rounded-lg bg-[#14532d] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#166534]"
              >
                Create First Analysis
              </Link>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
                    <th className="py-2 pr-3">Product</th>
                    <th className="py-2 px-3">Top Match</th>
                    <th className="py-2 px-3">Score</th>
                    <th className="py-2 pl-3 text-right">Date</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.recent_sessions.map((s) => (
                    <tr key={s.id} className="hover:bg-slate-50">
                      <td className="py-2.5 pr-3">
                        <Link to={`/app/results/${s.id}`} className="font-semibold text-[#14532d] hover:underline">
                          {s.food_name}
                        </Link>
                        <div className="text-xs text-slate-500">{s.food_category} · {s.storage_type}</div>
                      </td>
                      <td className="py-2.5 px-3">
                        {s.best_material_code ? (
                          <span className="rounded bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-xs font-semibold text-[#14532d]">
                            {s.best_material_code}
                          </span>
                        ) : (
                          <span className="rounded bg-red-100 border border-red-300 px-2 py-0.5 text-xs font-bold text-red-800">
                            BLOCKED
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 px-3 font-semibold text-slate-800">
                        {s.best_material_code ? s.best_compatibility_score.toFixed(1) : '—'}
                      </td>
                      <td className="py-2.5 pl-3 text-right text-xs text-slate-500">{formatDate(s.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Most Recommended Materials Chart */}
        <div className="card-surface p-5 lg:col-span-5">
          <h2 className="text-base font-bold text-slate-900 mb-4">Most Recommended Materials</h2>
          {!data?.most_recommended_materials.length ? (
            <div className="flex h-52 items-center justify-center rounded-lg border border-dashed border-slate-300 bg-slate-50 text-xs text-slate-500">
              Chart populates after your first recommendation.
            </div>
          ) : (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.most_recommended_materials}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="code" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Recommendations" fill="#14532d" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Saved Products & Recent Reports */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="card-surface p-5">
          <h2 className="text-base font-bold text-slate-900 mb-3">Saved Products (Reuse Inputs)</h2>
          {!data?.saved_products.length ? (
            <p className="text-sm text-slate-500">Tick &ldquo;Save product profile&rdquo; during analysis to reuse inputs quickly.</p>
          ) : (
            <div className="space-y-2.5">
              {data.saved_products.map((sp) => (
                <div key={sp.id} className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <div>
                    <div className="text-sm font-semibold text-slate-900">{sp.name}</div>
                    <div className="text-xs text-slate-500">{sp.category_name} · {formatDate(sp.created_at)}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => navigate('/app/analyze', { state: { presetPayload: sp.payload_json } })}
                      className="rounded-md bg-white border border-slate-300 px-2.5 py-1 text-xs font-semibold text-[#14532d] hover:bg-emerald-50 cursor-pointer"
                    >
                      Reuse
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDeleteSaved(sp.id)}
                      className="rounded-md p-1 text-slate-400 hover:text-red-600 cursor-pointer"
                      aria-label="Delete saved product"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card-surface p-5">
          <h2 className="text-base font-bold text-slate-900 mb-3">Recent PDF Reports</h2>
          {!data?.recent_reports.length ? (
            <p className="text-sm text-slate-500">No PDF reports downloaded yet.</p>
          ) : (
            <div className="space-y-2.5">
              {data.recent_reports.map((rep) => (
                <div key={rep.id} className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <div className="min-w-0 pr-3">
                    <div className="truncate text-sm font-medium text-slate-900">{rep.file_name}</div>
                    <div className="text-xs text-slate-500">{formatBytes(rep.file_size_bytes)} · {formatDate(rep.created_at)}</div>
                  </div>
                  <button
                    type="button"
                    onClick={() => recommendationsApi.downloadReport(rep.session_id, `session_${rep.session_id}`)}
                    className="inline-flex shrink-0 items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-[#14532d] hover:bg-emerald-50 cursor-pointer"
                  >
                    <FileDown className="h-3.5 w-3.5" />
                    Re-download
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
