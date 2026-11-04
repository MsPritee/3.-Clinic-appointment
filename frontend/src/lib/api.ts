import type { ApiErrorPayload, AuthResponse } from './types'

const API_URL = import.meta.env.VITE_API_URL ?? ''
const BASE = API_URL ? `${API_URL.replace(/\/$/, '')}/api/v1` : '/api/v1'

let accessToken: string | null = null
let refreshing: Promise<AuthResponse | null> | null = null
let onSessionExpired: (() => void) | null = null

export class ApiError extends Error {
  status: number
  code: string
  details?: Record<string, unknown>

  constructor(status: number, payload?: Partial<ApiErrorPayload>) {
    super(payload?.message || 'Something went wrong. Please try again.')
    this.name = 'ApiError'
    this.status = status
    this.code = payload?.code || 'UNKNOWN'
    this.details = payload?.details
  }
}

export function setAccessToken(token: string | null) {
  accessToken = token
}

export function getAccessToken() {
  return accessToken
}

export function setSessionExpiredHandler(handler: (() => void) | null) {
  onSessionExpired = handler
}

export async function refreshSession(): Promise<AuthResponse | null> {
  if (!refreshing) {
    refreshing = fetch(`${BASE}/auth/refresh`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
    })
      .then(async (response) => {
        if (!response.ok) return null
        const data = (await response.json()) as AuthResponse
        accessToken = data.access_token
        return data
      })
      .catch(() => null)
      .finally(() => {
        refreshing = null
      })
  }
  return refreshing
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  body?: unknown
  params?: Record<string, string | number | boolean | null | undefined>
  headers?: Record<string, string>
  signal?: AbortSignal
  skipAuth?: boolean
  skipRefresh?: boolean
}

function buildUrl(path: string, params?: RequestOptions['params']) {
  const url = `${BASE}${path}`
  if (!params) return url
  const search = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      search.set(key, String(value))
    }
  })
  const query = search.toString()
  return query ? `${url}?${query}` : url
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, params, headers, signal, skipAuth, skipRefresh } = options

  const perform = async (): Promise<Response> => {
    const requestHeaders: Record<string, string> = {
      Accept: 'application/json',
      ...headers,
    }
    if (body !== undefined) requestHeaders['Content-Type'] = 'application/json'
    if (accessToken && !skipAuth) requestHeaders.Authorization = `Bearer ${accessToken}`
    return fetch(buildUrl(path, params), {
      method,
      headers: requestHeaders,
      body: body === undefined ? undefined : JSON.stringify(body),
      credentials: 'include',
      signal,
    })
  }

  let response = await perform()

  if (response.status === 401 && !skipAuth && !skipRefresh) {
    const renewed = await refreshSession()
    if (renewed) {
      response = await perform()
    } else {
      accessToken = null
      onSessionExpired?.()
    }
  }

  if (!response.ok) {
    let payload: Partial<ApiErrorPayload> | undefined
    try {
      const parsed = (await response.json()) as { error?: Partial<ApiErrorPayload> }
      payload = parsed.error
    } catch {
      payload = undefined
    }
    throw new ApiError(response.status, payload)
  }

  if (response.status === 204) return undefined as T
  const text = await response.text()
  if (!text) return undefined as T
  return JSON.parse(text) as T
}

export const api = {
  get: <T>(path: string, options?: Omit<RequestOptions, 'method' | 'body'>) =>
    request<T>(path, { ...options, method: 'GET' }),
  post: <T>(path: string, body?: unknown, options?: Omit<RequestOptions, 'method' | 'body'>) =>
    request<T>(path, { ...options, method: 'POST', body }),
  put: <T>(path: string, body?: unknown, options?: Omit<RequestOptions, 'method' | 'body'>) =>
    request<T>(path, { ...options, method: 'PUT', body }),
  patch: <T>(path: string, body?: unknown, options?: Omit<RequestOptions, 'method' | 'body'>) =>
    request<T>(path, { ...options, method: 'PATCH', body }),
  delete: <T>(path: string, options?: Omit<RequestOptions, 'method' | 'body'>) =>
    request<T>(path, { ...options, method: 'DELETE' }),
}
