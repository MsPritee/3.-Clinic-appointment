import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { AuthContext, type AuthStatus } from '@/lib/auth-context'
import { api, refreshSession, setAccessToken, setSessionExpiredHandler } from '@/lib/api'
import type { AuthResponse, ClinicAccess, Role, User } from '@/lib/types'

const ACTIVE_CLINIC_KEY = 'clinicflow.activeClinic'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('loading')
  const [user, setUser] = useState<User | null>(null)
  const [clinics, setClinics] = useState<ClinicAccess[]>([])
  const [isPlatformAdmin, setIsPlatformAdmin] = useState(false)
  const [activeClinicId, setActiveClinicId] = useState<string | null>(() =>
    localStorage.getItem(ACTIVE_CLINIC_KEY),
  )
  const timer = useRef<number | undefined>(undefined)

  const applySession = useCallback((data: AuthResponse) => {
    setAccessToken(data.access_token)
    setUser(data.user)
    setClinics(data.clinics)
    setIsPlatformAdmin(data.is_platform_admin)
    setStatus('authenticated')
    setActiveClinicId((current) => {
      const stored = current ?? localStorage.getItem(ACTIVE_CLINIC_KEY)
      const valid = data.clinics.find((clinic) => clinic.clinic_id === stored)
      const next = valid?.clinic_id ?? data.clinics[0]?.clinic_id ?? null
      if (next) localStorage.setItem(ACTIVE_CLINIC_KEY, next)
      return next
    })
  }, [])

  const clearSession = useCallback(() => {
    setAccessToken(null)
    setUser(null)
    setClinics([])
    setIsPlatformAdmin(false)
    setStatus('anonymous')
  }, [])

  useEffect(() => {
    let cancelled = false
    refreshSession().then((data) => {
      if (cancelled) return
      if (data) applySession(data)
      else setStatus('anonymous')
    })
    return () => {
      cancelled = true
    }
  }, [applySession])

  useEffect(() => {
    setSessionExpiredHandler(clearSession)
    return () => setSessionExpiredHandler(null)
  }, [clearSession])

  useEffect(() => {
    if (status !== 'authenticated') {
      window.clearInterval(timer.current)
      return
    }
    timer.current = window.setInterval(
      async () => {
        const data = await refreshSession()
        if (data) applySession(data)
        else clearSession()
      },
      10 * 60 * 1000,
    )
    return () => window.clearInterval(timer.current)
  }, [status, applySession, clearSession])

  const login = useCallback(
    async (email: string, password: string) => {
      const data = await api.post<AuthResponse>(
        '/auth/login',
        { email, password },
        { skipAuth: true, skipRefresh: true },
      )
      applySession(data)
    },
    [applySession],
  )

  const logout = useCallback(async () => {
    try {
      await api.post('/auth/logout', undefined, { skipAuth: true, skipRefresh: true })
    } finally {
      clearSession()
    }
  }, [clearSession])

  const setActiveClinic = useCallback((clinicId: string) => {
    localStorage.setItem(ACTIVE_CLINIC_KEY, clinicId)
    setActiveClinicId(clinicId)
  }, [])

  const hasRole = useCallback(
    (...roles: Role[]) => {
      const active = clinics.find((clinic) => clinic.clinic_id === activeClinicId)
      return active ? roles.includes(active.role) : false
    },
    [clinics, activeClinicId],
  )

  const activeClinic = useMemo(
    () => clinics.find((clinic) => clinic.clinic_id === activeClinicId) ?? null,
    [clinics, activeClinicId],
  )

  const value = useMemo(
    () => ({
      status,
      user,
      clinics,
      isPlatformAdmin,
      activeClinicId,
      activeClinic,
      setActiveClinic,
      login,
      logout,
      hasRole,
    }),
    [
      status,
      user,
      clinics,
      isPlatformAdmin,
      activeClinicId,
      activeClinic,
      setActiveClinic,
      login,
      logout,
      hasRole,
    ],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
