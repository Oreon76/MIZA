export interface TelegramWebAppUser {
  id: number
  first_name: string
  last_name?: string
  username?: string
  language_code?: string
  photo_url?: string
  is_premium?: boolean
  allows_write_to_pm?: boolean
}

export interface TelegramWebAppInitData {
  query_id?: string
  user?: TelegramWebAppUser
  start_param?: string
  auth_date?: number
  hash?: string
}

export interface TelegramSafeArea {
  top: number
  bottom: number
  left: number
  right: number
}

export interface TelegramBackButton {
  isVisible: boolean
  show(): void
  hide(): void
  onClick(callback: () => void): void
  offClick(callback: () => void): void
}

export interface TelegramMainButton {
  text: string
  isVisible: boolean
  show(): void
  hide(): void
  setText(text: string): void
  onClick(callback: () => void): void
  offClick(callback: () => void): void
  enable(): void
  disable(): void
  showProgress(leaveActive?: boolean): void
  hideProgress(): void
}

export interface TelegramWebApp {
  initData: string
  initDataUnsafe: TelegramWebAppInitData
  version: string
  platform: string
  colorScheme: 'light' | 'dark'
  themeParams: Record<string, string>
  viewportHeight: number
  viewportStableHeight: number
  isExpanded: boolean
  isActive: boolean
  safeAreaInset?: TelegramSafeArea
  contentSafeAreaInset?: TelegramSafeArea
  BackButton: TelegramBackButton
  MainButton: TelegramMainButton
  HapticFeedback: {
    impactOccurred(style: 'light' | 'medium' | 'heavy' | 'rigid' | 'soft'): void
    notificationOccurred(type: 'error' | 'success' | 'warning'): void
    selectionChanged(): void
  }
  ready(): void
  expand(): void
  close(): void
  setHeaderColor(color: string): void
  setBackgroundColor(color: string): void
  setBottomBarColor?(color: string): void
  isVersionAtLeast?(version: string): boolean
  onEvent(event: string, callback: () => void): void
  offEvent(event: string, callback: () => void): void
  openLink(url: string, options?: { try_instant_view?: boolean }): void
  openTelegramLink(url: string): void
  requestWriteAccess(callback: (granted: boolean) => void): void
}

declare global {
  interface Window {
    Telegram?: {
      WebApp?: TelegramWebApp
    }
  }
}

export {}
