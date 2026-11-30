import { describe, expect, it } from 'vitest'
import {
  addDaysIso,
  appointmentSourceLabel,
  initials,
  isoDateInZone,
  money,
  roleLabel,
  statusLabel,
  weekdayName,
} from './format'

describe('format.money', () => {
  it('formats whole amounts without decimals', () => {
    expect(money(10000, 'INR')).toMatch(/100/)
  })
  it('falls back for invalid currency', () => {
    expect(money(1234, 'NOTACURRENCY')).toBe('NOTACURRENCY 12.34')
  })
})

describe('format.roleLabel', () => {
  it('maps known roles', () => {
    expect(roleLabel('clinic_admin')).toBe('Clinic admin')
    expect(roleLabel('doctor')).toBe('Doctor')
  })
  it('returns input for unknown role', () => {
    expect(roleLabel('admin')).toBe('admin')
  })
})

describe('format.initials', () => {
  it('takes first two parts', () => {
    expect(initials('Jane Doe')).toBe('JD')
  })
  it('handles single name', () => {
    expect(initials('Jane')).toBe('J')
  })
  it('handles empty', () => {
    expect(initials('')).toBe('')
  })
})

describe('format.statusLabel', () => {
  it('has entries for core statuses', () => {
    expect(statusLabel.confirmed).toBe('Confirmed')
    expect(statusLabel.paid).toBe('Paid')
  })
})

describe('format.appointmentSourceLabel', () => {
  it('maps known sources', () => {
    expect(appointmentSourceLabel('online')).toBe('Online')
    expect(appointmentSourceLabel('walk_in')).toBe('Walk-in')
  })
})

describe('format.addDaysIso', () => {
  it('adds days correctly', () => {
    expect(addDaysIso('2026-01-01', 1)).toBe('2026-01-02')
    expect(addDaysIso('2026-01-31', 1)).toBe('2026-02-01')
  })
})

describe('format.weekdayName', () => {
  it('returns names', () => {
    expect(weekdayName(0)).toBe('Sunday')
    expect(weekdayName(6)).toBe('Saturday')
  })
  it('returns empty for out of range', () => {
    expect(weekdayName(99)).toBe('')
  })
})

describe('format.isoDateInZone', () => {
  it('returns YYYY-MM-DD', () => {
    const out = isoDateInZone(new Date('2026-01-15T10:00:00Z'), 'Asia/Kolkata')
    expect(out).toMatch(/^\d{4}-\d{2}-\d{2}$/)
  })
})