import { apiRequest } from './client'
import type { Availability, PublicMaster, PublicService } from './types'

export function getPublicServices(slug: string): Promise<PublicService[]> {
  return apiRequest<PublicService[]>(`/b/${encodeURIComponent(slug)}/services`, {
    auth: false,
    allowRefresh: false,
  })
}

export function getPublicMasters(slug: string, serviceId?: string): Promise<PublicMaster[]> {
  const query = serviceId ? `?service_id=${encodeURIComponent(serviceId)}` : ''
  return apiRequest<PublicMaster[]>(`/b/${encodeURIComponent(slug)}/masters${query}`, {
    auth: false,
    allowRefresh: false,
  })
}

export function getAvailability(
  slug: string,
  serviceId: string,
  masterId: string,
  dateFrom?: string,
  dateTo?: string,
): Promise<Availability> {
  const params = new URLSearchParams({
    service_id: serviceId,
    master_id: masterId,
  })
  if (dateFrom) params.set('from', dateFrom)
  if (dateTo) params.set('to', dateTo)
  return apiRequest<Availability>(
    `/b/${encodeURIComponent(slug)}/availability?${params.toString()}`,
    { auth: false, allowRefresh: false },
  )
}
