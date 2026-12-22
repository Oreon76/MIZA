import { useMemo, useState, type ReactNode } from 'react'

import type { BusinessSummary } from '../api/types'
import { DEFAULT_BUSINESS_SLUG, parseTenantHint } from './resolve'
import { useTelegram } from '../telegram/useTelegram'
import { TenantContext } from './context'

export function TenantProvider({ children }: { children: ReactNode }) {
  const { bridge } = useTelegram()
  const hint = useMemo(() => parseTenantHint(bridge.startParam()), [bridge])
  const requestedSlug = hint.slug || DEFAULT_BUSINESS_SLUG
  const [slug, setSlug] = useState(requestedSlug)
  const [business, setBusiness] = useState<BusinessSummary | null>(null)

  const value = useMemo(
    () => ({
      requestedSlug,
      defaultSlug: DEFAULT_BUSINESS_SLUG,
      slug,
      action: hint.action,
      business,
      setSlug,
      setBusiness,
    }),
    [requestedSlug, slug, hint.action, business],
  )

  return <TenantContext.Provider value={value}>{children}</TenantContext.Provider>
}
