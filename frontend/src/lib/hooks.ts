import { useQuery } from '@tanstack/react-query'
import { api } from './api'
import type {
  Branch,
  ClinicSettings,
  Doctor,
  Membership,
  Overview,
  Patient,
  PatientList,
  Service,
} from './types'

export function useServices(base: string, includeInactive = false) {
  return useQuery({
    queryKey: ['services', base, includeInactive],
    queryFn: () =>
      api.get<Service[]>(`${base}/services`, {
        params: { include_inactive: includeInactive },
      }),
    enabled: Boolean(base),
  })
}

export function useDoctors(base: string, includeInactive = false) {
  return useQuery({
    queryKey: ['doctors', base, includeInactive],
    queryFn: () =>
      api.get<Doctor[]>(`${base}/doctors`, {
        params: { include_inactive: includeInactive },
      }),
    enabled: Boolean(base),
  })
}

export function useBranches(base: string) {
  return useQuery({
    queryKey: ['branches', base],
    queryFn: () => api.get<Branch[]>(`${base}/branches`),
    enabled: Boolean(base),
  })
}

export function useClinicSettings(base: string) {
  return useQuery({
    queryKey: ['settings', base],
    queryFn: () => api.get<ClinicSettings>(`${base}/settings`),
    enabled: Boolean(base),
  })
}

export function useMemberships(base: string) {
  return useQuery({
    queryKey: ['memberships', base],
    queryFn: () => api.get<Membership[]>(`${base}/memberships`),
    enabled: Boolean(base),
  })
}

export function usePatientSearch(base: string, search: string) {
  return useQuery({
    queryKey: ['patients', base, 'search', search],
    queryFn: () => api.get<PatientList>(`${base}/patients`, { params: { search, page_size: 8 } }),
    enabled: Boolean(base) && search.trim().length >= 2,
  })
}

export function usePatients(base: string, search: string, page: number) {
  return useQuery({
    queryKey: ['patients', base, search, page],
    queryFn: () =>
      api.get<PatientList>(`${base}/patients`, {
        params: { search: search || undefined, page, page_size: 20 },
      }),
    enabled: Boolean(base),
  })
}

export function useOverview(base: string, enabled = true) {
  return useQuery({
    queryKey: ['overview', base],
    queryFn: () => api.get<Overview>(`${base}/reports/overview`),
    enabled: Boolean(base) && enabled,
  })
}

export interface PatientOption {
  id: string
  full_name: string
  patient_number: string
  phone: string | null
}

export function patientToOption(patient: Patient): PatientOption {
  return {
    id: patient.id,
    full_name: patient.full_name,
    patient_number: patient.patient_number,
    phone: patient.phone,
  }
}
