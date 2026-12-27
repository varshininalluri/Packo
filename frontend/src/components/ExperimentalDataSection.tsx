import { lazy, Suspense, useEffect, useState } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  ClipboardList,
  Database,
  Eye,
  FileUp,
  History,
  Loader2,
  XCircle,
} from 'lucide-react'
import { experimentalDataApi, extractErrorMessage } from '../services/api'
import { LoadingSpinner } from './LoadingSpinner'
import { formatBytes, formatDate } from '../utils/format'
import type {
  DataAuditLogEntry,
  ExperimentalDataRecord,
  ExperimentalImportBatch,
} from '../types'

const ExperimentalQualityPanel = lazy(() =>
  import('./ExperimentalQualityPanel').then((m) => ({ default: m.ExperimentalQualityPanel }))
)
const ExperimentalTrainingPanel = lazy(() =>
  import('./ExperimentalTrainingPanel').then((m) => ({ default: m.ExperimentalTrainingPanel }))
)

function validationBadge(status: ExperimentalDataRecord['validation_status']) {
  if (status === 'valid_for_review') {
    return 'bg-emerald-50 text-emerald-900 border-emerald-200'
  }
  if (status === 'valid_incomplete') {
    return 'bg-amber-50 text-amber-900 border-amber-300'
  }
  return 'bg-red-50 text-red-900 border-red-300'
}

function reviewBadge(status: ExperimentalDataRecord['review_status']) {
  if (status === 'approved') return 'bg-emerald-700 text-white'
  if (status === 'rejected') return 'bg-red-700 text-white'
  return 'bg-slate-200 text-slate-800'
}

export function ExperimentalDataSection() {
  const [subTab, setSubTab] = useState<'import' | 'quality' | 'training'>('import')
  const [batches, setBatches] = useState<ExperimentalImportBatch[]>([])
  const [selectedBatchId, setSelectedBatchId] = useState<number | null>(null)
  const [records, setRecords] = useState<ExperimentalDataRecord[]>([])
  const [auditLogs, setAuditLogs] = useState<DataAuditLogEntry[]>([])
  const [inspectedRecord, setInspectedRecord] = useState<ExperimentalDataRecord | null>(null)

  const [file, setFile] = useState<File | null>(null)
  const [previewText, setPreviewText] = useState<string>('')
  const [sourceOrg, setSourceOrg] = useState('')
  const [sourceRef, setSourceRef] = useState('')
  const [batchNotes, setBatchNotes] = useState('')
  const [reviewReasons, setReviewReasons] = useState<Record<number, string>>({})

  const [loading, setLoading] = useState(true)
  const [uploading, setUploading] = useState(false)
  const [actionBusy, setActionBusy] = useState<number | null>(null)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  const loadBatches = async (selectId?: number | null) => {
    setLoading(true)
    try {
      const list = await experimentalDataApi.batches()
      setBatches(list)
      const targetId = selectId ?? selectedBatchId ?? (list[0]?.id ?? null)
      setSelectedBatchId(targetId)
      if (targetId) {
        const detail = await experimentalDataApi.batchDetail(targetId)
        setRecords(detail.records)
        setAuditLogs(detail.audit_logs)
      } else {
        setRecords([])
        const logs = await experimentalDataApi.auditLogs()
        setAuditLogs(logs)
      }
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadBatches()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const selectBatch = async (id: number) => {
    setSelectedBatchId(id)
    setInspectedRecord(null)
    setError('')
    try {
      const detail = await experimentalDataApi.batchDetail(id)
      setRecords(detail.records)
      setAuditLogs(detail.audit_logs)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleFileChange = async (next: File | null) => {
    setFile(next)
    setPreviewText('')
    setError('')
    if (!next) return
    try {
      const text = await next.text()
      const lines = text.split(/\r?\n/).slice(0, 6)
      setPreviewText(lines.join('\n'))
    } catch {
      setPreviewText('')
    }
  }

  const handleImport = async () => {
    if (!file) {
      setError('Select a CSV or JSON file to import.')
      return
    }
    setUploading(true)
    setError('')
    setNotice('')
    try {
      const res = await experimentalDataApi.importFile(file, {
        source_organization: sourceOrg || undefined,
        source_reference: sourceRef || undefined,
        notes: batchNotes || undefined,
      })
      setNotice(
        `Imported batch ${res.batch.batch_code}: ${res.batch.total_rows} row(s) (${res.batch.valid_complete_rows} complete, ${res.batch.valid_incomplete_rows} incomplete, ${res.batch.invalid_rows} invalid).`
      )
      setFile(null)
      setPreviewText('')
      setSourceOrg('')
      setSourceRef('')
      setBatchNotes('')
      await loadBatches(res.batch.id)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setUploading(false)
    }
  }

  const handleApprove = async (rec: ExperimentalDataRecord) => {
    const reason = (reviewReasons[rec.id] || '').trim()
    if (rec.validation_status === 'valid_incomplete' && reason.length < 5) {
      setError('Approving an incomplete record requires a review reason (min 5 characters) acknowledging missing fields.')
      return
    }
    setActionBusy(rec.id)
    setError('')
    setNotice('')
    try {
      await experimentalDataApi.approveRecord(rec.id, reason || undefined)
      setNotice(`Record #${rec.id} approved (passed human review — NOT automatically ML-training-ready).`)
      await loadBatches(rec.batch_id)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setActionBusy(null)
    }
  }

  const handleReject = async (rec: ExperimentalDataRecord) => {
    const reason = (reviewReasons[rec.id] || '').trim()
    if (reason.length < 5) {
      setError('Enter a rejection reason (at least 5 characters) before rejecting a record.')
      return
    }
    setActionBusy(rec.id)
    setError('')
    setNotice('')
    try {
      await experimentalDataApi.rejectRecord(rec.id, reason)
      setNotice(`Record #${rec.id} rejected with audit log entry.`)
      await loadBatches(rec.batch_id)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setActionBusy(null)
    }
  }

  const activeBatch = batches.find((b) => b.id === selectedBatchId) || null

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => setSubTab('import')}
          className={`rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${
            subTab === 'import' ? 'bg-[#14532d] text-white' : 'bg-white border border-slate-200 text-slate-700'
          }`}
        >
          Import & Review (Stage 3A)
        </button>
        <button
          type="button"
          onClick={() => setSubTab('quality')}
          className={`rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${
            subTab === 'quality' ? 'bg-[#14532d] text-white' : 'bg-white border border-slate-200 text-slate-700'
          }`}
        >
          Data Quality & Eligibility (Stage 3B)
        </button>
        <button
          type="button"
          onClick={() => setSubTab('training')}
          className={`rounded-lg px-3.5 py-2 text-xs font-semibold cursor-pointer ${
            subTab === 'training' ? 'bg-[#14532d] text-white' : 'bg-white border border-slate-200 text-slate-700'
          }`}
        >
          Experimental Training (Stage 3C)
        </button>
      </div>

      {subTab === 'quality' && (
        <Suspense fallback={<LoadingSpinner label="Loading quality & eligibility..." />}>
          <ExperimentalQualityPanel />
        </Suspense>
      )}

      {subTab === 'training' && (
        <Suspense fallback={<LoadingSpinner label="Loading experimental training..." />}>
          <ExperimentalTrainingPanel />
        </Suspense>
      )}

      {subTab === 'import' && (
      <>
      {/* Stage 3A scientific governance notice */}
      <div className="rounded-xl border-2 border-amber-300 bg-amber-50 p-4 text-xs text-amber-950 space-y-1">
        <div className="font-bold text-sm flex items-center gap-2">
          <Database className="h-4 w-4 text-amber-700" />
          Experimental Data Foundation (Stage 3A — Staging & Review Only)
        </div>
        <p>
          Passing schema validation or human approval confirms a record completed the review checklist only — it does <strong>NOT</strong> automatically certify scientific validity or ML training readiness. Active synthetic ML models and recommendation scoring are completely unchanged in Stage 3A.
        </p>
      </div>

      {notice && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
          <CheckCircle2 className="h-4 w-4 shrink-0" /> {notice}
        </div>
      )}
      {error && (
        <div role="alert" className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900">
          <AlertCircle className="h-4 w-4 shrink-0" /> {error}
        </div>
      )}

      {/* Upload Form */}
      <section className="card-surface p-5 space-y-4">
        <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <FileUp className="h-4 w-4 text-[#14532d]" />
          Import Experimental CSV / JSON Batch
        </h2>
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
          <div className="md:col-span-2 lg:col-span-1">
            <label htmlFor="exp-file-input" className="block text-[11px] font-bold uppercase text-slate-600 mb-1">
              CSV or JSON File (max 2 MB / 500 rows)
            </label>
            <input
              id="exp-file-input"
              type="file"
              accept=".csv,.json,text/csv,application/json"
              onChange={(e) => handleFileChange(e.target.files?.[0] || null)}
              className="w-full text-xs text-slate-700 file:mr-3 file:rounded file:border-0 file:bg-[#14532d] file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-white cursor-pointer"
            />
          </div>
          <div>
            <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">Source Lab / Org</label>
            <input
              type="text"
              value={sourceOrg}
              onChange={(e) => setSourceOrg(e.target.value)}
              placeholder="e.g., Central Packaging Lab"
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
          </div>
          <div>
            <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">Source Reference</label>
            <input
              type="text"
              value={sourceRef}
              onChange={(e) => setSourceRef(e.target.value)}
              placeholder="Report ID / DOI"
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
          </div>
          <div>
            <label className="block text-[11px] font-bold uppercase text-slate-600 mb-1">Batch Notes</label>
            <input
              type="text"
              value={batchNotes}
              onChange={(e) => setBatchNotes(e.target.value)}
              placeholder="Optional context"
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
          </div>
        </div>

        {previewText && (
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
            <div className="text-[11px] font-bold uppercase text-slate-500 mb-1">
              File Preview ({file?.name} · {file ? formatBytes(file.size) : ''})
            </div>
            <pre className="text-[11px] text-slate-800 overflow-x-auto whitespace-pre-wrap font-mono">{previewText}</pre>
          </div>
        )}

        <div className="flex justify-end">
          <button
            type="button"
            disabled={!file || uploading}
            onClick={handleImport}
            className="inline-flex items-center gap-2 rounded-lg bg-[#14532d] px-4 py-2 text-xs font-semibold text-white hover:bg-[#166534] disabled:opacity-50 cursor-pointer"
          >
            {uploading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileUp className="h-3.5 w-3.5" />}
            {uploading ? 'Validating & Importing...' : 'Upload & Validate Batch'}
          </button>
        </div>
      </section>

      {loading ? (
        <div className="card-surface p-6 text-xs text-slate-600 flex items-center gap-2">
          <Loader2 className="h-4 w-4 animate-spin text-[#14532d]" />
          Loading import batches...
        </div>
      ) : (
        <div className="grid gap-5 lg:grid-cols-12">
          {/* Batch list */}
          <div className="lg:col-span-4 space-y-2">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 flex items-center gap-1.5">
              <ClipboardList className="h-3.5 w-3.5" />
              Import Batches ({batches.length})
            </h3>
            {batches.length === 0 ? (
              <div className="card-surface p-4 text-xs text-slate-500">
                No experimental import batches yet. Upload a CSV or JSON file above to begin review staging.
              </div>
            ) : (
              batches.map((b) => (
                <button
                  key={b.id}
                  type="button"
                  onClick={() => selectBatch(b.id)}
                  className={`w-full text-left rounded-xl border p-3.5 text-xs transition cursor-pointer ${
                    b.id === selectedBatchId
                      ? 'border-[#14532d] bg-[#ecfdf5] ring-1 ring-emerald-200'
                      : 'border-slate-200 bg-white hover:border-slate-400'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-bold text-[#14532d]">{b.batch_code}</span>
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-slate-700">
                      {b.content_format}
                    </span>
                  </div>
                  <div className="mt-1 font-medium text-slate-900 truncate">{b.original_filename}</div>
                  <div className="mt-1 flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-slate-600">
                    <span>{b.total_rows} rows</span>
                    <span className="text-emerald-700">{b.approved_rows} appr.</span>
                    <span className="text-red-700">{b.invalid_rows} inv.</span>
                    <span className="text-amber-700">{b.valid_incomplete_rows} incomp.</span>
                  </div>
                  <div className="mt-1 text-[10px] text-slate-500">{formatDate(b.created_at)}</div>
                </button>
              ))
            )}
          </div>

          {/* Selected batch records & review */}
          <div className="lg:col-span-8 space-y-4">
            {activeBatch && (
              <div className="card-surface p-4 space-y-2 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-mono font-bold text-sm text-slate-900">{activeBatch.batch_code}</span>
                    <span className="ml-2 text-slate-500">{activeBatch.original_filename} ({formatBytes(activeBatch.file_size_bytes)})</span>
                  </div>
                  <span className="rounded-full bg-slate-100 border border-slate-300 px-2.5 py-0.5 text-[10px] font-bold uppercase text-slate-700">
                    {activeBatch.status.replace(/_/g, ' ')}
                  </span>
                </div>
                <div className="grid grid-cols-3 sm:grid-cols-6 gap-2 text-center">
                  {[
                    ['Total', activeBatch.total_rows],
                    ['Complete', activeBatch.valid_complete_rows],
                    ['Incomplete', activeBatch.valid_incomplete_rows],
                    ['Invalid', activeBatch.invalid_rows],
                    ['Duplicates', activeBatch.duplicate_rows],
                    ['Approved', activeBatch.approved_rows],
                  ].map(([lbl, val]) => (
                    <div key={String(lbl)} className="rounded bg-slate-50 border border-slate-200 p-2">
                      <div className="text-[10px] uppercase text-slate-500">{lbl}</div>
                      <div className="font-bold text-slate-900">{val}</div>
                    </div>
                  ))}
                </div>
                <div className="text-[10px] font-mono text-slate-500 break-all">
                  SHA-256: {activeBatch.content_sha256}
                </div>
              </div>
            )}

            {records.length > 0 && (
              <div className="card-surface overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="bg-slate-100 border-b border-slate-200 text-left text-[11px] uppercase text-slate-600">
                      <th className="px-3 py-2">#</th>
                      <th className="px-3 py-2">Material / Property</th>
                      <th className="px-3 py-2">Normalized Value</th>
                      <th className="px-3 py-2">Validation</th>
                      <th className="px-3 py-2">Review</th>
                      <th className="px-3 py-2">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 bg-white">
                    {records.map((rec) => (
                      <tr key={rec.id} className="align-top">
                        <td className="px-3 py-2.5 font-mono text-slate-500">{rec.row_number}</td>
                        <td className="px-3 py-2.5">
                          <div className="font-bold text-slate-900">{rec.material_code || '—'}</div>
                          <div className="text-slate-600">{rec.property_name || '—'}</div>
                          {rec.is_duplicate && (
                            <span className="mt-0.5 inline-block rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold text-amber-900">
                              Duplicate (#{rec.duplicate_of_record_id})
                            </span>
                          )}
                        </td>
                        <td className="px-3 py-2.5 font-mono">
                          {rec.normalized_value != null ? `${rec.normalized_value} ${rec.normalized_unit}` : '—'}
                        </td>
                        <td className="px-3 py-2.5 space-y-1">
                          <span className={`inline-flex rounded-full border px-2 py-0.5 text-[10px] font-bold ${validationBadge(rec.validation_status)}`}>
                            {rec.validation_status.replace(/_/g, ' ')}
                          </span>
                          {rec.validation_errors.length > 0 && (
                            <div className="text-[10px] text-red-700">{rec.validation_errors[0]}</div>
                          )}
                          {rec.validation_errors.length === 0 && rec.validation_warnings.length > 0 && (
                            <div className="text-[10px] text-amber-800">{rec.validation_warnings[0]}</div>
                          )}
                        </td>
                        <td className="px-3 py-2.5">
                          <span className={`inline-flex rounded-full px-2 py-0.5 text-[10px] font-bold ${reviewBadge(rec.review_status)}`}>
                            {rec.review_status.replace(/_/g, ' ')}
                          </span>
                        </td>
                        <td className="px-3 py-2.5 space-y-1.5 min-w-[180px]">
                          {rec.review_status !== 'approved' && (
                            <input
                              type="text"
                              placeholder="Review reason (req. reject/incomplete)"
                              value={reviewReasons[rec.id] || ''}
                              onChange={(e) => setReviewReasons({ ...reviewReasons, [rec.id]: e.target.value })}
                              className="w-full rounded border border-slate-300 px-2 py-1 text-[11px]"
                            />
                          )}
                          <div className="flex flex-wrap gap-1">
                            <button
                              type="button"
                              onClick={() => setInspectedRecord(rec)}
                              className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-1 text-[10px] font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
                            >
                              <Eye className="h-3 w-3" /> Inspect
                            </button>
                            {rec.review_status !== 'approved' && rec.validation_status !== 'invalid' && (
                              <button
                                type="button"
                                disabled={actionBusy === rec.id}
                                onClick={() => handleApprove(rec)}
                                className="inline-flex items-center gap-1 rounded bg-emerald-700 px-2 py-1 text-[10px] font-semibold text-white hover:bg-emerald-800 disabled:opacity-50 cursor-pointer"
                              >
                                <CheckCircle2 className="h-3 w-3" /> Approve
                              </button>
                            )}
                            {rec.review_status !== 'approved' && (
                              <button
                                type="button"
                                disabled={actionBusy === rec.id}
                                onClick={() => handleReject(rec)}
                                className="inline-flex items-center gap-1 rounded bg-red-700 px-2 py-1 text-[10px] font-semibold text-white hover:bg-red-800 disabled:opacity-50 cursor-pointer"
                              >
                                <XCircle className="h-3 w-3" /> Reject
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {inspectedRecord && (
              <div className="card-surface p-4 space-y-3 text-xs border-2 border-[#14532d]/30">
                <div className="flex items-center justify-between">
                  <h4 className="font-bold text-slate-900">
                    Record #{inspectedRecord.id} Inspection (Immutable Raw vs Normalized)
                  </h4>
                  <button
                    type="button"
                    onClick={() => setInspectedRecord(null)}
                    className="text-xs font-semibold text-slate-500 hover:text-slate-900 cursor-pointer"
                  >
                    Close
                  </button>
                </div>
                <div className="grid gap-3 md:grid-cols-2">
                  <div className="rounded bg-slate-50 border border-slate-200 p-3">
                    <div className="text-[10px] font-bold uppercase text-slate-500 mb-1">Original Raw Payload (Immutable)</div>
                    <pre className="text-[11px] font-mono whitespace-pre-wrap break-all">
                      {JSON.stringify(inspectedRecord.raw_payload_json, null, 2)}
                    </pre>
                  </div>
                  <div className="space-y-2">
                    <div className="rounded bg-slate-50 border border-slate-200 p-3">
                      <div className="text-[10px] font-bold uppercase text-slate-500 mb-1">Provenance & Test Conditions</div>
                      <ul className="space-y-0.5 text-[11px] text-slate-700">
                        <li>Standard: <strong>{inspectedRecord.test_standard || 'Missing'}</strong></li>
                        <li>Temp / RH: <strong>{inspectedRecord.test_temperature_c ?? '—'}°C / {inspectedRecord.test_relative_humidity_pct ?? '—'}%</strong></li>
                        <li>Thickness: <strong>{inspectedRecord.thickness_um ?? '—'} µm</strong></li>
                        <li>Sample / Group / Replicate: <strong>{inspectedRecord.sample_id || '—'} / {inspectedRecord.experiment_group_id || '—'} / {inspectedRecord.replicate_id || '—'}</strong></li>
                        <li>Lab / Ref: <strong>{inspectedRecord.lab_organization || '—'} / {inspectedRecord.source_reference || '—'}</strong></li>
                        <li>Origin: <strong>{inspectedRecord.data_origin}</strong></li>
                      </ul>
                    </div>
                    {inspectedRecord.eligibility_note && (
                      <div className="rounded bg-amber-50 border border-amber-200 p-2.5 text-[11px] text-amber-950">
                        {inspectedRecord.eligibility_note}
                      </div>
                    )}
                  </div>
                </div>
                {inspectedRecord.validation_errors.length > 0 && (
                  <div className="rounded bg-red-50 border border-red-200 p-2.5 text-[11px] text-red-900">
                    <strong>Errors:</strong>
                    <ul className="list-disc list-inside mt-0.5">
                      {inspectedRecord.validation_errors.map((e) => <li key={e}>{e}</li>)}
                    </ul>
                  </div>
                )}
                {inspectedRecord.validation_warnings.length > 0 && (
                  <div className="rounded bg-amber-50 border border-amber-200 p-2.5 text-[11px] text-amber-950">
                    <strong>Warnings:</strong>
                    <ul className="list-disc list-inside mt-0.5">
                      {inspectedRecord.validation_warnings.map((w) => <li key={w}>{w}</li>)}
                    </ul>
                  </div>
                )}
              </div>
            )}

            {/* Audit History */}
            <div className="card-surface p-4 space-y-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 flex items-center gap-1.5">
                <History className="h-3.5 w-3.5" />
                Audit History ({auditLogs.length})
              </h3>
              {auditLogs.length === 0 ? (
                <p className="text-xs text-slate-500">No audit entries recorded yet.</p>
              ) : (
                <ul className="space-y-1.5 max-h-56 overflow-y-auto text-xs">
                  {auditLogs.map((log) => (
                    <li key={log.id} className="rounded border border-slate-200 bg-slate-50 px-3 py-2">
                      <div className="flex flex-wrap justify-between gap-2">
                        <span className="font-mono font-bold text-[#14532d]">{log.action}</span>
                        <span className="text-[10px] text-slate-500">{formatDate(log.created_at)}</span>
                      </div>
                      <div className="text-[11px] text-slate-700 mt-0.5">{log.reason || '—'}</div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}
      </>
      )}
    </div>
  )
}
