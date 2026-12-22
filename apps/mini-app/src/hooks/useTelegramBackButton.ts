import { useEffect } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import { useTelegram } from '../telegram/useTelegram'

const BACK_ROUTES = ['/services', '/masters', '/promos', '/contacts', '/notifications']

export function useTelegramBackButton(): void {
  const { bridge } = useTelegram()
  const location = useLocation()
  const navigate = useNavigate()

  useEffect(() => {
    const nested =
      location.pathname.startsWith('/appointments/') || location.pathname.startsWith('/developer/')
    if (!BACK_ROUTES.includes(location.pathname) && !nested) return undefined
    return bridge.showBackButton(() => navigate(-1))
  }, [bridge, location.pathname, navigate])
}
