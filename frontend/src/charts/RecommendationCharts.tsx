import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  ReferenceLine,
} from 'recharts'
import type { RecommendationItem } from '../types'

const BARRIER_SCORE: Record<string, number> = {
  very_low: 1,
  low: 2,
  medium: 3,
  medium_high: 4,
  high: 5,
  very_high: 6,
}

export function RecommendationCharts({
  recommendations,
  shelfLifeComparison,
  desiredDays,
}: {
  recommendations: RecommendationItem[]
  shelfLifeComparison: Array<{
    material_code: string
    baseline_days: number
    estimated_midpoint_days: number
    desired_days: number
  }>
  desiredDays: number
}) {
  const compatData = recommendations.map((r) => ({
    name: r.material_code,
    Compatibility: r.compatibility_score,
    RuleFit: r.rule_score,
    Sustainability: r.sustainability_score,
    CostScore: r.cost_score,
  }))

  const costData = recommendations.map((r) => ({
    name: r.material_code,
    CostPer1000USD: Number(r.estimated_cost_per_1000_usd.toFixed(2)),
  }))

  const sustData = recommendations.map((r) => ({
    name: r.material_code,
    Overall: r.sustainability_details.overall_score,
    Recyclability: r.sustainability_details.recyclability_component ?? 0,
    Biodegradability: r.sustainability_details.biodegradability_component ?? 0,
    Renewable: r.sustainability_details.renewable_component ?? 0,
  }))

  const barrierData = recommendations.map((r) => ({
    name: r.material_code,
    OxygenBarrier: BARRIER_SCORE[r.oxygen_barrier_level] ?? 1,
    MoistureBarrier: BARRIER_SCORE[r.moisture_barrier_level] ?? 1,
    LightBarrier: BARRIER_SCORE[r.light_barrier_level] ?? 1,
  }))

  const shelfData = (shelfLifeComparison || []).map((s) => ({
    name: s.material_code,
    Baseline: s.baseline_days,
    Estimated: s.estimated_midpoint_days,
  }))

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      {/* Compatibility Comparison */}
      <div className="card-surface p-5">
        <h3 className="text-sm font-bold text-slate-900">Compatibility & Component Scores (0–100)</h3>
        <p className="text-xs text-slate-500 mb-3">Weighted engineering scores — not calibrated probabilities.</p>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={compatData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar dataKey="Compatibility" fill="#14532d" radius={[4, 4, 0, 0]} />
              <Bar dataKey="RuleFit" name="Rule Fit" fill="#0f766e" radius={[4, 4, 0, 0]} />
              <Bar dataKey="Sustainability" fill="#65a30d" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Shelf-Life Comparison */}
      <div className="card-surface p-5">
        <h3 className="text-sm font-bold text-slate-900">Estimated Shelf-Life Comparison (Days)</h3>
        <p className="text-xs text-slate-500 mb-3">Baseline vs recommended packaging estimate vs target ({desiredDays}d).</p>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={shelfData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <ReferenceLine y={desiredDays} stroke="#dc2626" strokeDasharray="4 4" label={{ value: 'Target', fontSize: 10, fill: '#dc2626' }} />
              <Bar dataKey="Baseline" fill="#94a3b8" radius={[4, 4, 0, 0]} />
              <Bar dataKey="Estimated" fill="#0f766e" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Cost Comparison */}
      <div className="card-surface p-5">
        <h3 className="text-sm font-bold text-slate-900">Illustrative Cost per 1,000 Units (USD)</h3>
        <p className="text-xs text-slate-500 mb-3">Based on seeded illustrative assumptions (editable by Admin).</p>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={costData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip formatter={(val: number) => `$${val.toFixed(2)}`} />
              <Bar dataKey="CostPer1000USD" name="USD / 1,000 units" fill="#1e40af" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Sustainability Breakdown */}
      <div className="card-surface p-5">
        <h3 className="text-sm font-bold text-slate-900">Sustainability Comparison (0–100)</h3>
        <p className="text-xs text-slate-500 mb-3">Recyclability, biodegradability caveat, and renewable content.</p>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={sustData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar dataKey="Overall" fill="#15803d" radius={[4, 4, 0, 0]} />
              <Bar dataKey="Recyclability" fill="#0d9488" radius={[4, 4, 0, 0]} />
              <Bar dataKey="Renewable" fill="#ca8a04" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Barrier Index (OTR / WVTR / Light) */}
      <div className="card-surface p-5 lg:col-span-2">
        <h3 className="text-sm font-bold text-slate-900">Barrier Rating Comparison (1 = Very Low → 6 = Very High)</h3>
        <p className="text-xs text-slate-500 mb-3">
          Ordinal engineering profile representing OTR (oxygen), WVTR (moisture), and UV/light blocking capability.
        </p>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={barrierData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} />
              <YAxis domain={[0, 6]} ticks={[1, 2, 3, 4, 5, 6]} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar dataKey="OxygenBarrier" name="O₂ Barrier (OTR)" fill="#14532d" radius={[4, 4, 0, 0]} />
              <Bar dataKey="MoistureBarrier" name="Moisture Barrier (WVTR)" fill="#0284c7" radius={[4, 4, 0, 0]} />
              <Bar dataKey="LightBarrier" name="Light/UV Barrier" fill="#475569" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  )
}
