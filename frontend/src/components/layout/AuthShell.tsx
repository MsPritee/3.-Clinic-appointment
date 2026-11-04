import { ArrowLeft, CalendarCheck2, HeartPulse, Stethoscope } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

export function AuthShell({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string
  subtitle: string
  children: ReactNode
  footer?: ReactNode
}) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.05fr_1fr]">
      <div className="relative hidden overflow-hidden bg-ink-950 p-10 text-white lg:flex lg:flex-col">
        <div className="absolute -left-24 -top-24 h-80 w-80 rounded-full bg-brand-500/20 blur-3xl" />
        <div className="absolute -bottom-20 right-0 h-96 w-96 rounded-full bg-accent-500/10 blur-3xl" />
        <Link to="/" className="relative flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-400/15 text-brand-300">
            <Stethoscope className="h-5 w-5" />
          </span>
          <span className="font-display text-xl font-semibold">ClinicFlow</span>
        </Link>

        <div className="relative my-auto max-w-lg py-16">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-brand-300">The clinic operating system</p>
          <h1 className="mt-4 font-display text-4xl font-semibold leading-tight tracking-tight">
            Calm days start with a clear front desk.
          </h1>
          <p className="mt-4 text-sm leading-6 text-ink-300">
            One workspace for appointments, walk-ins, live queues, payment records and the numbers that
            help your clinic grow.
          </p>

          <div className="mt-10 space-y-4">
            {[
              { icon: CalendarCheck2, title: 'No double bookings', copy: 'Database-level conflict protection keeps every doctor’s diary clean.' },
              { icon: HeartPulse, title: 'Reception that flows', copy: 'Check-in, call, start and complete visits from one live queue.' },
              { icon: Stethoscope, title: 'Clarity for every role', copy: 'Owners, receptionists and doctors each see exactly what they need.' },
            ].map((item) => (
              <div key={item.title} className="flex gap-3">
                <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-white/5 text-brand-300">
                  <item.icon className="h-4 w-4" />
                </span>
                <div>
                  <p className="text-sm font-semibold">{item.title}</p>
                  <p className="mt-0.5 text-xs leading-5 text-ink-400">{item.copy}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <p className="relative text-xs text-ink-500">
          Built for independent clinics · Sunrise Family Clinic demo included
        </p>
      </div>

      <div className="flex flex-col px-5 py-6 sm:px-10">
        <div className="flex items-center justify-between lg:justify-end">
          <Link to="/" className="flex items-center gap-2 text-sm text-ink-500 hover:text-ink-800 lg:hidden">
            <Stethoscope className="h-5 w-5 text-brand-700" />
            <span className="font-display font-semibold text-ink-900">ClinicFlow</span>
          </Link>
          <Link to="/" className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink-500 hover:text-ink-800">
            <ArrowLeft className="h-3.5 w-3.5" /> Public site
          </Link>
        </div>

        <div className="flex flex-1 items-center justify-center py-10">
          <div className="w-full max-w-sm animate-fade-in">
            <h2 className="font-display text-2xl font-semibold tracking-tight text-ink-950">{title}</h2>
            <p className="mt-1.5 text-sm text-ink-500">{subtitle}</p>
            <div className="mt-7">{children}</div>
            {footer && <div className="mt-6 text-center text-sm text-ink-500">{footer}</div>}
          </div>
        </div>
        <p className="text-center text-[11px] text-ink-400">
          By continuing you agree to your clinic’s data policies.
        </p>
      </div>
    </div>
  )
}
