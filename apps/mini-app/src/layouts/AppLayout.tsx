import { Outlet } from 'react-router-dom'

import { StartParamRedirect } from '../app/StartParamRedirect'
import { BottomNav } from '../components/ui/BottomNav'
import { ScrollToTop } from '../components/ui/ScrollToTop'
import { DevPreviewBanner } from '../features/dev/DevPreviewBanner'
import { useTelegramBackButton } from '../hooks/useTelegramBackButton'
import { useAuth } from '../auth/context'

export function AppLayout() {
  const { isDevPreview } = useAuth()
  useTelegramBackButton()

  return (
    <div className="app-frame">
      <ScrollToTop />
      <StartParamRedirect />
      {isDevPreview ? <DevPreviewBanner /> : null}
      <main>
        <Outlet />
      </main>
      <BottomNav />
    </div>
  )
}
