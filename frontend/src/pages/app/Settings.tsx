import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import clsx from 'clsx'
import {
  Building2,
  CalendarClock,
  Clock,
  Loader2,
  Plus,
  Settings2,
  Stethoscope,
  Trash2,
  UserPlus,
  Users,
  Wallet,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { Badge, EmptyState, ErrorState, Field, Modal, PageLoader, StatusBadge } from '@/components/ui'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth-context'
import { errorMessage } from '@/lib/error'
import { money, roleLabel, weekdayName } from '@/lib/format'
import { useBranches, useClinicSettings, useDoctors, useMemberships, useServices } from '@/lib/hooks'
import { useToast } from '@/lib/toast'
import type { Branch, ClinicAdmin, ClinicSettings, Doctor, Membership, Schedule, Service } from '@/lib/types'

type Tab = 'profile' | 'booking' | 'services' | 'team' | 'schedule'

const tabs: { key: Tab; label: string; icon: typeof Settings2 }[] = [
  { key: 'profile', label: 'Clinic profile', icon: Building2 },
  { key: 'booking', label: 'Booking rules', icon: Clock },
  { key: 'services', label: 'Services', icon: Wallet },
  { key: 'team', label: 'Team', icon: Users },
  { key: 'schedule', label: 'Schedules', icon: CalendarClock },
]

const TIMEZONES = [
  'Asia/Kolkata',
  'Asia/Dubai',
  'Asia/Singapore',
  'Europe/London',
  'America/New_York',
  'America/Los_Angeles',
  'UTC',
]

export default function SettingsPage() {
  const { activeClinic, hasRole } = useAuth()
  const base = `/clinics/${activeClinic?.clinic_id}`
  const canManage = hasRole('clinic_admin')
  const [tab, setTab] = useState<Tab>('profile')

  return (
    <div className="space-y-5">
      <div>
        <p className="text-xs font-semibold uppercase tracking-wider text-brand-700">Workspace</p>
        <h2 className="mt-1 font-display text-2xl font-semibold tracking-tight text-ink-950">Settings</h2>
        <p className="mt-1 text-sm text-ink-500">
          {canManage ? 'Manage your clinic profile, booking rules, services and team.' : 'Your clinic configuration. Ask an administrator to make changes.'}
        </p>
      </div>

      <div className="flex gap-1 overflow-x-auto rounded-lg border border-ink-200 bg-white p-1">
        {tabs.map((item) => (
          <button
            key={item.key}
            type="button"
            className={clsx(
              'flex items-center gap-1.5 whitespace-nowrap rounded-md px-3 py-1.5 text-sm font-medium transition',
              tab === item.key ? 'bg-ink-900 text-white' : 'text-ink-500 hover:bg-ink-50 hover:text-ink-800',
            )}
            onClick={() => setTab(item.key)}
          >
            <item.icon className="h-4 w-4" /> {item.label}
          </button>
        ))}
      </div>

      {tab === 'profile' && <ProfileTab base={base} canManage={canManage} />}
      {tab === 'booking' && <BookingTab base={base} canManage={canManage} />}
      {tab === 'services' && <ServicesTab base={base} canManage={canManage} currency={activeClinic?.currency ?? 'INR'} />}
      {tab === 'team' && <TeamTab base={base} canManage={canManage} />}
      {tab === 'schedule' && <ScheduleTab base={base} canManage={canManage} />}
    </div>
  )
}

function SectionCard({
  title,
  description,
  children,
  action,
}: {
  title: string
  description?: string
  children: React.ReactNode
  action?: React.ReactNode
}) {
  return (
    <section className="card">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-ink-100 px-5 py-4">
        <div>
          <h3 className="font-display font-semibold text-ink-950">{title}</h3>
          {description && <p className="mt-0.5 text-xs text-ink-500">{description}</p>}
        </div>
        {action}
      </div>
      <div className="p-5">{children}</div>
    </section>
  )
}

function ProfileTab({ base, canManage }: { base: string; canManage: boolean }) {
  const queryClient = useQueryClient()
  const { toast } = useToast()
  const clinicQuery = useQuery({
    queryKey: ['clinic', base],
    queryFn: () => api.get<ClinicAdmin>(base),
  })
  const [form, setForm] = useState({
    name: '',
    phone: '',
    email: '',
    address: '',
    about: '',
    brand_color: '#0f766e',
    timezone: 'Asia/Kolkata',
    currency: 'INR',
  })

  useEffect(() => {
    if (!clinicQuery.data) return
    setForm({
      name: clinicQuery.data.name,
      phone: clinicQuery.data.phone ?? '',
      email: clinicQuery.data.email ?? '',
      address: clinicQuery.data.address ?? '',
      about: clinicQuery.data.about ?? '',
      brand_color: clinicQuery.data.brand_color ?? '#0f766e',
      timezone: clinicQuery.data.timezone,
      currency: clinicQuery.data.currency,
    })
  }, [clinicQuery.data])

  const mutation = useMutation({
    mutationFn: () =>
      api.patch<ClinicAdmin>(base, {
        name: form.name.trim(),
        phone: form.phone.trim() || null,
        email: form.email.trim() || null,
        address: form.address.trim() || null,
        about: form.about.trim() || null,
        brand_color: form.brand_color,
        timezone: form.timezone,
        currency: form.currency.toUpperCase(),
      }),
    onSuccess: () => {
      toast({ title: 'Clinic profile saved', tone: 'success' })
      queryClient.invalidateQueries({ queryKey: ['clinic', base] })
      queryClient.invalidateQueries({ queryKey: ['public-clinics'] })
    },
    onError: (error) => toast({ title: 'Could not save profile', description: errorMessage(error), tone: 'error' }),
  })

  if (clinicQuery.isLoading) return <PageLoader label="Loading clinic profile" />
  if (clinicQuery.error) return <ErrorState message="Could not load the clinic profile." onRetry={() => clinicQuery.refetch()} />

  return (
    <SectionCard title="Clinic profile" description="Public identity and contact information shown to patients.">
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault()
          mutation.mutate()
        }}
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Clinic name">
            <input className="input" disabled={!canManage} value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} />
          </Field>
          <Field label="Brand color">
            <div className="flex items-center gap-2">
              <input
                type="color"
                className="h-9 w-12 rounded-md border border-ink-200 bg-white p-1"
                disabled={!canManage}
                value={form.brand_color}
                onChange={(event) => setForm({ ...form, brand_color: event.target.value })}
              />
              <input className="input" disabled={!canManage} value={form.brand_color} onChange={(event) => setForm({ ...form, brand_color: event.target.value })} />
            </div>
          </Field>
          <Field label="Phone">
            <input className="input" disabled={!canManage} value={form.phone} onChange={(event) => setForm({ ...form, phone: event.target.value })} />
          </Field>
          <Field label="Email">
            <input className="input" type="email" disabled={!canManage} value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} />
          </Field>
          <Field label="Timezone" hint="All appointments are displayed in this timezone.">
            <select className="select" disabled={!canManage} value={form.timezone} onChange={(event) => setForm({ ...form, timezone: event.target.value })}>
              {TIMEZONES.map((zone) => (
                <option key={zone} value={zone}>
                  {zone}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Currency">
            <select className="select" disabled={!canManage} value={form.currency} onChange={(event) => setForm({ ...form, currency: event.target.value })}>
              {['INR', 'AED', 'USD', 'GBP', 'EUR', 'SGD'].map((code) => (
                <option key={code} value={code}>
                  {code}
                </option>
              ))}
            </select>
          </Field>
        </div>
        <Field label="Address">
          <input className="input" disabled={!canManage} value={form.address} onChange={(event) => setForm({ ...form, address: event.target.value })} />
        </Field>
        <Field label="About the clinic">
          <textarea className="input min-h-[90px]" disabled={!canManage} value={form.about} onChange={(event) => setForm({ ...form, about: event.target.value })} />
        </Field>
        {canManage && (
          <div className="flex justify-end">
            <button type="submit" className="btn-primary" disabled={mutation.isPending}>
              {mutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
              Save profile
            </button>
          </div>
        )}
      </form>
    </SectionCard>
  )
}

function BookingTab({ base, canManage }: { base: string; canManage: boolean }) {
  const queryClient = useQueryClient()
  const { toast } = useToast()
  const settingsQuery = useClinicSettings(base)
  const [form, setForm] = useState<ClinicSettings | null>(null)

  useEffect(() => {
    if (settingsQuery.data) setForm(settingsQuery.data)
  }, [settingsQuery.data])

  const mutation = useMutation({
    mutationFn: () => api.put<ClinicSettings>(`${base}/settings`, form),
    onSuccess: () => {
      toast({ title: 'Booking rules saved', tone: 'success' })
      queryClient.invalidateQueries({ queryKey: ['settings', base] })
    },
    onError: (error) => toast({ title: 'Could not save rules', description: errorMessage(error), tone: 'error' }),
  })

  if (settingsQuery.isLoading || !form) return <PageLoader label="Loading booking rules" />
  if (settingsQuery.error) return <ErrorState message="Could not load booking rules." onRetry={() => settingsQuery.refetch()} />

  const numbers: { key: keyof ClinicSettings; label: string; hint: string; min: number; max: number }[] = [
    { key: 'slot_granularity_minutes', label: 'Slot granularity', hint: 'Minutes between slot start times', min: 5, max: 120 },
    { key: 'min_notice_minutes', label: 'Minimum notice', hint: 'How soon before a slot patients can book', min: 0, max: 10080 },
    { key: 'max_advance_days', label: 'Advance booking window', hint: 'Days into the future patients can book', min: 1, max: 365 },
    { key: 'buffer_before_minutes', label: 'Buffer before', hint: 'Gap before each appointment', min: 0, max: 240 },
    { key: 'buffer_after_minutes', label: 'Buffer after', hint: 'Gap after each appointment', min: 0, max: 240 },
    { key: 'cancellation_cutoff_minutes', label: 'Cancellation cutoff', hint: 'Free cancellation window for patients', min: 0, max: 10080 },
  ]

  return (
    <SectionCard title="Booking rules" description="Controls public availability, slot generation and cancellation policy.">
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault()
          mutation.mutate()
        }}
      >
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {numbers.map((item) => (
            <Field key={item.key} label={item.label} hint={item.hint}>
              <input
                type="number"
                className="input"
                min={item.min}
                max={item.max}
                disabled={!canManage}
                value={form[item.key] as number}
                onChange={(event) => setForm({ ...form, [item.key]: Number(event.target.value) })}
              />
            </Field>
          ))}
        </div>
        <Field label="Opening hours label" hint="Shown on the public booking page.">
          <input className="input" disabled={!canManage} value={form.opening_hours} onChange={(event) => setForm({ ...form, opening_hours: event.target.value })} />
        </Field>
        <label className="flex items-center gap-2 text-sm text-ink-700">
          <input
            type="checkbox"
            className="h-4 w-4 rounded border-ink-300 text-brand-700 focus:ring-brand-500"
            disabled={!canManage}
            checked={form.allow_public_booking}
            onChange={(event) => setForm({ ...form, allow_public_booking: event.target.checked })}
          />
          Allow patients to book online without signing in
        </label>
        {canManage && (
          <div className="flex justify-end">
            <button type="submit" className="btn-primary" disabled={mutation.isPending}>
              {mutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
              Save booking rules
            </button>
          </div>
        )}
      </form>
    </SectionCard>
  )
}

function ServicesTab({ base, canManage, currency }: { base: string; canManage: boolean; currency: string }) {
  const queryClient = useQueryClient()
  const servicesQuery = useServices(base, true)
  const [editing, setEditing] = useState<Service | 'new' | null>(null)
  const { toast } = useToast()

  const toggleMutation = useMutation({
    mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) => api.patch<Service>(`${base}/services/${id}`, { is_active }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['services', base] })
      queryClient.invalidateQueries({ queryKey: ['public-clinic'] })
    },
    onError: (error) => toast({ title: 'Could not update service', description: errorMessage(error), tone: 'error' }),
  })

  return (
    <SectionCard
      title="Services"
      description="Treatments that can be booked, with duration and price."
      action={
        canManage && (
          <button type="button" className="btn-primary btn-sm" onClick={() => setEditing('new')}>
            <Plus className="h-3.5 w-3.5" /> Add service
          </button>
        )
      }
    >
      {servicesQuery.isLoading && <div className="skeleton h-32 w-full" />}
      {servicesQuery.error && <ErrorState message="Could not load services." onRetry={() => servicesQuery.refetch()} />}
      {servicesQuery.data?.length === 0 && <EmptyState title="No services yet" description="Add your first bookable service." />}
      {servicesQuery.data && servicesQuery.data.length > 0 && (
        <div className="divide-y divide-ink-100">
          {servicesQuery.data.map((service) => (
            <div key={service.id} className="flex flex-wrap items-center gap-3 py-3 first:pt-0 last:pb-0">
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <p className="font-medium text-ink-900">{service.name}</p>
                  {!service.is_active && <Badge tone="red">Inactive</Badge>}
                </div>
                {service.description && <p className="truncate text-xs text-ink-500">{service.description}</p>}
                <p className="mt-0.5 text-[11px] text-ink-400">
                  {service.duration_minutes} min · {money(service.price_minor, service.currency || currency)}
                </p>
              </div>
              {canManage && (
                <div className="flex items-center gap-1.5">
                  <button type="button" className="btn-secondary btn-sm" onClick={() => setEditing(service)}>
                    Edit
                  </button>
                  <button
                    type="button"
                    className="btn-ghost btn-sm"
                    onClick={() => toggleMutation.mutate({ id: service.id, is_active: !service.is_active })}
                  >
                    {service.is_active ? 'Deactivate' : 'Activate'}
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      <ServiceModal
        base={base}
        currency={currency}
        editing={editing}
        onClose={() => setEditing(null)}
        onSaved={() => {
          setEditing(null)
          queryClient.invalidateQueries({ queryKey: ['services', base] })
        }}
      />
    </SectionCard>
  )
}

function ServiceModal({
  base,
  currency,
  editing,
  onClose,
  onSaved,
}: {
  base: string
  currency: string
  editing: Service | 'new' | null
  onClose: () => void
  onSaved: () => void
}) {
  const { toast } = useToast()
  const isNew = editing === 'new'
  const service = editing && editing !== 'new' ? editing : null
  const [form, setForm] = useState({ name: '', description: '', duration: '30', price: '0' })

  useEffect(() => {
    if (!editing) return
    setForm({
      name: service?.name ?? '',
      description: service?.description ?? '',
      duration: String(service?.duration_minutes ?? 30),
      price: service ? (service.price_minor / 100).toFixed(2) : '0',
    })
  }, [editing, service])

  const mutation = useMutation({
    mutationFn: () =>
      isNew
        ? api.post<Service>(`${base}/services`, {
            name: form.name.trim(),
            description: form.description.trim() || null,
            duration_minutes: Number(form.duration),
            price_minor: Math.round(Number(form.price || 0) * 100),
            currency,
          })
        : api.patch<Service>(`${base}/services/${service?.id}`, {
            name: form.name.trim(),
            description: form.description.trim() || null,
            duration_minutes: Number(form.duration),
            price_minor: Math.round(Number(form.price || 0) * 100),
          }),
    onSuccess: () => {
      toast({ title: isNew ? 'Service added' : 'Service updated', tone: 'success' })
      onSaved()
    },
    onError: (error) => toast({ title: 'Could not save service', description: errorMessage(error), tone: 'error' }),
  })

  return (
    <Modal
      open={Boolean(editing)}
      onClose={onClose}
      title={isNew ? 'Add service' : 'Edit service'}
      footer={
        <>
          <button type="button" className="btn-secondary" onClick={onClose}>
            Cancel
          </button>
          <button type="button" className="btn-primary" disabled={mutation.isPending} onClick={() => mutation.mutate()}>
            {mutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
            Save service
          </button>
        </>
      }
    >
      <div className="space-y-3">
        <Field label="Name">
          <input className="input" placeholder="General consultation" value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} />
        </Field>
        <Field label="Description">
          <textarea className="input min-h-[70px]" value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} />
        </Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Duration (minutes)">
            <input type="number" min={5} max={480} className="input" value={form.duration} onChange={(event) => setForm({ ...form, duration: event.target.value })} />
          </Field>
          <Field label={`Price (${currency})`}>
            <input type="number" min={0} step="0.01" className="input" value={form.price} onChange={(event) => setForm({ ...form, price: event.target.value })} />
          </Field>
        </div>
      </div>
    </Modal>
  )
}

function TeamTab({ base, canManage }: { base: string; canManage: boolean }) {
  const queryClient = useQueryClient()
  const { toast } = useToast()
  const membershipsQuery = useMemberships(base)
  const [addOpen, setAddOpen] = useState(false)

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: 'active' | 'inactive' }) =>
      api.patch<Membership>(`${base}/memberships/${id}`, { status }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['memberships', base] })
      queryClient.invalidateQueries({ queryKey: ['doctors', base] })
    },
    onError: (error) => toast({ title: 'Could not update member', description: errorMessage(error), tone: 'error' }),
  })

  return (
    <SectionCard
      title="Team"
      description="Clinic administrators, receptionists and doctors."
      action={
        canManage && (
          <button type="button" className="btn-primary btn-sm" onClick={() => setAddOpen(true)}>
            <UserPlus className="h-3.5 w-3.5" /> Add member
          </button>
        )
      }
    >
      {membershipsQuery.isLoading && <div className="skeleton h-32 w-full" />}
      {membershipsQuery.error && <ErrorState message="Could not load team." onRetry={() => membershipsQuery.refetch()} />}
      <div className="divide-y divide-ink-100">
        {membershipsQuery.data?.map((member) => (
          <div key={member.id} className="flex flex-wrap items-center gap-3 py-3 first:pt-0 last:pb-0">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-ink-100 text-xs font-semibold text-ink-600">
              {member.full_name
                .split(' ')
                .map((part) => part[0])
                .join('')
                .slice(0, 2)
                .toUpperCase()}
            </span>
            <div className="min-w-0 flex-1">
              <p className="font-medium text-ink-900">{member.full_name}</p>
              <p className="truncate text-xs text-ink-500">{member.email}</p>
            </div>
            <Badge tone={member.role === 'clinic_admin' ? 'brand' : 'neutral'}>{roleLabel(member.role)}</Badge>
            <StatusBadge status={member.status} />
            {canManage && (
              <button
                type="button"
                className="btn-secondary btn-sm"
                disabled={statusMutation.isPending}
                onClick={() => statusMutation.mutate({ id: member.id, status: member.status === 'active' ? 'inactive' : 'active' })}
              >
                {member.status === 'active' ? 'Deactivate' : 'Reactivate'}
              </button>
            )}
          </div>
        ))}
      </div>
      <AddStaffModal
        base={base}
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onSaved={() => {
          setAddOpen(false)
          queryClient.invalidateQueries({ queryKey: ['memberships', base] })
          queryClient.invalidateQueries({ queryKey: ['doctors', base] })
        }}
      />
    </SectionCard>
  )
}

function AddStaffModal({ base, open, onClose, onSaved }: { base: string; open: boolean; onClose: () => void; onSaved: () => void }) {
  const { toast } = useToast()
  const servicesQuery = useServices(base)
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    role: 'receptionist',
    password: '',
    specialty: '',
    qualifications: '',
    service_ids: [] as string[],
  })
  const [error, setError] = useState<string | null>(null)

  const mutation = useMutation({
    mutationFn: () =>
      api.post(`${base}/staff`, {
        full_name: form.full_name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim() || null,
        role: form.role,
        password: form.password,
        specialty: form.role === 'doctor' ? form.specialty.trim() : null,
        qualifications: form.role === 'doctor' ? form.qualifications.trim() || null : null,
        service_ids: form.role === 'doctor' ? form.service_ids : [],
      }),
    onSuccess: () => {
      toast({ title: 'Team member added', description: 'They can sign in with the email and password you set.', tone: 'success' })
      setForm({ full_name: '', email: '', phone: '', role: 'receptionist', password: '', specialty: '', qualifications: '', service_ids: [] })
      onSaved()
    },
    onError: (err) => setError(errorMessage(err)),
  })

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    setError(null)
    if (form.password.length < 8) return setError('Password must be at least 8 characters.')
    if (form.role === 'doctor' && form.specialty.trim().length < 2) return setError('Add the doctor’s specialty.')
    mutation.mutate()
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Add team member"
      description="Creates a sign-in account and adds them to this clinic."
      footer={
        <>
          <button type="button" className="btn-secondary" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" form="staff-form" className="btn-primary" disabled={mutation.isPending}>
            {mutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
            Add member
          </button>
        </>
      }
    >
      <form id="staff-form" onSubmit={submit} className="space-y-3">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Full name">
            <input className="input" value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })} />
          </Field>
          <Field label="Role">
            <select className="select" value={form.role} onChange={(event) => setForm({ ...form, role: event.target.value })}>
              <option value="receptionist">Receptionist</option>
              <option value="doctor">Doctor</option>
              <option value="clinic_admin">Clinic administrator</option>
            </select>
          </Field>
          <Field label="Email">
            <input type="email" className="input" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} />
          </Field>
          <Field label="Phone">
            <input className="input" value={form.phone} onChange={(event) => setForm({ ...form, phone: event.target.value })} />
          </Field>
        </div>
        <Field label="Temporary password" hint="At least 8 characters. Share it securely with the team member.">
          <input type="password" className="input" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} />
        </Field>
        {form.role === 'doctor' && (
          <>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Specialty">
                <input className="input" placeholder="Dermatology" value={form.specialty} onChange={(event) => setForm({ ...form, specialty: event.target.value })} />
              </Field>
              <Field label="Qualifications">
                <input className="input" placeholder="MBBS, MD" value={form.qualifications} onChange={(event) => setForm({ ...form, qualifications: event.target.value })} />
              </Field>
            </div>
            <Field label="Services">
              <div className="grid grid-cols-2 gap-1.5 rounded-lg border border-ink-200 p-2">
                {servicesQuery.data?.map((service) => (
                  <label key={service.id} className="flex items-center gap-2 text-xs text-ink-700">
                    <input
                      type="checkbox"
                      className="h-3.5 w-3.5 rounded border-ink-300 text-brand-700"
                      checked={form.service_ids.includes(service.id)}
                      onChange={(event) =>
                        setForm({
                          ...form,
                          service_ids: event.target.checked
                            ? [...form.service_ids, service.id]
                            : form.service_ids.filter((id) => id !== service.id),
                        })
                      }
                    />
                    {service.name}
                  </label>
                ))}
              </div>
            </Field>
          </>
        )}
        {error && <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">{error}</p>}
      </form>
    </Modal>
  )
}

function ScheduleTab({ base, canManage }: { base: string; canManage: boolean }) {
  const queryClient = useQueryClient()
  const { toast } = useToast()
  const doctorsQuery = useDoctors(base, true)
  const branchesQuery = useBranches(base)
  const schedulesQuery = useQuery({
    queryKey: ['schedules', base],
    queryFn: () => api.get<Schedule[]>(`${base}/schedules`),
  })
  const [scheduleOpen, setScheduleOpen] = useState(false)
  const [branchOpen, setBranchOpen] = useState(false)

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.delete(`${base}/schedules/${id}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['schedules', base] })
      toast({ title: 'Schedule removed', tone: 'success' })
    },
    onError: (error) => toast({ title: 'Could not remove schedule', description: errorMessage(error), tone: 'error' }),
  })

  const doctorName = (id: string) => doctorsQuery.data?.find((doctor) => doctor.id === id)?.display_name ?? 'Doctor'
  const branchName = (id: string) => branchesQuery.data?.find((branch) => branch.id === id)?.name ?? 'Branch'

  return (
    <div className="space-y-4">
      <SectionCard
        title="Weekly schedules"
        description="Recurring consulting windows used to generate bookable slots."
        action={
          canManage && (
            <button type="button" className="btn-primary btn-sm" onClick={() => setScheduleOpen(true)}>
              <Plus className="h-3.5 w-3.5" /> Add schedule
            </button>
          )
        }
      >
        {schedulesQuery.isLoading && <div className="skeleton h-24 w-full" />}
        {schedulesQuery.error && <ErrorState message="Could not load schedules." onRetry={() => schedulesQuery.refetch()} />}
        {schedulesQuery.data?.length === 0 && (
          <EmptyState icon={<CalendarClock className="h-5 w-5" />} title="No schedules" description="Add a weekly window so patients can book." />
        )}
        <div className="divide-y divide-ink-100">
          {schedulesQuery.data?.map((schedule) => (
            <div key={schedule.id} className="flex flex-wrap items-center gap-3 py-3 first:pt-0 last:pb-0">
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium text-ink-900">{doctorName(schedule.doctor_id)}</p>
                <p className="text-[11px] text-ink-500">
                  {weekdayName(schedule.weekday)} · {schedule.start_time.slice(0, 5)}–{schedule.end_time.slice(0, 5)} · {branchName(schedule.branch_id)}
                </p>
              </div>
              {!schedule.is_active && <Badge tone="red">Inactive</Badge>}
              <span className="text-[11px] text-ink-400">from {schedule.effective_from}</span>
              {canManage && (
                <button
                  type="button"
                  className="btn-ghost btn-sm px-2 text-red-500"
                  title="Remove schedule"
                  onClick={() => {
                    if (window.confirm('Remove this schedule? Existing appointments are not affected.')) {
                      deleteMutation.mutate(schedule.id)
                    }
                  }}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          ))}
        </div>
      </SectionCard>

      <SectionCard
        title="Branches"
        description="Locations where consultations take place."
        action={
          canManage && (
            <button type="button" className="btn-secondary btn-sm" onClick={() => setBranchOpen(true)}>
              <Plus className="h-3.5 w-3.5" /> Add branch
            </button>
          )
        }
      >
        {branchesQuery.isLoading && <div className="skeleton h-20 w-full" />}
        <div className="grid gap-2 sm:grid-cols-2">
          {branchesQuery.data?.map((branch) => (
            <div key={branch.id} className="rounded-lg border border-ink-200 p-3">
              <p className="text-sm font-medium text-ink-900">{branch.name}</p>
              <p className="text-[11px] text-ink-500">{branch.address ?? 'No address'}</p>
              {branch.phone && <p className="mt-1 text-[11px] text-ink-400">{branch.phone}</p>}
            </div>
          ))}
        </div>
      </SectionCard>

      <AddScheduleModal
        base={base}
        open={scheduleOpen}
        onClose={() => setScheduleOpen(false)}
        doctors={doctorsQuery.data ?? []}
        branches={branchesQuery.data ?? []}
        onSaved={() => {
          setScheduleOpen(false)
          queryClient.invalidateQueries({ queryKey: ['schedules', base] })
        }}
      />
      <AddBranchModal
        base={base}
        open={branchOpen}
        onClose={() => setBranchOpen(false)}
        onSaved={() => {
          setBranchOpen(false)
          queryClient.invalidateQueries({ queryKey: ['branches', base] })
        }}
      />
    </div>
  )
}

function AddScheduleModal({
  base,
  open,
  onClose,
  doctors,
  branches,
  onSaved,
}: {
  base: string
  open: boolean
  onClose: () => void
  doctors: Doctor[]
  branches: Branch[]
  onSaved: () => void
}) {
  const { toast } = useToast()
  const [form, setForm] = useState({
    doctor_id: '',
    branch_id: '',
    weekday: '1',
    start_time: '09:00',
    end_time: '17:00',
    effective_from: new Date().toISOString().slice(0, 10),
  })

  const mutation = useMutation({
    mutationFn: () => api.post(`${base}/schedules`, { ...form, doctor_id: form.doctor_id, branch_id: form.branch_id, weekday: Number(form.weekday) }),
    onSuccess: () => {
      toast({ title: 'Schedule added', tone: 'success' })
      onSaved()
    },
    onError: (error) => toast({ title: 'Could not add schedule', description: errorMessage(error), tone: 'error' }),
  })

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Add schedule"
      description="A recurring weekly consulting window."
      footer={
        <>
          <button type="button" className="btn-secondary" onClick={onClose}>
            Cancel
          </button>
          <button
            type="button"
            className="btn-primary"
            disabled={mutation.isPending || !form.doctor_id || !form.branch_id}
            onClick={() => mutation.mutate()}
          >
            {mutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
            Add schedule
          </button>
        </>
      }
    >
      <div className="space-y-3">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Doctor">
            <select className="select" value={form.doctor_id} onChange={(event) => setForm({ ...form, doctor_id: event.target.value })}>
              <option value="">Select doctor</option>
              {doctors.map((doctor) => (
                <option key={doctor.id} value={doctor.id}>
                  {doctor.display_name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Branch">
            <select className="select" value={form.branch_id} onChange={(event) => setForm({ ...form, branch_id: event.target.value })}>
              <option value="">Select branch</option>
              {branches.map((branch) => (
                <option key={branch.id} value={branch.id}>
                  {branch.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Weekday">
            <select className="select" value={form.weekday} onChange={(event) => setForm({ ...form, weekday: event.target.value })}>
              {[1, 2, 3, 4, 5, 6, 0].map((day) => (
                <option key={day} value={day}>
                  {weekdayName(day)}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Effective from">
            <input type="date" className="input" value={form.effective_from} onChange={(event) => setForm({ ...form, effective_from: event.target.value })} />
          </Field>
          <Field label="Start time">
            <input type="time" className="input" value={form.start_time} onChange={(event) => setForm({ ...form, start_time: event.target.value })} />
          </Field>
          <Field label="End time">
            <input type="time" className="input" value={form.end_time} onChange={(event) => setForm({ ...form, end_time: event.target.value })} />
          </Field>
        </div>
        <p className="flex items-center gap-1.5 text-[11px] text-ink-400">
          <Stethoscope className="h-3 w-3" /> Slots are generated from the clinic booking rules.
        </p>
      </div>
    </Modal>
  )
}

function AddBranchModal({ base, open, onClose, onSaved }: { base: string; open: boolean; onClose: () => void; onSaved: () => void }) {
  const { toast } = useToast()
  const [form, setForm] = useState({ name: '', address: '', phone: '' })

  const mutation = useMutation({
    mutationFn: () =>
      api.post<Branch>(`${base}/branches`, {
        name: form.name.trim(),
        address: form.address.trim() || null,
        phone: form.phone.trim() || null,
      }),
    onSuccess: () => {
      toast({ title: 'Branch added', tone: 'success' })
      setForm({ name: '', address: '', phone: '' })
      onSaved()
    },
    onError: (error) => toast({ title: 'Could not add branch', description: errorMessage(error), tone: 'error' }),
  })

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Add branch"
      footer={
        <>
          <button type="button" className="btn-secondary" onClick={onClose}>
            Cancel
          </button>
          <button type="button" className="btn-primary" disabled={mutation.isPending || form.name.trim().length < 2} onClick={() => mutation.mutate()}>
            {mutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
            Add branch
          </button>
        </>
      }
    >
      <div className="space-y-3">
        <Field label="Branch name">
          <input className="input" placeholder="Main clinic" value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} />
        </Field>
        <Field label="Address">
          <input className="input" value={form.address} onChange={(event) => setForm({ ...form, address: event.target.value })} />
        </Field>
        <Field label="Phone">
          <input className="input" value={form.phone} onChange={(event) => setForm({ ...form, phone: event.target.value })} />
        </Field>
      </div>
    </Modal>
  )
}
