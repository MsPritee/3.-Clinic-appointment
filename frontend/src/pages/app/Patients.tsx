import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarDays, Loader2, Mail, MapPin, Phone, Plus, Search, UserRound } from 'lucide-react'
import { useState } from 'react'
import {
  Avatar,
  Badge,
  Drawer,
  EmptyState,
  ErrorState,
  Field,
  Modal,
  Pagination,
  SkeletonRows,
  StatusBadge,
} from '@/components/ui'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth-context'
import { errorMessage } from '@/lib/error'
import { formatDate, formatDateTime, todayInZone } from '@/lib/format'
import { usePatients } from '@/lib/hooks'
import { useToast } from '@/lib/toast'
import type { AppointmentList, Patient } from '@/lib/types'

const emptyForm = {
  full_name: '',
  phone: '',
  email: '',
  date_of_birth: '',
  gender: '',
  address: '',
}

type PatientForm = typeof emptyForm

export default function PatientsPage() {
  const { activeClinic } = useAuth()
  const base = `/clinics/${activeClinic?.clinic_id}`
  const timezone = activeClinic?.timezone ?? 'UTC'
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [addOpen, setAddOpen] = useState(false)

  const patientsQuery = usePatients(base, search, page)
  const patients = patientsQuery.data?.items ?? []
  const total = patientsQuery.data?.total ?? 0

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-brand-700">Directory</p>
          <h2 className="mt-1 font-display text-2xl font-semibold tracking-tight text-ink-950">Patients</h2>
          <p className="mt-1 text-sm text-ink-500">Contact details and visit history for your clinic.</p>
        </div>
        <button type="button" className="btn-primary" onClick={() => setAddOpen(true)}>
          <Plus className="h-4 w-4" /> Add patient
        </button>
      </div>

      <div className="card">
        <div className="border-b border-ink-100 p-4">
          <div className="relative max-w-md">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-ink-400" />
            <input
              className="input pl-8"
              placeholder="Search name, phone, email or patient number"
              value={search}
              onChange={(event) => {
                setSearch(event.target.value)
                setPage(1)
              }}
            />
          </div>
        </div>

        {patientsQuery.isLoading && <SkeletonRows rows={7} cols={5} />}
        {patientsQuery.error && <ErrorState message="Could not load patients." onRetry={() => patientsQuery.refetch()} />}
        {!patientsQuery.isLoading && !patientsQuery.error && patients.length === 0 && (
          <EmptyState
            title="No patients found"
            description={search ? 'Try a different search term.' : 'Add your first patient to get started.'}
            action={
              <button type="button" className="btn-primary btn-sm" onClick={() => setAddOpen(true)}>
                <Plus className="h-3.5 w-3.5" /> Add patient
              </button>
            }
          />
        )}

        {patients.length > 0 && (
          <>
            <div className="table-wrap border-0">
              <table className="min-w-full">
                <thead className="bg-ink-50/60">
                  <tr>
                    <th className="th">Patient</th>
                    <th className="th">Contact</th>
                    <th className="th">Date of birth</th>
                    <th className="th">Gender</th>
                    <th className="th">Added</th>
                  </tr>
                </thead>
                <tbody>
                  {patients.map((patient) => (
                    <tr
                      key={patient.id}
                      className="cursor-pointer transition hover:bg-brand-50/40"
                      onClick={() => setSelectedId(patient.id)}
                    >
                      <td className="td">
                        <div className="flex items-center gap-2.5">
                          <Avatar name={patient.full_name} size="sm" />
                          <div>
                            <p className="font-medium text-ink-900">{patient.full_name}</p>
                            <p className="font-mono text-[11px] text-ink-400">{patient.patient_number}</p>
                          </div>
                        </div>
                      </td>
                      <td className="td">
                        <p className="text-ink-700">{patient.phone ?? '—'}</p>
                        <p className="text-[11px] text-ink-400">{patient.email ?? 'No email'}</p>
                      </td>
                      <td className="td">{patient.date_of_birth ? formatDate(`${patient.date_of_birth}T12:00:00`) : '—'}</td>
                      <td className="td capitalize">{patient.gender?.replaceAll('_', ' ') ?? '—'}</td>
                      <td className="td text-xs text-ink-400">{formatDate(patient.created_at, timezone)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pageSize={20} total={total} onPage={setPage} />
          </>
        )}
      </div>

      <AddPatientModal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        base={base}
        onCreated={(patient) => {
          setAddOpen(false)
          setSelectedId(patient.id)
        }}
      />

      <PatientDrawer
        id={selectedId}
        onClose={() => setSelectedId(null)}
        base={base}
        timezone={timezone}
        onUpdated={() => patientsQuery.refetch()}
      />
    </div>
  )
}

function AddPatientModal({
  open,
  onClose,
  base,
  onCreated,
}: {
  open: boolean
  onClose: () => void
  base: string
  onCreated: (patient: Patient) => void
}) {
  const [form, setForm] = useState<PatientForm>(emptyForm)
  const [error, setError] = useState<string | null>(null)
  const { toast } = useToast()
  const queryClient = useQueryClient()

  const mutation = useMutation({
    mutationFn: () =>
      api.post<Patient>(`${base}/patients`, {
        full_name: form.full_name.trim(),
        phone: form.phone.trim() || null,
        email: form.email.trim() || null,
        date_of_birth: form.date_of_birth || null,
        gender: form.gender || null,
        address: form.address.trim() || null,
      }),
    onSuccess: (patient) => {
      toast({ title: 'Patient added', description: patient.patient_number, tone: 'success' })
      queryClient.invalidateQueries({ queryKey: ['patients'] })
      setForm(emptyForm)
      onCreated(patient)
    },
    onError: (err) => setError(errorMessage(err)),
  })

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    setError(null)
    if (form.full_name.trim().length < 2) return setError('Enter the patient’s full name.')
    if (!form.phone.trim() && !form.email.trim()) return setError('Add at least a phone number or email.')
    mutation.mutate()
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Add patient"
      description="Create a patient record for booking and visit history."
      footer={
        <>
          <button type="button" className="btn-secondary" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" form="add-patient-form" className="btn-primary" disabled={mutation.isPending}>
            {mutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
            Add patient
          </button>
        </>
      }
    >
      <form id="add-patient-form" onSubmit={submit} className="space-y-3">
        <Field label="Full name">
          <input
            className="input"
            placeholder="Ananya Sharma"
            value={form.full_name}
            onChange={(event) => setForm({ ...form, full_name: event.target.value })}
          />
        </Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Phone">
            <input
              className="input"
              placeholder="+91 98765 43210"
              value={form.phone}
              onChange={(event) => setForm({ ...form, phone: event.target.value })}
            />
          </Field>
          <Field label="Email">
            <input
              className="input"
              type="email"
              placeholder="patient@email.com"
              value={form.email}
              onChange={(event) => setForm({ ...form, email: event.target.value })}
            />
          </Field>
          <Field label="Date of birth">
            <input
              className="input"
              type="date"
              value={form.date_of_birth}
              onChange={(event) => setForm({ ...form, date_of_birth: event.target.value })}
            />
          </Field>
          <Field label="Gender">
            <select className="select" value={form.gender} onChange={(event) => setForm({ ...form, gender: event.target.value })}>
              <option value="">Not specified</option>
              <option value="female">Female</option>
              <option value="male">Male</option>
              <option value="other">Other</option>
              <option value="prefer_not_to_say">Prefer not to say</option>
            </select>
          </Field>
        </div>
        <Field label="Address">
          <textarea
            className="input min-h-[70px]"
            placeholder="Optional"
            value={form.address}
            onChange={(event) => setForm({ ...form, address: event.target.value })}
          />
        </Field>
        {error && <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">{error}</p>}
      </form>
    </Modal>
  )
}

function PatientDrawer({
  id,
  onClose,
  base,
  timezone,
  onUpdated,
}: {
  id: string | null
  onClose: () => void
  base: string
  timezone: string
  onUpdated: () => void
}) {
  const { toast } = useToast()
  const queryClient = useQueryClient()
  const [editOpen, setEditOpen] = useState(false)
  const [form, setForm] = useState<PatientForm>(emptyForm)

  const patientQuery = useQuery({
    queryKey: ['patient', base, id],
    queryFn: () => api.get<Patient>(`${base}/patients/${id}`),
    enabled: Boolean(id),
  })

  const appointmentsQuery = useQuery({
    queryKey: ['patient-appointments', base, id],
    queryFn: () => api.get<AppointmentList>(`${base}/patients/${id}/appointments`, { params: { page_size: 20 } }),
    enabled: Boolean(id),
  })

  const patient = patientQuery.data

  const updateMutation = useMutation({
    mutationFn: () =>
      api.patch<Patient>(`${base}/patients/${id}`, {
        full_name: form.full_name.trim(),
        phone: form.phone.trim() || null,
        email: form.email.trim() || null,
        date_of_birth: form.date_of_birth || null,
        gender: form.gender || null,
        address: form.address.trim() || null,
      }),
    onSuccess: () => {
      toast({ title: 'Patient updated', tone: 'success' })
      queryClient.invalidateQueries({ queryKey: ['patient', base, id] })
      queryClient.invalidateQueries({ queryKey: ['patients'] })
      onUpdated()
      setEditOpen(false)
    },
    onError: (err) => toast({ title: 'Could not update patient', description: errorMessage(err), tone: 'error' }),
  })

  const openEdit = () => {
    if (!patient) return
    setForm({
      full_name: patient.full_name,
      phone: patient.phone ?? '',
      email: patient.email ?? '',
      date_of_birth: patient.date_of_birth ?? '',
      gender: patient.gender ?? '',
      address: patient.address ?? '',
    })
    setEditOpen(true)
  }

  const appointments = appointmentsQuery.data?.items ?? []

  return (
    <>
      <Drawer
        open={Boolean(id)}
        onClose={onClose}
        title={patient ? patient.full_name : 'Patient'}
        footer={
          patient && (
            <div className="flex gap-2">
              <button type="button" className="btn-secondary btn-sm" onClick={openEdit}>
                Edit details
              </button>
              <a href={`mailto:${patient.email ?? ''}`} className={`btn-primary btn-sm ${!patient.email ? 'pointer-events-none opacity-50' : ''}`}>
                <Mail className="h-3.5 w-3.5" /> Email patient
              </a>
            </div>
          )
        }
      >
        {patientQuery.isLoading && <div className="space-y-3"><div className="skeleton h-6 w-40" /><div className="skeleton h-24 w-full" /></div>}
        {patientQuery.error && <ErrorState message="Could not load this patient." onRetry={() => patientQuery.refetch()} />}
        {patient && (
          <div className="space-y-5">
            <div className="flex items-center gap-3">
              <Avatar name={patient.full_name} size="lg" />
              <div>
                <p className="font-display text-lg font-semibold text-ink-950">{patient.full_name}</p>
                <p className="font-mono text-xs text-ink-500">{patient.patient_number}</p>
                <div className="mt-1 flex gap-1.5">
                  <Badge tone="brand">{patient.gender?.replaceAll('_', ' ') || 'Not specified'}</Badge>
                  {patient.date_of_birth && <Badge>Born {formatDate(`${patient.date_of_birth}T12:00:00`)}</Badge>}
                </div>
              </div>
            </div>

            <div className="grid gap-2 rounded-xl border border-ink-200 bg-ink-50/60 p-4 text-sm">
              <a href={`tel:${patient.phone ?? ''}`} className="flex items-center gap-2 text-ink-700 hover:text-brand-700">
                <Phone className="h-4 w-4 text-ink-400" /> {patient.phone ?? 'No phone'}
              </a>
              <a href={`mailto:${patient.email ?? ''}`} className="flex items-center gap-2 text-ink-700 hover:text-brand-700">
                <Mail className="h-4 w-4 text-ink-400" /> {patient.email ?? 'No email'}
              </a>
              <p className="flex items-start gap-2 text-ink-700">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-ink-400" /> {patient.address ?? 'No address on file'}
              </p>
            </div>

            <div>
              <div className="flex items-center justify-between">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-400">Visit history</p>
                <span className="text-[11px] text-ink-400">{appointmentsQuery.data?.total ?? 0} total</span>
              </div>
              <div className="mt-2 space-y-2">
                {appointmentsQuery.isLoading && <div className="skeleton h-16 w-full" />}
                {!appointmentsQuery.isLoading && appointments.length === 0 && (
                  <p className="rounded-lg bg-ink-50 px-3 py-4 text-center text-xs text-ink-400">No visits recorded yet.</p>
                )}
                {appointments.map((appointment) => (
                  <div key={appointment.id} className="rounded-lg border border-ink-200 p-3">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-xs font-semibold text-ink-800">
                        {formatDateTime(appointment.start_at, timezone)}
                      </p>
                      <StatusBadge status={appointment.status} />
                    </div>
                    <p className="mt-1 text-[11px] text-ink-500">
                      {appointment.doctor.display_name} · {appointment.service.name}
                    </p>
                    <p className="mt-0.5 font-mono text-[10px] text-ink-400">{appointment.reference}</p>
                  </div>
                ))}
              </div>
            </div>

            <LinkHint today={todayInZone(timezone)} />
          </div>
        )}
      </Drawer>

      <Modal
        open={editOpen}
        onClose={() => setEditOpen(false)}
        title="Edit patient"
        footer={
          <>
            <button type="button" className="btn-secondary" onClick={() => setEditOpen(false)}>
              Cancel
            </button>
            <button type="button" className="btn-primary" disabled={updateMutation.isPending} onClick={() => updateMutation.mutate()}>
              {updateMutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
              Save changes
            </button>
          </>
        }
      >
        <div className="space-y-3">
          <Field label="Full name">
            <input className="input" value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })} />
          </Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Phone">
              <input className="input" value={form.phone} onChange={(event) => setForm({ ...form, phone: event.target.value })} />
            </Field>
            <Field label="Email">
              <input className="input" type="email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} />
            </Field>
            <Field label="Date of birth">
              <input className="input" type="date" value={form.date_of_birth} onChange={(event) => setForm({ ...form, date_of_birth: event.target.value })} />
            </Field>
            <Field label="Gender">
              <select className="select" value={form.gender} onChange={(event) => setForm({ ...form, gender: event.target.value })}>
                <option value="">Not specified</option>
                <option value="female">Female</option>
                <option value="male">Male</option>
                <option value="other">Other</option>
                <option value="prefer_not_to_say">Prefer not to say</option>
              </select>
            </Field>
          </div>
          <Field label="Address">
            <textarea className="input min-h-[70px]" value={form.address} onChange={(event) => setForm({ ...form, address: event.target.value })} />
          </Field>
        </div>
      </Modal>
    </>
  )
}

function LinkHint({ today }: { today: string }) {
  return (
    <p className="flex items-center gap-1.5 text-[11px] text-ink-400">
      <CalendarDays className="h-3 w-3" /> Today is {formatDate(`${today}T12:00:00`)}. Use the appointment diary to
      book this patient.
      <UserRound className="ml-1 h-3 w-3" />
    </p>
  )
}
