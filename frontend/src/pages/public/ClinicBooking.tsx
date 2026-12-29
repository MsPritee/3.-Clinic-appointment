import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  ArrowLeft,
  ArrowRight,
  BadgeCheck,
  CalendarDays,
  Check,
  ChevronRight,
  Clock,
  Loader2,
  MapPin,
  Phone,
  Stethoscope,
  UserRound,
} from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { PublicLayout } from '@/components/layout/PublicLayout'
import { resolveStandaloneContext, type StandaloneContext } from '@/lib/standalone'
import { EmptyState, ErrorState, PageLoader, Spinner } from '@/components/ui'
import { ApiError, api } from '@/lib/api'
import { errorMessage } from '@/lib/error'
import {
  addDaysIso,
  formatDate,
  formatLongDate,
  formatTime,
  isoDateInZone,
  money,
  todayInZone,
} from '@/lib/format'
import { useToast } from '@/lib/toast'
import type {
  Availability,
  ClinicPublic,
  PublicBookingConfirmation,
  Slot,
} from '@/lib/types'

type Step = 1 | 2 | 3

type BookingConfirmationData = {
  reference: string
  patientName?: string
  doctorName: string
  startAt: string
  timezone: string
  serviceName: string
  feeMinor: number
  currency: string
}

const CONFIRMATION_STORAGE_PREFIX = 'clinicflow:booking-confirmation:'

function confirmationFromConfirmation(booking: PublicBookingConfirmation): BookingConfirmationData {
  return {
    reference: booking.reference,
    doctorName: booking.doctor_name,
    startAt: booking.start_at,
    timezone: booking.timezone,
    serviceName: booking.service_name,
    feeMinor: booking.fee_minor,
    currency: booking.currency,
  }
}

function readStoredConfirmation(slug: string): BookingConfirmationData | null {
  try {
    const raw = sessionStorage.getItem(`${CONFIRMATION_STORAGE_PREFIX}${slug}`)
    if (!raw) return null
    const value = JSON.parse(raw) as Partial<BookingConfirmationData>
    if (
      typeof value.reference !== 'string' ||
      typeof value.doctorName !== 'string' ||
      typeof value.startAt !== 'string' ||
      typeof value.timezone !== 'string' ||
      typeof value.serviceName !== 'string' ||
      typeof value.feeMinor !== 'number' ||
      typeof value.currency !== 'string'
    ) {
      return null
    }
    // Patient name, phone and email are deliberately never persisted.
    return {
      reference: value.reference,
      doctorName: value.doctorName,
      startAt: value.startAt,
      timezone: value.timezone,
      serviceName: value.serviceName,
      feeMinor: value.feeMinor,
      currency: value.currency,
    }
  } catch {
    return null
  }
}

function writeStoredConfirmation(slug: string, data: BookingConfirmationData): void {
  try {
    const { reference, doctorName, startAt, timezone, serviceName, feeMinor, currency } = data
    sessionStorage.setItem(
      `${CONFIRMATION_STORAGE_PREFIX}${slug}`,
      JSON.stringify({ reference, doctorName, startAt, timezone, serviceName, feeMinor, currency }),
    )
  } catch {
    // Storage may be unavailable or full; the in-memory confirmation still works.
  }
}

function clearStoredConfirmation(slug: string): void {
  try {
    sessionStorage.removeItem(`${CONFIRMATION_STORAGE_PREFIX}${slug}`)
  } catch {
    // Ignore unavailable storage.
  }
}

type BookingErrorFeedback = { message: string; fields: Record<string, string>; refreshSlots: boolean }

function bookingErrorFeedback(error: unknown): BookingErrorFeedback {
  const fields: Record<string, string> = {}
  if (error instanceof ApiError) {
    const items = error.details?.fields
    if (Array.isArray(items)) {
      for (const item of items) {
        const loc = (item as { loc?: unknown } | null)?.loc
        if (!Array.isArray(loc) || loc.length === 0) continue
        const name = String(loc[loc.length - 1] ?? '')
        if (name === 'patient_name' && !fields.patient_name) fields.patient_name = 'Enter your full name.'
        if (name === 'phone' && !fields.phone) fields.phone = 'Enter a valid phone number.'
        if (name === 'email' && !fields.email) fields.email = 'Enter a valid email address.'
        if (name === 'start_at' && !fields.start_at)
          fields.start_at = 'That time is no longer available. Choose another slot.'
      }
    }
    if (error.status === 409) {
      return {
        message: 'That time was just booked or is no longer available. Please choose another slot.',
        fields,
        refreshSlots: true,
      }
    }
    if (error.status === 429) {
      return { message: 'Too many booking attempts. Please wait a moment and try again.', fields, refreshSlots: false }
    }
    if (error.status === 400 || error.status === 422) {
      return {
        message: Object.keys(fields).length
          ? 'Please check the highlighted details and try again.'
          : 'Please check your details and try again.',
        fields,
        refreshSlots: false,
      }
    }
  }
  return {
    message: 'We could not complete your booking. Please try again.',
    fields,
    refreshSlots: false,
  }
}

function normaliseIndianMobile(value: string): string {
  let compact = value.trim().replace(/[\s-]/g, '')
  if (compact.startsWith('+91')) compact = compact.slice(3)
  else if (compact.length === 12 && compact.startsWith('91')) compact = compact.slice(2)
  return compact
}

function isValidIndianMobile(value: string): boolean {
  return /^[6-9]\d{9}$/.test(normaliseIndianMobile(value))
}

export default function ClinicBookingPage() {
  const { slug = '' } = useParams()
  const [searchParams] = useSearchParams()
  const standalone = useMemo<StandaloneContext>(
    () => resolveStandaloneContext(searchParams.toString()),
    [searchParams]
  )
  const { toast } = useToast()
  const [step, setStep] = useState<Step>(1)
  const [serviceId, setServiceId] = useState<string | null>(null)
  const [doctorId, setDoctorId] = useState<string | null>(null)
  const [day, setDay] = useState<string | null>(null)
  const [slot, setSlot] = useState<Slot | null>(null)
  const [form, setForm] = useState({ name: '', phone: '', email: '' })
  const [formError, setFormError] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [apiError, setApiError] = useState<string | null>(null)
  const [confirmation, setConfirmation] = useState<BookingConfirmationData | null>(() =>
    readStoredConfirmation(slug),
  )
  const keyRef = useRef<string>(crypto.randomUUID())
  const submitGuardRef = useRef(false)
  const queryClient = useQueryClient()

  useEffect(() => {
    setConfirmation(readStoredConfirmation(slug))
  }, [slug])

  const clinicQuery = useQuery({
    queryKey: ['public', 'clinic', slug],
    queryFn: () => api.get<ClinicPublic>(`/public/clinics/${slug}`),
    enabled: Boolean(slug),
  })

  const clinic = clinicQuery.data
  const timezone = clinic?.timezone ?? 'UTC'
  const today = clinic ? todayInZone(timezone) : ''
  const days = useMemo(() => (today ? Array.from({ length: 14 }, (_, index) => addDaysIso(today, index)) : []), [today])

  const service = clinic?.services.find((item) => item.id === serviceId)
  const eligibleDoctors = useMemo(
    () => clinic?.doctors.filter((doctor) => doctor.service_ids.includes(serviceId ?? '')) ?? [],
    [clinic, serviceId],
  )
  const doctor = eligibleDoctors.find((item) => item.id === doctorId)

  const availabilityQuery = useQuery({
    queryKey: ['public', 'availability', slug, doctorId, serviceId, today],
    queryFn: () =>
      api.get<Availability>(`/public/clinics/${slug}/availability`, {
        params: {
          doctor_id: doctorId,
          service_id: serviceId,
          from_date: today,
          to_date: addDaysIso(today, 13),
        },
      }),
    enabled: Boolean(slug && doctorId && serviceId && today),
  })

  const grouped = useMemo(() => {
    const map = new Map<string, Slot[]>()
    availabilityQuery.data?.slots.forEach((item) => {
      const key = isoDateInZone(new Date(item.start_at), timezone)
      map.set(key, [...(map.get(key) ?? []), item])
    })
    return map
  }, [availabilityQuery.data, timezone])

  useEffect(() => {
    if (doctorId && !day) setDay(today)
  }, [doctorId, day, today])

  const bookMutation = useMutation({
    mutationFn: (variables: { typedName: string }) =>
      api.post<PublicBookingConfirmation>(`/public/clinics/${slug}/book`, {
        doctor_id: doctorId,
        service_id: serviceId,
        start_at: slot?.start_at,
        patient_name: variables.typedName,
        phone: form.phone.trim(),
        email: form.email.trim() || null,
        idempotency_key: keyRef.current,
      }),
    onSuccess: (confirmationResponse, variables) => {
      const data: BookingConfirmationData = {
        ...confirmationFromConfirmation(confirmationResponse),
        // Show only the name typed into the form, never a name from the API,
        // and never persist it to sessionStorage.
        patientName: variables.typedName || undefined,
      }
      setConfirmation(data)
      writeStoredConfirmation(slug, data)
      setFormError(null)
      setFieldErrors({})
      setApiError(null)
      window.scrollTo({ top: 0, behavior: 'smooth' })
    },
    onError: (error) => {
      submitGuardRef.current = false
      const feedback = bookingErrorFeedback(error)
      setFieldErrors(feedback.fields)
      setApiError(feedback.message)
      if (feedback.refreshSlots) {
        queryClient.invalidateQueries({ queryKey: ['public', 'availability', slug] })
      }
      toast({ title: 'Booking failed', description: feedback.message, tone: 'error' })
    },
  })

  const submitBooking = (event: React.FormEvent) => {
    event.preventDefault()
    if (submitGuardRef.current || bookMutation.isPending) return
    setFormError(null)
    setFieldErrors({})
    setApiError(null)
    const typedName = form.name.trim()
    if (typedName.length < 2) return setFormError('Enter your full name.')

    const phone = form.phone.trim()
    const requiresIndianMobile = clinic?.currency === 'INR'
    if (requiresIndianMobile) {
      if (!phone) return setFormError('Enter your 10-digit mobile number.')
      if (!isValidIndianMobile(phone)) {
        return setFormError('Enter a valid 10-digit Indian mobile number starting with 6, 7, 8 or 9.')
      }
    } else if (phone.length < 6) {
      return setFormError('Enter a phone number the clinic can reach you on.')
    }

    submitGuardRef.current = true
    bookMutation.mutate({ typedName })
  }

  if (clinicQuery.isLoading) {
    return (
      <PublicLayout clinic={clinic} standalone={standalone.isStandalone} returnUrl={standalone.returnUrl}>
        <PageLoader label="Loading clinic" />
      </PublicLayout>
    )
  }

  if (clinicQuery.error || !clinic) {
    return (
      <PublicLayout clinic={clinic} standalone={standalone.isStandalone} returnUrl={standalone.returnUrl}>
        <div className="mx-auto max-w-3xl px-4 py-20">
          <ErrorState
            message="We could not find that clinic. It may have been unpublished."
            onRetry={() => clinicQuery.refetch()}
          />
          <div className="text-center">
            {standalone.returnUrl ? (
              <a href={standalone.returnUrl} className="link text-sm">
                Back to clinic website
              </a>
            ) : !standalone.isStandalone ? (
              <Link to="/" className="link text-sm">
                Browse all clinics
              </Link>
            ) : null}
          </div>
        </div>
      </PublicLayout>
    )
  }

  return (
    <PublicLayout clinic={clinic} standalone={standalone.isStandalone} returnUrl={standalone.returnUrl}>
      <div className="border-b border-ink-100 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
          {standalone.returnUrl ? (
            <a href={standalone.returnUrl} className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink-500 hover:text-ink-800">
              <ArrowLeft className="h-3.5 w-3.5" /> Back to {clinic.name} website
            </a>
          ) : !standalone.isStandalone ? (
            <Link to="/" className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink-500 hover:text-ink-800">
              <ArrowLeft className="h-3.5 w-3.5" /> All clinics
            </Link>
          ) : null}
          <div className="mt-5 flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">
            <div>
              <div className="flex items-center gap-3">
                <span
                  className="flex h-11 w-11 items-center justify-center rounded-xl text-white"
                  style={{ backgroundColor: clinic.brand_color || '#2c9a87' }}
                >
                  <Stethoscope className="h-5 w-5" />
                </span>
                <div>
                  <h1 className="font-display text-2xl font-semibold tracking-tight text-ink-950 sm:text-3xl">
                    {clinic.name}
                  </h1>
                  <p className="text-sm text-ink-500">{clinic.about || 'Book a consultation online.'}</p>
                </div>
              </div>
              <div className="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-xs text-ink-500">
                {clinic.address && (
                  <span className="inline-flex items-center gap-1.5">
                    <MapPin className="h-3.5 w-3.5" /> {clinic.address}
                  </span>
                )}
                {clinic.phone && (
                  <span className="inline-flex items-center gap-1.5">
                    <Phone className="h-3.5 w-3.5" /> {clinic.phone}
                  </span>
                )}
                <span className="inline-flex items-center gap-1.5">
                  <Clock className="h-3.5 w-3.5" /> {clinic.opening_hours || 'Hours vary'}
                </span>
              </div>
            </div>
            <span className="inline-flex w-fit items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
              <BadgeCheck className="h-3.5 w-3.5" /> Online booking
            </span>
          </div>
        </div>
      </div>

      <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:py-10">
        {confirmation ? (
          <BookingConfirmation
            data={confirmation}
            clinic={clinic}
            standalone={standalone.isStandalone}
            returnUrl={standalone.returnUrl}
          />
        ) : (
          <div className="grid gap-8 lg:grid-cols-[1fr_340px]">
            <div>
              <Stepper step={step} />
              <div className="mt-7">
                {step === 1 && (
                  <section className="animate-fade-in">
                    <h2 className="font-display text-xl font-semibold text-ink-950">What do you need?</h2>
                    <p className="mt-1 text-sm text-ink-500">Choose the service you would like to book.</p>
                    <div className="mt-4 grid gap-3 sm:grid-cols-2">
                      {clinic.services.map((item) => (
                        <button
                          key={item.id}
                          type="button"
                          className="group rounded-xl border border-ink-200 bg-white p-4 text-left shadow-sm transition hover:-translate-y-0.5 hover:border-brand-300 hover:shadow-card"
                          onClick={() => {
                            clearStoredConfirmation(slug)
                            setServiceId(item.id)
                            setDoctorId(null)
                            setSlot(null)
                            setDay(null)
                            setStep(2)
                          }}
                        >
                          <div className="flex items-start justify-between gap-3">
                            <div>
                              <p className="font-semibold text-ink-900">{item.name}</p>
                              <p className="mt-1 line-clamp-2 text-xs leading-5 text-ink-500">
                                {item.description || 'Consultation with a clinic doctor.'}
                              </p>
                            </div>
                            <span className="shrink-0 rounded-lg bg-brand-50 px-2 py-1 text-[11px] font-semibold text-brand-800">
                              {money(item.price_minor, item.currency)}
                            </span>
                          </div>
                          <p className="mt-3 flex items-center justify-between text-[11px] text-ink-400">
                            <span>{item.duration_minutes} minutes</span>
                            <span className="inline-flex items-center gap-1 font-semibold text-brand-700">
                              Select <ChevronRight className="h-3.5 w-3.5" />
                            </span>
                          </p>
                        </button>
                      ))}
                    </div>
                    {clinic.services.length === 0 && (
                      <EmptyState title="No services published" description="Please call the clinic to book." />
                    )}
                  </section>
                )}

                {step === 2 && (
                  <section className="animate-fade-in">
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <h2 className="font-display text-xl font-semibold text-ink-950">Pick a doctor and time</h2>
                        <p className="mt-1 text-sm text-ink-500">
                          {service?.name} · {service?.duration_minutes} minutes
                        </p>
                      </div>
                      <button type="button" className="btn-ghost btn-sm shrink-0" onClick={() => setStep(1)}>
                        Change service
                      </button>
                    </div>

                    <div className="mt-4 grid gap-2 sm:grid-cols-2">
                      {eligibleDoctors.map((item) => (
                        <button
                          key={item.id}
                          type="button"
                          className={`rounded-xl border p-3.5 text-left transition ${
                            doctorId === item.id
                              ? 'border-brand-500 bg-brand-50/60 ring-1 ring-brand-500'
                              : 'border-ink-200 bg-white hover:border-brand-300'
                          }`}
                          onClick={() => {
                            setDoctorId(item.id)
                            setSlot(null)
                            setDay(today)
                          }}
                        >
                          <div className="flex items-center gap-3">
                            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-brand-100 text-brand-800">
                              <UserRound className="h-4 w-4" />
                            </span>
                            <div className="min-w-0">
                              <p className="truncate text-sm font-semibold text-ink-900">{item.display_name}</p>
                              <p className="truncate text-xs text-ink-500">{item.specialty}</p>
                            </div>
                            {doctorId === item.id && <Check className="ml-auto h-4 w-4 text-brand-600" />}
                          </div>
                          {item.qualifications && (
                            <p className="mt-2 truncate text-[11px] text-ink-400">{item.qualifications}</p>
                          )}
                        </button>
                      ))}
                      {eligibleDoctors.length === 0 && (
                        <p className="rounded-lg bg-amber-50 p-3 text-xs text-amber-800 sm:col-span-2">
                          No doctors currently offer this service online. Please call the clinic.
                        </p>
                      )}
                    </div>

                    {doctorId && (
                      <div className="mt-7">
                        <p className="label">Choose a day</p>
                        <div className="flex gap-2 overflow-x-auto pb-2">
                          {days.map((date) => {
                            const isSelected = day === date
                            const count = grouped.get(date)?.length ?? 0
                            return (
                              <button
                                key={date}
                                type="button"
                                onClick={() => {
                                  setDay(date)
                                  setSlot(null)
                                }}
                                className={`min-w-[76px] rounded-xl border px-2 py-2.5 text-center transition ${
                                  isSelected
                                    ? 'border-brand-600 bg-brand-700 text-white'
                                    : 'border-ink-200 bg-white text-ink-600 hover:border-brand-300'
                                }`}
                              >
                                <span className="block text-[10px] font-semibold uppercase tracking-wide opacity-70">
                                  {formatDate(`${date}T12:00:00`, undefined, { weekday: 'short' })}
                                </span>
                                <span className="mt-0.5 block font-display text-base font-semibold">
                                  {Number(date.slice(8, 10))}
                                </span>
                                <span className={`mt-0.5 block text-[9px] ${isSelected ? 'text-brand-100' : 'text-ink-400'}`}>
                                  {count ? `${count} slots` : '—'}
                                </span>
                              </button>
                            )
                          })}
                        </div>

                        <div className="mt-5 rounded-xl border border-ink-200 bg-white p-4">
                          <div className="flex items-center justify-between">
                            <p className="text-sm font-semibold text-ink-900">
                              {day ? formatLongDate(`${day}T12:00:00`) : 'Select a day'}
                            </p>
                            {availabilityQuery.isFetching && <Spinner className="h-4 w-4" />}
                          </div>
                          {availabilityQuery.isLoading && <p className="mt-3 text-sm text-ink-500">Loading availability…</p>}
                          {availabilityQuery.error && (
                            <p className="mt-3 text-sm text-red-600">
                              {errorMessage(availabilityQuery.error, 'Could not load slots.')}
                            </p>
                          )}
                          {!availabilityQuery.isLoading && day && (grouped.get(day)?.length ?? 0) === 0 && (
                            <p className="mt-3 rounded-lg bg-ink-50 px-3 py-3 text-xs text-ink-500">
                              No open slots on this day. Try another day.
                            </p>
                          )}
                          {day && (grouped.get(day)?.length ?? 0) > 0 && (
                            <div className="mt-3 grid grid-cols-3 gap-2 sm:grid-cols-4">
                              {grouped.get(day)?.map((item) => (
                                <button
                                  key={item.start_at}
                                  type="button"
                                  className={`rounded-lg border px-2 py-2 text-sm font-semibold transition ${
                                    slot?.start_at === item.start_at
                                      ? 'border-brand-600 bg-brand-700 text-white'
                                      : 'border-ink-200 text-ink-700 hover:border-brand-400 hover:text-brand-800'
                                  }`}
                                  onClick={() => {
                                    setSlot(item)
                                    keyRef.current = crypto.randomUUID()
                                    submitGuardRef.current = false
                                    setFieldErrors({})
                                    setApiError(null)
                                    setStep(3)
                                  }}
                                >
                                  {formatTime(item.start_at, timezone)}
                                </button>
                              ))}
                            </div>
                          )}
                        </div>
                      </div>
                    )}
                  </section>
                )}

                {step === 3 && slot && (
                  <section className="animate-fade-in">
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <h2 className="font-display text-xl font-semibold text-ink-950">Your details</h2>
                        <p className="mt-1 text-sm text-ink-500">
                          We only need a name and phone number to confirm the visit.
                        </p>
                      </div>
                      <button type="button" className="btn-ghost btn-sm shrink-0" onClick={() => setStep(2)}>
                        Change time
                      </button>
                    </div>

                    <form onSubmit={submitBooking} className="mt-5 space-y-4 rounded-xl border border-ink-200 bg-white p-5">
                      <div>
                        <label className="label" htmlFor="name">
                          Full name
                        </label>
                        <input
                          id="name"
                          className="input"
                          placeholder="Ananya Sharma"
                          autoComplete="name"
                          value={form.name}
                          onChange={(event) => setForm({ ...form, name: event.target.value })}
                        />
                        {fieldErrors.patient_name && (
                          <p className="mt-1 text-xs text-red-700">{fieldErrors.patient_name}</p>
                        )}
                      </div>
                      <div className="grid gap-4 sm:grid-cols-2">
                        <div>
                          <label className="label" htmlFor="phone">
                            Phone
                          </label>
                          <input
                            id="phone"
                            className="input"
                            placeholder={clinic.currency === 'INR' ? '98765 43210' : '+1 555 000 0000'}
                            autoComplete="tel"
                            inputMode="tel"
                            value={form.phone}
                            onChange={(event) => setForm({ ...form, phone: event.target.value })}
                          />
                          {clinic.currency === 'INR' && (
                            <p className="mt-1 text-[11px] text-ink-400">10-digit Indian mobile number</p>
                          )}
                          {fieldErrors.phone && (
                            <p className="mt-1 text-xs text-red-700">{fieldErrors.phone}</p>
                          )}
                        </div>
                        <div>
                          <label className="label" htmlFor="email">
                            Email <span className="normal-case text-ink-400">(optional)</span>
                          </label>
                          <input
                            id="email"
                            type="email"
                            className="input"
                            placeholder="you@email.com"
                            autoComplete="email"
                            value={form.email}
                            onChange={(event) => setForm({ ...form, email: event.target.value })}
                          />
                          {fieldErrors.email && <p className="mt-1 text-xs text-red-700">{fieldErrors.email}</p>}
                        </div>
                      </div>
                      {(formError || apiError) && (
                        <p
                          role="alert"
                          className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700"
                        >
                          {apiError ?? formError}
                        </p>
                      )}
                      <p className="text-[11px] leading-5 text-ink-400">
                        By confirming, you agree that {clinic.name} may contact you about this appointment. If
                        you need to cancel, please call the clinic.
                      </p>
                      <button type="submit" className="btn-primary w-full" disabled={bookMutation.isPending}>
                        {bookMutation.isPending ? (
                          <>
                            <Loader2 className="h-4 w-4 animate-spin" /> Booking your appointment…
                          </>
                        ) : (
                          <>Confirm appointment · {money(slot ? service?.price_minor ?? 0 : 0, clinic.currency)}</>
                        )}
                      </button>
                    </form>
                  </section>
                )}
              </div>
            </div>

            <aside className="lg:sticky lg:top-24 lg:self-start">
              <div className="rounded-2xl border border-ink-200 bg-white p-5 shadow-card">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-400">Your booking</p>
                <div className="mt-3 space-y-3">
                  <SummaryRow icon={<Stethoscope className="h-4 w-4" />} label="Clinic" value={clinic.name} />
                  <SummaryRow
                    icon={<CalendarDays className="h-4 w-4" />}
                    label="Service"
                    value={service ? `${service.name} · ${service.duration_minutes} min` : 'Not selected'}
                    muted={!service}
                  />
                  <SummaryRow
                    icon={<UserRound className="h-4 w-4" />}
                    label="Doctor"
                    value={doctor?.display_name ?? 'Not selected'}
                    muted={!doctor}
                  />
                  <SummaryRow
                    icon={<Clock className="h-4 w-4" />}
                    label="When"
                    value={
                      slot
                        ? `${formatLongDate(slot.start_at, timezone)} · ${formatTime(slot.start_at, timezone)}`
                        : 'Not selected'
                    }
                    muted={!slot}
                  />
                </div>
                <div className="mt-5 flex items-center justify-between border-t border-ink-100 pt-4">
                  <span className="text-sm text-ink-500">Consultation fee</span>
                  <span className="font-display text-lg font-semibold text-ink-950">
                    {service ? money(service.price_minor, service.currency) : '—'}
                  </span>
                </div>
                <div className="mt-4 rounded-xl border border-ink-100 bg-ink-50/70 p-3.5">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-500">Payment</p>
                  <p className="mt-1.5 text-xs leading-5 text-ink-700">
                    <strong>Cash at the clinic</strong> — pay reception after your visit. Your receipt is generated
                    automatically once reception confirms the cash has been received.
                  </p>
                  <p className="mt-1.5 text-[11px] leading-5 text-ink-400">
                    Online payment is not available for this clinic. No payment is taken when you submit this form.
                  </p>
                </div>
              </div>
              <div className="mt-3 rounded-xl border border-ink-200 bg-ink-50/70 p-4 text-xs leading-5 text-ink-500">
                <p className="font-semibold text-ink-700">Need to change something?</p>
                <p className="mt-1">
                  Call{' '}
                  {clinic.phone ? (
                    <a href={`tel:${clinic.phone}`} className="font-semibold text-brand-700 hover:underline">
                      {clinic.phone}
                    </a>
                  ) : (
                    'the clinic'
                  )}{' '}
                  and quote your booking reference. Online changes are not enabled.
                </p>
              </div>
            </aside>
          </div>
        )}
      </div>
    </PublicLayout>
  )
}

function Stepper({ step }: { step: Step }) {
  const steps = [
    { number: 1, label: 'Service' },
    { number: 2, label: 'Doctor & time' },
    { number: 3, label: 'Your details' },
  ]
  return (
    <ol className="flex items-center gap-2">
      {steps.map((item, index) => {
        const active = step === item.number
        const done = step > item.number
        return (
          <li key={item.number} className="flex flex-1 items-center gap-2">
            <span
              className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold ${
                active
                  ? 'bg-brand-700 text-white'
                  : done
                    ? 'bg-brand-100 text-brand-800'
                    : 'bg-ink-100 text-ink-500'
              }`}
            >
              {done ? <Check className="h-3.5 w-3.5" /> : item.number}
            </span>
            <span className={`hidden text-xs font-semibold sm:block ${active ? 'text-ink-900' : 'text-ink-400'}`}>
              {item.label}
            </span>
            {index < steps.length - 1 && <span className="h-px flex-1 bg-ink-200" />}
          </li>
        )
      })}
    </ol>
  )
}

function SummaryRow({
  icon,
  label,
  value,
  muted,
}: {
  icon: React.ReactNode
  label: string
  value: string
  muted?: boolean
}) {
  return (
    <div className="flex gap-2.5">
      <span className="mt-0.5 text-ink-400">{icon}</span>
      <div className="min-w-0">
        <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-400">{label}</p>
        <p className={`text-sm font-medium ${muted ? 'text-ink-400' : 'text-ink-800'}`}>{value}</p>
      </div>
    </div>
  )
}

function BookingConfirmation({
  data,
  clinic,
  standalone,
  returnUrl,
}: {
  data: BookingConfirmationData
  clinic: ClinicPublic
  standalone: boolean
  returnUrl: string | null
}) {
  return (
    <div className="mx-auto max-w-2xl animate-fade-in">
      <div className="overflow-hidden rounded-2xl border border-ink-200 bg-white shadow-card">
        <div
          className="px-6 py-8 text-center text-white"
          style={{ backgroundColor: clinic.brand_color || '#2c9a87' }}
        >
          <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-white/10">
            <Check className="h-6 w-6" />
          </span>
          <h1 className="mt-4 font-display text-2xl font-semibold">Appointment confirmed</h1>
          <p className="mt-1 text-sm text-brand-100">We look forward to seeing you at {clinic.name}.</p>
          <p className="mt-4 inline-flex items-center gap-2 rounded-full bg-white/10 px-4 py-1.5 font-mono text-sm font-semibold tracking-wider">
            {data.reference}
          </p>
        </div>
        <div className="space-y-4 px-6 py-6">
          <div className="grid gap-4 sm:grid-cols-2">
            {data.patientName && <Detail label="Patient" value={data.patientName} />}
            <Detail label="Doctor" value={data.doctorName} />
            <Detail label="Date" value={formatLongDate(data.startAt, data.timezone)} />
            <Detail label="Time" value={formatTime(data.startAt, data.timezone)} />
            <Detail label="Service" value={data.serviceName} />
            <Detail label="Fee" value={money(data.feeMinor, data.currency)} />
          </div>
          <div className="rounded-xl bg-ink-50 p-4 text-xs leading-6 text-ink-600">
            <p className="font-semibold text-ink-800">Before you arrive</p>
            <p>Please reach the clinic 10 minutes early and quote your reference at reception.</p>
            <p>Pay at reception after your visit. Your receipt is generated once reception confirms payment.</p>
            {clinic.phone && (
              <p>
                To change this booking, call{' '}
                <a href={`tel:${clinic.phone}`} className="font-semibold text-brand-700">
                  {clinic.phone}
                </a>
                .
              </p>
            )}
          </div>
          <div className="flex flex-col gap-2 sm:flex-row">
            <button
              type="button"
              className="btn-secondary flex-1"
              onClick={() => {
                clearStoredConfirmation(clinic.slug)
                window.location.assign(`${window.location.pathname}${window.location.search}`)
              }}
            >
              Book another visit
            </button>
            {returnUrl ? (
              <a href={returnUrl} className="btn-primary flex-1 text-center">
                Back to {clinic.name} website <ArrowRight className="h-4 w-4" />
              </a>
            ) : !standalone ? (
              <Link to="/" className="btn-primary flex-1">
                Browse clinics <ArrowRight className="h-4 w-4" />
              </Link>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  )
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-400">{label}</p>
      <p className="mt-0.5 text-sm font-medium text-ink-900">{value}</p>
    </div>
  )
}
