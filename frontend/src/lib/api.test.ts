import { describe, expect, it } from 'vitest'
import { ApiError } from './api'

describe('ApiError', () => {
  it('uses payload message when provided', () => {
    const err = new ApiError(400, { message: 'bad input', code: 'VALIDATION', details: { field: 'email' } })
    expect(err.message).toBe('bad input')
    expect(err.status).toBe(400)
    expect(err.code).toBe('VALIDATION')
    expect(err.details).toEqual({ field: 'email' })
    expect(err.name).toBe('ApiError')
  })

  it('falls back to default message', () => {
    const err = new ApiError(500)
    expect(err.message).toBe('Something went wrong. Please try again.')
    expect(err.code).toBe('UNKNOWN')
  })

  it('is an Error instance', () => {
    expect(new ApiError(404)).toBeInstanceOf(Error)
  })
})