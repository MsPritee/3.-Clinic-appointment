import { useQuery } from '@tanstack/react-query'
import clsx from 'clsx'
import {
  ArrowRight,
  CalendarPlus,
  ClipboardList,
  CreditCard,
  ListOrdered,
  Sparkles,
  TrendingUp,
  UserRound,
  Users,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { Avatar, StatusBadge } from '@/components/ui'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth-context'
import { formatDate, formatLongDate, formatTime, money, statusLabel, todayInZone } from '@/lib/format'
import { useOverview } from '@/lib/hooks'
import type { AppointmentList, QueueList } from '@/lib/types'

export default function DashboardPage() {
  const { user, activeClinic } = useAuth()
  const base = `/clinics/${activeClinic?.clinic_id}`
  const timezone = activeClinic?.timezone ?? 'UTC'
  const currency = activeClinic?.currency ?? 'INR'
  const role = activeClinic?.role ?? 'patient'
  const isPatient = role === 'patient'
  const canSeeReports = role === 'clinic_admin' || role === 'receptionist'
  const isStaff = !isPatient
  const today = todayInZone(timezone)

  const overviewQuery = useOverview(base, canSeeReports)

  const appointmentsQuery = useQuery({
    queryKey: ['appointments', base, 'dashboard', today],
    queryFn: () =>
      api.get<AppointmentList>(`${base}/appointments`, {
        params: { date_from: today, date_to: today, page_size: 50 },
      }),
    enabled: Boolean(activeClinic),
  })

  const queueQuery = useQuery({
    queryKey: ['queue', base, today],
    queryFn: () => api.get<QueueList>(`${base}/queue`, { params: { day: today } }),
    enabled: Boolean(activeClinic) && isStaff,
  })

  const appointments = appointmentsQuery.data?.items ?? []
  const queue = queueQuery.data?.items ?? []
  const overview = overviewQuery.data
  const upcoming = appointments
    .filter((item) => !['cancelled', 'completed', 'no_show'].includes(item.status))
    .slice(0, 6)
  const activeQueue = queue.filter((item) => ['waiting', 'called', 'in_progress'].includes(item.status))

  const greeting = new Date().getHours() < 12 ? 'Good morning' : new Date().getHours() < 17 ? 'Good afternoon' : 'Good evening'

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-brand-700">
            {formatLongDate(new Date(), timezone)}
          </p>
          <h2 className="mt-1 font-display text-2xl font-semibold tracking-tight text-ink-950">
            {greeting}, {user?.full_name?.split(' ')[0]}
          </h2>
          <p className="mt-1 text-sm text-ink-500">
            {isPatient
              ? 'Here are your visits with the clinic.'
              : role === 'doctor'
                ? 'Your list for today, in order.'
                : 'A quick view of the clinic day.'}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {isPatient ? (
            <Link to={`/c/${activeClinic?.clinic_slug}`} className="btn-primary">
              <CalendarPlus className="h-4 w-4" /> Book a visit
            </Link>
          ) : (
            <>
              <Link to="/app/appointments" className="btn-secondary">
                <ClipboardList className="h-4 w-4" /> Appointment diary
              </Link>
              <Link to="/app/queue" className="btn-primary">
                <ListOrdered className="h-4 w-4" /> Open queue
              </Link>
            </>
          )}
        </div>
      </div>

      {isPatient && <PatientHero appointments={appointments} timezone={timezone} currency={currency} slug={activeClinic?.clinic_slug} />}

      {!isPatient && canSeeReports && (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <Metric
            label="Today’s appointments"
            value={overview?.appointments_today ?? appointments.length}
            hint={`${overview?.completed_today ?? 0} completed`}
            icon={ClipboardList}
            tone="brand"
          />
          <Metric
            label="Waiting now"
            value={overview?.waiting_now ?? activeQueue.filter((item) => item.status === 'waiting').length}
            hint={`${overview?.in_progress_now ?? 0} in consult`}
            icon={ListOrdered}
            tone="sky"
          />
          <Metric
            label="Collected today"
            value={money(overview?.collections_today_minor ?? 0, currency)}
            hint={`${money(overview?.refunds_today_minor ?? 0, currency)} refunded`}
            icon={CreditCard}
            tone="emerald"
            compact
          />
          <Metric
            label="Outstanding"
            value={money(overview?.outstanding_minor ?? 0, currency)}
            hint={`${overview?.upcoming_7_days ?? 0} visits next 7 days`}
            icon={TrendingUp}
            tone="amber"
            compact
          />
        </div>
      )}

      {!isPatient && !canSeeReports && (
        <div className="grid gap-3 sm:grid-cols-3">
          <Metric label="Your appointments" value={appointments.length} hint="Scheduled today" icon={ClipboardList} tone="brand" />
          <Metric
            label="Waiting"
            value={activeQueue.filter((item) => item.status === 'waiting').length}
            hint="In the live queue"
            icon={ListOrdered}
            tone="sky"
          />
          <Metric
            label="Completed"
            value={appointments.filter((item) => item.status === 'completed').length}
            hint="Visits finished"
            icon={UserRound}
            tone="emerald"
          />
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-[1.45fr_1fr]">
        <section className="card">
          <div className="flex items-center justify-between border-b border-ink-100 px-5 py-4">
            <div>
              <h3 className="font-display font-semibold text-ink-950">
                {isPatient ? 'Upcoming visits' : 'Today’s schedule'}
              </h3>
              <p className="text-xs text-ink-500">{formatLongDate(`${today}T12:00:00`)}</p>
            </div>
            <Link to="/app/appointments" className="btn-ghost btn-sm">
              View all <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {appointments.length === 0 ? (
            <div className="px-5 py-10 text-center">
              <Sparkles className="mx-auto h-6 w-6 text-brand-400" />
              <p className="mt-2 text-sm font-medium text-ink-700">No visits booked for today</p>
              <p className="mt-1 text-xs text-ink-400">
                {isPatient ? 'Book online whenever you need care.' : 'A quiet desk is a good time to plan ahead.'}
              </p>
            </div>
          ) : (
            <div className="divide-y divide-ink-100">
              {(isPatient ? upcoming : appointments.slice(0, 7)).map((appointment) => (
                <Link
                  key={appointment.id}
                  to={`/app/appointments?focus=${appointment.id}`}
                  className="flex items-center gap-3 px-5 py-3 transition hover:bg-brand-50/40"
                >
                  <div className="w-14 shrink-0">
                    <p className="text-sm font-semibold text-ink-900">{formatTime(appointment.start_at, timezone)}</p>
                    <p className="text-[10px] text-ink-400">{appointment.service.duration_minutes} min</p>
                  </div>
                  <Avatar name={appointment.patient?.full_name ?? 'Patient'} size="sm" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-ink-900">
                      {appointment.patient?.full_name ?? 'Patient'}
                    </p>
                    <p className="truncate text-[11px] text-ink-400">
                      {appointment.doctor.display_name} · {appointment.service.name}
                    </p>
                  </div>
                  <StatusBadge status={appointment.status} />
                </Link>
              ))}
            </div>
          )}
        </section>

        {isStaff ? (
          <section className="card">
            <div className="flex items-center justify-between border-b border-ink-100 px-5 py-4">
              <div>
                <h3 className="font-display font-semibold text-ink-950">Live queue</h3>
                <p className="text-xs text-ink-500">{activeQueue.length} active patients</p>
              </div>
              <Link to="/app/queue" className="btn-ghost btn-sm">
                Manage <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
            {activeQueue.length === 0 ? (
              <div className="px-5 py-10 text-center">
                <Users className="mx-auto h-6 w-6 text-ink-300" />
                <p className="mt-2 text-sm font-medium text-ink-700">The waiting room is clear</p>
                <p className="mt-1 text-xs text-ink-400">Checked-in patients appear here.</p>
              </div>
            ) : (
              <div className="divide-y divide-ink-100">
                {activeQueue.slice(0, 6).map((entry) => (
                  <div key={entry.id} className="flex items-center gap-3 px-5 py-3">
                    <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-ink-100 font-display text-xs font-semibold text-ink-700">
                      {entry.queue_number}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium text-ink-900">{entry.patient.full_name}</p>
                      <p className="truncate text-[11px] text-ink-400">{entry.doctor_name}</p>
                    </div>
                    <StatusBadge status={entry.status} />
                  </div>
                ))}
              </div>
            )}
          </section>
        ) : (
          <section className="card p-5">
            <h3 className="font-display font-semibold text-ink-950">Need help?</h3>
            <p className="mt-1 text-xs leading-5 text-ink-500">
              Your clinic can help with changes, cancellations or booking a follow-up visit.
            </p>
            <div className="mt-4 space-y-2">
              <Link to="/app/appointments" className="btn-secondary w-full">
                View my appointments
              </Link>
              <Link to={`/c/${activeClinic?.clinic_slug}`} className="btn-primary w-full">
                Book another visit
              </Link>
            </div>
          </section>
        )}
      </div>

      {!isPatient && (
        <div className="grid gap-3 sm:grid-cols-3">
          {[
            { label: 'Appointment diary', copy: 'Find, create and update visits.', to: '/app/appointments', icon: ClipboardList },
            { label: 'Live queue', copy: 'Check in, call and complete patients.', to: '/app/queue', icon: ListOrdered },
            canSeeReports
              ? { label: 'Payments', copy: 'Record collections and receipts.', to: '/app/billing', icon: CreditCard }
              : { label: 'Patients', copy: 'Browse the patient directory.', to: '/app/patients', icon: Users },
          ].map((action) => (
            <Link
              key={action.label}
              to={action.to}
              className="group flex items-center gap-3 rounded-xl border border-ink-200 bg-white p-4 shadow-sm transition hover:border-brand-300 hover:shadow-card"
            >
              <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-50 text-brand-700">
                <action.icon className="h-4 w-4" />
              </span>
              <div className="flex-1">
                <p className="text-sm font-semibold text-ink-900">{action.label}</p>
                <p className="text-[11px] text-ink-400">{action.copy}</p>
              </div>
              <ArrowRight className="h-4 w-4 text-ink-300 transition group-hover:text-brand-600" />
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}

function Metric({
  label,
  value,
  hint,
  icon: Icon,
  tone,
  compact,
}: {
  label: string
  value: number | string
  hint: string
  icon: typeof ClipboardList
  tone: 'brand' | 'sky' | 'emerald' | 'amber'
  compact?: boolean
}) {
  return (
    <div className="card-pad">
      <div className="flex items-start justify-between">
        <p className="text-xs font-medium text-ink-500">{label}</p>
        <span
          className={clsx('flex h-8 w-8 items-center justify-center rounded-lg', {
            'bg-brand-50 text-brand-700': tone === 'brand',
            'bg-sky-50 text-sky-700': tone === 'sky',
            'bg-emerald-50 text-emerald-700': tone === 'emerald',
            'bg-amber-50 text-amber-700': tone === 'amber',
          })}
        >
          <Icon className="h-4 w-4" />
        </span>
      </div>
      <p className={clsx('mt-2 font-display font-semibold tracking-tight text-ink-950', compact ? 'text-xl' : 'text-3xl')}>
        {value}
      </p>
      <p className="mt-1 text-[11px] text-ink-400">{hint}</p>
    </div>
  )
}

function PatientHero({
  appointments,
  timezone,
  currency,
  slug,
}: {
  appointments: AppointmentList['items']
  timezone: string
  currency: string
  slug?: string
}) {
  const next = appointments
    .filter((item) => !['cancelled', 'completed', 'no_show'].includes(item.status))
    .sort((a, b) => a.start_at.localeCompare(b.start_at))[0]
  if (!next) {
    return (
      <div className="overflow-hidden rounded-2xl bg-ink-950 p-6 text-white">
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-300">Your care</p>
        <h3 className="mt-2 font-display text-2xl font-semibold">No upcoming visit</h3>
        <p className="mt-2 max-w-lg text-sm text-ink-300">
          Book a consultation with {activeClinicName(slug)} whenever you are ready.
        </p>
        <Link to={`/c/${slug}`} className="btn mt-5 bg-brand-400 text-brand-950 hover:bg-brand-300">
          Find a time <ArrowRight className="h-4 w-4" />
        </Link>
      </div>
    )
  }
  return (
    <div className="relative overflow-hidden rounded-2xl bg-ink-950 p-6 text-white">
      <div className="absolute -right-10 -top-10 h-48 w-48 rounded-full bg-brand-500/20 blur-2xl" />
      <div className="relative flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-300">Next appointment</p>
          <h3 className="mt-2 font-display text-2xl font-semibold">{next.doctor.display_name}</h3>
          <p className="mt-1 text-sm text-ink-300">
            {next.service.name} · {formatDate(next.start_at, timezone)} at {formatTime(next.start_at, timezone)}
          </p>
          <div className="mt-3 flex items-center gap-2">
            <span className="rounded-full bg-white/10 px-2.5 py-1 font-mono text-[11px] tracking-wide">
              {next.reference}
            </span>
            <StatusBadge status={next.status} />
          </div>
        </div>
        <div className="rounded-xl border border-white/10 bg-white/5 p-4 sm:min-w-[170px]">
          <p className="text-[10px] uppercase tracking-wider text-ink-400">Consultation fee</p>
          <p className="mt-1 font-display text-xl font-semibold">{money(next.fee_minor, currency)}</p>
          <p className="mt-1 text-[10px] text-ink-400">Pay at the clinic</p>
        </div>
      </div>
    </div>
  )
}

function activeClinicName(slug?: string) {
  return slug === 'lakeside' ? 'Lakeside Multispecialty' : 'Sunrise Family Clinic'
}

const _statuses = Object.keys(statusLabel)
void _statuses
