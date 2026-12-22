import type {
  TelegramSafeArea,
  TelegramWebApp,
  TelegramWebAppInitData,
  TelegramWebAppUser,
} from '../types/telegram'

export type TelegramEvent =
  | 'themeChanged'
  | 'viewportChanged'
  | 'safeAreaChanged'
  | 'contentSafeAreaChanged'
  | 'activated'
  | 'deactivated'

export interface Viewport {
  height: number
  stableHeight: number
  isExpanded: boolean
  isActive: boolean
}

export interface MainButtonOptions {
  text: string
  onClick: () => void
  isEnabled?: boolean
  isLoading?: boolean
}

export interface TelegramBridge {
  readonly isAvailable: boolean
  readonly isMock: boolean
  initData(): string
  initDataUnsafe(): TelegramWebAppInitData | null
  startParam(): string | null
  user(): TelegramWebAppUser | null
  ready(): void
  expand(): void
  close(): void
  viewport(): Viewport
  safeArea(): TelegramSafeArea
  contentSafeArea(): TelegramSafeArea
  on(event: TelegramEvent, handler: () => void): () => void
  showBackButton(handler: () => void): () => void
  showMainButton(options: MainButtonOptions): () => void
  hideMainButton(): void
  haptic(type: 'selection' | 'light' | 'success' | 'error'): void
  openLink(url: string): void
  openTelegramLink(url: string): void
  requestWriteAccess(): Promise<boolean>
}

interface BridgeOptions {
  webApp?: TelegramWebApp
  mock?: boolean
}

const ZERO_AREA: TelegramSafeArea = { top: 0, bottom: 0, left: 0, right: 0 }

export function resolveAppHeight(stableHeight: number, visibleHeight: number): number {
  if (visibleHeight > 0 && stableHeight > 0) {
    return Math.min(stableHeight, visibleHeight)
  }
  return stableHeight > 0 ? stableHeight : visibleHeight
}

function safeCall(callback: () => void): void {
  try {
    callback()
  } catch {
    // Telegram Desktop and some WebView versions expose only part of the API.
  }
}

function readUrlStartParam(): string | null {
  if (typeof window === 'undefined') return null
  const params = new URLSearchParams(window.location.search)
  return params.get('tgWebAppStartParam') || params.get('startapp')
}

/**
 * Telegram launches Mini Apps with signed initData in the URL fragment
 * (`#tgWebAppData=...`). Reading it here keeps authentication working when
 * telegram.org is slow or blocked, or when Telegram Desktop injects the
 * WebApp object after our bundle has already started.
 */
function readLaunchInitData(): string {
  if (typeof window === 'undefined') return ''
  const hash = window.location.hash.replace(/^#/, '')
  if (!hash) return ''
  try {
    return new URLSearchParams(hash).get('tgWebAppData') || ''
  } catch {
    return ''
  }
}

function parseLaunchUser(initData: string): TelegramWebAppUser | null {
  try {
    const raw = new URLSearchParams(initData).get('user')
    if (!raw) return null
    const parsed: unknown = JSON.parse(raw)
    return parsed && typeof parsed === 'object' ? (parsed as TelegramWebAppUser) : null
  } catch {
    return null
  }
}

function parseLaunchStartParam(initData: string): string | null {
  try {
    return new URLSearchParams(initData).get('start_param') || null
  } catch {
    return null
  }
}

function createLaunchHashBridge(initData: string): TelegramBridge {
  return {
    isAvailable: true,
    isMock: false,
    initData: () => initData,
    initDataUnsafe: () => {
      const user = parseLaunchUser(initData)
      if (!user) return null
      return {
        user,
        start_param: parseLaunchStartParam(initData) ?? undefined,
      }
    },
    startParam: () => parseLaunchStartParam(initData) || readUrlStartParam(),
    user: () => parseLaunchUser(initData),
    ready: () => undefined,
    expand: () => undefined,
    close: () => undefined,
    viewport: () => ({
      height: typeof window === 'undefined' ? 844 : window.innerHeight,
      stableHeight: typeof window === 'undefined' ? 844 : window.innerHeight,
      isExpanded: true,
      isActive: true,
    }),
    safeArea: () => ZERO_AREA,
    contentSafeArea: () => ZERO_AREA,
    on: () => () => undefined,
    showBackButton: () => () => undefined,
    showMainButton: () => () => undefined,
    hideMainButton: () => undefined,
    haptic: () => undefined,
    openLink: () => undefined,
    openTelegramLink: () => undefined,
    requestWriteAccess: async () => false,
  }
}

export function createTelegramBridge(options: BridgeOptions = {}): TelegramBridge {
  const webApp =
    options.webApp ?? (typeof window === 'undefined' ? undefined : window.Telegram?.WebApp)
  const devPreview = import.meta.env.DEV && import.meta.env.VITE_TELEGRAM_MOCK !== '0'
  const mock = options.mock ?? devPreview
  const launchInitData = readLaunchInitData()
  const hasTelegramSession = Boolean(webApp?.initData || launchInitData)

  // The official script creates window.Telegram.WebApp in a normal browser too,
  // but without initData. In development that is a preview, not a real session.
  if (!webApp) {
    if (launchInitData) return createLaunchHashBridge(launchInitData)
    return createMockBridge(mock)
  }
  if (mock && !hasTelegramSession) {
    return createMockBridge(mock)
  }

  return {
    isAvailable: true,
    isMock: false,
    initData: () => webApp.initData || launchInitData,
    initDataUnsafe: () => webApp.initDataUnsafe ?? null,
    startParam: () => webApp.initDataUnsafe?.start_param || readUrlStartParam(),
    user: () => webApp.initDataUnsafe?.user ?? null,
    ready: () => {
      safeCall(() => webApp.ready())
      safeCall(() => webApp.expand())
      safeCall(() => webApp.setHeaderColor('#000000'))
      safeCall(() => webApp.setBackgroundColor('#080808'))
      safeCall(() => {
        if (webApp.isVersionAtLeast?.('7.10')) {
          webApp.setBottomBarColor?.('#000000')
        }
      })
    },
    expand: () => safeCall(() => webApp.expand()),
    close: () => safeCall(() => webApp.close()),
    viewport: () => ({
      height: webApp.viewportHeight || window.innerHeight,
      stableHeight: webApp.viewportStableHeight || window.innerHeight,
      isExpanded: Boolean(webApp.isExpanded),
      isActive: webApp.isActive !== false,
    }),
    safeArea: () => webApp.safeAreaInset ?? ZERO_AREA,
    contentSafeArea: () => webApp.contentSafeAreaInset ?? ZERO_AREA,
    on: (event, handler) => {
      safeCall(() => webApp.onEvent(event, handler))
      return () => safeCall(() => webApp.offEvent(event, handler))
    },
    showBackButton: (handler) => {
      safeCall(() => {
        webApp.BackButton.onClick(handler)
        webApp.BackButton.show()
      })
      return () =>
        safeCall(() => {
          webApp.BackButton.offClick(handler)
          webApp.BackButton.hide()
        })
    },
    showMainButton: ({ text, onClick, isEnabled = true, isLoading = false }) => {
      safeCall(() => {
        webApp.MainButton.setText(text)
        webApp.MainButton.onClick(onClick)
        webApp.MainButton.show()
        if (isEnabled) webApp.MainButton.enable()
        else webApp.MainButton.disable()
        if (isLoading) webApp.MainButton.showProgress(false)
        else webApp.MainButton.hideProgress()
      })
      return () =>
        safeCall(() => {
          webApp.MainButton.offClick(onClick)
          webApp.MainButton.hide()
        })
    },
    hideMainButton: () => safeCall(() => webApp.MainButton.hide()),
    haptic: (type) => {
      safeCall(() => {
        if (type === 'selection') webApp.HapticFeedback.selectionChanged()
        else if (type === 'success') webApp.HapticFeedback.notificationOccurred('success')
        else if (type === 'error') webApp.HapticFeedback.notificationOccurred('error')
        else webApp.HapticFeedback.impactOccurred('light')
      })
    },
    openLink: (url) => safeCall(() => webApp.openLink(url)),
    openTelegramLink: (url) => safeCall(() => webApp.openTelegramLink(url)),
    requestWriteAccess: () =>
      new Promise<boolean>((resolve) => {
        if (typeof webApp.requestWriteAccess !== 'function') {
          resolve(false)
          return
        }
        let settled = false
        const finish = (granted: boolean) => {
          if (settled) return
          settled = true
          resolve(granted)
        }
        safeCall(() => webApp.requestWriteAccess(finish))
      }),
  }
}

function createMockBridge(mock: boolean): TelegramBridge {
  return {
    isAvailable: false,
    isMock: mock,
    initData: () => '',
    initDataUnsafe: () => null,
    startParam: () => readUrlStartParam(),
    user: () => null,
    ready: () => undefined,
    expand: () => undefined,
    close: () => undefined,
    viewport: () => ({
      height: typeof window === 'undefined' ? 844 : window.innerHeight,
      stableHeight: typeof window === 'undefined' ? 844 : window.innerHeight,
      isExpanded: true,
      isActive: true,
    }),
    safeArea: () => ZERO_AREA,
    contentSafeArea: () => ZERO_AREA,
    on: () => () => undefined,
    showBackButton: () => () => undefined,
    showMainButton: () => () => undefined,
    hideMainButton: () => undefined,
    haptic: () => undefined,
    openLink: () => undefined,
    openTelegramLink: () => undefined,
    requestWriteAccess: async () => false,
  }
}
