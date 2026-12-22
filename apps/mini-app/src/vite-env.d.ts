/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string
  readonly VITE_DEFAULT_BUSINESS_SLUG?: string
  readonly VITE_TELEGRAM_MOCK?: string
  readonly VITE_TELEGRAM_BOT_URL?: string
  readonly VITE_APP_VERSION?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
