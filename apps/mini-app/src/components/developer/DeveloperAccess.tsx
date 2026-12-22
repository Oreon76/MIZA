import { Outlet } from 'react-router-dom'

import { useAuth } from '../../auth/context'
import { DeveloperAccessDenied } from './DeveloperAccessDenied'

export function DeveloperAccess() {
  const { isMainDeveloper } = useAuth()

  if (!isMainDeveloper) {
    return <DeveloperAccessDenied />
  }
  return <Outlet />
}
