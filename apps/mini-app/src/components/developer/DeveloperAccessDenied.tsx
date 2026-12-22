import { ArrowLeft, ShieldAlert } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { useAuth } from '../../auth/context'
import { Button } from '../ui/Button'
import { PageHeader } from '../ui/PageHeader'

export function DeveloperAccessDenied() {
  const { refreshAccess } = useAuth()
  const navigate = useNavigate()
  const [checking, setChecking] = useState(false)
  const [message, setMessage] = useState<string | null>(null)

  const checkAccess = async () => {
    setChecking(true)
    setMessage(null)
    const allowed = await refreshAccess()
    setChecking(false)
    if (allowed) {
      window.location.reload()
      return
    }
    setMessage(
      'Сервер всё ещё не подтверждает роль MAIN_DEVELOPER. Проверьте Telegram ID в .env и перезапустите backend.',
    )
  }

  return (
    <div className="screen page-enter">
      <PageHeader title="Developer Panel" eyebrow="Платформа" back onBack={() => navigate('/')} />

      <div className="card px-5 py-8 text-center">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full border border-line text-white-72">
          <ShieldAlert size={22} strokeWidth={1.4} aria-hidden="true" />
        </div>
        <p className="eyebrow mt-5 text-faint">403</p>
        <h2 className="display-title mt-2 text-[28px] text-white">Доступ запрещён</h2>
        <p className="mt-3 text-[13px] leading-6 text-muted">
          Сервер не подтвердил роль MAIN_DEVELOPER для вашего Telegram ID.
        </p>
        <p className="mt-2 text-[11px] leading-5 text-faint">
          Если вы разработчик, проверьте, что ваш ID указан в MAIN_DEVELOPER_TELEGRAM_ID_1/2,
          backend перезапущен, а Mini App открыт заново.
        </p>

        {message ? (
          <p className="mt-4 rounded-control border border-line bg-elevated px-3 py-2 text-[11px] leading-5 text-white-72">
            {message}
          </p>
        ) : null}

        <div className="mt-5 space-y-2">
          <Button fullWidth loading={checking} onClick={() => void checkAccess()}>
            {checking ? 'Проверяем' : 'Проверить доступ'}
          </Button>
          <Link to="/" className="btn btn-secondary w-full">
            <ArrowLeft size={15} strokeWidth={1.5} aria-hidden="true" />В приложение
          </Link>
        </div>
      </div>
    </div>
  )
}
