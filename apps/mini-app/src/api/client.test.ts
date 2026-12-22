import { afterEach, describe, expect, it, vi } from 'vitest'

import { ApiError, apiRequest, setRefreshHandler } from './client'
import { loginWithTelegram, logoutSession, refreshSession } from './auth'
import { tokenStore } from '../services/token-store'
import { authResponse } from '../test/fixtures'

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  })
}

afterEach(() => {
  tokenStore.clear()
  setRefreshHandler(null)
})

describe('API client', () => {
  it('adds Authorization and request id to protected requests', async () => {
    tokenStore.set({ access_token: 'access-1', refresh_token: 'refresh-1' })
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true }))
    vi.stubGlobal('fetch', fetchMock)

    await apiRequest('/me')

    const [, options] = fetchMock.mock.calls[0]
    expect(options.headers.Authorization).toBe('Bearer access-1')
    expect(options.headers['X-Request-ID']).toEqual(expect.any(String))
  })

  it('parses problem+json into ApiError', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse(
          {
            code: 'BUSINESS_SUSPENDED',
            detail: 'Барбершоп временно недоступен.',
            request_id: 'req-1',
          },
          403,
        ),
      ),
    )

    await expect(apiRequest('/businesses/x')).rejects.toMatchObject({
      status: 403,
      code: 'BUSINESS_SUSPENDED',
      requestId: 'req-1',
    })
  })

  it('refreshes once on 401 and retries the request', async () => {
    tokenStore.set({ access_token: 'old', refresh_token: 'refresh-1' })
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ code: 'TOKEN_EXPIRED' }, 401))
      .mockResolvedValueOnce(jsonResponse({ ok: true }))
    vi.stubGlobal('fetch', fetchMock)
    let refreshes = 0
    setRefreshHandler(async () => {
      refreshes += 1
      tokenStore.set({ access_token: 'new', refresh_token: 'refresh-2' })
      return true
    })

    await expect(apiRequest('/me')).resolves.toEqual({ ok: true })
    expect(refreshes).toBe(1)
    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(fetchMock.mock.calls[1][1].headers.Authorization).toBe('Bearer new')
  })

  it('does not loop when refresh fails', async () => {
    tokenStore.set({ access_token: 'old', refresh_token: 'refresh-1' })
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ code: 'TOKEN_EXPIRED' }, 401)))
    setRefreshHandler(async () => false)

    await expect(apiRequest('/me')).rejects.toBeInstanceOf(ApiError)
  })

  it('maps network failure to NETWORK_ERROR', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('failed')))
    await expect(apiRequest('/me')).rejects.toMatchObject({
      code: 'NETWORK_ERROR',
      status: 0,
    })
  })

  it('calls auth endpoints with the expected payloads', async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(jsonResponse(authResponse)))
    vi.stubGlobal('fetch', fetchMock)

    await loginWithTelegram('signed', 'miza')
    const loginBody = JSON.parse(fetchMock.mock.calls[0][1].body)
    expect(loginBody).toEqual({ init_data: 'signed', business_slug: 'miza' })

    await refreshSession('refresh-1')
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({ refresh_token: 'refresh-1' })

    fetchMock.mockImplementationOnce(() => Promise.resolve(new Response(null, { status: 204 })))
    await logoutSession('refresh-1')
    expect(JSON.parse(fetchMock.mock.calls[2][1].body)).toEqual({ refresh_token: 'refresh-1' })
  })
})
