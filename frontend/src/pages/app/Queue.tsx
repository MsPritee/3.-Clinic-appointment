import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import clsx from 'clsx'
import { Bell, Check, ChevronRight, Clock, ListOrdered, Play, RefreshCw, SkipForward, Stethoscope, UserRound } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Avatar, EmptyState, ErrorState, PageLoader, StatusBadge } from '@/components/ui'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth-context'
import { errorMessage } from '@/lib/error'
import { formatDate, formatTime, todayInZone } from '@/lib/format'
import { useDoctors } from '@/lib/hooks'
import { useToast } from '@/lib/toast'
import type { QueueEntry, QueueList } from '@/lib/types'

const columns = [
  { key: 'waiting', title: 'Waiting', description: 'Checked in at reception' },
  { key: 'called', title: 'Called', description: 'Invited to the room' },
  { key: 'in_progress', title: 'In consult', description: 'With the doctor' },
] as const

export default function QueuePage() {
  const { activeClinic } = useAuth()
  const base = `/clinics/${activeClinic?.clinic_id}`
  const timezone = activeClinic?.timezone ?? 'UTC'
  const [date, setDate] = useState(todayInZone(timezone))
  const [doctorId, setDoctorId] = useState('')
  const { toast } = useToast()
  const queryClient = useQueryClient()
  const doctorsQuery = useDoctors(base)

  const queueQuery = useQuery({
    queryKey: ['queue', base, date, doctorId],
    queryFn: () => api.get<QueueList>(`${base}/queue`, { params: { day: date, doctor_id: doctorId || undefined } }),
    enabled: Boolean(activeClinic),
    refetchInterval: 20_000,
  })

  const actionMutation = useMutation({
    mutationFn: ({ id, action }: { id: string; action: string }) => api.post<QueueEntry>(`${base}/queue/${id}/${action}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['queue'] })
      queryClient.invalidateQueries({ queryKey: ['appointments'] })
      queryClient.invalidateQueries({ queryKey: ['overview'] })
    },
    onError: (error) => toast({ title: 'Queue action failed', description: errorMessage(error), tone: 'error' }),
  })

  const run = (id: string, action: string, label: string) => {
    actionMutation.mutate({ id, action })
    toast({ title: label, tone: 'info' })
  }

  const items = queueQuery.data?.items ?? []
  const activeCount = items.filter((item) => ['waiting', 'called', 'in_progress'].includes(item.status)).length
  const done = items.filter((item) => ['done', 'skipped'].includes(item.status))

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-brand-700">Reception</p>
          <h2 className="mt-1 font-display text-2xl font-semibold tracking-tight text-ink-950">Live queue</h2>
          <p className="mt-1 text-sm text-ink-500">
            {formatDate(`${date}T12:00:00`)} · {activeCount} active {activeCount === 1 ? 'patient' : 'patients'}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <input type="date" className="input w-auto" value={date} onChange={(event) => setDate(event.target.value)} />
          <select className="select w-auto" value={doctorId} onChange={(event) => setDoctorId(event.target.value)}>
            <option value="">All doctors</option>
            {doctorsQuery.data?.map((doctor) => (
              <option key={doctor.id} value={doctor.id}>
                {doctor.display_name}
              </option>
            ))}
          </select>
          <button
            type="button"
            className="btn-secondary btn-sm"
            onClick={() => queueQuery.refetch()}
            title="Refresh queue"
          >
            <RefreshCw className={clsx('h-3.5 w-3.5', queueQuery.isFetching && 'animate-spin')} />
          </button>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-4">
        {[
          { label: 'Waiting', value: items.filter((item) => item.status === 'waiting').length, icon: Clock, tone: 'bg-sky-50 text-sky-700' },
          { label: 'Called', value: items.filter((item) => item.status === 'called').length, icon: Bell, tone: 'bg-indigo-50 text-indigo-700' },
          {
            label: 'In consult',
            value: items.filter((item) => item.status === 'in_progress').length,
            icon: Stethoscope,
            tone: 'bg-amber-50 text-amber-700',
          },
          { label: 'Completed', value: done.filter((item) => item.status === 'done').length, icon: Check, tone: 'bg-emerald-50 text-emerald-700' },
        ].map((stat) => (
          <div key={stat.label} className="card-pad flex items-center gap-3 py-3.5">
            <span className={clsx('flex h-8 w-8 items-center justify-center rounded-lg', stat.tone)}>
              <stat.icon className="h-4 w-4" />
            </span>
            <div>
              <p className="font-display text-lg font-semibold text-ink-950">{stat.value}</p>
              <p className="text-[11px] text-ink-500">{stat.label}</p>
            </div>
          </div>
        ))}
      </div>

      {queueQuery.isLoading && <PageLoader label="Loading queue" />}
      {queueQuery.error && <ErrorState message="Could not load the queue." onRetry={() => queueQuery.refetch()} />}
      {!queueQuery.isLoading && !queueQuery.error && items.length === 0 && (
        <div className="card">
          <EmptyState
            icon={<ListOrdered className="h-5 w-5" />}
            title="No one in the queue"
            description="Patients appear here after reception checks them in."
            action={
              <Link to="/app/appointments" className="btn-secondary btn-sm">
                Open appointment diary
              </Link>
            }
          />
        </div>
      )}

      {items.length > 0 && (
        <div className="grid gap-4 lg:grid-cols-3">
          {columns.map((column) => {
            const entries = items.filter((item) => item.status === column.key)
            return (
              <section key={column.key} className="rounded-xl border border-ink-200 bg-ink-50/60 p-3">
                <div className="mb-3 flex items-center justify-between px-1">
                  <div>
                    <h3 className="text-sm font-semibold text-ink-900">{column.title}</h3>
                    <p className="text-[10px] text-ink-400">{column.description}</p>
                  </div>
                  <span className="rounded-full bg-white px-2 py-0.5 text-[11px] font-semibold text-ink-600 shadow-sm">
                    {entries.length}
                  </span>
                </div>
                <div className="space-y-2">
                  {entries.length === 0 && (
                    <div className="rounded-lg border border-dashed border-ink-200 bg-white/60 px-3 py-6 text-center text-[11px] text-ink-400">
                      Empty
                    </div>
                  )}
                  {entries.map((entry) => (
                    <QueueCard
                      key={entry.id}
                      entry={entry}
                      timezone={timezone}
                      busy={actionMutation.isPending}
                      onAction={run}
                    />
                  ))}
                </div>
              </section>
            )
          })}
        </div>
      )}

      {done.length > 0 && (
        <section className="card">
          <div className="border-b border-ink-100 px-5 py-4">
            <h3 className="font-display font-semibold text-ink-950">Closed visits</h3>
            <p className="text-xs text-ink-500">{done.length} completed or skipped today</p>
          </div>
          <div className="divide-y divide-ink-100">
            {done.map((entry) => (
              <div key={entry.id} className="flex items-center gap-3 px-5 py-3">
                <span className="w-8 text-xs font-semibold text-ink-400">#{entry.queue_number}</span>
                <Avatar name={entry.patient.full_name} size="sm" />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-ink-800">{entry.patient.full_name}</p>
                  <p className="truncate text-[11px] text-ink-400">
                    {entry.doctor_name} · {entry.completed_at ? formatTime(entry.completed_at, timezone) : ''}
                  </p>
                </div>
                <StatusBadge status={entry.status} />
                <Link to={`/app/appointments?focus=${entry.appointment_id}`} className="btn-ghost btn-sm">
                  <ChevronRight className="h-4 w-4" />
                </Link>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}

function QueueCard({
  entry,
  timezone,
  busy,
  onAction,
}: {
  entry: QueueEntry
  timezone: string
  busy: boolean
  onAction: (id: string, action: string, label: string) => void
}) {
  return (
    <article className="rounded-xl border border-ink-200 bg-white p-3.5 shadow-sm">
      <div className="flex items-start gap-3">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand-800 font-display text-sm font-semibold text-white">
          {entry.queue_number}
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold text-ink-900">{entry.patient.full_name}</p>
          <p className="truncate text-[11px] text-ink-500">{entry.doctor_name}</p>
          <p className="mt-0.5 flex items-center gap-1 text-[10px] text-ink-400">
            <Clock className="h-3 w-3" /> {formatTime(entry.appointment_start_at, timezone)}
            {entry.checked_in_at ? ` · in at ${formatTime(entry.checked_in_at, timezone)}` : ''}
          </p>
        </div>
        <StatusBadge status={entry.status} />
      </div>

      <div className="mt-3 flex items-center gap-1.5">
        {entry.status === 'waiting' && (
          <>
            <button type="button" className="btn-primary btn-sm flex-1" disabled={busy} onClick={() => onAction(entry.id, 'call', `Calling ${entry.patient.full_name}`)}>
              <Bell className="h-3 w-3" /> Call
            </button>
            <button type="button" className="btn-secondary btn-sm" disabled={busy} onClick={() => onAction(entry.id, 'start', 'Consultation started')}>
              <Play className="h-3 w-3" /> Start
            </button>
            <button type="button" className="btn-ghost btn-sm px-2 text-red-500" disabled={busy} onClick={() => onAction(entry.id, 'skip', 'Patient skipped')} title="Skip patient">
              <SkipForward className="h-3.5 w-3.5" />
            </button>
          </>
        )}
        {entry.status === 'called' && (
          <>
            <button type="button" className="btn-primary btn-sm flex-1" disabled={busy} onClick={() => onAction(entry.id, 'start', 'Consultation started')}>
              <Play className="h-3 w-3" /> Start consult
            </button>
            <button type="button" className="btn-ghost btn-sm px-2 text-red-500" disabled={busy} onClick={() => onAction(entry.id, 'skip', 'Patient skipped')} title="Skip patient">
              <SkipForward className="h-3.5 w-3.5" />
            </button>
          </>
        )}
        {entry.status === 'in_progress' && (
          <button type="button" className="btn-primary btn-sm flex-1" disabled={busy} onClick={() => onAction(entry.id, 'done', 'Visit completed')}>
            <Check className="h-3 w-3" /> Complete visit
          </button>
        )}
        <Link to={`/app/appointments?focus=${entry.appointment_id}`} className="btn-ghost btn-sm px-2" title="Open appointment">
          <UserRound className="h-3.5 w-3.5" />
        </Link>
      </div>
    </article>
  )
}
