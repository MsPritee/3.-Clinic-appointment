import { describe, expect, it, vi } from 'vitest'
import { render } from '@testing-library/react'
import { useAuth } from './auth-context'

function Consumer() {
  const auth = useAuth()
  return <span>{auth.status}</span>
}

describe('useAuth', () => {
  it('throws when used outside AuthProvider', () => {
    // Suppress React error boundary console noise
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {})
    expect(() => render(<Consumer />)).toThrow('useAuth must be used inside AuthProvider')
    spy.mockRestore()
  })
})