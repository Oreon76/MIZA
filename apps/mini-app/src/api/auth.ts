import { apiRequest } from './client'
import type { AuthResponse, MeResponse } from './types'

export function loginWithTelegram(initData: string, businessSlug: string): Promise<AuthResponse> {
  return apiRequest<AuthResponse>('/auth/telegram', {
    method: 'POST',
    body: JSON.stringify({ init_data: initData, business_slug: businessSlug }),
    auth: false,
    allowRefresh: false,
  })
}

export function loginDev(businessSlug: string): Promise<AuthResponse> {
  return apiRequest<AuthResponse>('/auth/dev', {
    method: 'POST',
    body: JSON.stringify({ business_slug: businessSlug }),
    auth: false,
    allowRefresh: false,
  })
}

export function getMe(): Promise<MeResponse> {
  return apiRequest<MeResponse>('/auth/me')
}

export function refreshSession(refreshToken: string): Promise<AuthResponse> {
  return apiRequest<AuthResponse>('/auth/refresh', {
    method: 'POST',
    body: JSON.stringify({ refresh_token: refreshToken }),
    auth: false,
    allowRefresh: false,
  })
}

export function logoutSession(refreshToken: string): Promise<void> {
  return apiRequest<void>('/auth/logout', {
    method: 'POST',
    body: JSON.stringify({ refresh_token: refreshToken }),
    auth: false,
    allowRefresh: false,
  })
}
