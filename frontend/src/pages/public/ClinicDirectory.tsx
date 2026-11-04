import { useQuery } from '@tanstack/react-query'
import { ArrowRight, CalendarCheck2, Clock, ListOrdered, MapPin, ShieldCheck, Sparkles, Stethoscope } from 'lucide-react'
import { Link } from 'react-router-dom'
import { PublicLayout } from '@/components/layout/PublicLayout'
import { EmptyState, ErrorState, PageLoader } from '@/components/ui'
import { api } from '@/lib/api'
import { money } from '@/lib/format'
import type { ClinicDirectoryItem } from '@/lib/types'

export default function ClinicDirectoryPage() {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['public', 'clinics'],
    queryFn: () => api.get<ClinicDirectoryItem[]>('/public/clinics'),
  })

  return (
    <PublicLayout>
      <section className="relative overflow-hidden bg-ink-950 text-white">
        <div className="absolute -left-24 top-0 h-80 w-80 rounded-full bg-brand-500/20 blur-3xl" />
        <div className="absolute -right-10 bottom-0 h-96 w-96 rounded-full bg-accent-500/10 blur-3xl" />
        <div className="relative mx-auto grid max-w-6xl gap-12 px-4 py-16 sm:px-6 lg:grid-cols-[1.1fr_0.9fr] lg:items-center lg:py-24">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-brand-200">
              <Sparkles className="h-3 w-3" /> Booking that respects your time
            </span>
            <h1 className="mt-5 font-display text-4xl font-semibold leading-[1.08] tracking-tight sm:text-5xl">
              Find care nearby.
              <br />
              <span className="text-brand-300">Skip the phone queue.</span>
            </h1>
            <p className="mt-5 max-w-lg text-sm leading-6 text-ink-300 sm:text-base">
              Book a real appointment slot at a ClinicFlow clinic. Choose your doctor, pick a time and get
              an instant confirmation reference — no account required.
            </p>
            <div className="mt-7 flex flex-wrap items-center gap-3">
              <a href="#clinics" className="btn bg-brand-400 text-brand-950 hover:bg-brand-300">
                Browse clinics <ArrowRight className="h-4 w-4" />
              </a>
              <Link to="/login" className="btn border border-white/15 text-white hover:bg-white/5">
                Clinic team sign in
              </Link>
            </div>
            <div className="mt-9 flex flex-wrap gap-x-7 gap-y-3 text-xs text-ink-400">
              <span className="inline-flex items-center gap-1.5">
                <CalendarCheck2 className="h-3.5 w-3.5 text-brand-300" /> Live availability
              </span>
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="h-3.5 w-3.5 text-brand-300" /> No double bookings
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Clock className="h-3.5 w-3.5 text-brand-300" /> Instant confirmation
              </span>
            </div>
          </div>

          <div className="relative hidden lg:block">
            <div className="absolute inset-0 rotate-2 rounded-3xl border border-white/10 bg-white/[0.03]" />
            <div className="relative -rotate-1 rounded-2xl border border-white/10 bg-ink-900/80 p-5 shadow-lift backdrop-blur">
              <div className="flex items-center justify-between border-b border-white/10 pb-3">
                <div>
                  <p className="text-[11px] uppercase tracking-wider text-ink-400">Today at Sunrise</p>
                  <p className="font-display text-lg font-semibold">Live reception desk</p>
                </div>
                <span className="flex items-center gap-1.5 rounded-full bg-emerald-400/10 px-2 py-1 text-[10px] font-semibold text-emerald-300">
                  <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" /> Open
                </span>
              </div>
              <div className="mt-4 space-y-2.5">
                {[
                  { n: 'A-12', name: 'Ananya Sharma', doctor: 'Dr. Meera Rao', status: 'In consult', tone: 'amber' },
                  { n: 'A-13', name: 'Rohan Mehta', doctor: 'Dr. Meera Rao', status: 'Waiting', tone: 'sky' },
                  { n: 'A-14', name: 'Priya Nair', doctor: 'Dr. Arjun Iyer', status: 'Checked in', tone: 'indigo' },
                ].map((row) => (
                  <div key={row.n} className="flex items-center gap-3 rounded-xl border border-white/5 bg-white/[0.03] p-3">
                    <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-400/10 font-display text-sm font-semibold text-brand-300">
                      {row.n}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium">{row.name}</p>
                      <p className="text-[11px] text-ink-400">{row.doctor}</p>
                    </div>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        row.tone === 'amber'
                          ? 'bg-amber-400/10 text-amber-300'
                          : row.tone === 'sky'
                            ? 'bg-sky-400/10 text-sky-300'
                            : 'bg-indigo-400/10 text-indigo-300'
                      }`}
                    >
                      {row.status}
                    </span>
                  </div>
                ))}
              </div>
              <p className="mt-4 flex items-center gap-1.5 text-[11px] text-ink-500">
                <ListOrdered className="h-3 w-3" /> Queue position updates as the desk checks patients in.
              </p>
            </div>
          </div>
        </div>
      </section>

      <section id="clinics" className="mx-auto max-w-6xl px-4 py-14 sm:px-6 lg:py-20">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-700">Available now</p>
            <h2 className="mt-2 font-display text-3xl font-semibold tracking-tight text-ink-950">
              Clinics on ClinicFlow
            </h2>
            <p className="mt-2 max-w-xl text-sm text-ink-500">
              Each clinic sets its own services, doctors and working hours. Availability below is real.
            </p>
          </div>
          <Link to="/register" className="btn-secondary shrink-0">
            Are you a clinic? <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        {isLoading && <PageLoader label="Loading clinics" />}
        {error && <ErrorState message="Could not load clinics right now." onRetry={() => refetch()} />}
        {data && data.length === 0 && (
          <EmptyState title="No clinics published yet" description="Check back soon." />
        )}
        {data && data.length > 0 && (
          <div className="mt-8 grid gap-5 md:grid-cols-2">
            {data.map((clinic) => (
              <Link
                key={clinic.id}
                to={`/c/${clinic.slug}`}
                className="group relative overflow-hidden rounded-2xl border border-ink-200 bg-white p-6 shadow-card transition hover:-translate-y-0.5 hover:border-brand-300 hover:shadow-lift"
              >
                <div
                  className="absolute inset-x-0 top-0 h-1.5"
                  style={{ backgroundColor: clinic.brand_color || '#2c9a87' }}
                />
                <div className="flex items-start justify-between gap-4">
                  <div className="min-w-0">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-brand-700">
                      {clinic.timezone.split('/')[1]?.replaceAll('_', ' ') ?? clinic.timezone}
                    </p>
                    <h3 className="mt-1.5 truncate font-display text-xl font-semibold text-ink-950">
                      {clinic.name}
                    </h3>
                    <p className="mt-1.5 line-clamp-2 text-sm leading-6 text-ink-500">
                      {clinic.about || 'Primary care and specialist consultations.'}
                    </p>
                  </div>
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-700">
                    <Stethoscope className="h-5 w-5" />
                  </span>
                </div>
                <div className="mt-5 flex flex-wrap gap-x-5 gap-y-2 text-xs text-ink-500">
                  <span className="inline-flex items-center gap-1.5">
                    <MapPin className="h-3.5 w-3.5" /> {clinic.address || 'See clinic page'}
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <Clock className="h-3.5 w-3.5" /> {clinic.opening_hours || 'Hours vary'}
                  </span>
                </div>
                <div className="mt-5 flex items-center justify-between border-t border-ink-100 pt-4">
                  <div className="flex gap-5 text-xs text-ink-500">
                    <span>
                      <strong className="text-ink-900">{clinic.doctors_count}</strong> doctors
                    </span>
                    <span>
                      <strong className="text-ink-900">{clinic.services_count}</strong> services
                    </span>
                    <span>
                      from{' '}
                      <strong className="text-ink-900">
                        {money(0, clinic.currency)}
                      </strong>
                    </span>
                  </div>
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-brand-700 group-hover:gap-2 transition-all">
                    Book a visit <ArrowRight className="h-3.5 w-3.5" />
                  </span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>

      <section className="border-y border-ink-100 bg-ink-50/70">
        <div className="mx-auto grid max-w-6xl gap-8 px-4 py-14 sm:px-6 md:grid-cols-3">
          {[
            { icon: CalendarCheck2, title: 'Real availability', copy: 'Slots respect each doctor’s schedule, service length and buffers. What you see is bookable.' },
            { icon: ListOrdered, title: 'A queue that moves', copy: 'Check-in at the desk and watch your position move from waiting to in consult.' },
            { icon: CreditCardIcon, title: 'Clean payment records', copy: 'Reception records cash, card or UPI payments and issues a receipt reference.' },
          ].map((feature) => (
            <div key={feature.title}>
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-100 text-brand-800">
                <feature.icon className="h-5 w-5" />
              </span>
              <h3 className="mt-4 font-display text-lg font-semibold text-ink-900">{feature.title}</h3>
              <p className="mt-1.5 text-sm leading-6 text-ink-500">{feature.copy}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <div className="overflow-hidden rounded-2xl bg-ink-950 px-6 py-10 text-white sm:px-10 lg:flex lg:items-center lg:justify-between">
          <div className="max-w-xl">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-accent-300">For clinic teams</p>
            <h2 className="mt-2 font-display text-2xl font-semibold sm:text-3xl">
              Run the whole day from one screen.
            </h2>
            <p className="mt-3 text-sm leading-6 text-ink-300">
              Appointment diary, walk-in queue, payment records and owner reports — without ten browser tabs.
            </p>
          </div>
          <div className="mt-6 flex flex-wrap gap-3 lg:mt-0">
            <Link to="/login" className="btn bg-brand-400 text-brand-950 hover:bg-brand-300">
              Open the demo <ArrowRight className="h-4 w-4" />
            </Link>
            <Link to="/register" className="btn border border-white/15 text-white hover:bg-white/5">
              Create account
            </Link>
          </div>
        </div>
      </section>
    </PublicLayout>
  )
}

function CreditCardIcon({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect width="20" height="14" x="2" y="5" rx="2" />
      <line x1="2" x2="22" y1="10" y2="10" />
    </svg>
  )
}
