import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bell, RotateCcw } from 'lucide-react'

import { ApiError } from '../api/client'
import {
  getNotificationHistory,
  getNotificationPreferences,
  patchNotificationPreferences,
} from '../api/notifications'
import type { NotificationPreferences } from '../api/types'
import { Button } from '../components/ui/Button'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { Skeleton } from '../components/ui/Skeleton'
import {
  formatAppointmentDate,
  formatAppointmentTime,
  notificationStatusLabel,
  notificationTypeLabel,
} from '../services/format'
import { useToast } from '../components/ui/toast-context'
import { useTelegram } from '../telegram/useTelegram'

function ToggleRow({
  title,
  description,
  checked,
  disabled,
  onChange,
}: {
  title: string
  description: string
  checked: boolean
  disabled?: boolean
  onChange: (next: boolean) => void
}) {
  return (
    <div className="flex items-center gap-4 px-4 py-4">
      <div className="min-w-0 flex-1">
        <p className={`text-[14px] ${disabled ? 'text-faint' : 'text-white'}`}>{title}</p>
        <p className="mt-1 text-[11px] leading-5 text-faint">{description}</p>
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-label={title}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={`relative h-7 w-12 shrink-0 rounded-full border transition ${
          checked ? 'border-white bg-white' : 'border-line bg-steel'
        } ${disabled ? 'cursor-not-allowed opacity-40' : ''}`}
      >
        <span
          className={`absolute top-0.5 h-5 w-5 rounded-full transition ${
            checked ? 'left-6 bg-black' : 'left-0.5 bg-white-48'
          }`}
        />
      </button>
    </div>
  )
}

export function NotificationsPage() {
  const queryClient = useQueryClient()
  const toast = useToast()
  const { bridge } = useTelegram()
  const preferences = useQuery({
    queryKey: ['notification-preferences'],
    queryFn: getNotificationPreferences,
  })
  const history = useQuery({
    queryKey: ['notification-history'],
    queryFn: getNotificationHistory,
  })
  const mutation = useMutation({
    mutationFn: (changes: Partial<NotificationPreferences>) =>
      patchNotificationPreferences(changes),
    onSuccess: (data) => {
      queryClient.setQueryData(['notification-preferences'], data)
      bridge.haptic('selection')
    },
    onError: (error) => {
      toast.show(error instanceof ApiError ? error.detail : 'Не удалось сохранить настройки.')
    },
  })

  const update = (changes: Partial<NotificationPreferences>) => {
    if (mutation.isPending) return
    mutation.mutate(changes)
  }

  return (
    <div className="screen page-enter">
      <PageHeader title="Уведомления" back />

      {preferences.isLoading ? (
        <div className="space-y-3">
          <Skeleton className="h-44 w-full" />
          <Skeleton className="h-32 w-full" />
        </div>
      ) : preferences.isError ? (
        <ErrorState
          error={preferences.error instanceof ApiError ? preferences.error : null}
          onRetry={() => void preferences.refetch()}
        />
      ) : preferences.data ? (
        <>
          <section className="card divide-y divide-line">
            <ToggleRow
              title="Напоминания о визите"
              description="Транзакционные сообщения от MIZA."
              checked={preferences.data.reminders_enabled}
              onChange={(next) => update({ reminders_enabled: next })}
            />
            <ToggleRow
              title="За 24 часа"
              description="Напомним накануне визита."
              checked={preferences.data.reminder_24h_enabled}
              disabled={!preferences.data.reminders_enabled}
              onChange={(next) => update({ reminder_24h_enabled: next })}
            />
            <ToggleRow
              title="За 2 часа"
              description="Короткое напоминание перед визитом."
              checked={preferences.data.reminder_2h_enabled}
              disabled={!preferences.data.reminders_enabled}
              onChange={(next) => update({ reminder_2h_enabled: next })}
            />
          </section>

          <section className="card mt-5 divide-y divide-line">
            <ToggleRow
              title="Сервисные сообщения"
              description="Подтверждения, отмены и переносы записи."
              checked={preferences.data.service_enabled}
              onChange={(next) => update({ service_enabled: next })}
            />
          </section>

          <p className="mt-3 px-1 text-[11px] leading-5 text-ghost">
            Рекламные сообщения в MIZA не отправляются. Если бот заблокирован, доставка
            приостанавливается.
          </p>
        </>
      ) : null}

      <section className="mt-7" aria-labelledby="notification-history-title">
        <div className="mb-3 flex items-baseline justify-between">
          <h2 id="notification-history-title" className="text-[15px] text-white">
            История
          </h2>
          <span className="mono text-[10px] text-faint">последние 50</span>
        </div>
        {history.isLoading ? (
          <Skeleton className="h-24 w-full" />
        ) : history.isError ? (
          <ErrorState
            error={history.error instanceof ApiError ? history.error : null}
            onRetry={() => void history.refetch()}
            title="История недоступна"
          />
        ) : history.data?.items.length ? (
          <div className="card divide-y divide-line">
            {history.data.items.map((item) => (
              <div key={item.id} className="flex items-start gap-3 px-4 py-3.5">
                <Bell size={16} strokeWidth={1.5} className="mt-0.5 text-faint" />
                <div className="min-w-0 flex-1">
                  <p className="text-[13px] text-white">{notificationTypeLabel(item.type)}</p>
                  <p className="mt-1 text-[11px] text-faint">
                    {formatAppointmentDate(item.scheduled_at, item.timezone)}
                    {' · '}
                    {formatAppointmentTime(item.scheduled_at, item.timezone)}
                  </p>
                </div>
                <span className="text-[10px] font-bold text-white-48">
                  {notificationStatusLabel(item.status)}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            icon={Bell}
            title="Пока нет уведомлений"
            description="Здесь появятся подтверждения и напоминания после первой записи."
          />
        )}
        {history.data?.items.length ? (
          <Button
            variant="ghost"
            size="sm"
            className="mt-2"
            icon={<RotateCcw size={14} />}
            onClick={() => void history.refetch()}
          >
            Обновить
          </Button>
        ) : null}
      </section>
    </div>
  )
}
