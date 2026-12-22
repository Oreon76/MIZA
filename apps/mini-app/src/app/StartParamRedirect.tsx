import { useEffect, useRef } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import { useTenant } from '../tenant/useTenant'

const ACTION_ROUTES: Record<string, string> = {
  book: '/booking',
  appointments: '/appointments',
  owner: '/profile',
  developer: '/developer',
}

export function StartParamRedirect() {
  const { action } = useTenant()
  const location = useLocation()
  const navigate = useNavigate()
  const applied = useRef(false)

  useEffect(() => {
    if (applied.current || location.pathname !== '/' || !action) return
    const destination = ACTION_ROUTES[action]
    if (!destination) return
    applied.current = true
    navigate(destination, { replace: true })
  }, [action, location.pathname, navigate])

  return null
}
