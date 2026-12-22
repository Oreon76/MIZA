import { ArrowUpRight, MessageCircle } from 'lucide-react'

import { TELEGRAM_BOT_URL } from '../app/config'
import { useAuth } from '../auth/context'
import { BrandMark } from '../components/ui/BrandMark'
import { Button } from '../components/ui/Button'
import { useTelegram } from '../telegram/useTelegram'

export function UnauthorizedPage() {
  const { error } = useAuth()
  const { bridge } = useTelegram()

  const expired = error?.code.startsWith('INIT_DATA') || error?.code.startsWith('TOKEN')
  const message = expired
    ? 'Данные Telegram устарели. Закройте Mini App и откройте его снова.'
    : 'MIZA открывается внутри Telegram. Внешняя авторизация не используется.'

  return (
    <div className="screen flex min-h-[100dvh] flex-col items-center justify-center text-center">
      <BrandMark />
      <div className="mt-10 flex h-12 w-12 items-center justify-center rounded-full border border-line text-white-72">
        <MessageCircle size={22} strokeWidth={1.4} aria-hidden="true" />
      </div>
      <h1 className="display-title mt-5 max-w-[330px] text-[30px] text-white">
        Откройте MIZA через Telegram
      </h1>
      <p className="mt-3 max-w-[320px] text-[14px] leading-6 text-muted">{message}</p>

      {TELEGRAM_BOT_URL ? (
        <Button
          className="mt-7"
          icon={<ArrowUpRight size={16} strokeWidth={1.6} />}
          onClick={() => bridge.openTelegramLink(TELEGRAM_BOT_URL)}
        >
          Открыть бота
        </Button>
      ) : (
        <p className="mt-7 text-[11px] leading-5 text-ghost">
          Бот и публичный URL ещё не настроены.
        </p>
      )}
    </div>
  )
}
