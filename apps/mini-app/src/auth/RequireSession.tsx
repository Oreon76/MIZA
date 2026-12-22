import type { ReactNode } from 'react'

import { useAuth } from './context'
import { LoadingScreen } from '../components/ui/LoadingScreen'
import { SessionErrorPage } from '../pages/SessionErrorPage'
import { UnauthorizedPage } from '../pages/UnauthorizedPage'

export function RequireSession({ children }: { children: ReactNode }) {
  const { status, error, retry } = useAuth()

  if (status === 'loading') return <LoadingScreen />
  if (status === 'unauthorized') return <UnauthorizedPage />
  if (status === 'error') return <SessionErrorPage error={error} onRetry={retry} />
  return <>{children}</>
}
