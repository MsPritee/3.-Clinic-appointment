import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Building2, Eye, Loader2, Lock, Search, ShieldCheck, ShieldOff, Users, CalendarDays } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Badge, EmptyState, ErrorState, Modal, PageLoader, StatusBadge } from '@/components/ui'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/error'
import { formatDate, money } from '@/lib/format'
import { useToast } from '@/lib/toast'
import type { PlatformClinic, PlatformStats } from '@/lib/types'

export default function PlatformConsole() {
  const queryClient = useQueryClient()
  const { toast } = useToast()
  const [search, setSearch] = useState('')
  const [target, setTarget] = useState<{ clinic: PlatformClinic; action: 'suspend' | 'activate' } | null>(null)
  const [reason, setReason] = useState('')

  const statsQuery = useQuery({
    queryKey: ['platform-stats'],
    queryFn: () => api.get<PlatformStats>('/platform/stats'),
  })
  const clinicsQuery = useQuery({
    queryKey: ['platform-clinics'],
    queryFn: () => api.get<PlatformClinic[]>('/platform/clinics'),
  })

  const clinics = useMemo(() => {
    const term = search.trim().toLowerCase()
    const list = clinicsQuery.data ?? []
    if (!term) return list
    return list.filter((clinic) => `${clinic.name} ${clinic.slug}`.toLowerCase().includes(term))
  }, [clinicsQuery.data, search])

  const mutation = useMutation({
    mutationFn: ({ clinic, action }: { clinic: PlatformClinic; action: 'suspend' | 'activate' }) =>
      api.patch<PlatformClinic>(`/platform/clinics/${clinic.id}/status`, {
        status: action === 'suspend' ? 'suspended' : 'active',
        reason: reason.trim() || null,
      }),
    onSuccess: (updated) => {
      toast({
        title: updated.status === 'suspended' ? 'Clinic suspended' : 'Clinic reactivated',
        description: `${updated.name} is now ${updated.status}.`,
        tone: updated.status === 'suspended' ? 'info' : 'success',
      })
      setTarget(null)
      setReason('')
      queryClient.invalidateQueries({ queryKey: ['platform-clinics'] })
      queryClient.invalidateQueries({ queryKey: ['platform-stats'] })
      queryClient.invalidateQueries({ queryKey: ['public-clinics'] })
    },
    onError: (error) => toast({ title: 'Could not update clinic', description: errorMessage(error), tone: 'error' }),
  })

  if (statsQuery.isLoading || clinicsQuery.isLoading) return <PageLoader label="Loading platform console" />
  if (statsQuery.error || clinicsQuery.error) {
    return (
      <ErrorState
        message="Could not load platform data."
        onRetry={() => {
          statsQuery.refetch()
          clinicsQuery.refetch()
        }}
      />
    )
  }

  const stats = statsQuery.data

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-brand-700">
            <Lock className="h-3 w-3" /> Platform administration
          </p>
          <h1 className="mt-1 font-display text-2xl font-semibold tracking-tight text-ink-950">Operations console</h1>
          <p className="mt-1 max-w-2xl text-sm text-ink-500">
            Aggregate health and access control across clinics. Clinical records, patient details and payments are not
            exposed here.
          </p>
        </div>
        <Badge tone="amber" className="self-start px-2.5 py-1">
          <ShieldCheck className="mr-1 h-3 w-3" /> Restricted access
        </Badge>
      </div>

      {stats && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard icon={Building2} label="Clinics" value={stats.clinics_total} hint={`${stats.clinics_active} active · ${stats.clinics_suspended} suspended`} />
          <StatCard icon={Users} label="Patients" value={stats.patients_total} hint={`${stats.doctors_total} doctors across clinics`} />
          <StatCard icon={CalendarDays} label="Appointments (30d)" value={stats.appointments_30d} hint="Created in the last 30 days" />
          <StatCard
            icon={ShieldCheck}
            label="Collections (30d)"
            value={money(stats.collections_30d_minor, 'INR')}
            hint={stats.currency_note}
          />
        </div>
      )}

      <div className="card">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-ink-100 p-4">
          <div>
            <h2 className="font-display font-semibold text-ink-950">Clinics</h2>
            <p className="text-xs text-ink-500">{clinics.length} shown</p>
          </div>
          <div className="relative w-full max-w-xs">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-ink-400" />
            <input className="input pl-8" placeholder="Search clinics" value={search} onChange={(event) => setSearch(event.target.value)} />
          </div>
        </div>

        {clinics.length === 0 ? (
          <EmptyState title="No clinics match" description="Try a different search." />
        ) : (
          <div className="table-wrap border-0">
            <table className="min-w-full">
              <thead className="bg-ink-50/60">
                <tr>
                  <th className="th">Clinic</th>
                  <th className="th">Status</th>
                  <th className="th">Doctors</th>
                  <th className="th">Patients</th>
                  <th className="th">Appointments 30d</th>
                  <th className="th">Last activity</th>
                  <th className="th">Created</th>
                  <th className="th" />
                </tr>
              </thead>
              <tbody>
                {clinics.map((clinic) => (
                  <tr key={clinic.id} className="transition hover:bg-brand-50/30">
                    <td className="td">
                      <p className="font-medium text-ink-900">{clinic.name}</p>
                      <p className="font-mono text-[11px] text-ink-400">/{clinic.slug}</p>
                    </td>
                    <td className="td">
                      <StatusBadge status={clinic.status} />
                    </td>
                    <td className="td">{clinic.doctors_count}</td>
                    <td className="td">{clinic.patients_count}</td>
                    <td className="td">{clinic.appointments_30d}</td>
                    <td className="td text-xs text-ink-500">
                      {clinic.last_appointment_at ? formatDate(clinic.last_appointment_at, clinic.timezone) : 'No appointments'}
                    </td>
                    <td className="td text-xs text-ink-400">{formatDate(clinic.created_at, clinic.timezone)}</td>
                    <td className="td text-right">
                      <div className="flex items-center justify-end gap-1.5">
                        <a
                          href={`/clinic/${clinic.slug}`}
                          target="_blank"
                          rel="noreferrer"
                          className="btn-ghost btn-sm px-2"
                          title="View public page"
                        >
                          <Eye className="h-3.5 w-3.5" />
                        </a>
                        <button
                          type="button"
                          className={clinic.status === 'suspended' ? 'btn-secondary btn-sm' : 'btn-secondary btn-sm text-red-600'}
                          onClick={() => setTarget({ clinic, action: clinic.status === 'suspended' ? 'activate' : 'suspend' })}
                        >
                          {clinic.status === 'suspended' ? (
                            <>
                              <ShieldCheck className="h-3.5 w-3.5" /> Reactivate
                            </>
                          ) : (
                            <>
                              <ShieldOff className="h-3.5 w-3.5" /> Suspend
                            </>
                          )}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal
        open={Boolean(target)}
        onClose={() => {
          setTarget(null)
          setReason('')
        }}
        title={target?.action === 'suspend' ? 'Suspend clinic' : 'Reactivate clinic'}
        description={
          target
            ? target.action === 'suspend'
              ? `${target.clinic.name} will lose access to ClinicFlow. The public booking page will stop accepting appointments.`
              : `${target.clinic.name} will regain access for all active clinic members.`
            : undefined
        }
        footer={
          <>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => {
                setTarget(null)
                setReason('')
              }}
            >
              Cancel
            </button>
            <button
              type="button"
              className={target?.action === 'suspend' ? 'btn-danger' : 'btn-primary'}
              disabled={mutation.isPending}
              onClick={() => target && mutation.mutate(target)}
            >
              {mutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
              {target?.action === 'suspend' ? 'Suspend clinic' : 'Reactivate clinic'}
            </button>
          </>
        }
      >
        <label className="label" htmlFor="platform-reason">
          Note to clinic administrators <span className="normal-case text-ink-400">(optional)</span>
        </label>
        <textarea
          id="platform-reason"
          className="input min-h-[80px]"
          placeholder={target?.action === 'suspend' ? 'Reason for suspension…' : 'Optional note…'}
          value={reason}
          onChange={(event) => setReason(event.target.value)}
        />
        <p className="mt-2 rounded-lg bg-ink-50 px-3 py-2 text-[11px] leading-5 text-ink-500">
          Clinic administrators receive an in-app notification. This action is recorded in the platform audit trail.
        </p>
      </Modal>
    </div>
  )
}

function StatCard({
  icon: Icon,
  label,
  value,
  hint,
}: {
  icon: typeof Building2
  label: string
  value: string | number
  hint?: string
}) {
  return (
    <div className="card-pad">
      <div className="flex items-center justify-between">
        <p className="text-xs font-medium text-ink-500">{label}</p>
        <Icon className="h-4 w-4 text-brand-500" />
      </div>
      <p className="mt-1 font-display text-2xl font-semibold text-ink-950">{value}</p>
      {hint && <p className="mt-0.5 text-[11px] text-ink-400">{hint}</p>}
    </div>
  )
}
