import { useEffect, useMemo, useState, type ReactNode } from 'react'

import { createTelegramBridge, resolveAppHeight } from './bridge'
import { TelegramContext } from './context'

export function TelegramProvider({ children }: { children: ReactNode }) {
  const [bridge] = useState(() => createTelegramBridge())

  useEffect(() => {
    bridge.ready()
    const root = document.documentElement
    const applyLayout = () => {
      const viewport = bridge.viewport()
      const safe = bridge.safeArea()
      const content = bridge.contentSafeArea()
      const visibleHeight =
        window.visualViewport?.height || window.innerHeight || viewport.height || 0
      const stableHeight = viewport.stableHeight || visibleHeight
      const appHeight = resolveAppHeight(stableHeight, visibleHeight)
      if (appHeight > 0) {
        root.style.setProperty('--tg-app-height', `${appHeight}px`)
      }
      root.style.setProperty('--tg-viewport-stable-height', `${stableHeight}px`)
      root.style.setProperty('--tg-safe-area-inset-top', `${safe.top}px`)
      root.style.setProperty('--tg-safe-area-inset-bottom', `${safe.bottom}px`)
      root.style.setProperty('--tg-content-safe-area-inset-top', `${content.top}px`)
      root.style.setProperty('--tg-content-safe-area-inset-bottom', `${content.bottom}px`)
    }
    applyLayout()
    const unsubscribeViewport = bridge.on('viewportChanged', applyLayout)
    const unsubscribeSafeArea = bridge.on('safeAreaChanged', applyLayout)
    const unsubscribeContent = bridge.on('contentSafeAreaChanged', applyLayout)
    window.visualViewport?.addEventListener('resize', applyLayout)
    return () => {
      unsubscribeViewport()
      unsubscribeSafeArea()
      unsubscribeContent()
      window.visualViewport?.removeEventListener('resize', applyLayout)
    }
  }, [bridge])

  const value = useMemo(() => ({ bridge }), [bridge])
  return <TelegramContext.Provider value={value}>{children}</TelegramContext.Provider>
}
