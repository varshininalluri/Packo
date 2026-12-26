import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { AlertCircle, ArrowLeft, CheckCircle2, AlertTriangle } from 'lucide-react'
import { extractErrorMessage, materialsApi } from '../services/api'
import { LoadingSpinner } from '../components/LoadingSpinner'
import { costTierLabel, formatLevel, levelBadgeColor } from '../utils/format'
import type { MaterialDetail } from '../types'

export function MaterialDetailPage() {
  const { id } = useParams()
  const location = useLocation()
  const backPath = location.pathname.startsWith('/app') ? '/app/materials' : '/materials'

  const [material, setMaterial] = useState<MaterialDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!id) return
    setLoading(true)
    materialsApi
      .detail(Number(id))
      .then(setMaterial)
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [id])

  if (loading) return <LoadingSpinner label="Loading material specifications..." />
  if (error || !material) {
    return (
      <div className="mx-auto max-w-4xl p-8 text-center">
        <AlertCircle className="mx-auto h-7 w-7 text-red-500" />
        <p className="mt-2 text-sm text-slate-700">{error || 'Material not found.'}</p>
        <Link to={backPath} className="mt-4 inline-block text-sm font-semibold text-[#14532d] hover:underline">Back to Materials</Link>
      </div>
    )
  }

  const cost = material.costs[0]

  return (
    <div className={backPath === '/materials' ? 'mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-6' : 'space-y-6'}>
      <div>
        <Link to={backPath} className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-[#14532d] mb-2">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Materials Database
        </Link>
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="rounded bg-[#14532d] px-2.5 py-0.5 text-xs font-bold text-white">{material.code}</span>
          <h1 className="text-2xl font-bold text-slate-900">{material.name}</h1>
          <span className="rounded-full border border-slate-200 bg-white px-2.5 py-0.5 text-xs font-medium text-slate-700">{material.category}</span>
          {material.is_multilayer && (
            <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-800">Multilayer Structure</span>
          )}
        </div>
        <p className="mt-2 text-sm text-slate-600 max-w-3xl">{material.description}</p>
      </div>

      {/* Measured / Sourced Properties with Test Conditions */}
      <section className="card-surface p-6">
        <h2 className="text-base font-bold text-slate-900 mb-1">Measured & Sourced Property Ranges</h2>
        <p className="text-xs text-slate-500 mb-4">Values vary by resin grade, orientation, coating, thickness, temperature, and relative humidity.</p>
        <div className="overflow-x-auto">
          <table className="w-full text-sm border border-slate-200 rounded-lg overflow-hidden">
            <thead>
              <tr className="bg-slate-100 text-left text-xs font-semibold uppercase tracking-wider text-slate-600">
                <th className="px-3.5 py-2.5">Property</th>
                <th className="px-3.5 py-2.5">Range / Value</th>
                <th className="px-3.5 py-2.5">Test Condition</th>
                <th className="px-3.5 py-2.5">Data Status</th>
                <th className="px-3.5 py-2.5">Reference</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 bg-white">
              {material.properties.map((p) => (
                <tr key={p.id}>
                  <td className="px-3.5 py-2.5 font-semibold text-slate-900">{p.display_label}</td>
                  <td className="px-3.5 py-2.5 text-slate-800">
                    {p.value_min !== null && p.value_min !== undefined && p.value_max !== null && p.value_max !== undefined
                      ? `${p.value_min}–${p.value_max} ${p.unit}`
                      : 'Unavailable / Porous'}
                    {p.notes && <div className="text-[11px] text-slate-500 mt-0.5">{p.notes}</div>}
                  </td>
                  <td className="px-3.5 py-2.5 text-xs text-slate-600">
                    {p.test_condition ? (
                      <>
                        <div>{p.test_condition.test_standard || p.test_condition.condition_name}</div>
                        <div className="text-slate-400">
                          {p.test_condition.temperature_c !== null ? `${p.test_condition.temperature_c}°C` : ''}
                          {p.test_condition.relative_humidity_pct !== null ? ` / ${p.test_condition.relative_humidity_pct}% RH` : ''}
                          {p.test_condition.reference_thickness_um ? ` @ ${p.test_condition.reference_thickness_um} µm` : ''}
                        </div>
                      </>
                    ) : '—'}
                  </td>
                  <td className="px-3.5 py-2.5">
                    <span className={`inline-flex rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                      p.data_status === 'sourced_typical'
                        ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
                        : p.data_status === 'estimated_range'
                        ? 'bg-amber-50 text-amber-800 border border-amber-200'
                        : 'bg-slate-100 text-slate-600 border border-slate-200'
                    }`}>
                      {formatLevel(p.data_status)}
                    </span>
                  </td>
                  <td className="px-3.5 py-2.5 text-xs text-slate-600">
                    {p.reference ? `${p.reference.authors} (${p.reference.publication_year ?? ''})` : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Profile Grid */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card-surface p-6 space-y-3">
          <h2 className="text-base font-bold text-slate-900">Engineering & Food-Contact Profile</h2>
          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div><dt className="text-slate-500">Composition</dt><dd className="font-medium text-slate-900">{material.composition}</dd></div>
            <div><dt className="text-slate-500">Sealability</dt><dd className="font-medium text-slate-900">{material.sealability}</dd></div>
            <div><dt className="text-slate-500">Optical Properties</dt><dd className="font-medium text-slate-900">{material.optical_properties}</dd></div>
            <div><dt className="text-slate-500">Thermal Properties</dt><dd className="font-medium text-slate-900">{material.thermal_properties}</dd></div>
            <div className="sm:col-span-2"><dt className="text-slate-500">Chemical Compatibility</dt><dd className="font-medium text-slate-900">{material.chemical_compatibility}</dd></div>
            <div className="sm:col-span-2"><dt className="text-slate-500">Food-Contact Suitability</dt><dd className="font-medium text-slate-900">{material.food_contact_suitability}</dd></div>
          </dl>
          <div className="flex flex-wrap gap-2 pt-2 text-[11px]">
            <span className={`rounded-full border px-2.5 py-0.5 font-medium ${levelBadgeColor(material.oxygen_barrier_level)}`}>O₂: {formatLevel(material.oxygen_barrier_level)}</span>
            <span className={`rounded-full border px-2.5 py-0.5 font-medium ${levelBadgeColor(material.moisture_barrier_level)}`}>Moisture: {formatLevel(material.moisture_barrier_level)}</span>
            <span className={`rounded-full border px-2.5 py-0.5 font-medium ${levelBadgeColor(material.light_barrier_level)}`}>Light: {formatLevel(material.light_barrier_level)}</span>
          </div>
        </section>

        <section className="card-surface p-6 space-y-3">
          <h2 className="text-base font-bold text-slate-900">Sustainability & Illustrative Cost</h2>
          <dl className="grid grid-cols-2 gap-3 text-xs">
            <div><dt className="text-slate-500">Recyclability</dt><dd className="font-medium text-slate-900">{material.recyclability_status} ({material.recyclability_score}/100)</dd></div>
            <div><dt className="text-slate-500">Renewable Content</dt><dd className="font-medium text-slate-900">{material.renewable_content_pct}%</dd></div>
            <div><dt className="text-slate-500">Biodegradable</dt><dd className="font-medium text-slate-900">{material.biodegradable ? 'Yes (see caveat)' : 'No'}</dd></div>
            <div><dt className="text-slate-500">Relative Cost Tier</dt><dd className="font-medium text-slate-900">{costTierLabel(material.relative_cost_tier)}</dd></div>
            {cost && (
              <>
                <div><dt className="text-slate-500">Assumed Cost / kg*</dt><dd className="font-medium text-slate-900">${cost.cost_per_kg_usd.toFixed(2)} USD</dd></div>
                <div><dt className="text-slate-500">Est. / 1,000 units*</dt><dd className="font-medium text-slate-900">${cost.cost_per_1000_units_usd.toFixed(2)} USD ({cost.assumed_unit_weight_g} g/unit)</dd></div>
              </>
            )}
          </dl>
          <p className="text-xs text-slate-600"><strong>End-of-life:</strong> {material.end_of_life_pathway}</p>
          <p className="text-[11px] italic text-slate-500">{material.biodegradability_note}</p>
          {cost?.notes && <p className="text-[11px] text-amber-800 bg-amber-50 border border-amber-200 rounded p-2">*{cost.notes}</p>}
        </section>
      </div>

      {/* Structures, Advantages, Limitations */}
      <div className="grid gap-6 lg:grid-cols-3">
        <section className="card-surface p-5">
          <h3 className="text-sm font-bold text-slate-900 mb-3">Typical Packaging Structures</h3>
          <div className="space-y-2.5 text-xs">
            {material.structures.map((s) => (
              <div key={s.id} className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="font-semibold text-slate-900">{s.structure_name}</div>
                <div className="text-slate-600 mt-0.5">{s.layer_description}</div>
                <div className="text-slate-500 mt-1">
                  Gauge: {s.thickness_min_um}–{s.thickness_max_um} µm · ~{s.typical_unit_weight_g} g · {s.seal_method}
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="card-surface p-5">
          <h3 className="text-sm font-bold text-slate-900 mb-3">Advantages</h3>
          <ul className="space-y-2 text-xs text-slate-700">
            {material.advantages.map((a) => (
              <li key={a} className="flex gap-2">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-[#14532d]" />
                <span>{a}</span>
              </li>
            ))}
          </ul>
          <h4 className="text-xs font-bold text-slate-500 uppercase tracking-wider mt-4 mb-2">Typical Applications</h4>
          <div className="flex flex-wrap gap-1.5">
            {material.typical_applications.map((app) => (
              <span key={app} className="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-700">{app}</span>
            ))}
          </div>
        </section>

        <section className="card-surface p-5">
          <h3 className="text-sm font-bold text-slate-900 mb-3">Limitations</h3>
          <ul className="space-y-2 text-xs text-slate-700">
            {material.limitations.map((l) => (
              <li key={l} className="flex gap-2">
                <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" />
                <span>{l}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  )
}
