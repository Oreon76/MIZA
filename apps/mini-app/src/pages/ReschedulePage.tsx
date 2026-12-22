import { useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarCheck2 } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'

import { ApiError } from '../api/client'
import { getAppointment, rescheduleAppointment } from '../api/appointments'
import { getAvailability } from '../api/catalog'
import type { Slot } from '../api/types'
import { DateStrip, SlotGrid } from '../components/booking/SchedulePicker'
import { Button } from '../components/ui/Button'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { Skeleton } from '../components/ui/Skeleton'
import { useToast } from '../components/ui/toast-context'
import {
  addDaysIso,
  formatAppointmentDate,
  formatAppointmentTime,
  formatPriceMinor,
  todayIsoDate,
} from '../services/format'
import { monthsFromDays } from '../services/months'
import { useTelegram } from '../telegram/useTelegram'

export function ReschedulePage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const toast = useToast()
  const { bridge } = useTelegram()
  const [selectedDay, setSelectedDay] = useState<string | null>(null)
  const [selectedSlot, setSelectedSlot] = useState<Slot | null>(null)
  const [activeMonth, setActiveMonth] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<ApiError | null>(null)

  const appointmentQuery = useQuery({
    queryKey: ['appointment', id],
    queryFn: () => getAppointment(id),
    enabled: Boolean(id),
  })
  const appointment = appointmentQuery.data
  const timezone = appointment?.business.timezone ?? 'UTC'
  const availabilityFrom = useMemo(() => todayIsoDate(timezone), [timezone])
  const availabilityTo = useMemo(() => addDaysIso(availabilityFrom, 31), [availabilityFrom])
  const availability = useQuery({
    queryKey: [
      'reschedule-availability',
      appointment?.business.slug,
      appointment?.service.id,
      appointment?.master.id,
      availabilityFrom,
      availabilityTo,
    ],
    queryFn: () =>
      getAvailability(
        appointment?.business.slug ?? '',
        appointment?.service.id ?? '',
        appointment?.master.id ?? '',
        availabilityFrom,
        availabilityTo,
      ),
    enabled: Boolean(appointment),
    refetchOnMount: 'always',
  })

  const months = useMemo(() => monthsFromDays(availability.data?.days ?? []), [availability.data])
  const currentMonth =
    (activeMonth && months.some((month) => month.key === activeMonth) ? activeMonth : null) ??
    (selectedDay ? selectedDay.slice(0, 7) : null) ??
    months[0]?.key ??
    null
  const visibleDays = useMemo(
    () =>
      currentMonth
        ? (availability.data?.days ?? []).filter((item) => item.date.startsWith(currentMonth))
        : [],
    [availability.data, currentMonth],
  )
  const day = useMemo(
    () => availability.data?.days.find((item) => item.date === selectedDay) ?? null,
    [availability.data, selectedDay],
  )
  const changeMonth = (month: string) => {
    setActiveMonth(month)
    if (selectedDay?.startsWith(month)) return
    setSelectedDay(null)
    setSelectedSlot(null)
  }

  const submit = async () => {
    if (!selectedSlot || submitting) return
    setSubmitting(true)
    setError(null)
    try {
      const moved = await rescheduleAppointment(id, selectedSlot.start_at)
      bridge.haptic('success')
      toast.show('Запись перенесена.')
      await queryClient.invalidateQueries({ queryKey: ['appointments'] })
      await queryClient.invalidateQueries({ queryKey: ['appointment-stats'] })
      await queryClient.invalidateQueries({ queryKey: ['appointment', id] })
      navigate(`/appointments/${moved.id}`, { replace: true })
    } catch (caught) {
      const apiError =
        caught instanceof ApiError
          ? caught
          : new ApiError('Не удалось перенести запись.', { code: 'RESCHEDULE_FAILED' })
      setError(apiError)
      toast.show(apiError.detail)
      if (apiError.code === 'SLOT_TAKEN' || apiError.code === 'SLOT_UNAVAILABLE') {
        setSelectedSlot(null)
        await availability.refetch()
      }
    } finally {
      setSubmitting(false)
    }
  }

  if (appointmentQuery.isLoading) {
    return (
      <div className="screen">
        <PageHeader title="Перенести" back />
        <Skeleton className="mb-3 h-24 w-full" />
        <Skeleton className="h-40 w-full" />
      </div>
    )
  }
  if (appointmentQuery.isError || !appointment) {
    return (
      <div className="screen">
        <PageHeader title="Перенести" back />
        <ErrorState
          error={appointmentQuery.error instanceof ApiError ? appointmentQuery.error : null}
          onRetry={() => void appointmentQuery.refetch()}
          title="Запись не найдена"
        />
      </div>
    )
  }
  if (!appointment.can_reschedule) {
    return (
      <div className="screen">
        <PageHeader title="Перенести" back />
        <EmptyState
          icon={CalendarCheck2}
          title="Перенос недоступен"
          description="Эту запись уже нельзя перенести по правилам барбершопа. Свяжитесь с ним напрямую."
        />
      </div>
    )
  }

  return (
    <div className="screen page-enter">
      <PageHeader title="Перенести" back />
      <div className="card mb-5 px-4 py-4">
        <p className="eyebrow text-faint">Текущая запись</p>
        <p className="mt-1 text-[14px] text-white">
          {formatAppointmentDate(appointment.start_at, appointment.business.timezone)}
          {' · '}
          <span className="mono">
            {formatAppointmentTime(appointment.start_at, appointment.business.timezone)}
          </span>
        </p>
        <p className="mt-1 text-[12px] text-faint">
          {appointment.service.name} · {appointment.master.name}
        </p>
        <p className="mono mt-2 text-[12px] text-white-72">
          {formatPriceMinor(appointment.price_minor, appointment.currency)}
        </p>
      </div>

      {availability.isLoading ? (
        <div className="flex gap-2">
          {[0, 1, 2, 3].map((item) => (
            <Skeleton key={item} className="h-[60px] w-[48px] shrink-0" />
          ))}
        </div>
      ) : availability.isError ? (
        <ErrorState
          error={availability.error instanceof ApiError ? availability.error : null}
          onRetry={() => void availability.refetch()}
        />
      ) : availability.data ? (
        <div className="space-y-4">
          <DateStrip
            days={visibleDays}
            selected={selectedDay}
            onSelect={(value) => {
              setSelectedDay(value.date)
              setSelectedSlot(null)
              setActiveMonth(value.date.slice(0, 7))
              bridge.haptic('selection')
            }}
            months={months}
            activeMonth={currentMonth}
            onMonthChange={changeMonth}
          />
          {selectedDay ? (
            day && day.slots.length ? (
              <SlotGrid
                slots={day.slots}
                selected={selectedSlot?.start_at ?? null}
                onSelect={(value) => {
                  setSelectedSlot(value)
                  bridge.haptic('selection')
                }}
                timezone={availability.data.timezone}
              />
            ) : (
              <EmptyState
                icon={CalendarCheck2}
                title="На этот день свободного времени нет"
                description="Выберите другую дату."
              />
            )
          ) : null}
        </div>
      ) : null}

      {error ? (
        <div className="mt-4 rounded-control border border-line-strong bg-elevated px-4 py-3">
          <p className="text-[13px] leading-5 text-white-72">{error.detail}</p>
        </div>
      ) : null}

      <Button
        fullWidth
        className="mt-5"
        disabled={!selectedSlot}
        loading={submitting}
        onClick={() => void submit()}
      >
        {submitting ? 'Переносим' : 'Подтвердить перенос'}
      </Button>
      <p className="mt-3 text-center text-[11px] leading-5 text-ghost">
        Старая запись станет «Перенесена». Если новый слот занят, старая останется активной.
      </p>
    </div>
  )
}
