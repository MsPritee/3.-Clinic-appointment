export type Role = 'clinic_admin' | 'receptionist' | 'doctor' | 'patient'

export interface ClinicAccess {
  clinic_id: string
  clinic_name: string
  clinic_slug: string
  role: Role
  timezone: string
  currency: string
  doctor_id: string | null
  patient_id: string | null
}

export interface User {
  id: string
  email: string
  full_name: string
  phone: string | null
  is_verified: boolean
  last_login_at: string | null
}

export interface AuthResponse {
  access_token: string
  token_type: string
  expires_in: number
  user: User
  clinics: ClinicAccess[]
  is_platform_admin: boolean
}

export interface MeResponse {
  user: User
  clinics: ClinicAccess[]
  is_platform_admin: boolean
}

export interface Branch {
  id: string
  name: string
  address: string | null
  phone: string | null
  timezone: string | null
  is_active: boolean
}

export interface ServicePublic {
  id: string
  name: string
  description: string | null
  duration_minutes: number
  price_minor: number
  currency: string
  is_active: boolean
}

export interface DoctorPublic {
  id: string
  display_name: string
  specialty: string
  qualifications: string | null
  bio: string | null
  is_active: boolean
  service_ids: string[]
}

export interface ClinicPublic {
  id: string
  name: string
  slug: string
  timezone: string
  currency: string
  phone: string | null
  email: string | null
  address: string | null
  about: string | null
  brand_color: string
  opening_hours: string | null
  branches: Branch[]
  services: ServicePublic[]
  doctors: DoctorPublic[]
}

export interface ClinicDirectoryItem {
  id: string
  name: string
  slug: string
  timezone: string
  currency: string
  phone: string | null
  address: string | null
  about: string | null
  brand_color: string
  opening_hours: string | null
  doctors_count: number
  services_count: number
}

export interface ClinicAdmin {
  id: string
  name: string
  slug: string
  timezone: string
  currency: string
  status: string
  phone: string | null
  email: string | null
  address: string | null
  about: string | null
  brand_color: string | null
  opening_hours: string | null
  created_at: string
}

export interface ClinicSettings {
  slot_granularity_minutes: number
  min_notice_minutes: number
  max_advance_days: number
  buffer_before_minutes: number
  buffer_after_minutes: number
  cancellation_cutoff_minutes: number
  allow_public_booking: boolean
  opening_hours: string
}

export interface Service extends ServicePublic {
  doctor_ids: string[]
}

export interface Doctor extends Omit<DoctorPublic, 'bio'> {
  qualifications: string | null
  bio: string | null
  registration_no: string | null
  email: string | null
}

export interface Patient {
  id: string
  patient_number: string
  full_name: string
  phone: string | null
  email: string | null
  date_of_birth: string | null
  gender: string | null
  address: string | null
  is_active: boolean
  created_at: string
}

export interface PatientMini {
  id: string
  patient_number: string
  full_name: string
  phone: string | null
  email: string | null
  date_of_birth: string | null
}

export interface PatientList {
  items: Patient[]
  total: number
  page: number
  page_size: number
}

export type AppointmentStatus =
  | 'confirmed'
  | 'checked_in'
  | 'in_progress'
  | 'completed'
  | 'cancelled'
  | 'no_show'

export interface InvoiceMini {
  id: string
  invoice_number: string
  total_minor: number
  currency: string
  status: string
  paid_minor: number
  balance_minor: number
}

export interface QueueMini {
  id: string
  queue_number: number
  status: string
}

export interface Appointment {
  id: string
  reference: string
  clinic_id: string
  start_at: string
  end_at: string
  status: AppointmentStatus
  source: string
  fee_minor: number
  currency: string
  rescheduled_count: number
  cancelled_reason: string | null
  created_at: string
  timezone: string
  patient: PatientMini | null
  doctor: { id: string; display_name: string; specialty: string }
  service: { id: string; name: string; duration_minutes: number; price_minor: number; currency: string }
  branch: { id: string; name: string }
  invoice: InvoiceMini | null
  queue: QueueMini | null
}

export interface PublicBookingConfirmation {
  reference: string
  status: string
  start_at: string
  end_at: string
  timezone: string
  fee_minor: number
  currency: string
  doctor_name: string
  service_name: string
  clinic_name: string
}

export interface StatusHistory {
  id: string
  from_status: string | null
  to_status: string
  reason: string | null
  created_at: string
}

export interface AppointmentDetail extends Appointment {
  history: StatusHistory[]
}

export interface AppointmentList {
  items: Appointment[]
  total: number
  page: number
  page_size: number
  timezone: string
}

export interface Slot {
  start_at: string
  end_at: string
  local_label: string
  doctor_id: string
  service_id: string
  branch_id: string
}

export interface Availability {
  timezone: string
  currency: string
  slots: Slot[]
  days: string[]
}

export type QueueStatus = 'waiting' | 'called' | 'in_progress' | 'done' | 'skipped'

export interface QueueEntry {
  id: string
  clinic_id: string
  queue_date: string
  queue_number: number
  status: QueueStatus
  checked_in_at: string | null
  called_at: string | null
  started_at: string | null
  completed_at: string | null
  appointment_id: string
  appointment_start_at: string
  doctor_id: string
  doctor_name: string
  patient: PatientMini
  timezone: string
}

export interface QueueList {
  items: QueueEntry[]
  date: string
  timezone: string
}

export interface Payment {
  id: string
  amount_minor: number
  refunded_minor: number
  currency: string
  method: string
  status: string
  reference: string | null
  receipt_number: string
  paid_at: string
  recorded_by_name: string | null
  invoice_id: string | null
  invoice_number: string | null
  patient_name: string | null
}

export interface Refund {
  id: string
  amount_minor: number
  reason: string | null
  status: string
  refunded_at: string
}

export interface InvoiceItem {
  id: string
  description: string
  quantity: number
  unit_price_minor: number
  line_total_minor: number
}

export interface Invoice {
  id: string
  invoice_number: string
  appointment_id: string
  total_minor: number
  paid_minor: number
  refunded_minor: number
  balance_minor: number
  currency: string
  status: string
  issued_at: string
  items: InvoiceItem[]
  payments: Payment[]
}

export interface PaymentRecorded extends Invoice {
  payment_id?: string | null
  payment?: Payment | null
}

export interface PaymentList {
  items: Payment[]
  total: number
  page: number
  page_size: number
  collected_minor: number
  refunded_minor: number
  currency: string
}

export interface Receipt {
  receipt_number: string
  payment_id: string
  invoice_id: string
  invoice_number: string
  appointment_id: string
  appointment_reference: string
  appointment_date: string
  patient_name: string
  patient_number: string | null
  doctor_name: string | null
  service_name: string | null
  clinic_name: string
  clinic_phone: string | null
  clinic_email: string | null
  clinic_address: string | null
  payment_amount_minor: number
  payment_method: string
  payment_reference: string | null
  payment_status: string
  paid_at: string
  total_invoice_amount_minor: number
  previous_payments_minor: number
  amount_paid_total_minor: number
  refunded_minor: number
  remaining_balance_minor: number
  currency: string
  invoice_status: string
  issued_at: string
  items: InvoiceItem[]
  payments: Payment[]
}

export interface Overview {
  date: string
  timezone: string
  currency: string
  appointments_today: number
  completed_today: number
  cancelled_today: number
  no_show_today: number
  waiting_now: number
  in_progress_now: number
  collections_today_minor: number
  refunds_today_minor: number
  outstanding_minor: number
  upcoming_7_days: number
  active_doctors: number
  active_patients: number
}

export interface AppointmentsReport {
  from_date: string
  to_date: string
  timezone: string
  currency: string
  rows: { date: string; total: number; completed: number; cancelled: number; no_show: number; confirmed: number }[]
  total: number
  completed: number
  cancelled: number
  no_show: number
}

export interface RevenueReport {
  from_date: string
  to_date: string
  timezone: string
  currency: string
  rows: { date: string; collected_minor: number; refunded_minor: number; net_minor: number }[]
  collected_minor: number
  refunded_minor: number
  net_minor: number
}

export interface UtilizationReport {
  from_date: string
  to_date: string
  timezone: string
  currency: string
  rows: {
    doctor_id: string
    doctor_name: string
    specialty: string
    scheduled_minutes: number
    booked_minutes: number
    completed_visits: number
    utilization_pct: number
  }[]
}

export interface Schedule {
  id: string
  doctor_id: string
  branch_id: string
  weekday: number
  start_time: string
  end_time: string
  effective_from: string
  effective_to: string | null
  is_active: boolean
}

export interface Membership {
  id: string
  user_id: string
  full_name: string
  email: string
  phone: string | null
  role: string
  status: string
  created_at: string
}

export interface PlatformClinic {
  id: string
  name: string
  slug: string
  status: string
  timezone: string
  currency: string
  created_at: string
  doctors_count: number
  patients_count: number
  appointments_30d: number
  last_appointment_at: string | null
}

export interface PlatformStats {
  clinics_total: number
  clinics_active: number
  clinics_suspended: number
  doctors_total: number
  patients_total: number
  appointments_30d: number
  collections_30d_minor: number
  currency_note: string
}

export interface ApiErrorPayload {
  code: string
  message: string
  details?: Record<string, unknown>
}

// --- Milestone 4: doctor availability & notifications --------------------

export interface AvailabilityException {
  id: string
  doctor_id: string
  branch_id: string
  starts_at: string
  ends_at: string
  exception_type: string
  reason: string | null
  status: string
  delay_minutes: number | null
  category: string | null
  note: string | null
  return_unknown: boolean
  resolved_at: string | null
  created_at: string | null
  updated_at: string | null
}

export interface AvailabilityImpact {
  id: string
  appointment_id: string
  appointment_reference: string | null
  patient_name: string | null
  original_start_at: string
  estimated_start_at: string | null
  rescheduled_start_at: string | null
  appointment_status: string
  coordination_status: 'pending' | 'contacted' | 'rescheduled' | 'complete'
  coordination_note: string | null
  patient_notified: boolean
  timezone: string
  link: string
}

export interface DoctorAvailability {
  doctor_id: string
  doctor_name: string
  status: 'available' | 'delayed' | 'temporarily_unavailable'
  active_exception: AvailabilityException | null
  upcoming: AvailabilityImpact[]
  history: AvailabilityException[]
  affected_count: number
  timezone: string
}

export interface StaffAvailability {
  doctor_id: string
  doctor_name: string
  status: 'available' | 'delayed' | 'temporarily_unavailable'
  active_exception: AvailabilityException | null
  affected_count: number
  next_estimated_start_at: string | null
}

export interface StaffAvailabilityList {
  items: StaffAvailability[]
  timezone: string
}

export interface PatientImpact {
  id: string
  appointment_id: string
  appointment_reference: string | null
  doctor_name: string | null
  service_name: string | null
  original_start_at: string
  estimated_start_at: string | null
  rescheduled_start_at: string | null
  appointment_status: string
  timing_label: string
  timezone: string
  link: string
}

export interface AppNotification {
  id: string
  type: string
  title: string
  body: string
  link: string | null
  read_at: string | null
  delivery_status: string
  created_at: string
  delivered_at: string | null
}

export interface NotificationPage {
  items: AppNotification[]
  total: number
  unread: number
  page: number
  page_size: number
}
