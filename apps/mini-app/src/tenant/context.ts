import { createContext } from 'react'

import type { BusinessSummary } from '../api/types'

export interface TenantContextValue {
  requestedSlug: string
  defaultSlug: string
  slug: string
  action: string | null
  business: BusinessSummary | null
  setSlug: (slug: string) => void
  setBusiness: (business: BusinessSummary | null) => void
}

export const TenantContext = createContext<TenantContextValue | null>(null)
