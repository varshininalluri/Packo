import { useEffect, useState } from 'react'
import { AlertCircle, Cpu, Loader2, Play, ShieldAlert } from 'lucide-react'
import { experimentalDataApi, extractErrorMessage } from '../services/api'
import type {
  ExperimentalTrainingReadinessItem,
  ExperimentalTrainingReport,
  ExperimentalTrainingRunSummary,
} from '../types'

export function ExperimentalTrainingPanel() {
  const [readiness, setReadiness] = useState<ExperimentalTrainingReadinessItem[]>([])
  const [runs, setRuns] = useState<ExperimentalTrainingRunSummary[]>([])
  const [activeReport, setActiveReport] = useState<ExperimentalTrainingReport | null>(null)
  const [loading, setLoading] = useState(true)
  const [trainingProp, setTrainingProp] = useState<string | null>(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const loadAll = async () => {
    setLoading(true)
    setError('')
    try {
      const [rd, rs] = await Promise.all([
        experimentalDataApi.trainingReadiness(),
        experimentalDataApi.trainingRuns(),
      ])
      setReadiness(rd)
      setRuns(rs)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadAll()
  }, [])

  const handleTrain = async (prop: string) => {
    setTrainingProp(prop)
    setError('')
    setNotice('')
    try {
      const rep = await experimentalDataApi.runTraining(prop, 0.2, 42)
      setActiveReport(rep)
      setNotice(`Isolated Stage 3C run '${rep.run_id}' completed (is_active=false; live recommendations unchanged).`)
      await loadAll()
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setTrainingProp(null)
    }
  }

  const openRun = async (runId: string) => {
    setError('')
    try {
      const detail = await experimentalDataApi.trainingRunDetail(runId)
      setActiveReport(detail.report)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  if (loading) {
    return (
      <div className="card-surface p-6 flex items-center gap-2 text-xs text-slate-600">
        <Loader2 className="h-4 w-4 animate-spin text-[#14532d]" />
        Checking Stage 3C experimental training readiness...
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="rounded-xl border-2 border-amber-300 bg-amber-50 p-4 text-xs text-amber-950 space-y-1">
        <div className="font-bold text-sm flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 text-amber-700" />
          Experimental Model Training & Evaluation (Stage 3C — Isolated Artifacts Only)
        </div>
        <p>
          Models trained here are saved as isolated, <strong>inactive</strong> artifacts (<code>is_active=false</code>). The active <code>SYNTHETIC_DEMO_DATA</code> model and live Packo recommendations are <strong>never</strong> changed or activated in Stage 3C.
        </p>
      </div>

      {notice && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
          {notice}
        </div>
      )}
      {error && (
        <div role="alert" className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900">
          <AlertCircle className="h-4 w-4 shrink-0" /> {error}
        </div>
      )}

      {/* Per-Property Training Readiness */}
      <section className="card-surface p-5 space-y-3">
        <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
          <Cpu className="h-4 w-4 text-[#14532d]" />
          Per-Property Training Readiness (Continuous Regression)
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs border border-slate-200 rounded-lg overflow-hidden">
            <thead>
              <tr className="bg-slate-100 text-left text-[11px] uppercase text-slate-600">
                <th className="px-3 py-2">Property (Unit)</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Eligible / Groups / Units</th>
                <th className="px-3 py-2">Blocking Reasons</th>
                <th className="px-3 py-2">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 bg-white">
              {readiness.map((item) => (
                <tr key={item.property_name}>
                  <td className="px-3 py-2">
                    <div className="font-semibold text-slate-900">{item.property_name}</div>
                    <div className="text-[10px] text-slate-500">{item.canonical_unit}</div>
                  </td>
                  <td className="px-3 py-2">
                    <span
                      className={`inline-flex rounded-full border px-2 py-0.5 text-[10px] font-bold ${
                        item.training_status === 'ready_preliminary'
                          ? 'bg-emerald-50 text-emerald-900 border-emerald-200'
                          : 'bg-red-50 text-red-900 border-red-200'
                      }`}
                    >
                      {item.training_status === 'ready_preliminary' ? 'Ready (Preliminary)' : 'Not Trainable'}
                    </span>
                  </td>
                  <td className="px-3 py-2 tabular-nums">
                    {item.eligible_records} rec · {item.independent_groups} grp · {item.atomic_unit_count} unit
                  </td>
                  <td className="px-3 py-2 text-[11px] text-red-800 space-y-0.5">
                    {item.blocking_reasons.length > 0
                      ? item.blocking_reasons.map((br) => <div key={br}>{br}</div>)
                      : <span className="text-emerald-800">Meets preliminary training gates.</span>}
                  </td>
                  <td className="px-3 py-2">
                    <button
                      type="button"
                      disabled={item.training_status !== 'ready_preliminary' || trainingProp === item.property_name}
                      onClick={() => handleTrain(item.property_name)}
                      className="inline-flex items-center gap-1 rounded bg-[#14532d] px-2.5 py-1 text-[11px] font-semibold text-white disabled:opacity-40 cursor-pointer"
                    >
                      {trainingProp === item.property_name ? <Loader2 className="h-3 w-3 animate-spin" /> : <Play className="h-3 w-3" />}
                      Train
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Isolated Training Runs History */}
      <section className="card-surface p-5 space-y-3">
        <h3 className="text-sm font-bold text-slate-900">Isolated Experimental Runs ({runs.length})</h3>
        {runs.length === 0 ? (
          <p className="text-xs text-slate-500">
            No isolated experimental models have been trained yet. Training stays blocked until a property satisfies all Stage 3B eligibility and grouped-split requirements.
          </p>
        ) : (
          <div className="space-y-2">
            {runs.map((run) => (
              <button
                key={run.run_id}
                type="button"
                onClick={() => openRun(run.run_id)}
                className="w-full text-left rounded-lg border border-slate-200 bg-white px-3.5 py-2.5 text-xs hover:border-[#14532d] cursor-pointer flex flex-wrap items-center justify-between gap-2"
              >
                <div>
                  <span className="font-mono font-bold text-[#14532d]">{run.run_id}</span>
                  <span className="ml-2 font-semibold text-slate-800">{run.selected_algorithm}</span>
                  <span className="ml-2 rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-bold text-slate-700">
                    INACTIVE
                  </span>
                </div>
                <div className="tabular-nums text-slate-600">
                  MAE: <strong>{run.test_metrics.mae}</strong> · RMSE: <strong>{run.test_metrics.rmse}</strong> · R²:{' '}
                  <strong>{run.test_metrics.r2 ?? 'N/A'}</strong> {run.target_unit}
                </div>
              </button>
            ))}
          </div>
        )}
      </section>

      {activeReport && (
        <section className="card-surface p-5 space-y-4 border-2 border-[#14532d]/30 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h4 className="font-bold text-sm text-slate-900">
                Evaluation Report: {activeReport.run_id} ({activeReport.display_label})
              </h4>
              <p className="text-[11px] text-slate-600">{activeReport.selected_model.improvement_note}</p>
            </div>
            <span className="rounded-full bg-slate-200 px-2.5 py-1 text-[10px] font-bold text-slate-800">
              INACTIVE — Isolated Artifact
            </span>
          </div>

          <div className="grid gap-3 sm:grid-cols-4">
            <div className="rounded bg-slate-50 border border-slate-200 p-2.5">
              <div className="text-[10px] uppercase text-slate-500">Test MAE ({activeReport.target_unit})</div>
              <div className="font-bold text-slate-900">{activeReport.test_metrics.mae}</div>
              <div className="text-[10px] text-slate-500">Baseline: {activeReport.baseline_test_metrics.mae}</div>
            </div>
            <div className="rounded bg-slate-50 border border-slate-200 p-2.5">
              <div className="text-[10px] uppercase text-slate-500">Test RMSE ({activeReport.target_unit})</div>
              <div className="font-bold text-slate-900">{activeReport.test_metrics.rmse}</div>
              <div className="text-[10px] text-slate-500">Baseline: {activeReport.baseline_test_metrics.rmse}</div>
            </div>
            <div className="rounded bg-slate-50 border border-slate-200 p-2.5">
              <div className="text-[10px] uppercase text-slate-500">Test R²</div>
              <div className="font-bold text-slate-900">{activeReport.test_metrics.r2 ?? 'N/A'}</div>
              <div className="text-[10px] text-slate-500">Baseline: {activeReport.baseline_test_metrics.r2 ?? 'N/A'}</div>
            </div>
            <div className="rounded bg-slate-50 border border-slate-200 p-2.5">
              <div className="text-[10px] uppercase text-slate-500">Original Groups / Units</div>
              <div className="font-bold text-slate-900">
                {activeReport.partition_summary.original_independent_groups} / {activeReport.partition_summary.final_atomic_unit_count}
              </div>
              <div className="text-[10px] text-slate-500">
                Tr: {activeReport.partition_summary.train_record_count} · Te: {activeReport.partition_summary.test_record_count}
              </div>
            </div>
          </div>

          <div className="text-[11px] text-slate-600">
            <strong>Disclaimer:</strong> {activeReport.disclaimer}
          </div>
        </section>
      )}
    </div>
  )
}
