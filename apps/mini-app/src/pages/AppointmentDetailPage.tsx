import { useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarX2, ChevronRight, RotateCw } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { ApiError } from '../api/client'
import { cancelAppointment, getAppointment } from '../api/appointments'
import { AppointmentSummary } from '../components/booking/BookingSummary'
import { StatusBadge } from '../components/booking/AppointmentCard'
import { Button } from '../components/ui/Button'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { Sheet } from '../components/ui/Sheet'
import { Skeleton } from '../components/ui/Skeleton'
import { useToast } from '../components/ui/toast-context'
import { formatAppointmentDate } from '../services/format'
import { useTelegram } from '../telegram/useTelegram'

export function AppointmentDetailPage() {
  const { id = '' } = useParams()
  const queryClient = useQueryClient()
  const toast = useToast()
  const { bridge } = useTelegram()
  const [sheetOpen, setSheetOpen] = useState(false)
  const [reason, setReason] = useState('')
  const [cancelling, setCancelling] = useState(false)
  const [actionError, setActionError] = useState<ApiError | null>(null)

  const query = useQuery({
    queryKey: ['appointment', id],
    queryFn: () => getAppointment(id),
    enabled: Boolean(id),
  })

  const cancel = async () => {
    if (cancelling) return
    setCancelling(true)
    setActionError(null)
    try {
      await cancelAppointment(id, reason.trim() || null)
      bridge.haptic('success')
      setSheetOpen(false)
      toast.show('Запись отменена.')
      await queryClient.invalidateQueries({ queryKey: ['appointment', id] })
      await queryClient.invalidateQueries({ queryKey: ['appointments'] })
      await queryClient.invalidateQueries({ queryKey: ['appointment-stats'] })
    } catch (caught) {
      setActionError(
        caught instanceof ApiError
          ? caught
          : new ApiError('Не удалось отменить запись.', { code: 'CANCEL_FAILED' }),
      )
    } finally {
      setCancelling(false)
    }
  }

  if (query.isLoading) {
    return (
      <div className="screen">
        <PageHeader title="Запись" back />
        <Skeleton className="mb-3 h-20 w-full" />
        <Skeleton className="h-72 w-full" />
      </div>
    )
  }
  if (query.isError || !query.data) {
    return (
      <div className="screen">
        <PageHeader title="Запись" back />
        <ErrorState
          error={query.error instanceof ApiError ? query.error : null}
          onRetry={() => void query.refetch()}
          title="Запись не найдена"
        />
      </div>
    )
  }

  const appointment = query.data
  return (
    <div className="screen page-enter">
      <PageHeader title="Запись" back />
      <div className="mb-4 flex items-center justify-between">
        <StatusBadge status={appointment.status} />
        <span className="mono text-[11px] text-faint">
          {formatAppointmentDate(appointment.start_at, appointment.business.timezone)}
        </span>
      </div>
      <AppointmentSummary appointment={appointment} />

      {appointment.cancellation_reason ? (
        <div className="mt-4 rounded-control border border-line bg-elevated px-4 py-3">
          <p className="eyebrow mb-1 text-faint">Причина отмены</p>
          <p className="text-[13px] leading-5 text-white-72">{appointment.cancellation_reason}</p>
        </div>
      ) : null}

      {actionError ? (
        <div className="mt-4 rounded-control border border-line-strong bg-elevated px-4 py-3">
          <p className="text-[13px] leading-5 text-white-72">{actionError.detail}</p>
        </div>
      ) : null}

      {appointment.status === 'CONFIRMED' ? (
        <div className="mt-5 space-y-2.5">
          {appointment.can_reschedule ? (
            <Link
              to={`/appointments/${appointment.id}/reschedule`}
              className="btn btn-primary w-full"
            >
              <RotateCw size={16} strokeWidth={1.5} aria-hidden="true" />
              Перенести
            </Link>
          ) : null}
          {appointment.can_cancel ? (
            <Button
              variant="secondary"
              fullWidth
              icon={<CalendarX2 size={16} strokeWidth={1.5} />}
              onClick={() => setSheetOpen(true)}
            >
              Отменить запись
            </Button>
          ) : (
            <p className="px-2 text-center text-[11px] leading-5 text-faint">
              Изменить запись уже нельзя по правилам барбершопа. Свяжитесь с ним напрямую.
            </p>
          )}
        </div>
      ) : null}

      <Link
        to="/appointments"
        className="mt-5 flex items-center justify-center gap-1 text-[12px] text-faint"
      >
        Все записи
        <ChevronRight size={14} />
      </Link>

      <Sheet
        open={sheetOpen}
        onClose={() => {
          if (!cancelling) setSheetOpen(false)
        }}
        title="Отменить запись?"
        description="Слот снова станет доступен. Если отмена позже допустимого времени, сервер попросит связаться с барбершопом."
        footer={
          <div className="space-y-2">
            <Button
              variant="secondary"
              fullWidth
              loading={cancelling}
              onClick={() => void cancel()}
            >
              {cancelling ? 'Отменяем' : 'Подтвердить отмену'}
            </Button>
            <Button variant="ghost" fullWidth onClick={() => setSheetOpen(false)}>
              Оставить запись
            </Button>
          </div>
        }
      >
        <label className="block">
          <span className="eyebrow mb-2 block text-faint">Причина · необязательно</span>
          <textarea
            value={reason}
            onChange={(event) => setReason(event.target.value.slice(0, 500))}
            rows={3}
            className="w-full resize-none rounded-control border border-line bg-panel px-4 py-3 text-[14px] text-white outline-none focus:border-white"
            placeholder="Например, изменились планы"
          />
        </label>
      </Sheet>
    </div>
  )
}
