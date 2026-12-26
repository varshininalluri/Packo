import React, { createContext, useContext, useEffect, useState } from 'react'
import { authApi } from '../services/api'
import type { User } from '../types'

interface AuthContextValue {
  user: User | null
  token: string | null
  loading: boolean
  login: (email: string, password: string) => Promise<User>
  register: (payload: {
    full_name: string
    email: string
    password: string
    organization?: string
    job_title?: string
  }) => Promise<User>
  logout: () => void
  refreshUser: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(() => {
    const raw = localStorage.getItem('packsense_user')
    return raw ? JSON.parse(raw) : null
  })
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('packsense_token'))
  const [loading, setLoading] = useState<boolean>(!!localStorage.getItem('packsense_token'))

  const saveSession = (tok: string, u: User) => {
    localStorage.setItem('packsense_token', tok)
    localStorage.setItem('packsense_user', JSON.stringify(u))
    setToken(tok)
    setUser(u)
  }

  const logout = () => {
    localStorage.removeItem('packsense_token')
    localStorage.removeItem('packsense_user')
    setToken(null)
    setUser(null)
  }

  const refreshUser = async () => {
    try {
      const me = await authApi.me()
      setUser(me)
      localStorage.setItem('packsense_user', JSON.stringify(me))
    } catch {
      logout()
    }
  }

  useEffect(() => {
    if (token) {
      refreshUser().finally(() => setLoading(false))
    } else {
      setLoading(false)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const login = async (email: string, password: string) => {
    const res = await authApi.login({ email, password })
    saveSession(res.access_token, res.user)
    return res.user
  }

  const register = async (payload: {
    full_name: string
    email: string
    password: string
    organization?: string
    job_title?: string
  }) => {
    const res = await authApi.register(payload)
    saveSession(res.access_token, res.user)
    return res.user
  }

  return (
    <AuthContext.Provider value={{ user, token, loading, login, register, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
