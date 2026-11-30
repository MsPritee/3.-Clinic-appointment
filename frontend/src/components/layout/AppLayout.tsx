import clsx from 'clsx'
import {
  Activity,
  BarChart3,
  Bell,
  CalendarDays,
  ChevronDown,
  CreditCard,
  LayoutDashboard,
  LifeBuoy,
  ListOrdered,
  LogOut,
  Menu,
  Settings,
  ShieldCheck,
  Stethoscope,
  Users,
  X,
} from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '@/lib/auth-context'
import { roleLabel } from '@/lib/format'
import { Avatar } from '@/components/ui'

const navItems = [
  { to: '/app', label: 'Dashboard', icon: LayoutDashboard, roles: ['clinic_admin', 'receptionist', 'doctor', 'patient'] },
  { to: '/app/appointments', label: 'Appointments', icon: CalendarDays, roles: ['clinic_admin', 'receptionist', 'doctor', 'patient'] },
  { to: '/app/availability', label: 'Availability', icon: Activity, roles: ['clinic_admin', 'receptionist', 'doctor'] },
  { to: '/app/queue', label: 'Live queue', icon: ListOrdered, roles: ['clinic_admin', 'receptionist', 'doctor'] },
  { to: '/app/patients', label: 'Patients', icon: Users, roles: ['clinic_admin', 'receptionist', 'doctor'] },
  { to: '/app/billing', label: 'Payments', icon: CreditCard, roles: ['clinic_admin', 'receptionist'] },
  { to: '/app/reports', label: 'Reports', icon: BarChart3, roles: ['clinic_admin', 'receptionist'] },
  { to: '/app/notifications', label: 'Notifications', icon: Bell, roles: ['clinic_admin', 'receptionist', 'doctor', 'patient'] },
  { to: '/app/settings', label: 'Settings', icon: Settings, roles: ['clinic_admin'] },
]

const titleForPath: Array<[string, string]> = [
  ['/app/appointments', 'Appointments'],
  ['/app/availability', 'Availability'],
  ['/app/notifications', 'Notifications'],
  ['/app/queue', 'Live queue'],
  ['/app/patients', 'Patients'],
  ['/app/billing', 'Payments'],
  ['/app/reports', 'Reports'],
  ['/app/settings', 'Settings'],
  ['/platform', 'Platform console'],
  ['/app', 'Dashboard'],
]

export function AppLayout() {
  const { user, activeClinic, clinics, setActiveClinic, hasRole, isPlatformAdmin, logout } = useAuth()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [userOpen, setUserOpen] = useState(false)
  const [clinicOpen, setClinicOpen] = useState(false)
  const location = useLocation()
  const navigate = useNavigate()

  useEffect(() => {
    setMobileOpen(false)
    setUserOpen(false)
    setClinicOpen(false)
  }, [location.pathname])

  const pageTitle = useMemo(() => {
    const match = titleForPath.find(([path]) => location.pathname === path || location.pathname.startsWith(`${path}/`))
    return match?.[1] ?? 'Workspace'
  }, [location.pathname])

  const visibleNav = navItems.filter((item) => hasRole(...(item.roles as never[])))

  const handleLogout = async () => {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="min-h-screen bg-ink-50">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-white focus:px-3 focus:py-2 focus:text-sm focus:font-semibold focus:text-ink-900 focus:shadow-lift"
      >
        Skip to main content
      </a>
      {mobileOpen && (
        <button
          type="button"
          aria-label="Close navigation"
          className="fixed inset-0 z-30 bg-ink-950/30 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}
      <aside
        className={clsx(
          'fixed inset-y-0 left-0 z-40 flex w-[248px] flex-col border-r border-ink-200/70 bg-ink-950 text-ink-200 transition-transform lg:translate-x-0',
          mobileOpen ? 'translate-x-0' : '-translate-x-full',
        )}
      >
        <div className="flex items-center justify-between px-5 py-5">
          <Link to="/app" className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-400/15 text-brand-300">
              <Stethoscope className="h-4.5 w-4.5" />
            </span>
            <span className="font-display text-lg font-semibold tracking-tight text-white">ClinicFlow</span>
          </Link>
          <button
            type="button"
            className="rounded p-1 text-ink-400 hover:bg-white/5 lg:hidden"
            onClick={() => setMobileOpen(false)}
            aria-label="Close menu"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {activeClinic && (
          <div className="relative mx-3 mb-4">
            <button
              type="button"
              className="flex w-full items-center justify-between gap-2 rounded-lg border border-white/10 bg-white/5 px-3 py-2.5 text-left transition hover:bg-white/[0.08]"
              onClick={() => clinics.length > 1 && setClinicOpen((open) => !open)}
            >
              <span className="min-w-0">
                <span className="block truncate text-[13px] font-semibold text-white">{activeClinic.clinic_name}</span>
                <span className="block text-[11px] text-ink-400">{roleLabel(activeClinic.role)}</span>
              </span>
              {clinics.length > 1 && <ChevronDown className="h-3.5 w-3.5 shrink-0 text-ink-400" />}
            </button>
            {clinicOpen && clinics.length > 1 && (
              <div className="absolute inset-x-0 top-full z-20 mt-1 overflow-hidden rounded-lg border border-ink-700 bg-ink-900 shadow-lift">
                {clinics.map((clinic) => (
                  <button
                    key={clinic.clinic_id}
                    type="button"
                    className={clsx(
                      'block w-full px-3 py-2 text-left text-xs transition hover:bg-white/5',
                      clinic.clinic_id === activeClinic.clinic_id ? 'text-brand-300' : 'text-ink-200',
                    )}
                    onClick={() => {
                      setActiveClinic(clinic.clinic_id)
                      setClinicOpen(false)
                    }}
                  >
                    <span className="block font-semibold">{clinic.clinic_name}</span>
                    <span className="text-[11px] text-ink-400">{roleLabel(clinic.role)}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        <nav className="flex-1 space-y-0.5 overflow-y-auto px-3 pb-4">
          {visibleNav.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/app'}
              className={({ isActive }) =>
                clsx(
                  'flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] font-medium transition',
                  isActive
                    ? 'bg-brand-400/15 text-brand-200'
                    : 'text-ink-300 hover:bg-white/[0.06] hover:text-white',
                )
              }
            >
              <item.icon className="h-4 w-4" />
              {item.label}
            </NavLink>
          ))}

          {isPlatformAdmin && (
            <div className="mt-3 border-t border-white/10 pt-3">
              <NavLink
                to="/platform"
                className={({ isActive }) =>
                  clsx(
                    'flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] font-medium transition',
                    isActive
                      ? 'bg-accent-400/15 text-accent-300'
                      : 'text-ink-300 hover:bg-white/[0.06] hover:text-white',
                  )
                }
              >
                <ShieldCheck className="h-4 w-4" />
                Platform console
              </NavLink>
            </div>
          )}
        </nav>

        <div className="border-t border-white/10 p-3">
          <div className="flex items-center gap-2.5 rounded-lg px-2 py-2">
            <Avatar name={user?.full_name ?? 'User'} size="sm" />
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-semibold text-white">{user?.full_name}</p>
              <p className="truncate text-[11px] text-ink-400">{user?.email}</p>
            </div>
            <button
              type="button"
              className="rounded p-1 text-ink-400 hover:bg-white/5 hover:text-white"
              onClick={handleLogout}
              aria-label="Sign out"
              title="Sign out"
            >
              <LogOut className="h-3.5 w-3.5" />
            </button>
          </div>
          <Link
            to="/"
            className="mt-1 flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-[11px] text-ink-500 transition hover:text-ink-300"
          >
            <LifeBuoy className="h-3 w-3" /> Public clinic pages
          </Link>
        </div>
      </aside>

      <div className="lg:pl-[248px]">
        <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-ink-200/70 bg-ink-50/90 px-4 backdrop-blur sm:px-6">
          <button
            type="button"
            className="btn-ghost -ml-2 p-2 lg:hidden"
            onClick={() => setMobileOpen(true)}
            aria-label="Open menu"
          >
            <Menu className="h-5 w-5" />
          </button>
          <div className="min-w-0 flex-1">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-400">Workspace</p>
            <h1 className="truncate font-display text-lg font-semibold text-ink-950">{pageTitle}</h1>
          </div>
          <div className="relative">
            <button
              type="button"
              className="flex items-center gap-2 rounded-lg border border-ink-200 bg-white px-2 py-1.5 text-left shadow-sm transition hover:border-ink-300"
              onClick={() => setUserOpen((open) => !open)}
            >
              <Avatar name={user?.full_name ?? 'User'} size="sm" />
              <span className="hidden text-xs font-semibold text-ink-700 sm:block">{user?.full_name}</span>
              <ChevronDown className="h-3.5 w-3.5 text-ink-400" />
            </button>
            {userOpen && (
              <div className="absolute right-0 top-full z-30 mt-1.5 w-56 overflow-hidden rounded-xl border border-ink-200 bg-white shadow-lift animate-fade-in">
                <div className="border-b border-ink-100 px-3 py-2.5">
                  <p className="text-sm font-semibold text-ink-900">{user?.full_name}</p>
                  <p className="truncate text-xs text-ink-500">{user?.email}</p>
                </div>
                <button
                  type="button"
                  className="flex w-full items-center gap-2 px-3 py-2.5 text-left text-sm text-ink-600 hover:bg-ink-50"
                  onClick={handleLogout}
                >
                  <LogOut className="h-4 w-4" /> Sign out
                </button>
              </div>
            )}
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:py-8 outline-none">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
