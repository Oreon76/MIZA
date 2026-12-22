import { useContext } from 'react'

import { TelegramContext, type TelegramContextValue } from './context'

export function useTelegram(): TelegramContextValue {
  const value = useContext(TelegramContext)
  if (!value) throw new Error('useTelegram must be used inside TelegramProvider')
  return value
}
