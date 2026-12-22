import { tokenStore } from '../services/token-store'
import type { ApiProblem } from './types'

export const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1'

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly requestId: string | null
  readonly detail: string

  constructor(
    message: string,
    options: { status?: number; code?: string; requestId?: string | null; detail?: string } = {},
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = options.status ?? 0
    this.code = options.code ?? 'NETWORK_ERROR'
    this.requestId = options.requestId ?? null
    this.detail = options.detail ?? message
  }
}

type RefreshHandler = () => Promise<boolean>

let refreshHandler: RefreshHandler | null = null

export function setRefreshHandler(handler: RefreshHandler | null): void {
  refreshHandler = handler
}

interface RequestOptions extends Omit<RequestInit, 'headers'> {
  headers?: Record<string, string>
  auth?: boolean
  allowRefresh?: boolean
}

function requestId(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
    return crypto.randomUUID()
  }
  return `req-${Date.now()}-${Math.random().toString(16).slice(2)}`
}

async function parseResponse<T>(response: Response): Promise<T> {
  if (response.status === 204) return undefined as T
  const contentType = response.headers.get('content-type') ?? ''
  if (!contentType.includes('json')) {
    return (await response.text()) as T
  }
  return (await response.json()) as T
}

function problemToError(payload: unknown, status: number): ApiError {
  const problem = (payload ?? {}) as ApiProblem
  return new ApiError(problem.detail || problem.title || 'Запрос не выполнен.', {
    status,
    code: problem.code || 'HTTP_ERROR',
    requestId: problem.request_id ?? null,
    detail: problem.detail || problem.title || 'Запрос не выполнен.',
  })
}

async function execute<T>(path: string, options: RequestOptions, withAuth: boolean): Promise<T> {
  const headers: Record<string, string> = {
    Accept: 'application/json',
    'X-Request-ID': requestId(),
    ...options.headers,
  }
  if (options.body !== undefined) headers['Content-Type'] = 'application/json'
  if (withAuth) {
    const token = tokenStore.getAccess()
    if (token) headers.Authorization = `Bearer ${token}`
  }

  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
      credentials: 'same-origin',
    })
  } catch {
    throw new ApiError('Не удалось подключиться к серверу.', {
      code: 'NETWORK_ERROR',
      detail: 'Проверьте соединение и повторите попытку.',
    })
  }

  if (!response.ok) {
    let payload: unknown
    try {
      payload = await response.clone().json()
    } catch {
      payload = null
    }
    throw problemToError(payload, response.status)
  }
  return parseResponse<T>(response)
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const useAuth = options.auth !== false
  try {
    return await execute<T>(path, options, useAuth)
  } catch (error) {
    if (
      error instanceof ApiError &&
      error.status === 401 &&
      useAuth &&
      options.allowRefresh !== false &&
      refreshHandler
    ) {
      const refreshed = await refreshHandler()
      if (refreshed) {
        return execute<T>(path, { ...options, allowRefresh: false }, true)
      }
    }
    throw error
  }
}
