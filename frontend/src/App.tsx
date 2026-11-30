import type { ReactNode } from 'react'
import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { AppLayout } from '@/components/layout/AppLayout'
import { PageLoader } from '@/components/ui'
import { useAuth } from '@/lib/auth-context'
import type { Role } from '@/lib/types'
import NoAccessPage from '@/pages/NoAccess'
import NotFoundPage from '@/pages/NotFound'
const AppointmentsPage = lazy(() => import('@/pages/app/Appointments'))
const AvailabilityPage = lazy(() => import('@/pages/app/Availability'))
const BillingPage = lazy(() => import('@/pages/app/Billing'))
const DashboardPage = lazy(() => import('@/pages/app/Dashboard'))
const NotificationsPage = lazy(() => import('@/pages/app/Notifications'))
const PatientsPage = lazy(() => import('@/pages/app/Patients'))
const QueuePage = lazy(() => import('@/pages/app/Queue'))
const ReportsPage = lazy(() => import('@/pages/app/Reports'))
const SettingsPage = lazy(() => import('@/pages/app/Settings'))
const ForgotPasswordPage = lazy(() => import('@/pages/auth/ForgotPassword'))
const LoginPage = lazy(() => import('@/pages/auth/Login'))
const RegisterPage = lazy(() => import('@/pages/auth/Register'))
const ResetPasswordPage = lazy(() => import('@/pages/auth/ResetPassword'))
const VerifyEmailPage = lazy(() => import('@/pages/auth/VerifyEmail'))
const PlatformConsole = lazy(() => import('@/pages/platform/PlatformConsole'))
const ClinicBookingPage = lazy(() => import('@/pages/public/ClinicBooking'))
const ClinicDirectoryPage = lazy(() => import('@/pages/public/ClinicDirectory'))

export default function App() {
  const { status } = useAuth()

  if (status === 'loading') {
    return (
      <div className="flex min-h-screen items-center justify-center bg-ink-50">
        <PageLoader label="Starting ClinicFlow" />
      </div>
    )
  }

  return (
    <Suspense fallback={<div className="flex min-h-screen items-center justify-center bg-ink-50"><PageLoader label="Loading" /></div>}>
    <Routes>
      <Route path="/" element={<ClinicDirectoryPage />} />
      <Route path="/c/:slug" element={<ClinicBookingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/verify-email" element={<VerifyEmailPage />} />

      <Route
        path="/app"
        element={
          <RequireAuth>
            <RequireClinic>
              <AppLayout />
            </RequireClinic>
          </RequireAuth>
        }
      >
        <Route index element={<DashboardPage />} />
        <Route path="appointments" element={<AppointmentsPage />} />
        <Route
          path="availability"
          element={
            <RequireRole roles={['clinic_admin', 'receptionist', 'doctor']}>
              <AvailabilityPage />
            </RequireRole>
          }
        />
        <Route path="notifications" element={<NotificationsPage />} />
        <Route
          path="queue"
          element={
            <RequireRole roles={['clinic_admin', 'receptionist', 'doctor']}>
              <QueuePage />
            </RequireRole>
          }
        />
        <Route
          path="patients"
          element={
            <RequireRole roles={['clinic_admin', 'receptionist', 'doctor']}>
              <PatientsPage />
            </RequireRole>
          }
        />
        <Route
          path="billing"
          element={
            <RequireRole roles={['clinic_admin', 'receptionist']}>
              <BillingPage />
            </RequireRole>
          }
        />
        <Route
          path="reports"
          element={
            <RequireRole roles={['clinic_admin', 'receptionist']}>
              <ReportsPage />
            </RequireRole>
          }
        />
        <Route
          path="settings"
          element={
            <RequireRole roles={['clinic_admin']}>
              <SettingsPage />
            </RequireRole>
          }
        />
      </Route>

      <Route
        path="/platform"
        element={
          <RequirePlatform>
            <AppLayout />
          </RequirePlatform>
        }
      >
        <Route index element={<PlatformConsole />} />
      </Route>

      <Route path="*" element={<NotFoundPage />} />
    </Routes>
    </Suspense>
  )
}

function RequireAuth({ children }: { children: ReactNode }) {
  const { status } = useAuth()
  const location = useLocation()
  if (status !== 'authenticated') {
    return <Navigate to="/login" state={{ from: `${location.pathname}${location.search}` }} replace />
  }
  return <>{children}</>
}

function RequireClinic({ children }: { children: ReactNode }) {
  const { clinics, isPlatformAdmin } = useAuth()
  if (clinics.length === 0) {
    if (isPlatformAdmin) return <Navigate to="/platform" replace />
    return <NoAccessPage />
  }
  return <>{children}</>
}

function RequirePlatform({ children }: { children: ReactNode }) {
  const { status, isPlatformAdmin } = useAuth()
  const location = useLocation()
  if (status !== 'authenticated') {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />
  }
  if (!isPlatformAdmin) return <NoAccessPage />
  return <>{children}</>
}

function RequireRole({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { hasRole } = useAuth()
  if (!hasRole(...roles)) return <NoAccessPage />
  return <>{children}</>
}
