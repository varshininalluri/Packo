import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { LoadingSpinner } from './LoadingSpinner'

export function ProtectedRoute({
  children,
  requireAdmin = false,
}: {
  children: React.ReactNode
  requireAdmin?: boolean
}) {
  const { user, loading } = useAuth()
  const location = useLocation()

  if (loading) return <LoadingSpinner label="Verifying session..." />
  if (!user) return <Navigate to="/login" state={{ from: location }} replace />
  if (requireAdmin && user.role !== 'admin') return <Navigate to="/app/dashboard" replace />
  return <>{children}</>
}
