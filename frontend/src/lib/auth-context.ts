import { createContext, useContext } from 'react'
import type { ClinicAccess, Role, User } from './types'

export type AuthStatus = 'loading' | 'authenticated' | 'anonymous'

export interface AuthContextValue {
  status: AuthStatus
  user: User | null
  clinics: ClinicAccess[]
  isPlatformAdmin: boolean
  activeClinicId: string | null
  activeClinic: ClinicAccess | null
  setActiveClinic: (clinicId: string) => void
  login: (email: string, password: string) => Promise<void>
  logout: () => Promise<void>
  hasRole: (...roles: Role[]) => boolean
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
