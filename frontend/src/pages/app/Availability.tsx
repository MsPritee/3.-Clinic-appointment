import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, CheckCircle2, Clock3, RotateCcw } from 'lucide-react'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth-context'
import { errorMessage } from '@/lib/error'
import { formatDateTime, statusLabel } from '@/lib/format'
import { useToast } from '@/lib/toast'
import type {
  AvailabilityImpact,
  DoctorAvailability,
  StaffAvailabilityList,
} from '@/lib/types'
import { Badge, EmptyState, ErrorState, Field, Modal, PageLoader, StatusBadge } from '@/components/ui'

const statusTone = (status: string): 'neutral' | 'amber' | 'red' | 'brand' => {
  if (status === 'delayed') return 'amber'
  if (status === 'temporarily_unavailable') return 'red'
  if (status === 'available') return 'brand'
  return 'neutral'
}

const statusText = (status: string) =>
  status === 'temporarily_unavailable' ? 'Temporarily unavailable' : statusLabel[status] ?? status

function DelayModal({ base, open, onClose }: { base: string; open: boolean; onClose: () => void }) {
  const queryClient = useQueryClient()
  const { toast } = useToast()
  const [duration, setDuration] = useState(30)
  const [custom, setCustom] = useState('')
  const [category, setCategory] = useState('running_late')
  const [error, setError] = useState<string | null>(null)
  const mutation = useMutation({
    mutationFn: () =>
      api.post<DoctorAvailability>(`${base}/availability/delay`, {
        duration_minutes: custom ? Number(custom) : duration,
        category,
      }),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['availability'] })
      queryClient.invalidateQueries({ queryKey: ['appointments'] })
      toast({
        title: 'Delay announced',
        description: `${data.affected_count} appointment(s) may be affected. Patients keep their booked time.`,
        tone: 'success',
      })
      onClose()
    },
    onError: (err) => setError(errorMessage(err)),
  })
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Announce a delay"
      description="Patient appointment times are not changed automatically."
      footer={
        <>
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
          <button type="button" className="btn-primary" disabled={mutation.isPending} onClick={() => mutation.mutate()}>
            {mutation.isPending ? 'Announcing…' : 'Announce delay'}
          </button>
        </>
      }
    >
      <div className="space-y-4">
        <div>
          <p className="label">Delay duration</p>
          <div className="flex flex-wrap gap-2">
            {[15, 30, 45, 60].map((value) => (
              <button
                key={value}
                type="button"
                onClick={() => { setDuration(value); setCustom('') }}
                className={`rounded-lg border px-3 py-2 text-sm font-medium ${
                  !custom && duration === value
                    ? 'border-brand-400 bg-brand-50 text-brand-800'
                    : 'border-ink-200 text-ink-600'
                }`}
              >
                {value} min
              </button>
            ))}
          </div>
          <div className="mt-2">
            <Field label="Custom duration (minutes, 5–480)">
              <input
                className="input"
                inputMode="numeric"
                value={custom}
                onChange={(event) => setCustom(event.target.value.replace(/[^0-9]/g, ''))}
                placeholder="e.g. 90"
              />
            </Field>
          </div>
        </div>
        <Field label="Category">
          <select className="select" value={category} onChange={(event) => setCategory(event.target.value)}>
            <option value="running_late">Running late</option>
            <option value="clinical">Clinical reason</option>
            <option value="other">Other</option>
          </select>
        </Field>
        {error && <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">{error}</p>}
        <p className="rounded-lg bg-ink-50 px-3 py-2 text-[11px] leading-5 text-ink-500">
          In-app notifications are sent to affected patients. No SMS or WhatsApp message is sent.
        </p>
      </div>
    </Modal>
  )
}

function UnavailableModal({ base, open, onClose }: { base: string; open: boolean; onClose: () => void }) {
  const queryClient = useQueryClient()
  const { toast } = useToast()
  const [returnUnknown, setReturnUnknown] = useState(false)
  const [startsAt, setStartsAt] = useState('')
  const [returnAt, setReturnAt] = useState('')
  const [error, setError] = useState<string | null>(null)
  const mutation = useMutation({
    mutationFn: () =>
      api.post<DoctorAvailability>(`${base}/availability/unavailable`, {
        starts_at: startsAt ? new Date(startsAt).toISOString() : undefined,
        estimated_return_at: !returnUnknown && returnAt ? new Date(returnAt).toISOString() : undefined,
        return_unknown: returnUnknown,
        category: 'emergency',
      }),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['availability'] })
      queryClient.invalidateQueries({ queryKey: ['appointments'] })
      toast({
        title: 'Marked temporarily unavailable',
        description: `${data.affected_count} appointment(s) flagged for reception. None were cancelled.`,
        tone: 'success',
      })
      onClose()
    },
    onError: (err) => setError(errorMessage(err)),
  })
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Temporarily unavailable"
      description="Appointments stay booked. Reception coordinates any changes."
      footer={
        <>
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
          <button type="button" className="btn-primary" disabled={mutation.isPending} onClick={() => mutation.mutate()}>
            {mutation.isPending ? 'Saving…' : 'Mark unavailable'}
          </button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label="Starts at (optional)">
          <input className="input" type="datetime-local" value={startsAt} onChange={(event) => setStartsAt(event.target.value)} />
        </Field>
        <label className="flex items-center gap-2 text-sm text-ink-700">
          <input type="checkbox" checked={returnUnknown} onChange={(event) => setReturnUnknown(event.target.checked)} />
          Return time unknown
        </label>
        {!returnUnknown && (
          <Field label="Expected return">
            <input className="input" type="datetime-local" value={returnAt} onChange={(event) => setReturnAt(event.target.value)} />
          </Field>
        )}
        {error && <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">{error}</p>}
        <p className="rounded-lg bg-ink-50 px-3 py-2 text-[11px] leading-5 text-ink-500">
          Patients receive neutral in-app updates. No appointment is cancelled, rescheduled or deleted.
        </p>
      </div>
    </Modal>
  )
}

function ImpactRow({ impact, onCoordinate }: { impact: AvailabilityImpact; onCoordinate: (id: string, status: string) => void }) {
  return (
    <div className="rounded-xl border border-ink-200 bg-white p-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-sm font-semibold text-ink-900">{impact.patient_name ?? 'Patient'}</p>
          <p className="text-[11px] text-ink-500">
            {impact.appointment_reference} · {statusLabel[impact.appointment_status] ?? impact.appointment_status}
          </p>
        </div>
        <Badge tone={impact.coordination_status === 'complete' ? 'brand' : impact.coordination_status === 'pending' ? 'amber' : 'sky'}>
          {statusLabel[impact.coordination_status] ?? impact.coordination_status}
        </Badge>
      </div>
      <div className="mt-2 grid gap-2 text-xs sm:grid-cols-3">
        <p><span className="text-ink-500">Booked</span><br />{formatDateTime(impact.original_start_at, impact.timezone)}</p>
        <p><span className="text-ink-500">Estimated</span><br />{impact.estimated_start_at ? formatDateTime(impact.estimated_start_at, impact.timezone) : 'To be confirmed'}</p>
        <p><span className="text-ink-500">Rescheduled</span><br />{impact.rescheduled_start_at ? formatDateTime(impact.rescheduled_start_at, impact.timezone) : '—'}</p>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        {(['contacted', 'rescheduled', 'complete', 'pending'] as const).map((status) => (
          <button
            key={status}
            type="button"
            className="btn-secondary btn-sm"
            disabled={impact.coordination_status === status}
            onClick={() => onCoordinate(impact.id, status)}
          >
            {status === 'contacted' ? 'Contacted' : status === 'rescheduled' ? 'Rescheduled' : status === 'complete' ? 'Done' : 'Pending'}
          </button>
        ))}
        {impact.link && (
          <a className="btn-ghost btn-sm" href={impact.link}>Open appointment</a>
        )}
      </div>
    </div>
  )
}

export default function AvailabilityPage() {
  const { hasRole, activeClinicId } = useAuth()
  const { toast } = useToast()
  const queryClient = useQueryClient()
  const [delayOpen, setDelayOpen] = useState(false)
  const [unavailableOpen, setUnavailableOpen] = useState(false)
  const isDoctor = hasRole('doctor')
  const clinicId = activeClinicId ?? ''
  const base = `/clinics/${clinicId}`

  const mine = useQuery({
    queryKey: ['availability', 'mine', clinicId],
    queryFn: () => api.get<DoctorAvailability>(`${base}/availability/status`),
    enabled: isDoctor && Boolean(clinicId),
  })
  const staff = useQuery({
    queryKey: ['availability', 'staff', clinicId],
    queryFn: () => api.get<StaffAvailabilityList>(`${base}/availability/doctors`),
    enabled: !isDoctor && Boolean(clinicId),
    refetchInterval: 30_000,
  })

  const coordinate = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      api.post<AvailabilityImpact>(`${base}/availability/impacts/${id}/coordination`, {
        coordination_status: status,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['availability'] })
      toast({ title: 'Coordination updated', tone: 'success' })
    },
    onError: (err) => toast({ title: 'Could not update', description: errorMessage(err), tone: 'error' }),
  })

  const restore = useMutation({
    mutationFn: () => api.post<DoctorAvailability>(`${base}/availability/restore`, {}),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['availability'] })
      toast({ title: 'Available again', description: 'Previous appointment changes are untouched.', tone: 'success' })
    },
    onError: (err) => toast({ title: 'Could not restore', description: errorMessage(err), tone: 'error' }),
  })

  if (isDoctor ? mine.isLoading : staff.isLoading) return <PageLoader label="Loading availability" />
  if (isDoctor ? mine.isError : staff.isError) {
    return <ErrorState message="Could not load availability." onRetry={() => (isDoctor ? mine.refetch() : staff.refetch())} />
  }

  if (isDoctor) {
    const data = mine.data
    if (!data) return <EmptyState title="No availability data" />
    return (
      <div className="space-y-5">
        <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-400">My schedule</p>
            <h1 className="font-display text-2xl font-semibold text-ink-950">Availability</h1>
          </div>
          <Badge tone={statusTone(data.status)}>{statusText(data.status)}</Badge>
        </header>

        <section className="card p-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-sm text-ink-700">
              {data.status === 'available' ? <CheckCircle2 className="h-4 w-4 text-emerald-600" /> : <AlertTriangle className="h-4 w-4 text-amber-600" />}
              {data.active_exception ? (
                <span>
                  {statusText(data.status)} · {data.active_exception.delay_minutes ? `${data.active_exception.delay_minutes} min delay` : data.active_exception.return_unknown ? 'return time unknown' : `until ${formatDateTime(data.active_exception.ends_at, data.timezone)}`}
                </span>
              ) : (
                <span>You are available for your scheduled appointments.</span>
              )}
            </div>
            <div className="flex flex-wrap gap-2">
              <button className="btn-secondary btn-sm" onClick={() => setDelayOpen(true)}><Clock3 className="h-3.5 w-3.5" /> Announce delay</button>
              <button className="btn-secondary btn-sm" onClick={() => setUnavailableOpen(true)}><AlertTriangle className="h-3.5 w-3.5" /> Unavailable</button>
              <button className="btn-primary btn-sm" disabled={data.status === 'available' || restore.isPending} onClick={() => restore.mutate()}>
                <RotateCcw className="h-3.5 w-3.5" /> Restore
              </button>
            </div>
          </div>
        </section>

        <section>
          <h2 className="mb-2 font-display text-lg font-semibold text-ink-900">Upcoming impact ({data.affected_count})</h2>
          {data.upcoming.length === 0 ? (
            <EmptyState title="No affected appointments" description="An announced delay or unavailability will list affected visits here." />
          ) : (
            <div className="grid gap-3 lg:grid-cols-2">
              {data.upcoming.map((impact) => <ImpactRow key={impact.id} impact={impact} onCoordinate={(id, status) => coordinate.mutate({ id, status })} />)}
            </div>
          )}
        </section>

        <section>
          <h2 className="mb-2 font-display text-lg font-semibold text-ink-900">Exception history</h2>
          {data.history.length === 0 ? (
            <p className="text-sm text-ink-500">No previous exceptions recorded.</p>
          ) : (
            <div className="card divide-y divide-ink-100">
              {data.history.map((item) => (
                <div key={item.id} className="flex flex-wrap items-center justify-between gap-2 p-3 text-sm">
                  <div>
                    <p className="font-medium text-ink-800">{statusLabel[item.exception_type] ?? item.exception_type}</p>
                    <p className="text-[11px] text-ink-500">{formatDateTime(item.starts_at, data.timezone)} · {item.resolved_at ? `Restored ${formatDateTime(item.resolved_at, data.timezone)}` : 'Active'}</p>
                  </div>
                  <StatusBadge status={item.status} />
                </div>
              ))}
            </div>
          )}
        </section>

        <DelayModal base={base} open={delayOpen} onClose={() => setDelayOpen(false)} />
        <UnavailableModal base={base} open={unavailableOpen} onClose={() => setUnavailableOpen(false)} />
      </div>
    )
  }

  const doctors = staff.data?.items ?? []
  const affected = doctors.filter((doctor) => doctor.affected_count > 0)
  return (
    <div className="space-y-5">
      <header>
        <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-400">Operations</p>
        <h1 className="font-display text-2xl font-semibold text-ink-950">Doctor availability</h1>
      </header>
      <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {doctors.map((doctor) => (
          <div key={doctor.doctor_id} className="card p-4">
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="text-sm font-semibold text-ink-900">{doctor.doctor_name}</p>
                <p className="text-[11px] text-ink-500">{doctor.affected_count} affected appointment(s)</p>
              </div>
              <Badge tone={statusTone(doctor.status)}>{statusText(doctor.status)}</Badge>
            </div>
            {doctor.next_estimated_start_at && (
              <p className="mt-2 text-[11px] text-ink-500">Next estimate: {formatDateTime(doctor.next_estimated_start_at, staff.data?.timezone ?? 'UTC')}</p>
            )}
          </div>
        ))}
      </section>
      <section>
        <h2 className="mb-2 font-display text-lg font-semibold text-ink-900">Affected appointments</h2>
        {affected.length === 0 ? (
          <EmptyState title="All doctors available" description="Delays and unavailability will appear here with affected appointments." />
        ) : (
          <AffectedList clinicId={clinicId} doctors={affected.map((doctor) => doctor.doctor_id)} onCoordinate={(id, status) => coordinate.mutate({ id, status })} />
        )}
      </section>
    </div>
  )
}

function AffectedList({ clinicId, doctors, onCoordinate }: { clinicId: string; doctors: string[]; onCoordinate: (id: string, status: string) => void }) {
  const first = doctors[0]
  const query = useQuery({
    queryKey: ['availability', 'affected', clinicId, first],
    queryFn: () => api.get<{ items: AvailabilityImpact[] }>(`/clinics/${clinicId}/availability/affected`, {
      params: first ? { doctor_id: first } : undefined,
    }),
    enabled: Boolean(first),
  })
  if (query.isLoading) return <PageLoader label="Loading affected appointments" />
  if (query.isError) return <ErrorState message="Could not load affected appointments." onRetry={query.refetch} />
  return (
    <div className="grid gap-3 lg:grid-cols-2">
      {(query.data?.items ?? []).map((impact) => (
        <ImpactRow key={impact.id} impact={impact} onCoordinate={onCoordinate} />
      ))}
    </div>
  )
}
