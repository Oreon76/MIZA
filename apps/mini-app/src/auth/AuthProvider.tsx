import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'

import { getMe, loginDev, loginWithTelegram, logoutSession, refreshSession } from '../api/auth'
import { ApiError, setRefreshHandler } from '../api/client'
import type { AuthResponse, AuthUser, BusinessSummary } from '../api/types'
import { tokenStore } from '../services/token-store'
import { useTenant } from '../tenant/useTenant'
import { tenantCandidates } from '../tenant/resolve'
import { useTelegram } from '../telegram/useTelegram'
import { AuthContext } from './context'
import type { AuthStatus } from './types'

export function AuthProvider({ children }: { children: ReactNode }) {
  const { bridge } = useTelegram()
  const { slug, setSlug, setBusiness: setTenantBusiness } = useTenant()
  const [status, setStatus] = useState<AuthStatus>('loading')
  const [user, setUser] = useState<AuthUser | null>(null)
  const [business, setBusiness] = useState<BusinessSummary | null>(null)
  const [role, setRole] = useState('CLIENT')
  const [businessRole, setBusinessRole] = useState('CLIENT')
  const [isMainDeveloper, setIsMainDeveloper] = useState(false)
  const [error, setError] = useState<ApiError | null>(null)
  const bootstrapped = useRef(false)

  const applySession = useCallback(
    (response: AuthResponse) => {
      tokenStore.set(response)
      setUser(response.user)
      setBusiness(response.business)
      setRole(response.role)
      setBusinessRole(response.business_role)
      setIsMainDeveloper(response.is_main_developer)
      setTenantBusiness(response.business)
      setSlug(response.business.slug)
    },
    [setSlug, setTenantBusiness],
  )

  const authenticate = useCallback(async () => {
    if (bridge.isMock) {
      setError(null)
      try {
        const response = await loginDev(slug || 'miza')
        applySession(response)
        setStatus('authenticated')
      } catch {
        setStatus('dev-preview')
      }
      return
    }
    const initData = bridge.initData()
    if (!initData) {
      setStatus('unauthorized')
      return
    }

    setStatus('loading')
    setError(null)
    const candidates = tenantCandidates(slug)
    for (const [index, candidate] of candidates.entries()) {
      try {
        const response = await loginWithTelegram(initData, candidate)
        applySession(response)
        setStatus('authenticated')
        return
      } catch (caught) {
        const apiError =
          caught instanceof ApiError
            ? caught
            : new ApiError('Не удалось авторизоваться.', { code: 'AUTH_FAILED' })

        if (apiError.code === 'BUSINESS_NOT_FOUND' && index < candidates.length - 1) {
          continue
        }
        setError(apiError)
        setStatus(apiError.status === 401 ? 'unauthorized' : 'error')
        return
      }
    }
  }, [applySession, bridge, slug])

  useEffect(() => {
    if (bootstrapped.current) return
    bootstrapped.current = true
    void authenticate()
  }, [authenticate])

  useEffect(() => {
    setRefreshHandler(async () => {
      const refreshToken = tokenStore.getRefresh()
      if (!refreshToken) return false
      try {
        const response = await refreshSession(refreshToken)
        applySession(response)
        return true
      } catch {
        tokenStore.clear()
        setUser(null)
        setBusiness(null)
        setRole('CLIENT')
        setBusinessRole('CLIENT')
        setIsMainDeveloper(false)
        setTenantBusiness(null)
        setStatus('unauthorized')
        return false
      }
    })
    return () => setRefreshHandler(null)
  }, [applySession, setTenantBusiness])

  const refreshAccess = useCallback(async () => {
    try {
      const me = await getMe()
      setUser(me.user)
      setBusiness(me.business)
      setRole(me.role)
      setBusinessRole(me.business_role)
      setIsMainDeveloper(me.is_main_developer)
      return me.is_main_developer
    } catch {
      return false
    }
  }, [])

  const logout = useCallback(async () => {
    const refreshToken = tokenStore.getRefresh()
    tokenStore.clear()
    setUser(null)
    setBusiness(null)
    setRole('CLIENT')
    setBusinessRole('CLIENT')
    setIsMainDeveloper(false)
    setTenantBusiness(null)
    setStatus('unauthorized')
    if (refreshToken) {
      try {
        await logoutSession(refreshToken)
      } catch {
        // Local logout still wins; the refresh family expires server-side.
      }
    }
  }, [setTenantBusiness])

  return (
    <AuthContext.Provider
      value={{
        status,
        user,
        business,
        role,
        businessRole,
        isMainDeveloper,
        error,
        isDevPreview: status === 'dev-preview',
        retry: () => {
          bootstrapped.current = true
          void authenticate()
        },
        refreshAccess,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}
