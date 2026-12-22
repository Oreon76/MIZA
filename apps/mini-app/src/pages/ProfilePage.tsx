import { useQuery } from '@tanstack/react-query'
import {
  Bell,
  CalendarDays,
  ChevronRight,
  Code2,
  History,
  LogOut,
  MessageCircle,
  Scissors,
  Settings,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Link } from 'react-router-dom'

import { getAppointmentStats } from '../api/appointments'
import { useAuth } from '../auth/context'
import { APP_VERSION } from '../app/config'
import { Avatar } from '../components/ui/Avatar'
import { Button } from '../components/ui/Button'
import { PageHeader } from '../components/ui/PageHeader'
import { useToast } from '../components/ui/toast-context'
import { displayName } from '../services/format'
import { useTelegram } from '../telegram/useTelegram'

interface MenuRowProps {
  icon: LucideIcon
  label: string
  to?: string
  soon?: boolean
  onClick?: () => void
}

function MenuRow({ icon: Icon, label, to, soon, onClick }: MenuRowProps) {
  const content = (
    <>
      <span className="flex h-9 w-9 items-center justify-center rounded-full border border-line text-white-72">
        <Icon size={17} strokeWidth={1.5} aria-hidden="true" />
      </span>
      <span className="min-w-0 flex-1 text-[14px] text-white">{label}</span>
      {soon ? (
        <span className="mono text-[9px] font-bold uppercase tracking-[0.12em] text-ghost">
          скоро
        </span>
      ) : null}
      <ChevronRight size={17} strokeWidth={1.5} className="text-ghost" aria-hidden="true" />
    </>
  )

  if (to) {
    return (
      <Link to={to} className="flex min-h-14 items-center gap-3 px-4 py-2.5">
        {content}
      </Link>
    )
  }
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex min-h-14 w-full items-center gap-3 px-4 py-2.5 text-left"
    >
      {content}
    </button>
  )
}

function Stat({ value, label }: { value: string; label: string }) {
  return (
    <div className="flex flex-1 flex-col items-center px-2 py-3 text-center">
      <span className="display-title text-[22px] text-white">{value}</span>
      <span className="mt-0.5 text-[10px] font-bold uppercase tracking-[0.1em] text-faint">
        {label}
      </span>
    </div>
  )
}

export function ProfilePage() {
  const { user, business, logout, isDevPreview, isMainDeveloper } = useAuth()
  const toast = useToast()
  const { bridge } = useTelegram()

  const name = displayName(user?.first_name, user?.last_name)
  const username = user?.username ? `@${user.username}` : 'Telegram'

  const stats = useQuery({
    queryKey: ['appointment-stats', business?.id, user?.id],
    queryFn: getAppointmentStats,
    enabled: Boolean(user && business),
  })
  const appointmentsValue =
    typeof stats.data?.appointments === 'number' ? String(stats.data.appointments) : '—'
  const visitsValue = typeof stats.data?.visits === 'number' ? String(stats.data.visits) : '—'

  const soon = (label: string) => toast.show(`${label} появятся на следующем этапе.`)

  return (
    <div className="screen page-enter">
      <PageHeader title="Профиль" />

      <section className="flex flex-col items-center pb-6 text-center">
        <Avatar src={user?.photo_url} name={name} />
        <h2 className="display-title mt-4 text-[27px] text-white">{name}</h2>
        <p className="mt-1 text-[12px] text-faint">{username}</p>
        {business ? <p className="mt-3 text-[11px] text-ghost">{business.name}</p> : null}
      </section>

      <div className="card flex divide-x divide-line">
        <Stat value={appointmentsValue} label="Записей" />
        <Stat value={visitsValue} label="Посещений" />
        <Stat value="—" label="С нами" />
      </div>

      <div className="card mt-5 divide-y divide-line overflow-hidden">
        {isMainDeveloper ? <MenuRow icon={Code2} label="Developer Panel" to="/developer" /> : null}
        <MenuRow icon={CalendarDays} label="Мои записи" to="/appointments" />
        <MenuRow icon={History} label="История посещений" onClick={() => soon('История')} soon />
        <MenuRow icon={Scissors} label="Избранный мастер" onClick={() => soon('Избранные')} soon />
        <MenuRow icon={Settings} label="Настройки" onClick={() => soon('Настройки')} soon />
        <MenuRow icon={Bell} label="Уведомления" to="/notifications" />
        <MenuRow icon={MessageCircle} label="Связаться с нами" to="/contacts" />
      </div>

      {isDevPreview ? (
        <div className="mt-5 rounded-card border border-line bg-elevated px-4 py-4 text-[12px] leading-5 text-muted">
          Это preview без Telegram-авторизации. Профиль, токены и записи не считаются настоящими.
        </div>
      ) : (
        <Button
          variant="secondary"
          fullWidth
          className="mt-5"
          icon={<LogOut size={16} strokeWidth={1.5} />}
          onClick={() => {
            bridge.haptic('light')
            void logout().then(() => toast.show('Вы вышли. Откройте Mini App заново.'))
          }}
        >
          Выйти
        </Button>
      )}

      <p className="mono mt-7 text-center text-[10px] text-ghost">MIZA · {APP_VERSION}</p>
    </div>
  )
}
