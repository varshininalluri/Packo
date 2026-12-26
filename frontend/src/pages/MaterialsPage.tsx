import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { AlertCircle, Search } from 'lucide-react'
import { extractErrorMessage, materialsApi } from '../services/api'
import { LoadingSpinner } from '../components/LoadingSpinner'
import { costTierLabel, formatLevel, levelBadgeColor } from '../utils/format'
import type { MaterialSummary } from '../types'

const CATEGORIES = ['All', 'Polyolefin', 'Polyester', 'Vinyl', 'Barrier Foil', 'Cellulosic / Bio-based', 'Rigid', 'Multilayer', 'Specialty Film']

export function MaterialsPage() {
  const location = useLocation()
  const basePath = location.pathname.startsWith('/app') ? '/app/materials' : '/materials'

  const [materials, setMaterials] = useState<MaterialSummary[]>([])
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('All')
  const [onlyBio, setOnlyBio] = useState(false)
  const [onlyMap, setOnlyMap] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    setLoading(true)
    materialsApi
      .list({
        search: search || undefined,
        category: category !== 'All' ? category : undefined,
        biodegradable: onlyBio ? true : undefined,
        map_suitable: onlyMap ? true : undefined,
      })
      .then(setMaterials)
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [search, category, onlyBio, onlyMap])

  return (
    <div className={basePath === '/materials' ? 'mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-6' : 'space-y-6'}>
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Food Packaging Material Knowledge Base</h1>
        <p className="mt-1 text-sm text-slate-600">
          Structured database of 20 packaging materials with OTR/WVTR ranges, test conditions, data-provenance tags, and references.
        </p>
      </div>

      {/* Filters */}
      <div className="card-surface p-4 flex flex-col lg:flex-row gap-3 lg:items-center justify-between">
        <div className="relative flex-1 min-w-[260px]">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search name, code (BOPP, PLA), or polymer..."
            className="w-full rounded-lg border border-slate-300 bg-white pl-9 pr-3 py-2 text-sm focus:border-[#14532d] focus:outline-none focus:ring-2 focus:ring-emerald-100"
          />
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-[#14532d] focus:outline-none"
          >
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>{c === 'All' ? 'All Categories' : c}</option>
            ))}
          </select>
          <label className="flex items-center gap-1.5 text-xs font-medium text-slate-700 cursor-pointer">
            <input type="checkbox" checked={onlyBio} onChange={(e) => setOnlyBio(e.target.checked)} className="accent-[#14532d]" />
            Biodegradable
          </label>
          <label className="flex items-center gap-1.5 text-xs font-medium text-slate-700 cursor-pointer">
            <input type="checkbox" checked={onlyMap} onChange={(e) => setOnlyMap(e.target.checked)} className="accent-[#14532d]" />
            MAP-suitable
          </label>
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          <AlertCircle className="h-4 w-4" /> {error}
        </div>
      )}

      {loading ? (
        <LoadingSpinner label="Loading packaging materials..." />
      ) : materials.length === 0 ? (
        <div className="card-surface p-10 text-center text-sm text-slate-500">
          No packaging materials matched your filter criteria.
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {materials.map((m) => (
            <Link
              key={m.id}
              to={`${basePath}/${m.id}`}
              className="card-surface p-5 hover:border-[#14532d] transition flex flex-col justify-between"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-bold text-slate-700">{m.code}</span>
                  <span className="text-[11px] font-medium text-slate-500">{m.category}</span>
                </div>
                <h3 className="mt-2.5 text-sm font-bold text-slate-900">{m.name}</h3>
                <p className="mt-1 text-xs text-slate-500 line-clamp-2">{m.composition}</p>

                <div className="mt-3 space-y-1 text-xs text-slate-700">
                  <div className="truncate"><span className="text-slate-400">OTR:</span> {m.otr_summary}</div>
                  <div className="truncate"><span className="text-slate-400">WVTR:</span> {m.wvtr_summary}</div>
                </div>
              </div>

              <div className="mt-4 pt-3 border-t border-slate-100 flex flex-wrap items-center gap-1.5 text-[11px]">
                <span className={`rounded-full border px-2 py-0.5 font-medium ${levelBadgeColor(m.oxygen_barrier_level)}`}>
                  O₂: {formatLevel(m.oxygen_barrier_level)}
                </span>
                <span className={`rounded-full border px-2 py-0.5 font-medium ${levelBadgeColor(m.moisture_barrier_level)}`}>
                  H₂O: {formatLevel(m.moisture_barrier_level)}
                </span>
                <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 font-medium text-slate-600">
                  Cost: {costTierLabel(m.relative_cost_tier)}
                </span>
                {m.biodegradable && (
                  <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-800">
                    Biodegradable*
                  </span>
                )}
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
