import { useQuery } from '@tanstack/react-query'
import clsx from 'clsx'
import { Activity, CalendarCheck2, IndianRupee, Stethoscope } from 'lucide-react'
import { useState } from 'react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { ErrorState, PageLoader } from '@/components/ui'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth-context'
import { addDaysIso, formatDate, money, todayInZone } from '@/lib/format'
import type { AppointmentsReport, RevenueReport, UtilizationReport } from '@/lib/types'

type Tab = 'appointments' | 'revenue' | 'utilization'

const tabs: { key: Tab; label: string; icon: typeof Activity }[] = [
  { key: 'appointments', label: 'Appointments', icon: CalendarCheck2 },
  { key: 'revenue', label: 'Revenue', icon: IndianRupee },
  { key: 'utilization', label: 'Doctor utilization', icon: Stethoscope },
]

const COLORS = ['#0f766e', '#14b8a6', '#f59e0b', '#ef4444']

export default function ReportsPage() {
  const { activeClinic } = useAuth()
  const base = `/clinics/${activeClinic?.clinic_id}`
  const timezone = activeClinic?.timezone ?? 'UTC'
  const today = todayInZone(timezone)
  const [tab, setTab] = useState<Tab>('appointments')
  const [range, setRange] = useState(30)
  const fromDate = addDaysIso(today, -(range - 1))
  const [customFrom, setCustomFrom] = useState(fromDate)
  const [customTo, setCustomTo] = useState(today)
  const [custom, setCustom] = useState(false)

  const from = custom ? customFrom : fromDate
  const to = custom ? customTo : today
  const params = { from_date: from, to_date: to }

  const appointmentsQuery = useQuery({
    queryKey: ['report-appointments', base, from, to],
    queryFn: () => api.get<AppointmentsReport>(`${base}/reports/appointments`, { params }),
    enabled: Boolean(activeClinic) && tab === 'appointments',
  })
  const revenueQuery = useQuery({
    queryKey: ['report-revenue', base, from, to],
    queryFn: () => api.get<RevenueReport>(`${base}/reports/revenue`, { params }),
    enabled: Boolean(activeClinic) && tab === 'revenue',
  })
  const utilizationQuery = useQuery({
    queryKey: ['report-utilization', base, from, to],
    queryFn: () => api.get<UtilizationReport>(`${base}/reports/utilization`, { params }),
    enabled: Boolean(activeClinic) && tab === 'utilization',
  })

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 lg:flex-row lg:items-end">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-brand-700">Analytics</p>
          <h2 className="mt-1 font-display text-2xl font-semibold tracking-tight text-ink-950">Reports</h2>
          <p className="mt-1 text-sm text-ink-500">
            {formatDate(`${from}T12:00:00`)} – {formatDate(`${to}T12:00:00`)} · {timezone}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex rounded-lg border border-ink-200 bg-white p-0.5">
            {[7, 30, 90].map((days) => (
              <button
                key={days}
                type="button"
                className={clsx(
                  'rounded-md px-2.5 py-1 text-xs font-semibold transition',
                  !custom && range === days ? 'bg-brand-700 text-white' : 'text-ink-500 hover:text-ink-800',
                )}
                onClick={() => {
                  setRange(days)
                  setCustom(false)
                }}
              >
                {days}d
              </button>
            ))}
            <button
              type="button"
              className={clsx(
                'rounded-md px-2.5 py-1 text-xs font-semibold transition',
                custom ? 'bg-brand-700 text-white' : 'text-ink-500 hover:text-ink-800',
              )}
              onClick={() => setCustom(true)}
            >
              Custom
            </button>
          </div>
          {custom && (
            <div className="flex items-center gap-1.5">
              <input type="date" className="input w-auto py-1.5 text-xs" value={customFrom} max={customTo} onChange={(event) => setCustomFrom(event.target.value)} />
              <span className="text-xs text-ink-400">to</span>
              <input type="date" className="input w-auto py-1.5 text-xs" value={customTo} min={customFrom} max={today} onChange={(event) => setCustomTo(event.target.value)} />
            </div>
          )}
        </div>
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

      {tab === 'appointments' && (
        <AppointmentsReportView query={appointmentsQuery} currency={activeClinic?.currency ?? 'INR'} />
      )}
      {tab === 'revenue' && <RevenueReportView query={revenueQuery} />}
      {tab === 'utilization' && <UtilizationReportView query={utilizationQuery} />}
    </div>
  )
}

function AppointmentsReportView({
  query,
  currency,
}: {
  query: ReturnType<typeof useQuery<AppointmentsReport>>
  currency: string
}) {
  if (query.isLoading) return <PageLoader label="Building report" />
  if (query.error || !query.data) return <ErrorState message="Could not load this report." onRetry={() => query.refetch()} />
  const data = query.data
  const chartData = data.rows.map((row) => ({ ...row, label: formatDate(`${row.date}T12:00:00`, undefined, { weekday: undefined }) }))
  const noShowRate = data.total ? Math.round((data.no_show / data.total) * 100) : 0
  const completionRate = data.total ? Math.round((data.completed / data.total) * 100) : 0

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-4">
        <Stat label="Appointments" value={data.total} hint="In selected period" />
        <Stat label="Completed" value={data.completed} hint={`${completionRate}% completion`} tone="emerald" />
        <Stat label="Cancelled" value={data.cancelled} hint="Patient or clinic" tone="red" />
        <Stat label="No-shows" value={data.no_show} hint={`${noShowRate}% of visits`} tone="amber" />
      </div>
      <div className="card-pad">
        <h3 className="font-display font-semibold text-ink-950">Daily appointment mix</h3>
        <p className="mb-4 text-xs text-ink-500">Completed, cancelled and no-show appointments ({currency})</p>
        <div className="h-72 w-full">
          <ResponsiveContainer>
            <BarChart data={chartData} margin={{ top: 4, right: 8, bottom: 0, left: -18 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e6eaf0" />
              <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#7b8798' }} tickLine={false} axisLine={false} interval="preserveStartEnd" />
              <YAxis tick={{ fontSize: 11, fill: '#7b8798' }} tickLine={false} axisLine={false} allowDecimals={false} />
              <Tooltip contentStyle={{ borderRadius: 10, border: '1px solid #e6eaf0', fontSize: 12 }} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar dataKey="completed" name="Completed" stackId="a" fill="#0f766e" radius={[0, 0, 0, 0]} />
              <Bar dataKey="confirmed" name="Confirmed" stackId="a" fill="#93c5fd" />
              <Bar dataKey="cancelled" name="Cancelled" stackId="a" fill="#ef4444" />
              <Bar dataKey="no_show" name="No-show" stackId="a" fill="#f59e0b" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
      <ReportTable
        headers={['Date', 'Total', 'Completed', 'Cancelled', 'No-show']}
        rows={data.rows.map((row) => [
          formatDate(`${row.date}T12:00:00`),
          row.total,
          row.completed,
          row.cancelled,
          row.no_show,
        ])}
      />
    </div>
  )
}

function RevenueReportView({ query }: { query: ReturnType<typeof useQuery<RevenueReport>> }) {
  if (query.isLoading) return <PageLoader label="Building report" />
  if (query.error || !query.data) return <ErrorState message="Could not load this report." onRetry={() => query.refetch()} />
  const data = query.data
  const chartData = data.rows.map((row) => ({
    label: formatDate(`${row.date}T12:00:00`, undefined, { weekday: undefined }),
    collected: row.collected_minor / 100,
    refunded: row.refunded_minor / 100,
    net: row.net_minor / 100,
  }))
  const average = data.rows.length ? Math.round(data.net_minor / data.rows.length) : 0

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-3">
        <Stat label="Collected" value={money(data.collected_minor, data.currency)} hint="Gross payments" tone="emerald" />
        <Stat label="Refunded" value={money(data.refunded_minor, data.currency)} hint="Issued refunds" tone="red" />
        <Stat label="Net revenue" value={money(data.net_minor, data.currency)} hint={`Avg ${money(average, data.currency)} / day`} />
      </div>
      <div className="card-pad">
        <h3 className="font-display font-semibold text-ink-950">Revenue trend</h3>
        <p className="mb-4 text-xs text-ink-500">Recorded desk payments in {data.currency}</p>
        <div className="h-72 w-full">
          <ResponsiveContainer>
            <AreaChart data={chartData} margin={{ top: 4, right: 8, bottom: 0, left: -12 }}>
              <defs>
                <linearGradient id="netFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#0f766e" stopOpacity={0.25} />
                  <stop offset="95%" stopColor="#0f766e" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e6eaf0" />
              <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#7b8798' }} tickLine={false} axisLine={false} interval="preserveStartEnd" />
              <YAxis tick={{ fontSize: 11, fill: '#7b8798' }} tickLine={false} axisLine={false} />
              <Tooltip
                formatter={(value) => money(Math.round(Number(value) * 100), data.currency)}
                contentStyle={{ borderRadius: 10, border: '1px solid #e6eaf0', fontSize: 12 }}
              />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Area type="monotone" dataKey="net" name="Net" stroke="#0f766e" strokeWidth={2} fill="url(#netFill)" />
              <Area type="monotone" dataKey="collected" name="Collected" stroke="#14b8a6" strokeWidth={1.5} fillOpacity={0} />
              <Area type="monotone" dataKey="refunded" name="Refunded" stroke="#ef4444" strokeWidth={1.5} fillOpacity={0} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>
      <ReportTable
        headers={['Date', 'Collected', 'Refunded', 'Net']}
        rows={data.rows.map((row) => [
          formatDate(`${row.date}T12:00:00`),
          money(row.collected_minor, data.currency),
          money(row.refunded_minor, data.currency),
          money(row.net_minor, data.currency),
        ])}
      />
    </div>
  )
}

function UtilizationReportView({ query }: { query: ReturnType<typeof useQuery<UtilizationReport>> }) {
  if (query.isLoading) return <PageLoader label="Building report" />
  if (query.error || !query.data) return <ErrorState message="Could not load this report." onRetry={() => query.refetch()} />
  const data = query.data
  const chartData = data.rows.map((row) => ({
    name: row.doctor_name,
    utilization: Math.round(row.utilization_pct),
    visits: row.completed_visits,
  }))

  return (
    <div className="space-y-4">
      <div className="card-pad">
        <h3 className="font-display font-semibold text-ink-950">Booked vs scheduled time</h3>
        <p className="mb-4 text-xs text-ink-500">
          Share of available doctor time that was booked in {data.currency} · {data.rows.length} doctors
        </p>
        {chartData.length === 0 ? (
          <p className="rounded-lg bg-ink-50 px-3 py-8 text-center text-sm text-ink-400">No schedules or visits in this period.</p>
        ) : (
          <div className="w-full" style={{ height: Math.max(180, chartData.length * 56) }}>
            <ResponsiveContainer>
              <BarChart data={chartData} layout="vertical" margin={{ top: 0, right: 24, bottom: 0, left: 8 }}>
                <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#e6eaf0" />
                <XAxis type="number" domain={[0, 100]} unit="%" tick={{ fontSize: 11, fill: '#7b8798' }} tickLine={false} axisLine={false} />
                <YAxis type="category" dataKey="name" width={120} tick={{ fontSize: 11, fill: '#556170' }} tickLine={false} axisLine={false} />
                <Tooltip
                  formatter={(value) => [`${value}%`, 'Utilization']}
                  contentStyle={{ borderRadius: 10, border: '1px solid #e6eaf0', fontSize: 12 }}
                />
                <Bar dataKey="utilization" radius={[0, 5, 5, 0]} barSize={22}>
                  {chartData.map((entry) => (
                    <Cell key={entry.name} fill={entry.utilization >= 75 ? COLORS[0] : entry.utilization >= 40 ? COLORS[1] : COLORS[2]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>
      <ReportTable
        headers={['Doctor', 'Specialty', 'Scheduled hrs', 'Booked hrs', 'Completed visits', 'Utilization']}
        rows={data.rows.map((row) => [
          row.doctor_name,
          row.specialty,
          (row.scheduled_minutes / 60).toFixed(1),
          (row.booked_minutes / 60).toFixed(1),
          row.completed_visits,
          `${Math.round(row.utilization_pct)}%`,
        ])}
      />
    </div>
  )
}

function Stat({
  label,
  value,
  hint,
  tone = 'default',
}: {
  label: string
  value: string | number
  hint?: string
  tone?: 'default' | 'emerald' | 'red' | 'amber'
}) {
  return (
    <div className="card-pad">
      <p className="text-xs font-medium text-ink-500">{label}</p>
      <p
        className={clsx('mt-1 font-display text-xl font-semibold', {
          'text-ink-950': tone === 'default',
          'text-emerald-700': tone === 'emerald',
          'text-red-600': tone === 'red',
          'text-amber-700': tone === 'amber',
        })}
      >
        {value}
      </p>
      {hint && <p className="mt-0.5 text-[11px] text-ink-400">{hint}</p>}
    </div>
  )
}

function ReportTable({ headers, rows }: { headers: string[]; rows: (string | number)[][] }) {
  return (
    <div className="table-wrap">
      <table className="min-w-full">
        <thead className="bg-ink-50/60">
          <tr>
            {headers.map((header) => (
              <th key={header} className="th">
                {header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index} className="hover:bg-ink-50/50">
              {row.map((cell, cellIndex) => (
                <td key={cellIndex} className={clsx('td', cellIndex === 0 && 'font-medium text-ink-900')}>
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
