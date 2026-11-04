import { useQuery } from '@tanstack/react-query'
import { CalendarDays, Clock } from 'lucide-react'
import { useMemo, useState } from 'react'
import { api } from '@/lib/api'
import { addDaysIso, formatDate, formatLongDate, formatTime, isoDateInZone, todayInZone } from '@/lib/format'
import type { Availability, Slot } from '@/lib/types'
import { Spinner } from '@/components/ui'

export function SlotPicker({
  base,
  doctorId,
  serviceId,
  timezone,
  value,
  onSelect,
  publicApi = false,
  slug,
}: {
  base: string
  doctorId: string | null
  serviceId: string | null
  timezone: string
  value: Slot | null
  onSelect: (slot: Slot) => void
  publicApi?: boolean
  slug?: string
}) {
  const today = todayInZone(timezone)
  const [day, setDay] = useState(today)
  const days = useMemo(() => Array.from({ length: 14 }, (_, index) => addDaysIso(today, index)), [today])

  const path = publicApi ? `/public/clinics/${slug}/availability` : `${base}/availability`

  const { data, isLoading, error, isFetching } = useQuery({
    queryKey: ['availability', path, doctorId, serviceId, today],
    queryFn: () =>
      api.get<Availability>(path, {
        params: {
          doctor_id: doctorId,
          service_id: serviceId,
          from_date: today,
          to_date: addDaysIso(today, 13),
        },
      }),
    enabled: Boolean(doctorId && serviceId),
  })

  const grouped = useMemo(() => {
    const map = new Map<string, Slot[]>()
    data?.slots.forEach((slot) => {
      const key = isoDateInZone(new Date(slot.start_at), timezone)
      map.set(key, [...(map.get(key) ?? []), slot])
    })
    return map
  }, [data, timezone])

  if (!doctorId || !serviceId) {
    return (
      <div className="rounded-lg border border-dashed border-ink-200 px-3 py-5 text-center text-xs text-ink-400">
        Select a doctor and service to see available times.
      </div>
    )
  }

  return (
    <div>
      <div className="flex items-center justify-between">
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink-600">
          <CalendarDays className="h-3.5 w-3.5" /> Pick a day
        </span>
        {isFetching && <Spinner className="h-3.5 w-3.5" />}
      </div>
      <div className="mt-2 flex gap-1.5 overflow-x-auto pb-1.5">
        {days.map((date) => {
          const count = grouped.get(date)?.length ?? 0
          const selected = day === date
          return (
            <button
              key={date}
              type="button"
              onClick={() => setDay(date)}
              className={`min-w-[58px] rounded-lg border px-1.5 py-2 text-center transition ${
                selected ? 'border-brand-600 bg-brand-700 text-white' : 'border-ink-200 bg-white text-ink-600 hover:border-brand-300'
              }`}
            >
              <span className="block text-[9px] font-semibold uppercase tracking-wide opacity-70">
                {formatDate(`${date}T12:00:00`, undefined, { weekday: 'short' })}
              </span>
              <span className="mt-0.5 block text-sm font-semibold">{Number(date.slice(8, 10))}</span>
              <span className={`mt-0.5 block text-[8px] ${selected ? 'text-brand-100' : 'text-ink-400'}`}>
                {count ? `${count}` : '—'}
              </span>
            </button>
          )
        })}
      </div>

      <div className="mt-2 rounded-lg border border-ink-200 bg-white p-3">
        <p className="text-xs font-semibold text-ink-700">{formatLongDate(`${day}T12:00:00`)}</p>
        {isLoading && <p className="mt-2 text-xs text-ink-400">Loading slots…</p>}
        {error && <p className="mt-2 text-xs text-red-600">Could not load availability.</p>}
        {!isLoading && !error && (grouped.get(day)?.length ?? 0) === 0 && (
          <p className="mt-2 rounded bg-ink-50 px-2 py-2 text-xs text-ink-500">No open slots this day.</p>
        )}
        {(grouped.get(day)?.length ?? 0) > 0 && (
          <div className="mt-2 grid grid-cols-3 gap-1.5 sm:grid-cols-4">
            {grouped.get(day)?.map((slot) => {
              const selected = value?.start_at === slot.start_at
              return (
                <button
                  key={slot.start_at}
                  type="button"
                  className={`inline-flex items-center justify-center gap-1 rounded-md border px-1.5 py-1.5 text-xs font-semibold transition ${
                    selected
                      ? 'border-brand-600 bg-brand-700 text-white'
                      : 'border-ink-200 text-ink-700 hover:border-brand-400 hover:text-brand-800'
                  }`}
                  onClick={() => onSelect(slot)}
                >
                  <Clock className="h-3 w-3" />
                  {formatTime(slot.start_at, timezone)}
                </button>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
