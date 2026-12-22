import type { ApiError } from '../api/client'
import type { AuthUser, BusinessSummary } from '../api/types'

export type AuthStatus = 'loading' | 'authenticated' | 'dev-preview' | 'unauthorized' | 'error'

export interface AuthContextValue {
  status: AuthStatus
  user: AuthUser | null
  business: BusinessSummary | null
  role: string
  businessRole: string
  isMainDeveloper: boolean
  error: ApiError | null
  isDevPreview: boolean
  retry: () => void
  refreshAccess: () => Promise<boolean>
  logout: () => Promise<void>
}
