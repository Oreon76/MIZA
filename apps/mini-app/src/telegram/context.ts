import { createContext } from 'react'

import type { TelegramBridge } from './bridge'

export interface TelegramContextValue {
  bridge: TelegramBridge
}

export const TelegramContext = createContext<TelegramContextValue | null>(null)
