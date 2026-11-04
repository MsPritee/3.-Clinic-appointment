import clsx from 'clsx'

const DATE_LOCALE = 'en-US'

export function money(minor: number, currency: string, options?: { compact?: boolean }) {
  const amount = minor / 100
  try {
    return new Intl.NumberFormat(DATE_LOCALE, {
      style: 'currency',
      currency,
      maximumFractionDigits: amount % 1 === 0 ? 0 : 2,
      notation: options?.compact ? 'compact' : 'standard',
    }).format(amount)
  } catch {
    return `${currency} ${amount.toFixed(2)}`
  }
}

export function formatDate(value: string | Date, timeZone?: string, opts?: Intl.DateTimeFormatOptions) {
  const date = typeof value === 'string' ? new Date(value) : value
  return new Intl.DateTimeFormat(DATE_LOCALE, {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    ...(timeZone ? { timeZone } : {}),
    ...opts,
  }).format(date)
}

export function formatLongDate(value: string | Date, timeZone?: string) {
  return formatDate(value, timeZone, { weekday: 'long', year: 'numeric' })
}

export function formatTime(value: string | Date, timeZone?: string) {
  const date = typeof value === 'string' ? new Date(value) : value
  return new Intl.DateTimeFormat(DATE_LOCALE, {
    hour: 'numeric',
    minute: '2-digit',
    ...(timeZone ? { timeZone } : {}),
  }).format(date)
}

export function formatDateTime(value: string | Date, timeZone?: string) {
  return `${formatDate(value, timeZone)} · ${formatTime(value, timeZone)}`
}

export function isoDateInZone(date: Date, timeZone: string) {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(date)
}

export function todayInZone(timeZone: string) {
  return isoDateInZone(new Date(), timeZone)
}

export function addDaysIso(isoDate: string, days: number) {
  const [year, month, day] = isoDate.split('-').map(Number)
  const date = new Date(Date.UTC(year, month - 1, day + days, 12))
  return date.toISOString().slice(0, 10)
}

export function weekdayName(index: number) {
  return ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'][index] ?? ''
}

export function initials(name: string) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join('')
}

export const statusLabel: Record<string, string> = {
  confirmed: 'Confirmed',
  checked_in: 'Checked in',
  in_progress: 'In progress',
  completed: 'Completed',
  cancelled: 'Cancelled',
  no_show: 'No show',
  waiting: 'Waiting',
  called: 'Called',
  done: 'Done',
  skipped: 'Skipped',
  unpaid: 'Unpaid',
  partial: 'Partially paid',
  paid: 'Paid',
  partially_refunded: 'Refunded',
  void: 'Void',
  active: 'Active',
  suspended: 'Suspended',
  inactive: 'Inactive',
  succeeded: 'Succeeded',
}

export function statusClass(status: string) {
  return clsx('inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-semibold', {
    'bg-emerald-50 text-emerald-700': ['completed', 'paid', 'done', 'active'].includes(status),
    'bg-sky-50 text-sky-700': ['confirmed', 'waiting'].includes(status),
    'bg-indigo-50 text-indigo-700': ['checked_in', 'called'].includes(status),
    'bg-amber-50 text-amber-800': ['in_progress', 'partial', 'partially_refunded'].includes(status),
    'bg-red-50 text-red-700': ['cancelled', 'no_show', 'void', 'suspended', 'inactive', 'skipped'].includes(
      status,
    ),
    'bg-ink-100 text-ink-600': ['unpaid'].includes(status),
  })
}

export function dotClass(status: string) {
  return clsx('h-1.5 w-1.5 rounded-full', {
    'bg-emerald-500': ['completed', 'paid', 'done', 'active'].includes(status),
    'bg-sky-500': ['confirmed', 'waiting'].includes(status),
    'bg-indigo-500': ['checked_in', 'called'].includes(status),
    'bg-amber-500': ['in_progress', 'partial', 'partially_refunded'].includes(status),
    'bg-red-500': ['cancelled', 'no_show', 'void', 'suspended', 'inactive', 'skipped'].includes(status),
    'bg-ink-400': ['unpaid'].includes(status),
  })
}

export function appointmentSourceLabel(source: string) {
  return { online: 'Online', reception: 'Reception', walk_in: 'Walk-in' }[source] ?? source
}

export function roleLabel(role: string) {
  return (
    {
      clinic_admin: 'Clinic admin',
      receptionist: 'Receptionist',
      doctor: 'Doctor',
      patient: 'Patient',
    }[role] ?? role
  )
}

export function cn(...values: Parameters<typeof clsx>) {
  return clsx(...values)
}
