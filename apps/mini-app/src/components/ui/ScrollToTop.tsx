import { useLayoutEffect } from 'react'
import { useLocation } from 'react-router-dom'

import { useTelegram } from '../../telegram/useTelegram'

export function ScrollToTop() {
  const { pathname } = useLocation()
  const { bridge } = useTelegram()

  useLayoutEffect(() => {
    if ('scrollRestoration' in history) {
      history.scrollRestoration = 'manual'
    }

    const reset = () => {
      window.scrollTo({ top: 0, left: 0, behavior: 'auto' })
      document.documentElement.scrollTop = 0
      document.body.scrollTop = 0
    }

    reset()
    // Telegram may restore the previous WebView scroll position after React mounts.
    const frame = window.requestAnimationFrame(reset)
    const unsubscribe = bridge.on('activated', reset)
    return () => {
      window.cancelAnimationFrame(frame)
      unsubscribe()
    }
  }, [bridge, pathname])

  return null
}
