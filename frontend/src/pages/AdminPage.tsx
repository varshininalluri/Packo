import { lazy, Suspense, useEffect, useState } from 'react'
import { AlertCircle, CheckCircle2, Cpu, RefreshCw, Shield } from 'lucide-react'
import { adminApi, extractErrorMessage } from '../services/api'
import { LoadingSpinner } from '../components/LoadingSpinner'
import type { MaterialSummary, ScientificReference } from '../types'

const ExperimentalDataSection = lazy(() =>
  import('../components/ExperimentalDataSection').then((m) => ({ default: m.ExperimentalDataSection }))
)

interface RuleItem {
  id: number
  rule_code: string
  name: string
  description: string
  category: string
  weight: number
  is_active: boolean
  scientific_rationale: string
}

export function AdminPage() {
  const [tab, setTab] = useState<'overview' | 'materials' | 'rules' | 'ml' | 'references' | 'experimental'>('overview')
  const [stats, setStats] = useState<Record<string, number> | null>(null)
  const [health, setHealth] = useState<Record<string, unknown> | null>(null)
  const [materials, setMaterials] = useState<MaterialSummary[]>([])
  const [rules, setRules] = useState<RuleItem[]>([])
  const [mlInfo, setMlInfo] = useState<Record<string, unknown> | null>(null)
  const [refs, setRefs] = useState<ScientificReference[]>([])
  const [users, setUsers] = useState<Array<{ id: number; full_name: string; email: string; role: string; organization?: string }>>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  const [editingCost, setEditingCost] = useState<Record<number, string>>({})

  const loadAll = async () => {
    setLoading(true)
    try {
      const [s, h, m, r, ml, rf, u] = await Promise.all([
        adminApi.stats(),
        adminApi.health(),
        adminApi.materials(),
        adminApi.rules(),
        adminApi.mlInfo(),
        adminApi.references(),
        adminApi.users(),
      ])
      setStats(s)
      setHealth(h)
      setMaterials(m)
      setRules(r)
      setMlInfo(ml)
      setRefs(rf)
      setUsers(u)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadAll()
  }, [])

  const toggleRule = async (rule: RuleItem) => {
    try {
      await adminApi.updateRule(rule.id, { is_active: !rule.is_active })
      setNotice(`Rule ${rule.rule_code} ${!rule.is_active ? 'enabled' : 'disabled'}.`)
      loadAll()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const updateMaterialCost = async (mat: MaterialSummary) => {
    const val = parseFloat(editingCost[mat.id] || '')
    if (Number.isNaN(val) || val <= 0) {
      setError('Enter a valid positive cost per kg (USD).')
      return
    }
    try {
      await adminApi.updateMaterial(mat.id, {
        cost_per_kg_usd: val,
        cost_basis: 'supplier_quote',
        cost_notes: 'Updated via Admin Panel.',
      })
      setNotice(`Updated cost for ${mat.code} to $${val.toFixed(2)}/kg.`)
      loadAll()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const retrainMl = async () => {
    setBusy(true)
    setError('')
    try {
      const meta = await adminApi.mlRetrain()
      setMlInfo(meta)
      setNotice('ML RandomForest models retrained on synthetic demonstration dataset.')
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <LoadingSpinner label="Loading administrator dashboard..." />

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
            <Shield className="h-6 w-6 text-[#14532d]" />
            Administrator Dashboard
          </h1>
          <p className="text-sm text-slate-600">Manage packaging material costs, compatibility rules, references, ML pipeline, and system health.</p>
        </div>
        <button
          type="button"
          onClick={loadAll}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Refresh
        </button>
      </div>

      {notice && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
          <CheckCircle2 className="h-4 w-4" /> {notice}
        </div>
      )}
      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          <AlertCircle className="h-4 w-4" /> {error}
        </div>
      )}

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
        {[
          ['overview', 'Overview & Health'],
          ['materials', 'Materials & Costs'],
          ['rules', 'Compatibility Rules'],
          ['ml', 'ML Model Info'],
          ['references', 'References'],
          ['experimental', 'Experimental Data'],
        ].map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key as typeof tab)}
            className={`rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer transition ${
              tab === key ? 'bg-[#14532d] text-white' : 'bg-white border border-slate-200 text-slate-700 hover:bg-slate-50'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === 'overview' && stats && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              ['Registered Users', stats.total_users],
              ['Packaging Materials', stats.total_packaging_materials],
              ['Food Commodities', stats.total_food_commodities],
              ['Total Recommendations', stats.total_recommendations],
              ['Generated PDF Reports', stats.total_reports_generated],
              ['Active Rules', `${stats.active_rules}/${stats.total_rules}`],
              ['Scientific References', stats.total_references],
              ['Database Engine', String(health?.database_dialect || '—')],
            ].map(([lbl, val]) => (
              <div key={String(lbl)} className="card-surface p-4">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">{lbl}</div>
                <div className="mt-1.5 text-2xl font-bold text-slate-900">{val}</div>
              </div>
            ))}
          </div>

          <div className="card-surface p-5">
            <h2 className="text-base font-bold text-slate-900 mb-3">Registered Users</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-left text-slate-500 uppercase">
                    <th className="py-2 pr-3">Name</th>
                    <th className="py-2 px-3">Email</th>
                    <th className="py-2 px-3">Organization</th>
                    <th className="py-2 pl-3">Role</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {users.map((u) => (
                    <tr key={u.id}>
                      <td className="py-2 pr-3 font-medium text-slate-900">{u.full_name}</td>
                      <td className="py-2 px-3 text-slate-600">{u.email}</td>
                      <td className="py-2 px-3 text-slate-500">{u.organization || '—'}</td>
                      <td className="py-2 pl-3 uppercase font-semibold text-[#14532d]">{u.role}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {tab === 'materials' && (
        <div className="card-surface overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="bg-slate-100 border-b border-slate-200 text-left uppercase text-slate-600">
                <th className="px-3 py-2.5">Code</th>
                <th className="px-3 py-2.5">Material</th>
                <th className="px-3 py-2.5">Recyc. Score</th>
                <th className="px-3 py-2.5">Est. Unit Cost</th>
                <th className="px-3 py-2.5">Update Cost/kg (USD)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {materials.map((m) => (
                <tr key={m.id}>
                  <td className="px-3 py-2.5 font-bold text-[#14532d]">{m.code}</td>
                  <td className="px-3 py-2.5 font-medium text-slate-900">{m.name}</td>
                  <td className="px-3 py-2.5">{m.recyclability_score}/100</td>
                  <td className="px-3 py-2.5">${(m.estimated_unit_cost_usd ?? 0).toFixed(4)}</td>
                  <td className="px-3 py-2.5 flex items-center gap-2">
                    <input
                      type="number"
                      step="0.05"
                      placeholder="New $/kg"
                      value={editingCost[m.id] || ''}
                      onChange={(e) => setEditingCost({ ...editingCost, [m.id]: e.target.value })}
                      className="w-24 rounded border border-slate-300 px-2 py-1 text-xs"
                    />
                    <button
                      type="button"
                      onClick={() => updateMaterialCost(m)}
                      className="rounded bg-[#14532d] px-2.5 py-1 text-xs font-semibold text-white cursor-pointer"
                    >
                      Save
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'rules' && (
        <div className="space-y-3">
          {rules.map((r) => (
            <div key={r.id} className="card-surface p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-bold text-slate-700">{r.rule_code}</span>
                  <span className="font-bold text-sm text-slate-900">{r.name}</span>
                  <span className="text-[11px] text-slate-500">(Weight: {r.weight})</span>
                </div>
                <p className="text-xs text-slate-600 mt-1">{r.description}</p>
                <p className="text-[11px] italic text-slate-500 mt-0.5">{r.scientific_rationale}</p>
              </div>
              <button
                type="button"
                onClick={() => toggleRule(r)}
                className={`shrink-0 rounded-lg px-3 py-1.5 text-xs font-semibold cursor-pointer ${
                  r.is_active ? 'bg-emerald-100 text-emerald-900' : 'bg-slate-200 text-slate-700'
                }`}
              >
                {r.is_active ? 'Active' : 'Disabled'}
              </button>
            </div>
          ))}
        </div>
      )}

      {tab === 'ml' && mlInfo && (
        <div className="card-surface p-6 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <Cpu className="h-5 w-5 text-[#14532d]" />
              Scikit-learn ML Pipeline Status
            </h2>
            <button
              type="button"
              onClick={retrainMl}
              disabled={busy}
              className="rounded-lg bg-[#14532d] px-4 py-2 text-xs font-semibold text-white disabled:opacity-60 cursor-pointer"
            >
              {busy ? 'Retraining...' : 'Retrain Models'}
            </button>
          </div>
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
            <strong>Data Source Flag:</strong> {String(mlInfo.data_source_type)} — {String(mlInfo.scientific_validation_status)}
          </div>
          <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
            <div className="rounded bg-slate-50 p-3 border border-slate-200"><dt className="text-slate-500">Classifier</dt><dd className="font-semibold text-slate-900">{String(mlInfo.algorithm_classifier)}</dd></div>
            <div className="rounded bg-slate-50 p-3 border border-slate-200"><dt className="text-slate-500">Regressor</dt><dd className="font-semibold text-slate-900">{String(mlInfo.algorithm_regressor)}</dd></div>
            <div className="rounded bg-slate-50 p-3 border border-slate-200"><dt className="text-slate-500">Training Samples</dt><dd className="font-semibold text-slate-900">{String(mlInfo.training_samples)} (synthetic)</dd></div>
            <div className="rounded bg-slate-50 p-3 border border-slate-200"><dt className="text-slate-500">Synthetic 3-fold CV</dt><dd className="font-semibold text-slate-900">Acc {String(mlInfo.synthetic_cv_accuracy_mean)} / R² {String(mlInfo.synthetic_cv_r2_mean)}</dd></div>
          </dl>
          <div>
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">Limitations</h3>
            <ul className="space-y-1 text-xs text-slate-600 list-disc list-inside">
              {((mlInfo.limitations as string[]) || []).map((l) => <li key={l}>{l}</li>)}
            </ul>
          </div>
        </div>
      )}

      {tab === 'references' && (
        <div className="card-surface p-5 space-y-3">
          {refs.map((ref) => (
            <div key={ref.id} className="border-b border-slate-100 pb-3 last:border-b-0">
              <div className="text-sm font-semibold text-slate-900">{ref.title}</div>
              <div className="text-xs text-slate-600">{ref.authors} ({ref.publication_year}) · {ref.publisher_or_journal}</div>
              {ref.notes && <div className="text-[11px] text-slate-500 mt-0.5">{ref.notes}</div>}
            </div>
          ))}
        </div>
      )}

      {tab === 'experimental' && (
        <Suspense fallback={<LoadingSpinner label="Loading experimental data review..." />}>
          <ExperimentalDataSection />
        </Suspense>
      )}
    </div>
  )
}
