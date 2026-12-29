import axios from 'axios'
import type {
  AssistantStatusResponse,
  AuthResponse,
  CandidateExplanationResponse,
  DashboardSummary,
  DataAuditLogEntry,
  ExperimentalDataRecord,
  ExperimentalImportBatch,
  ExperimentalQualitySummary,
  ExperimentalRecordQuality,
  ExperimentalTrainingReadinessItem,
  ExperimentalTrainingReport,
  ExperimentalTrainingRunSummary,
  ExtractFormResponse,
  FoodCategory,
  GroupedSplitPreview,
  FoodCommodity,
  MaterialDetail,
  MaterialSummary,
  RecommendationListItem,
  RecommendationSessionDetail,
  ScientificReference,
  SessionCandidatesResponse,
  User,
  WhatIfResponse,
  WhatIfVariableSpec,
} from '../types'

const baseURL = import.meta.env.VITE_API_BASE_URL || ''

export const api = axios.create({
  baseURL,
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('packsense_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401 && !err.config?.url?.includes('/api/auth/login')) {
      const currentPath = window.location.pathname
      if (currentPath.startsWith('/app') || currentPath.startsWith('/admin')) {
        localStorage.removeItem('packsense_token')
        localStorage.removeItem('packsense_user')
      }
    }
    return Promise.reject(err)
  }
)

export function extractErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as { detail?: string; errors?: Array<{ field: string; message: string }> } | undefined
    if (data?.errors && data.errors.length > 0) {
      return `${data.detail || 'Validation failed'}: ${data.errors.map((e) => `${e.field} (${e.message})`).join('; ')}`
    }
    return data?.detail || err.message || 'Request failed.'
  }
  return err instanceof Error ? err.message : 'An unexpected error occurred.'
}

export const authApi = {
  register: (payload: { full_name: string; email: string; password: string; organization?: string; job_title?: string }) =>
    api.post<AuthResponse>('/api/auth/register', payload).then((r) => r.data),
  login: (payload: { email: string; password: string }) =>
    api.post<AuthResponse>('/api/auth/login', payload).then((r) => r.data),
  me: () => api.get<User>('/api/auth/me').then((r) => r.data),
  updateMe: (payload: { full_name?: string; organization?: string; job_title?: string }) =>
    api.put<User>('/api/auth/me', payload).then((r) => r.data),
}

export const foodsApi = {
  categories: () => api.get<FoodCategory[]>('/api/foods/categories').then((r) => r.data),
  list: (params?: { search?: string; category_id?: number }) =>
    api.get<FoodCommodity[]>('/api/foods', { params }).then((r) => r.data),
  savedList: () => api.get('/api/foods/saved/list').then((r) => r.data),
  deleteSaved: (id: number) => api.delete(`/api/foods/saved/${id}`),
}

export const materialsApi = {
  list: (params?: { search?: string; category?: string; biodegradable?: boolean; map_suitable?: boolean }) =>
    api.get<MaterialSummary[]>('/api/materials', { params }).then((r) => r.data),
  detail: (id: number) => api.get<MaterialDetail>(`/api/materials/${id}`).then((r) => r.data),
  references: () => api.get<ScientificReference[]>('/api/materials/references').then((r) => r.data),
}

export const recommendationsApi = {
  analyze: (payload: Record<string, unknown>) =>
    api.post<RecommendationSessionDetail>('/api/recommendations/analyze', payload).then((r) => r.data),
  list: () => api.get<RecommendationListItem[]>('/api/recommendations').then((r) => r.data),
  get: (id: number) => api.get<RecommendationSessionDetail>(`/api/recommendations/${id}`).then((r) => r.data),
  delete: (id: number) => api.delete(`/api/recommendations/${id}`),
  compare: (session_ids: number[]) =>
    api.post<RecommendationSessionDetail[]>('/api/recommendations/compare', { session_ids }).then((r) => r.data),
  candidates: (sessionId: number) =>
    api.get<SessionCandidatesResponse>(`/api/recommendations/${sessionId}/candidates`).then((r) => r.data),
  explain: (sessionId: number, materialId: number) =>
    api.get<CandidateExplanationResponse>(`/api/recommendations/${sessionId}/explain/${materialId}`).then((r) => r.data),
  whatIfVariables: () =>
    api.get<WhatIfVariableSpec[]>('/api/recommendations/what-if/variables').then((r) => r.data),
  runWhatIf: (sessionId: number, variable: string, values: unknown[]) =>
    api.post<WhatIfResponse>(`/api/recommendations/${sessionId}/what-if`, { variable, values }).then((r) => r.data),
  downloadReport: async (sessionId: number, foodName: string) => {
    const res = await api.get(`/api/reports/${sessionId}/download`, { responseType: 'blob' })
    const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `Packo_Report_${sessionId}_${foodName.replace(/[^a-zA-Z0-9_-]/g, '_')}.pdf`)
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  },
}

export const dashboardApi = {
  summary: () => api.get<DashboardSummary>('/api/dashboard/summary').then((r) => r.data),
}

export const adminApi = {
  stats: () => api.get('/api/admin/statistics').then((r) => r.data),
  materials: () => api.get<MaterialSummary[]>('/api/admin/materials').then((r) => r.data),
  updateMaterial: (id: number, payload: Record<string, unknown>) =>
    api.put<MaterialDetail>(`/api/admin/materials/${id}`, payload).then((r) => r.data),
  rules: () => api.get('/api/admin/rules').then((r) => r.data),
  updateRule: (id: number, payload: { is_active?: boolean; weight?: number; description?: string }) =>
    api.put(`/api/admin/rules/${id}`, payload).then((r) => r.data),
  mlInfo: () => api.get('/api/admin/ml-info').then((r) => r.data),
  mlRetrain: () => api.post('/api/admin/ml-retrain').then((r) => r.data),
  users: () => api.get('/api/admin/users').then((r) => r.data),
  health: () => api.get('/api/admin/health').then((r) => r.data),
  references: () => api.get<ScientificReference[]>('/api/admin/references').then((r) => r.data),
}

export const experimentalDataApi = {
  schema: () => api.get('/api/admin/experimental-data/schema').then((r) => r.data),
  batches: () => api.get<ExperimentalImportBatch[]>('/api/admin/experimental-data/batches').then((r) => r.data),
  batchDetail: (batchId: number) =>
    api
      .get<{ batch: ExperimentalImportBatch; records: ExperimentalDataRecord[]; audit_logs: DataAuditLogEntry[] }>(
        `/api/admin/experimental-data/batches/${batchId}`
      )
      .then((r) => r.data),
  importFile: (file: File, meta?: { source_organization?: string; source_reference?: string; notes?: string }) => {
    const form = new FormData()
    form.append('file', file)
    if (meta?.source_organization) form.append('source_organization', meta.source_organization)
    if (meta?.source_reference) form.append('source_reference', meta.source_reference)
    if (meta?.notes) form.append('notes', meta.notes)
    return api
      .post<{ batch: ExperimentalImportBatch; records: ExperimentalDataRecord[] }>(
        '/api/admin/experimental-data/import',
        form,
        { headers: { 'Content-Type': 'multipart/form-data' } }
      )
      .then((r) => r.data)
  },
  approveRecord: (recordId: number, reason?: string) =>
    api
      .post<ExperimentalDataRecord>(`/api/admin/experimental-data/records/${recordId}/approve`, {
        reason: reason || null,
      })
      .then((r) => r.data),
  rejectRecord: (recordId: number, reason: string) =>
    api
      .post<ExperimentalDataRecord>(`/api/admin/experimental-data/records/${recordId}/reject`, { reason })
      .then((r) => r.data),
  auditLogs: () => api.get<DataAuditLogEntry[]>('/api/admin/experimental-data/audit-logs').then((r) => r.data),
  qualitySummary: () =>
    api.get<ExperimentalQualitySummary>('/api/admin/experimental-data/quality/summary').then((r) => r.data),
  qualityRecords: (params?: {
    property_name?: string
    material_code?: string
    batch_id?: number
    review_status?: string
    eligibility_status?: string
  }) =>
    api.get<ExperimentalRecordQuality[]>('/api/admin/experimental-data/quality/records', { params }).then((r) => r.data),
  splitPreview: (propertyName: string, testFraction = 0.2, seed = 42) =>
    api
      .get<GroupedSplitPreview>(`/api/admin/experimental-data/quality/split-preview/${propertyName}`, {
        params: { test_fraction: testFraction, seed },
      })
      .then((r) => r.data),
  trainingReadiness: (testFraction = 0.2, seed = 42) =>
    api
      .get<ExperimentalTrainingReadinessItem[]>('/api/admin/experimental-data/training/readiness', {
        params: { test_fraction: testFraction, seed },
      })
      .then((r) => r.data),
  runTraining: (propertyName: string, testFraction = 0.2, seed = 42) =>
    api
      .post<ExperimentalTrainingReport>(
        `/api/admin/experimental-data/training/run/${propertyName}`,
        null,
        { params: { test_fraction: testFraction, seed } }
      )
      .then((r) => r.data),
  trainingRuns: () =>
    api.get<ExperimentalTrainingRunSummary[]>('/api/admin/experimental-data/training/runs').then((r) => r.data),
  trainingRunDetail: (runId: string) =>
    api
      .get<{ report: ExperimentalTrainingReport; split_manifest: Record<string, unknown> }>(
        `/api/admin/experimental-data/training/runs/${runId}`
      )
      .then((r) => r.data),
}

export const assistantApi = {
  status: () => api.get<AssistantStatusResponse>('/api/assistant/status').then((r) => r.data),
  extractForm: (description: string) =>
    api.post<ExtractFormResponse>('/api/assistant/extract-form', { description }).then((r) => r.data),
}
