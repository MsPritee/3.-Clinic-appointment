import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import clsx from 'clsx'
import {
  CalendarDays,
  CheckCircle2,
  Clock,
  CreditCard,
  Loader2,
  LogIn,
  Play,
  Plus,
  Printer,
  Search,
  UserX,
  XCircle,
} from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { SlotPicker } from '@/components/SlotPicker'
import { PaymentModal } from '@/components/PaymentModal'
import {
  Avatar,
  Badge,
  Drawer,
  EmptyState,
  ErrorState,
  Field,
  Modal,
  PageLoader,
  Pagination,
  SkeletonRows,
  StatusBadge,
} from '@/components/ui'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth-context'
import { errorMessage } from '@/lib/error'
import {
  addDaysIso,
  appointmentSourceLabel,
  formatDate,
  formatDateTime,
  formatLongDate,
  formatTime,
  money,
  statusLabel,
  todayInZone,
} from '@/lib/format'
import { useDoctors, usePatientSearch, useServices } from '@/lib/hooks'
import { useToast } from '@/lib/toast'
import type {
  Appointment,
  AppointmentDetail,
  AppointmentList,
  AppointmentStatus,
  ClinicAccess,
  Receipt,
  Slot,
  StaffAvailabilityList,
} from '@/lib/types'

const statusOptions: AppointmentStatus[] = [
  'confirmed',
  'checked_in',
  'in_progress',
  'completed',
  'cancelled',
  'no_show',
]

export default function AppointmentsPage() {
  const { activeClinic, user } = useAuth()
  const base = `/clinics/${activeClinic?.clinic_id}`
  const timezone = activeClinic?.timezone ?? 'UTC'
  const currency = activeClinic?.currency ?? 'INR'
  const { toast } = useToast()
  const queryClient = useQueryClient()

  const [date, setDate] = useState(todayInZone(timezone))
  const [status, setStatus] = useState('')
  const [doctorId, setDoctorId] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [newOpen, setNewOpen] = useState(false)
  const [detailId, setDetailId] = useState<string | null>(null)

  const isPatient = activeClinic?.role === 'patient'
  const canBook = !isPatient
  const doctorsQuery = useDoctors(base)
  const doctors = doctorsQuery.data ?? []

  const appointmentsQuery = useQuery({
    queryKey: ['appointments', base, date, status, doctorId, search, page],
    queryFn: () =>
      api.get<AppointmentList>(`${base}/appointments`, {
        params: {
          date_from: date || undefined,
          date_to: date || undefined,
          status: status || undefined,
          doctor_id: doctorId || undefined,
          search: search.trim() || undefined,
          page,
          page_size: 20,
        },
      }),
    enabled: Boolean(activeClinic),
  })

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ['appointments'] })
    queryClient.invalidateQueries({ queryKey: ['appointment'] })
    queryClient.invalidateQueries({ queryKey: ['queue'] })
    queryClient.invalidateQueries({ queryKey: ['overview'] })
    queryClient.invalidateQueries({ queryKey: ['patients'] })
  }

  const appointments = useMemo(() => appointmentsQuery.data?.items ?? [], [appointmentsQuery.data])
  const total = appointmentsQuery.data?.total ?? 0

  const summary = useMemo(() => {
    const counts = { confirmed: 0, checked_in: 0, completed: 0, cancelled: 0 }
    appointments.forEach((item) => {
      if (item.status in counts) counts[item.status as keyof typeof counts] += 1
    })
    return counts
  }, [appointments])

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-brand-700">Front desk</p>
          <h2 className="mt-1 font-display text-2xl font-semibold tracking-tight text-ink-950">
            {isPatient ? 'My appointments' : 'Appointment diary'}
          </h2>
          <p className="mt-1 text-sm text-ink-500">
            {isPatient
              ? 'Your upcoming visits and consultation history.'
              : 'Check patients in, manage the day and keep the diary accurate.'}
          </p>
        </div>
        <div className="flex gap-2">
          {isPatient ? (
            <Link to={`/c/${activeClinic?.clinic_slug}`} className="btn-primary">
              <Plus className="h-4 w-4" /> Book a visit
            </Link>
          ) : (
            canBook && (
              <button type="button" className="btn-primary" onClick={() => setNewOpen(true)}>
                <Plus className="h-4 w-4" /> New appointment
              </button>
            )
          )}
        </div>
      </div>

      {!isPatient && <AvailabilityStrip base={base} />}

      {!isPatient && (
        <div className="grid gap-3 sm:grid-cols-4">
          {[
            { label: 'Confirmed', value: summary.confirmed, icon: CalendarDays, tone: 'text-sky-600 bg-sky-50' },
            { label: 'Checked in', value: summary.checked_in, icon: LogIn, tone: 'text-indigo-600 bg-indigo-50' },
            { label: 'Completed', value: summary.completed, icon: CheckCircle2, tone: 'text-emerald-600 bg-emerald-50' },
            { label: 'Cancelled', value: summary.cancelled, icon: XCircle, tone: 'text-red-600 bg-red-50' },
          ].map((item) => (
            <div key={item.label} className="card-pad flex items-center gap-3 py-4">
              <span className={clsx('flex h-9 w-9 items-center justify-center rounded-lg', item.tone)}>
                <item.icon className="h-4 w-4" />
              </span>
              <div>
                <p className="font-display text-xl font-semibold text-ink-950">{item.value}</p>
                <p className="text-xs text-ink-500">{item.label} today</p>
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="card">
        <div className="flex flex-col gap-3 border-b border-ink-100 p-4 lg:flex-row lg:items-center">
          <div className="flex items-center gap-2">
            <input
              type="date"
              className="input w-auto"
              value={date}
              onChange={(event) => {
                setDate(event.target.value)
                setPage(1)
              }}
            />
            <div className="hidden gap-1 sm:flex">
              <button type="button" className="btn-ghost btn-sm" onClick={() => setDate(todayInZone(timezone))}>
                Today
              </button>
              <button type="button" className="btn-ghost btn-sm" onClick={() => setDate(addDaysIso(todayInZone(timezone), 1))}>
                Tomorrow
              </button>
            </div>
          </div>

          <div className="relative flex-1 lg:max-w-xs">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-ink-400" />
            <input
              className="input pl-8"
              placeholder="Patient, reference, phone…"
              value={search}
              onChange={(event) => {
                setSearch(event.target.value)
                setPage(1)
              }}
            />
          </div>

          {!isPatient && (
            <select
              className="select lg:w-44"
              value={doctorId}
              onChange={(event) => {
                setDoctorId(event.target.value)
                setPage(1)
              }}
            >
              <option value="">All doctors</option>
              {doctors.map((doctor) => (
                <option key={doctor.id} value={doctor.id}>
                  {doctor.display_name}
                </option>
              ))}
            </select>
          )}

          <select
            className="select lg:w-40"
            value={status}
            onChange={(event) => {
              setStatus(event.target.value)
              setPage(1)
            }}
          >
            <option value="">All statuses</option>
            {statusOptions.map((option) => (
              <option key={option} value={option}>
                {statusLabel[option]}
              </option>
            ))}
          </select>
        </div>

        {appointmentsQuery.isLoading && <SkeletonRows rows={7} cols={6} />}
        {appointmentsQuery.error && (
          <ErrorState message="Could not load appointments." onRetry={() => appointmentsQuery.refetch()} />
        )}
        {!appointmentsQuery.isLoading && !appointmentsQuery.error && appointments.length === 0 && (
          <EmptyState
            title="Nothing booked for this view"
            description={isPatient ? 'Book a visit from the clinic page.' : 'Adjust the filters or create an appointment.'}
            action={
              canBook && !isPatient ? (
                <button type="button" className="btn-primary btn-sm" onClick={() => setNewOpen(true)}>
                  <Plus className="h-3.5 w-3.5" /> New appointment
                </button>
              ) : undefined
            }
          />
        )}

        {appointments.length > 0 && (
          <>
            <div className="table-wrap border-0">
              <table className="min-w-full">
                <thead className="bg-ink-50/60">
                  <tr>
                    <th className="th">Time</th>
                    <th className="th">Patient</th>
                    <th className="th">Doctor / service</th>
                    <th className="th">Status</th>
                    {!isPatient && <th className="th">Payment</th>}
                    <th className="th">Source</th>
                  </tr>
                </thead>
                <tbody>
                  {appointments.map((appointment) => (
                    <tr
                      key={appointment.id}
                      className="cursor-pointer transition hover:bg-brand-50/40"
                      onClick={() => setDetailId(appointment.id)}
                    >
                      <td className="td">
                        <p className="font-semibold text-ink-900">{formatTime(appointment.start_at, timezone)}</p>
                        <p className="text-[11px] text-ink-400">{formatDate(appointment.start_at, timezone)}</p>
                      </td>
                      <td className="td">
                        <div className="flex items-center gap-2.5">
                          <Avatar name={appointment.patient?.full_name ?? 'Walk-in'} size="sm" />
                          <div>
                            <p className="font-medium text-ink-900">{appointment.patient?.full_name ?? 'Patient'}</p>
                            <p className="text-[11px] text-ink-400">
                              {appointment.patient?.patient_number} · {appointment.reference}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="td">
                        <p className="font-medium text-ink-800">{appointment.doctor.display_name}</p>
                        <p className="text-[11px] text-ink-400">{appointment.service.name}</p>
                      </td>
                      <td className="td">
                        <StatusBadge status={appointment.status} />
                      </td>
                      {!isPatient && (
                        <td className="td">
                          {appointment.invoice ? (
                            <div>
                              <StatusBadge status={appointment.invoice.status} />
                              <p className="mt-1 text-[11px] text-ink-400">
                                {money(appointment.invoice.balance_minor, appointment.invoice.currency)} due
                              </p>
                            </div>
                          ) : (
                            <span className="text-xs text-ink-400">—</span>
                          )}
                        </td>
                      )}
                      <td className="td">
                        <Badge tone={appointment.source === 'online' ? 'sky' : 'neutral'}>
                          {appointmentSourceLabel(appointment.source)}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pageSize={20} total={total} onPage={setPage} />
          </>
        )}
      </div>

      <div className="flex items-center justify-between text-[11px] text-ink-400">
        <span>
          {isPatient
            ? `Signed in as ${user?.full_name}. Only your visits are shown.`
            : `${total} appointment${total === 1 ? '' : 's'} in this view`}
        </span>
        <span>{formatLongDate(`${date}T12:00:00`)}</span>
      </div>

      {canBook && !isPatient && (
        <NewAppointmentModal
          open={newOpen}
          onClose={() => setNewOpen(false)}
          base={base}
          timezone={timezone}
          currency={currency}
          onCreated={(appointment) => {
            toast({
              title: 'Appointment created',
              description: `${appointment.reference} · ${appointment.patient?.full_name ?? 'Patient'}`,
              tone: 'success',
            })
            invalidateAll()
            setNewOpen(false)
            setDetailId(appointment.id)
          }}
        />
      )}

      <AppointmentDrawer
        id={detailId}
        onClose={() => setDetailId(null)}
        base={base}
        clinic={activeClinic}
        onChanged={invalidateAll}
      />
    </div>
  )
}

function NewAppointmentModal({
  open,
  onClose,
  base,
  timezone,
  currency,
  onCreated,
}: {
  open: boolean
  onClose: () => void
  base: string
  timezone: string
  currency: string
  onCreated: (appointment: Appointment) => void
}) {
  const doctorsQuery = useDoctors(base)
  const servicesQuery = useServices(base)
  const doctors = doctorsQuery.data ?? []
  const services = servicesQuery.data ?? []
  const [kind, setKind] = useState<'scheduled' | 'walk_in'>('scheduled')
  const [doctorId, setDoctorId] = useState('')
  const [serviceId, setServiceId] = useState('')
  const [slot, setSlot] = useState<Slot | null>(null)
  const [patientMode, setPatientMode] = useState<'existing' | 'new'>('existing')
  const [patientId, setPatientId] = useState('')
  const [patientSearch, setPatientSearch] = useState('')
  const [newPatient, setNewPatient] = useState({ full_name: '', phone: '', email: '' })
  const [error, setError] = useState<string | null>(null)
  const { toast } = useToast()

  const patientResults = usePatientSearch(base, patientSearch)
  const selectedDoctor = doctors.find((item) => item.id === doctorId)
  const eligibleServices = selectedDoctor
    ? services.filter((service) => selectedDoctor.service_ids.includes(service.id))
    : services
  const selectedService = services.find((item) => item.id === serviceId)
  const selectedPatient = patientResults.data?.items.find((item) => item.id === patientId)

  const mutation = useMutation({
    mutationFn: () => {
      if (kind === 'walk_in') {
        return api.post<Appointment>(`${base}/appointments/walk-in`, {
          doctor_id: doctorId,
          service_id: serviceId,
          ...(patientMode === 'existing'
            ? { patient_id: patientId }
            : {
                patient: {
                  full_name: newPatient.full_name.trim(),
                  phone: newPatient.phone.trim() || null,
                  email: newPatient.email.trim() || null,
                },
              }),
        })
      }
      return api.post<Appointment>(`${base}/appointments`, {
        doctor_id: doctorId,
        service_id: serviceId,
        start_at: slot?.start_at,
        ...(patientMode === 'existing'
          ? { patient_id: patientId }
          : {
              patient: {
                full_name: newPatient.full_name.trim(),
                phone: newPatient.phone.trim() || null,
                email: newPatient.email.trim() || null,
              },
            }),
        idempotency_key: crypto.randomUUID(),
      })
    },
    onSuccess: (appointment) => {
      onCreated(appointment)
      setSlot(null)
      setPatientSearch('')
      setPatientId('')
      setNewPatient({ full_name: '', phone: '', email: '' })
    },
    onError: (err) => {
      setError(errorMessage(err))
      toast({ title: 'Could not create appointment', description: errorMessage(err), tone: 'error' })
    },
  })

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    setError(null)
    if (!doctorId || !serviceId) return setError('Select a doctor and service.')
    if (kind === 'scheduled' && !slot) return setError('Choose an available time slot.')
    if (patientMode === 'existing' && !patientId) return setError('Select a patient from the search results.')
    if (patientMode === 'new' && newPatient.full_name.trim().length < 2) return setError('Enter the patient’s full name.')
    mutation.mutate()
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="New appointment"
      description="Book a scheduled visit or add a walk-in to today’s queue."
      width="lg"
      footer={
        <>
          <button type="button" className="btn-secondary" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" form="new-appointment-form" className="btn-primary" disabled={mutation.isPending}>
            {mutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
            {kind === 'walk_in' ? 'Add walk-in to queue' : 'Create appointment'}
          </button>
        </>
      }
    >
      <form id="new-appointment-form" onSubmit={submit} className="space-y-4">
        <div className="flex rounded-lg bg-ink-100 p-1">
          {(['scheduled', 'walk_in'] as const).map((option) => (
            <button
              key={option}
              type="button"
              className={clsx(
                'flex-1 rounded-md px-3 py-1.5 text-xs font-semibold transition',
                kind === option ? 'bg-white text-ink-900 shadow-sm' : 'text-ink-500 hover:text-ink-700',
              )}
              onClick={() => setKind(option)}
            >
              {option === 'scheduled' ? 'Scheduled visit' : 'Walk-in'}
            </button>
          ))}
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Doctor">
            <select
              className="select"
              value={doctorId}
              onChange={(event) => {
                setDoctorId(event.target.value)
                setServiceId('')
                setSlot(null)
              }}
            >
              <option value="">Select doctor</option>
              {doctors.map((doctor) => (
                <option key={doctor.id} value={doctor.id}>
                  {doctor.display_name} · {doctor.specialty}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Service">
            <select
              className="select"
              value={serviceId}
              onChange={(event) => {
                setServiceId(event.target.value)
                setSlot(null)
              }}
            >
              <option value="">Select service</option>
              {eligibleServices.map((service) => (
                <option key={service.id} value={service.id}>
                  {service.name} · {money(service.price_minor, service.currency)}
                </option>
              ))}
            </select>
          </Field>
        </div>

        {kind === 'scheduled' && (
          <SlotPicker
            base={base}
            doctorId={doctorId || null}
            serviceId={serviceId || null}
            timezone={timezone}
            value={slot}
            onSelect={setSlot}
          />
        )}
        {selectedService && kind === 'scheduled' && (
          <p className="text-[11px] text-ink-500">
            {selectedService.duration_minutes} minutes · {money(selectedService.price_minor, selectedService.currency)}
            {slot ? ` · ${formatDateTime(slot.start_at, timezone)}` : ''}
          </p>
        )}

        <div>
          <div className="flex items-center justify-between">
            <p className="label">Patient</p>
            <div className="flex rounded-md bg-ink-100 p-0.5">
              {(['existing', 'new'] as const).map((option) => (
                <button
                  key={option}
                  type="button"
                  className={clsx(
                    'rounded px-2 py-1 text-[10px] font-semibold transition',
                    patientMode === option ? 'bg-white text-ink-800 shadow-sm' : 'text-ink-500',
                  )}
                  onClick={() => setPatientMode(option)}
                >
                  {option === 'existing' ? 'Existing' : 'New patient'}
                </button>
              ))}
            </div>
          </div>

          {patientMode === 'existing' ? (
            <div className="mt-1">
              <div className="relative">
                <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-ink-400" />
                <input
                  className="input pl-8"
                  placeholder="Search by name, phone or patient number"
                  value={patientSearch}
                  onChange={(event) => {
                    setPatientSearch(event.target.value)
                    setPatientId('')
                  }}
                />
              </div>
              {selectedPatient && (
                <div className="mt-2 flex items-center justify-between rounded-lg border border-brand-200 bg-brand-50 px-3 py-2">
                  <div className="flex items-center gap-2">
                    <Avatar name={selectedPatient.full_name} size="sm" />
                    <div>
                      <p className="text-sm font-semibold text-brand-900">{selectedPatient.full_name}</p>
                      <p className="text-[11px] text-brand-700">{selectedPatient.patient_number}</p>
                    </div>
                  </div>
                  <button type="button" className="text-[11px] font-semibold text-brand-700" onClick={() => setPatientId('')}>
                    Change
                  </button>
                </div>
              )}
              {!selectedPatient && patientSearch.trim().length >= 2 && (
                <div className="mt-2 max-h-40 overflow-y-auto rounded-lg border border-ink-200">
                  {patientResults.isLoading && <p className="px-3 py-2 text-xs text-ink-400">Searching…</p>}
                  {patientResults.data?.items.map((patient) => (
                    <button
                      key={patient.id}
                      type="button"
                      className="flex w-full items-center justify-between border-b border-ink-100 px-3 py-2 text-left last:border-0 hover:bg-ink-50"
                      onClick={() => setPatientId(patient.id)}
                    >
                      <span>
                        <span className="block text-sm font-medium text-ink-800">{patient.full_name}</span>
                        <span className="block text-[11px] text-ink-400">{patient.patient_number}</span>
                      </span>
                      <span className="text-[11px] text-ink-400">{patient.phone}</span>
                    </button>
                  ))}
                  {patientResults.data?.items.length === 0 && (
                    <p className="px-3 py-2 text-xs text-ink-400">No matching patients. Use “New patient”.</p>
                  )}
                </div>
              )}
            </div>
          ) : (
            <div className="mt-1 grid gap-2 sm:grid-cols-2">
              <input
                className="input sm:col-span-2"
                placeholder="Full name"
                value={newPatient.full_name}
                onChange={(event) => setNewPatient({ ...newPatient, full_name: event.target.value })}
              />
              <input
                className="input"
                placeholder="Phone"
                value={newPatient.phone}
                onChange={(event) => setNewPatient({ ...newPatient, phone: event.target.value })}
              />
              <input
                className="input"
                placeholder="Email (optional)"
                type="email"
                value={newPatient.email}
                onChange={(event) => setNewPatient({ ...newPatient, email: event.target.value })}
              />
            </div>
          )}
        </div>

        {error && <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">{error}</p>}
        <p className="text-[11px] text-ink-400">
          {kind === 'walk_in'
            ? `The patient joins today’s live queue immediately in ${currency}.`
            : 'A fee invoice is created automatically. Payment can be recorded from the appointment.'}
        </p>
      </form>
    </Modal>
  )
}

function AppointmentDrawer({
  id,
  onClose,
  base,
  clinic,
  onChanged,
}: {
  id: string | null
  onClose: () => void
  base: string
  clinic: ClinicAccess | null
  onChanged: () => void
}) {
  const queryClient = useQueryClient()
  const { toast } = useToast()
  const [paymentOpen, setPaymentOpen] = useState(false)
  const [rescheduleOpen, setRescheduleOpen] = useState(false)
  const [confirmAction, setConfirmAction] = useState<'cancel' | 'no_show' | null>(null)
  const [receiptPaymentId, setReceiptPaymentId] = useState<string | null>(null)

  const detailQuery = useQuery({
    queryKey: ['appointment', base, id],
    queryFn: () => api.get<AppointmentDetail>(`${base}/appointments/${id}`),
    enabled: Boolean(id && clinic),
  })

  const appointment = detailQuery.data

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['appointment', base, id] })
    onChanged()
  }

  const actionMutation = useMutation({
    mutationFn: ({ action, reason }: { action: string; reason?: string }) =>
      api.post<Appointment>(`${base}/appointments/${id}/status/${action}`, { reason: reason || null }),
    onSuccess: (result) => {
      toast({ title: `Appointment ${statusLabel[result.status]?.toLowerCase() ?? 'updated'}`, tone: 'success' })
      setConfirmAction(null)
      refresh()
    },
    onError: (err) => toast({ title: 'Could not update appointment', description: errorMessage(err), tone: 'error' }),
  })

  const cancelMutation = useMutation({
    mutationFn: (reason?: string) =>
      api.post<Appointment>(`${base}/appointments/${id}/cancel`, { reason: reason || null }),
    onSuccess: () => {
      toast({ title: 'Appointment cancelled', tone: 'success' })
      setConfirmAction(null)
      refresh()
    },
    onError: (err) => toast({ title: 'Could not cancel', description: errorMessage(err), tone: 'error' }),
  })

  if (!clinic) return null

  const role = clinic.role
  const isPatient = role === 'patient'
  const canCheckIn = appointment?.status === 'confirmed' && (role === 'clinic_admin' || role === 'receptionist')
  const canStart = appointment?.status === 'checked_in' && role !== 'patient'
  const canComplete = appointment?.status === 'in_progress' && (role === 'clinic_admin' || role === 'doctor')
  const canNoShow = appointment && ['confirmed', 'checked_in'].includes(appointment.status) && role !== 'patient'
  const canCancel = appointment && ['confirmed', 'checked_in'].includes(appointment.status)
  const canReschedule = appointment?.status === 'confirmed' && (role === 'clinic_admin' || role === 'receptionist')
  const canBill = (role === 'clinic_admin' || role === 'receptionist') && appointment?.invoice
  const canRefund = false

  return (
    <>
      <Drawer
        open={Boolean(id)}
        onClose={onClose}
        title={appointment ? `${appointment.reference}` : 'Appointment'}
        footer={
          appointment && (
            <div className="flex flex-wrap gap-2">
              {canCheckIn && (
                <button
                  type="button"
                  className="btn-primary btn-sm"
                  onClick={() => actionMutation.mutate({ action: 'check_in' })}
                  disabled={actionMutation.isPending}
                >
                  <LogIn className="h-3.5 w-3.5" /> Check in
                </button>
              )}
              {canStart && (
                <button
                  type="button"
                  className="btn-primary btn-sm"
                  onClick={() => actionMutation.mutate({ action: 'start' })}
                  disabled={actionMutation.isPending}
                >
                  <Play className="h-3.5 w-3.5" /> Start consult
                </button>
              )}
              {canComplete && (
                <button
                  type="button"
                  className="btn-primary btn-sm"
                  onClick={() => actionMutation.mutate({ action: 'complete' })}
                  disabled={actionMutation.isPending}
                >
                  <CheckCircle2 className="h-3.5 w-3.5" /> Complete
                </button>
              )}
              {canBill && appointment.invoice && appointment.invoice.balance_minor > 0 && (
                <button type="button" className="btn-secondary btn-sm" onClick={() => setPaymentOpen(true)}>
                  <CreditCard className="h-3.5 w-3.5" /> Record payment
                </button>
              )}
              {canReschedule && (
                <button type="button" className="btn-secondary btn-sm" onClick={() => setRescheduleOpen(true)}>
                  <Clock className="h-3.5 w-3.5" /> Reschedule
                </button>
              )}
              {canNoShow && (
                <button
                  type="button"
                  className="btn-ghost btn-sm text-red-600 hover:bg-red-50 hover:text-red-700"
                  onClick={() => setConfirmAction('no_show')}
                >
                  <UserX className="h-3.5 w-3.5" /> No show
                </button>
              )}
              {canCancel && (
                <button
                  type="button"
                  className="btn-ghost btn-sm text-red-600 hover:bg-red-50 hover:text-red-700"
                  onClick={() => setConfirmAction('cancel')}
                >
                  <XCircle className="h-3.5 w-3.5" /> Cancel
                </button>
              )}
              {isPatient && !canCancel && (
                <span className="text-[11px] text-ink-400">Call the clinic to change this visit.</span>
              )}
            </div>
          )
        }
      >
        {detailQuery.isLoading && <PageLoader label="Loading appointment" />}
        {detailQuery.error && <ErrorState message="Could not load this appointment." onRetry={() => detailQuery.refetch()} />}
        {appointment && (
          <div className="space-y-5">
            <div className="flex items-start justify-between gap-3">
              <div>
                <StatusBadge status={appointment.status} />
                <p className="mt-2 font-display text-lg font-semibold text-ink-950">
                  {appointment.patient?.full_name ?? 'Patient'}
                </p>
                <p className="text-xs text-ink-500">
                  {appointment.patient?.patient_number} · {appointment.patient?.phone ?? 'No phone'}
                </p>
              </div>
              <Badge tone={appointment.source === 'online' ? 'sky' : 'neutral'}>
                {appointmentSourceLabel(appointment.source)}
              </Badge>
            </div>

            <div className="rounded-xl border border-ink-200 bg-ink-50/60 p-4">
              <div className="grid grid-cols-2 gap-3 text-sm">
                <DetailItem label="Date" value={formatLongDate(appointment.start_at, appointment.timezone)} />
                <DetailItem label="Time" value={formatTime(appointment.start_at, appointment.timezone)} />
                <DetailItem label="Doctor" value={appointment.doctor.display_name} />
                <DetailItem label="Service" value={appointment.service.name} />
                <DetailItem label="Branch" value={appointment.branch.name} />
                <DetailItem label="Fee" value={money(appointment.fee_minor, appointment.currency)} />
              </div>
            </div>

            {appointment.queue && (
              <div className="flex items-center justify-between rounded-xl border border-brand-200 bg-brand-50 px-4 py-3">
                <div>
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-brand-700">Queue</p>
                  <p className="font-display text-lg font-semibold text-brand-900">#{appointment.queue.queue_number}</p>
                </div>
                <StatusBadge status={appointment.queue.status} />
              </div>
            )}

            {appointment.invoice && !isPatient && (
              <div className="card p-4">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-400">Invoice</p>
                    <p className="font-mono text-sm font-semibold text-ink-800">{appointment.invoice.invoice_number}</p>
                  </div>
                  <StatusBadge status={appointment.invoice.status} />
                </div>
                <div className="mt-3 grid grid-cols-3 gap-2 text-center">
                  <div className="rounded-lg bg-ink-50 py-2">
                    <p className="text-[10px] uppercase tracking-wide text-ink-400">Total</p>
                    <p className="text-sm font-semibold text-ink-800">
                      {money(appointment.invoice.total_minor, appointment.invoice.currency)}
                    </p>
                  </div>
                  <div className="rounded-lg bg-emerald-50 py-2">
                    <p className="text-[10px] uppercase tracking-wide text-emerald-600">Paid</p>
                    <p className="text-sm font-semibold text-emerald-800">
                      {money(appointment.invoice.paid_minor, appointment.invoice.currency)}
                    </p>
                  </div>
                  <div className="rounded-lg bg-amber-50 py-2">
                    <p className="text-[10px] uppercase tracking-wide text-amber-600">Balance</p>
                    <p className="text-sm font-semibold text-amber-800">
                      {money(appointment.invoice.balance_minor, appointment.invoice.currency)}
                    </p>
                  </div>
                </div>
              {canBill && appointment.invoice && appointment.invoice.balance_minor > 0 && (
                  <button type="button" className="btn-secondary btn-sm mt-3 w-full" onClick={() => setPaymentOpen(true)}>
                    <CreditCard className="h-3.5 w-3.5" /> Record payment
                  </button>
                )}
                {canRefund && <span />}
              </div>
            )}

            <div>
              <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-400">Timeline</p>
              <ol className="mt-2 space-y-3 border-l border-ink-200 pl-4">
                {appointment.history.map((entry) => (
                  <li key={entry.id} className="relative">
                    <span className="absolute -left-[21px] top-1.5 h-2 w-2 rounded-full border-2 border-white bg-brand-500" />
                    <p className="text-xs font-semibold text-ink-800">
                      {statusLabel[entry.to_status] ?? entry.to_status}
                    </p>
                    <p className="text-[11px] text-ink-400">
                      {formatDateTime(entry.created_at, appointment.timezone)}
                      {entry.reason ? ` · ${entry.reason}` : ''}
                    </p>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        )}
      </Drawer>

      {appointment && (
        <>
          <PaymentModal
            open={paymentOpen}
            onClose={() => setPaymentOpen(false)}
            base={base}
            invoice={appointment.invoice}
            onPaid={() => refresh()}
            onReceipt={(r) => setReceiptPaymentId(r.payment_id)}
          />
          <ReceiptModal base={base} paymentId={receiptPaymentId} timezone={appointment.timezone} onClose={() => setReceiptPaymentId(null)} />
          <RescheduleModal
            open={rescheduleOpen}
            onClose={() => setRescheduleOpen(false)}
            base={base}
            appointment={appointment}
            onDone={() => {
              setRescheduleOpen(false)
              refresh()
            }}
          />
          <Modal
            open={Boolean(confirmAction)}
            onClose={() => setConfirmAction(null)}
            title={confirmAction === 'cancel' ? 'Cancel appointment' : 'Mark as no show'}
            description={
              confirmAction === 'cancel'
                ? 'The slot is released immediately and the invoice is voided if unpaid.'
                : 'The visit is closed and the queue entry is skipped.'
            }
            width="sm"
            footer={
              <>
                <button type="button" className="btn-secondary" onClick={() => setConfirmAction(null)}>
                  Keep appointment
                </button>
                <button
                  type="button"
                  className="btn-danger"
                  disabled={actionMutation.isPending || cancelMutation.isPending}
                  onClick={() => {
                    if (confirmAction === 'cancel') cancelMutation.mutate('Cancelled from workspace')
                    else actionMutation.mutate({ action: 'no_show', reason: 'Patient did not attend' })
                  }}
                >
                  {(actionMutation.isPending || cancelMutation.isPending) && <Loader2 className="h-4 w-4 animate-spin" />}
                  {confirmAction === 'cancel' ? 'Cancel appointment' : 'Mark no show'}
                </button>
              </>
            }
          >
            <p className="text-sm text-ink-600">
              {appointment.patient?.full_name} · {formatDateTime(appointment.start_at, appointment.timezone)}
            </p>
          </Modal>
        </>
      )}
    </>
  )
}

function RescheduleModal({
  open,
  onClose,
  base,
  appointment,
  onDone,
}: {
  open: boolean
  onClose: () => void
  base: string
  appointment: AppointmentDetail
  onDone: () => void
}) {
  const [slot, setSlot] = useState<Slot | null>(null)
  const { toast } = useToast()
  const mutation = useMutation({
    mutationFn: () => api.post(`${base}/appointments/${appointment.id}/reschedule`, { start_at: slot?.start_at }),
    onSuccess: () => {
      toast({ title: 'Appointment rescheduled', tone: 'success' })
      onDone()
    },
    onError: (err) => toast({ title: 'Could not reschedule', description: errorMessage(err), tone: 'error' }),
  })

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Reschedule appointment"
      description={`${appointment.patient?.full_name} · currently ${formatDateTime(appointment.start_at, appointment.timezone)}`}
      footer={
        <>
          <button type="button" className="btn-secondary" onClick={onClose}>
            Cancel
          </button>
          <button
            type="button"
            className="btn-primary"
            disabled={!slot || mutation.isPending}
            onClick={() => mutation.mutate()}
          >
            {mutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
            Move appointment
          </button>
        </>
      }
    >
      <SlotPicker
        base={base}
        doctorId={appointment.doctor.id}
        serviceId={appointment.service.id}
        timezone={appointment.timezone}
        value={slot}
        onSelect={setSlot}
      />
    </Modal>
  )
}

function DetailItem({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-400">{label}</p>
      <p className="mt-0.5 font-medium text-ink-800">{value}</p>
    </div>
  )
}


function ReceiptModal({ base, paymentId, timezone, onClose }: { base: string; paymentId: string | null; timezone: string; onClose: () => void }) {
  const query = useQuery({
    queryKey: ['receipt', base, paymentId],
    queryFn: () => api.get<Receipt>(`${base}/payments/${paymentId}/receipt`),
    enabled: Boolean(paymentId),
  })
  const receipt = query.data
  return (
    <Modal
      open={Boolean(paymentId)}
      onClose={onClose}
      title={receipt ? `Receipt ${receipt.receipt_number}` : 'Receipt'}
      description={receipt ? `${receipt.invoice_number} · ${receipt.patient_name}` : undefined}
      width="lg"
      footer={
        <>
          <button type="button" className="btn-secondary" onClick={onClose}>Close</button>
          <button type="button" className="btn-primary" onClick={() => window.print()} disabled={!receipt}><Printer className="h-4 w-4" /> Print</button>
        </>
      }
    >
      {query.isLoading && <div className="skeleton h-64 w-full" />}
      {query.error && <ErrorState message="Could not load receipt." onRetry={() => query.refetch()} />}
      {receipt && (
        <div id="receipt-print" className="print-area space-y-4 text-sm">
          <div className="flex flex-wrap items-start justify-between gap-3 rounded-xl border border-ink-200 bg-ink-50/60 p-4">
            <div>
              <p className="font-display text-lg font-semibold text-ink-950">{receipt.clinic_name}</p>
              <p className="text-xs text-ink-500">{[receipt.clinic_address, receipt.clinic_phone, receipt.clinic_email].filter(Boolean).join(' · ') || 'Clinic receipt'}</p>
            </div>
            <div className="text-right text-xs text-ink-600">
              <p><span className="font-medium">Receipt:</span> {receipt.receipt_number}</p>
              <p><span className="font-medium">Invoice:</span> {receipt.invoice_number}</p>
              <p><span className="font-medium">Status:</span> <span className="capitalize">{receipt.invoice_status.replace('_', ' ')}</span></p>
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-ink-200 p-3">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-400">Patient & appointment</p>
              <p className="mt-1 font-medium text-ink-900">{receipt.patient_name}{receipt.patient_number ? ` (${receipt.patient_number})` : ''}</p>
              <p className="text-xs text-ink-500">Appointment {receipt.appointment_reference}</p>
              <p className="text-xs text-ink-500">{formatDateTime(receipt.appointment_date, timezone)}</p>
              {(receipt.doctor_name || receipt.service_name) && <p className="text-xs text-ink-500">{[receipt.doctor_name, receipt.service_name].filter(Boolean).join(' · ')}</p>}
            </div>
            <div className="rounded-xl border border-ink-200 p-3">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-400">Payment</p>
              <p className="mt-1 font-medium text-ink-900">{money(receipt.payment_amount_minor, receipt.currency)} · <span className="uppercase">{receipt.payment_method}</span></p>
              <p className="text-xs text-ink-500">Paid {formatDateTime(receipt.paid_at, timezone)}</p>
              <p className="text-xs text-ink-500">Reference: {receipt.payment_reference || '—'}</p>
              <p className="text-xs text-ink-500 capitalize">{receipt.payment_status.replace('_', ' ')}</p>
            </div>
          </div>
          <div className="rounded-xl border border-ink-200 p-3">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-400">Invoice summary</p>
            <div className="mt-2 grid grid-cols-2 gap-2 text-sm sm:grid-cols-4">
              <div><p className="text-xs text-ink-500">Total</p><p className="font-semibold">{money(receipt.total_invoice_amount_minor, receipt.currency)}</p></div>
              <div><p className="text-xs text-ink-500">Previous payments</p><p className="font-semibold">{money(receipt.previous_payments_minor, receipt.currency)}</p></div>
              <div><p className="text-xs text-ink-500">Paid total</p><p className="font-semibold text-emerald-700">{money(receipt.amount_paid_total_minor, receipt.currency)}</p></div>
              <div><p className="text-xs text-ink-500">Remaining</p><p className="font-semibold text-red-600">{money(receipt.remaining_balance_minor, receipt.currency)}</p></div>
            </div>
          </div>
        </div>
      )}
    </Modal>
  )
}

function AvailabilityStrip({ base }: { base: string }) {
  const query = useQuery({
    queryKey: ['availability', 'strip', base],
    queryFn: () => api.get<StaffAvailabilityList>(`${base}/availability/doctors`),
    refetchInterval: 60_000,
  })
  const disrupted = (query.data?.items ?? []).filter((item) => item.status !== 'available')
  if (disrupted.length === 0) return null
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
      <span className="font-semibold">Doctor update:</span>
      {disrupted.map((item) => (
        <span key={item.doctor_id} className="rounded-md bg-white px-2 py-1">
          {item.doctor_name} · {item.status === 'delayed' ? 'delayed' : 'unavailable'} · {item.affected_count} affected
        </span>
      ))}
      <Link to="/app/availability" className="ml-auto font-semibold underline underline-offset-2">Review</Link>
    </div>
  )
}
