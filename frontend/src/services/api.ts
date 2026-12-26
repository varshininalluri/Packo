import axios from 'axios'
import type {
  AuthResponse,
  DashboardSummary,
  FoodCategory,
  FoodCommodity,
  MaterialDetail,
  MaterialSummary,
  RecommendationListItem,
  RecommendationSessionDetail,
  ScientificReference,
  User,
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
  downloadReport: async (sessionId: number, foodName: string) => {
    const res = await api.get(`/api/reports/${sessionId}/download`, { responseType: 'blob' })
    const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `PackSense_Report_${sessionId}_${foodName.replace(/[^a-zA-Z0-9_-]/g, '_')}.pdf`)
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
