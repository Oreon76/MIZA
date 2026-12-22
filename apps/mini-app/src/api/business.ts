import { apiRequest } from './client'
import type { PublicBusiness } from './types'

export function getPublicBusiness(slug: string): Promise<PublicBusiness> {
  return apiRequest<PublicBusiness>(`/b/${encodeURIComponent(slug)}`, {
    auth: false,
    allowRefresh: false,
  })
}
