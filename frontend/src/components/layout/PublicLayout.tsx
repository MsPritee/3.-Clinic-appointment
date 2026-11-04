import { ArrowRight, Stethoscope } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '@/lib/auth-context'

export function PublicLayout({ children }: { children: ReactNode }) {
  const { status, clinics } = useAuth()

  return (
    <div className="flex min-h-screen flex-col bg-white">
      <header className="sticky top-0 z-30 border-b border-ink-100 bg-white/85 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-800 text-brand-200">
              <Stethoscope className="h-4 w-4" />
            </span>
            <span className="font-display text-lg font-semibold tracking-tight text-ink-950">ClinicFlow</span>
          </Link>
          <nav className="flex items-center gap-1 sm:gap-2">
            <Link to="/" className="hidden rounded-lg px-3 py-2 text-sm font-medium text-ink-600 hover:bg-ink-50 sm:block">
              Clinics
            </Link>
            {status === 'authenticated' ? (
              <Link to="/app" className="btn-primary btn-sm">
                Open workspace <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            ) : (
              <>
                <Link to="/login" className="btn-ghost btn-sm">
                  Sign in
                </Link>
                <Link to="/register" className="btn-primary btn-sm">
                  Create account
                </Link>
              </>
            )}
            {clinics.length > 0 && status === 'authenticated' && (
              <span className="sr-only">Signed in</span>
            )}
          </nav>
        </div>
      </header>

      <div className="flex-1">{children}</div>

      <footer className="border-t border-ink-100 bg-ink-50">
        <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 sm:px-6 md:flex-row md:items-start md:justify-between">
          <div className="max-w-sm">
            <div className="flex items-center gap-2">
              <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-800 text-brand-200">
                <Stethoscope className="h-3.5 w-3.5" />
              </span>
              <span className="font-display font-semibold text-ink-900">ClinicFlow</span>
            </div>
            <p className="mt-3 text-sm leading-6 text-ink-500">
              Appointment, reception and payment records for independent clinics. Calm operations, clearer
              days.
            </p>
          </div>
          <div className="flex gap-14 text-sm">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-ink-400">Patients</p>
              <Link to="/" className="mt-2 block text-ink-600 hover:text-brand-700">
                Find a clinic
              </Link>
              <Link to="/register" className="mt-1.5 block text-ink-600 hover:text-brand-700">
                Create account
              </Link>
            </div>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-ink-400">Clinic teams</p>
              <Link to="/login" className="mt-2 block text-ink-600 hover:text-brand-700">
                Sign in
              </Link>
              <a href="mailto:hello@clinicflow.dev" className="mt-1.5 block text-ink-600 hover:text-brand-700">
                Talk to us
              </a>
            </div>
          </div>
        </div>
        <div className="border-t border-ink-200/60 px-4 py-4 text-center text-[11px] text-ink-400">
          © {new Date().getFullYear()} ClinicFlow. Demo product. No clinical records are stored.
        </div>
      </footer>
    </div>
  )
}
