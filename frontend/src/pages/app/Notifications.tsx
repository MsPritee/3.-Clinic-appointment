import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bell, Clock3 } from 'lucide-react'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth-context'
import { errorMessage } from '@/lib/error'
import { formatDateTime } from '@/lib/format'
import { useToast } from '@/lib/toast'
import type { NotificationPage, PatientImpact } from '@/lib/types'
import { Badge, EmptyState, ErrorState, PageLoader, StatusBadge } from '@/components/ui'

const deliveryLabel = (status: string) => {
  if (status === 'failed') return 'Delivery issue'
  return 'In app'
}

export default function NotificationsPage() {
  const { activeClinicId } = useAuth()
  const { toast } = useToast()
  const queryClient = useQueryClient()
  const [page, setPage] = useState(1)
  const clinicId = activeClinicId ?? ''

  const notifications = useQuery({
    queryKey: ['notifications', clinicId, page],
    queryFn: () => api.get<NotificationPage>(`/clinics/${clinicId}/notifications`, { params: { page, page_size: 20 } }),
    enabled: Boolean(clinicId),
    refetchInterval: 60_000,
  })
  const impacts = useQuery({
    queryKey: ['patient-impacts', clinicId],
    queryFn: () => api.get<{ items: PatientImpact[] }>(`/clinics/${clinicId}/availability/patient-impacts`),
    enabled: Boolean(clinicId),
  })

  const markRead = useMutation({
    mutationFn: (id: string) => api.post(`/clinics/${clinicId}/notifications/${id}/read`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notifications'] }),
    onError: (err) => toast({ title: 'Could not update', description: errorMessage(err), tone: 'error' }),
  })

  if (notifications.isLoading) return <PageLoader label="Loading notifications" />
  if (notifications.isError) {
    return <ErrorState message="Could not load notifications." onRetry={notifications.refetch} />
  }
  const data = notifications.data
  if (!data) return <EmptyState title="No notifications" />

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-400">Inbox</p>
          <h1 className="font-display text-2xl font-semibold text-ink-950">Notifications</h1>
        </div>
        {data.unread > 0 && <Badge tone="amber">{data.unread} unread</Badge>}
      </header>

      {(impacts.data?.items.length ?? 0) > 0 && (
        <section>
          <h2 className="mb-2 font-display text-lg font-semibold text-ink-900">Appointment timing updates</h2>
          <div className="grid gap-3 lg:grid-cols-2">
            {impacts.data?.items.map((impact) => (
              <div key={impact.id} className="card p-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-semibold text-ink-900">{impact.doctor_name ?? 'Your doctor'}</p>
                    <p className="text-[11px] text-ink-500">{impact.appointment_reference} · {impact.service_name ?? 'Appointment'}</p>
                  </div>
                  <StatusBadge status={impact.appointment_status} />
                </div>
                <p className="mt-2 text-xs font-medium text-brand-800">{impact.timing_label}</p>
                <div className="mt-2 grid gap-2 text-xs sm:grid-cols-3">
                  <p><span className="text-ink-500">Booked</span><br />{formatDateTime(impact.original_start_at, impact.timezone)}</p>
                  <p><span className="text-ink-500">Estimated</span><br />{impact.estimated_start_at ? formatDateTime(impact.estimated_start_at, impact.timezone) : 'To be confirmed'}</p>
                  <p><span className="text-ink-500">Confirmed new time</span><br />{impact.rescheduled_start_at ? formatDateTime(impact.rescheduled_start_at, impact.timezone) : '—'}</p>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      <section>
        <h2 className="mb-2 font-display text-lg font-semibold text-ink-900">Message history</h2>
        {data.items.length === 0 ? (
          <EmptyState title="Nothing here yet" description="Appointment and availability updates will appear here." icon={<Bell className="h-5 w-5" />} />
        ) : (
          <div className="card divide-y divide-ink-100">
            {data.items.map((item) => (
              <div key={item.id} className={`p-4 ${item.read_at ? '' : 'bg-brand-50/30'}`}>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-semibold text-ink-900">{item.title}</p>
                    <p className="mt-1 text-xs leading-5 text-ink-600">{item.body}</p>
                    <p className="mt-1 flex items-center gap-1 text-[11px] text-ink-400">
                      <Clock3 className="h-3 w-3" /> {formatDateTime(item.created_at)}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone={item.read_at ? 'neutral' : 'brand'}>{item.read_at ? 'Read' : 'Unread'}</Badge>
                    {!item.read_at && (
                      <button className="btn-secondary btn-sm" disabled={markRead.isPending} onClick={() => markRead.mutate(item.id)}>
                        Mark read
                      </button>
                    )}
                  </div>
                </div>
                <p className="mt-1 text-[10px] uppercase tracking-wide text-ink-400">{deliveryLabel(item.delivery_status)} · no SMS/WhatsApp sent</p>
              </div>
            ))}
          </div>
        )}
        {data.total > data.page_size && (
          <div className="mt-3 flex items-center justify-center gap-2">
            <button className="btn-secondary btn-sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</button>
            <span className="text-xs text-ink-500">Page {data.page}</span>
            <button className="btn-secondary btn-sm" disabled={page * data.page_size >= data.total} onClick={() => setPage((p) => p + 1)}>Next</button>
          </div>
        )}
      </section>
    </div>
  )
}
