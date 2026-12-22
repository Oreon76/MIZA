import { apiRequest } from './client'
import type { DeveloperBusiness, DeveloperBusinessDetail, DeveloperOverview } from './types'

export function getDeveloperOverview(): Promise<DeveloperOverview> {
  return apiRequest<DeveloperOverview>('/developer/overview')
}

export function getDeveloperBusinesses(): Promise<DeveloperBusiness[]> {
  return apiRequest<DeveloperBusiness[]>('/developer/businesses')
}

export function getDeveloperBusiness(id: string): Promise<DeveloperBusinessDetail> {
  return apiRequest<DeveloperBusinessDetail>(`/developer/businesses/${id}`)
}
