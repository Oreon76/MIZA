import { useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, CalendarCheck2, CheckCircle2, Scissors, Users } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'

import { ApiError } from '../api/client'
import { createAppointment } from '../api/appointments'
import { getAvailability, getPublicMasters, getPublicServices } from '../api/catalog'
import type { Appointment, PublicMaster, PublicService, Slot } from '../api/types'
import { useAuth } from '../auth/context'
import type { BookingDraft, BookingRouteState, BookingStep } from '../booking/draft'
import {
  BookingProgress,
  MasterOptionCard,
  MasterSummaryCard,
  ServiceOptionCard,
} from '../components/booking/BookingParts'
import { BookingSummary } from '../components/booking/BookingSummary'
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
  todayIsoDate,
} from '../services/format'
import { monthsFromDays } from '../services/months'
import { useTelegram } from '../telegram/useTelegram'
import { useTenant } from '../tenant/useTenant'

type Step = BookingStep

const STEP_TITLES: Record<Step, string> = {
  1: 'Выберите мастера',
  2: 'Выберите услугу',
  3: 'Выберите дату',
  4: 'Выберите время',
  5: 'Подтверждение',
}

function newKey(): string {
  return crypto.randomUUID()
}

export function BookingPage() {
  const { slug } = useTenant()
  const { business } = useAuth()
  const { bridge } = useTelegram()
  const toast = useToast()
  const queryClient = useQueryClient()
  const location = useLocation()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const preselectedServiceId = searchParams.get('service')
  const restored = (location.state as BookingRouteState | null)?.bookingDraft

  const [step, setStep] = useState<Step>(restored?.step ?? 1)
  const [selectedService, setSelectedService] = useState<PublicService | null>(
    restored?.service ?? null,
  )
  const [master, setMaster] = useState<PublicMaster | null>(restored?.master ?? null)
  const [selectedDay, setSelectedDay] = useState<string | null>(restored?.selectedDay ?? null)
  const [selectedSlot, setSelectedSlot] = useState<Slot | null>(restored?.selectedSlot ?? null)
  const [comment, setComment] = useState(restored?.comment ?? '')
  const [idempotencyKey, setIdempotencyKey] = useState(restored?.idempotencyKey ?? newKey)
  const [created, setCreated] = useState<Appointment | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState<ApiError | null>(null)
  const [activeMonth, setActiveMonth] = useState<string | null>(restored?.activeMonth ?? null)

  const timezone = business?.timezone ?? 'UTC'
  const availabilityFrom = useMemo(() => todayIsoDate(timezone), [timezone])
  const availabilityTo = useMemo(() => addDaysIso(availabilityFrom, 31), [availabilityFrom])

  const services = useQuery({
    queryKey: ['booking-services', slug],
    queryFn: () => getPublicServices(slug),
    enabled: Boolean(slug),
  })
  const service =
    selectedService ?? services.data?.find((item) => item.id === preselectedServiceId) ?? null
  const masters = useQuery({
    queryKey: ['booking-masters', slug],
    queryFn: () => getPublicMasters(slug),
    enabled: Boolean(slug),
  })
  const visibleServices = useMemo(() => {
    const rows = services.data ?? []
    if (!master) return rows
    if (master.service_ids.length === 0) return rows
    const allowed = new Set(master.service_ids)
    return rows.filter((item) => allowed.has(item.id))
  }, [master, services.data])
  const availability = useQuery({
    queryKey: [
      'booking-availability',
      slug,
      service?.id,
      master?.id,
      availabilityFrom,
      availabilityTo,
    ],
    queryFn: () =>
      getAvailability(slug, service?.id ?? '', master?.id ?? '', availabilityFrom, availabilityTo),
    enabled: Boolean(slug && service && master && step >= 3),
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

  useEffect(() => {
    if (step === 1 || created) return undefined
    return bridge.showBackButton(() => setStep((value) => (value > 1 ? ((value - 1) as Step) : 1)))
  }, [bridge, step, created])

  const resetFromMaster = (value: PublicMaster) => {
    setMaster(value)
    setSelectedDay(null)
    setSelectedSlot(null)
    setIdempotencyKey(newKey())
    setSubmitError(null)
    setActiveMonth(null)
    const candidate =
      selectedService ?? services.data?.find((item) => item.id === preselectedServiceId) ?? null
    if (candidate && value.service_ids.includes(candidate.id)) {
      setSelectedService(candidate)
      setStep(3)
    } else {
      setSelectedService(null)
      setStep(2)
    }
    bridge.haptic('selection')
  }

  const resetFromService = (value: PublicService) => {
    setSelectedService(value)
    setSelectedDay(null)
    setSelectedSlot(null)
    setIdempotencyKey(newKey())
    setSubmitError(null)
    setActiveMonth(null)
    setStep(3)
    bridge.haptic('selection')
  }

  const chooseDay = (value: string) => {
    setSelectedDay(value)
    setSelectedSlot(null)
    setIdempotencyKey(newKey())
    setActiveMonth(value.slice(0, 7))
    setStep(4)
    bridge.haptic('selection')
  }

  const changeMonth = (month: string) => {
    setActiveMonth(month)
    if (selectedDay?.startsWith(month)) return
    setSelectedSlot(null)
    if (step === 4) {
      const firstAvailable = availability.data?.days.find(
        (item) => item.date.startsWith(month) && item.is_available,
      )
      if (firstAvailable) {
        setSelectedDay(firstAvailable.date)
        return
      }
      setStep(3)
    }
    setSelectedDay(null)
  }

  const changeMaster = () => {
    setStep(1)
    bridge.haptic('selection')
  }

  const openMasterProfile = (value: PublicMaster) => {
    const draft: BookingDraft = {
      service: selectedService ?? service,
      master,
      selectedDay,
      selectedSlot,
      step,
      activeMonth: currentMonth,
      comment,
      idempotencyKey,
    }
    navigate(`/masters/${value.id}`, {
      state: { bookingDraft: draft } satisfies BookingRouteState,
    })
  }

  const chooseSlot = (value: Slot) => {
    setSelectedSlot(value)
    setIdempotencyKey(newKey())
    setStep(5)
    bridge.haptic('selection')
  }

  const submit = async () => {
    if (!service || !master || !selectedSlot || submitting) return
    setSubmitting(true)
    setSubmitError(null)
    try {
      const appointment = await createAppointment(
        {
          service_id: service.id,
          master_id: master.id,
          start_at: selectedSlot.start_at,
          client_comment: comment.trim() || null,
        },
        idempotencyKey,
      )
      setCreated(appointment)
      bridge.haptic('success')
      await queryClient.invalidateQueries({ queryKey: ['appointments'] })
      await queryClient.invalidateQueries({ queryKey: ['appointment-stats'] })
      await queryClient.invalidateQueries({ queryKey: ['booking-availability'] })
    } catch (caught) {
      const error =
        caught instanceof ApiError
          ? caught
          : new ApiError('Не удалось создать запись.', { code: 'BOOKING_FAILED' })
      setSubmitError(error)
      if (error.code === 'SLOT_TAKEN' || error.code === 'SLOT_UNAVAILABLE') {
        setSelectedSlot(null)
        setStep(4)
        await availability.refetch()
      }
      toast.show(error.detail)
    } finally {
      setSubmitting(false)
    }
  }

  if (created) {
    return <BookingSuccess appointment={created} />
  }

  return (
    <div className="screen page-enter">
      <PageHeader title="Запись" />
      <BookingProgress step={step} />

      <div className="mb-5 flex items-center gap-3">
        {step > 1 ? (
          <button
            type="button"
            aria-label="Назад"
            onClick={() => setStep((value) => (value - 1) as Step)}
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-line text-white-72 transition hover:border-line-strong hover:text-white active:scale-95"
          >
            <ArrowLeft size={18} strokeWidth={1.5} />
          </button>
        ) : null}
        <h2 className="text-[17px] text-white">{STEP_TITLES[step]}</h2>
      </div>

      {master && (step === 3 || step === 4) ? (
        <div className="mb-4">
          <MasterSummaryCard
            master={master}
            onChange={changeMaster}
            onInfo={() => openMasterProfile(master)}
          />
        </div>
      ) : null}

      {step === 1 ? (
        masters.isPending ? (
          <div className="space-y-3">
            {[0, 1, 2].map((item) => (
              <Skeleton key={item} className="h-[112px] w-full" />
            ))}
          </div>
        ) : masters.isError ? (
          <ErrorState
            error={masters.error instanceof ApiError ? masters.error : null}
            onRetry={() => void masters.refetch()}
          />
        ) : masters.data?.length ? (
          <div className="space-y-3">
            {masters.data.map((item) => (
              <MasterOptionCard
                key={item.id}
                master={item}
                selected={master?.id === item.id}
                onSelect={() => resetFromMaster(item)}
                onInfo={() => openMasterProfile(item)}
              />
            ))}
          </div>
        ) : (
          <EmptyState
            icon={Users}
            title="Нет доступных мастеров"
            description="Барбершоп ещё не добавил мастеров. Загляните позже или свяжитесь с ним."
            action={
              <Link to="/contacts" className="btn btn-secondary w-full">
                Контакты
              </Link>
            }
          />
        )
      ) : null}

      {step === 2 ? (
        services.isLoading ? (
          <div className="space-y-3">
            {[0, 1, 2].map((item) => (
              <Skeleton key={item} className="h-[112px] w-full" />
            ))}
          </div>
        ) : services.isError ? (
          <ErrorState
            error={services.error instanceof ApiError ? services.error : null}
            onRetry={() => void services.refetch()}
          />
        ) : visibleServices.length ? (
          <div className="space-y-3">
            {visibleServices.map((item) => (
              <ServiceOptionCard
                key={item.id}
                service={item}
                selected={service?.id === item.id}
                onSelect={() => resetFromService(item)}
              />
            ))}
          </div>
        ) : (
          <EmptyState
            icon={Scissors}
            title="У мастера нет услуг"
            description="Для выбранного мастера пока не настроены услуги. Выберите другого мастера."
            action={
              <Button variant="secondary" fullWidth onClick={() => setStep(1)}>
                Другой мастер
              </Button>
            }
          />
        )
      ) : null}

      {step === 3 || step === 4 ? (
        availability.isLoading ? (
          <div className="flex gap-2">
            {[0, 1, 2, 3, 4].map((item) => (
              <Skeleton key={item} className="h-[60px] w-[48px] shrink-0" />
            ))}
          </div>
        ) : availability.isError ? (
          <ErrorState
            error={availability.error instanceof ApiError ? availability.error : null}
            onRetry={() => void availability.refetch()}
          />
        ) : availability.data ? (
          <div className={step === 4 ? 'space-y-4' : undefined}>
            <DateStrip
              days={visibleDays}
              selected={selectedDay}
              onSelect={(value) => chooseDay(value.date)}
              months={months}
              activeMonth={currentMonth}
              onMonthChange={changeMonth}
            />
            {step === 4 ? (
              day && day.slots.length ? (
                <SlotGrid
                  slots={day.slots}
                  selected={selectedSlot?.start_at ?? null}
                  onSelect={chooseSlot}
                  timezone={availability.data.timezone}
                />
              ) : (
                <EmptyState
                  icon={CalendarCheck2}
                  title="На этот день свободного времени нет"
                  description="Выберите другую дату или вернитесь к выбору мастера."
                  action={
                    <Button variant="secondary" fullWidth onClick={() => setStep(3)}>
                      Другая дата
                    </Button>
                  }
                />
              )
            ) : null}
          </div>
        ) : null
      ) : null}

      {step === 5 && service && master && selectedSlot && selectedDay && availability.data ? (
        <div className="space-y-5">
          <BookingSummary
            businessName={business?.name ?? 'МИЗА'}
            service={service}
            master={master}
            day={selectedDay}
            slot={selectedSlot}
            timezone={availability.data.timezone}
          />
          <label className="block">
            <span className="eyebrow mb-2 block text-faint">Комментарий · необязательно</span>
            <textarea
              value={comment}
              onChange={(event) => setComment(event.target.value.slice(0, 200))}
              maxLength={200}
              rows={3}
              placeholder="Например, короткая стрижка"
              className="w-full resize-none rounded-control border border-line bg-panel px-4 py-3 text-[14px] text-white outline-none placeholder:text-ghost focus:border-white"
            />
            <span className="mono mt-1 block text-right text-[10px] text-ghost">
              {comment.length}/200
            </span>
          </label>
          {submitError ? (
            <div className="rounded-control border border-line-strong bg-elevated px-4 py-3">
              <p className="text-[13px] leading-5 text-white-72">{submitError.detail}</p>
            </div>
          ) : null}
          <Button fullWidth loading={submitting} onClick={() => void submit()}>
            {submitting ? 'Создаём запись' : 'Подтвердить запись'}
          </Button>
          <p className="text-center text-[11px] leading-5 text-ghost">
            Запись появится после подтверждения сервером. Слот проверяется повторно.
          </p>
        </div>
      ) : null}
    </div>
  )
}

function BookingSuccess({ appointment }: { appointment: Appointment }) {
  const { bridge } = useTelegram()
  const formattedDate = formatAppointmentDate(appointment.start_at, appointment.business.timezone)
  const formattedTime = formatAppointmentTime(appointment.start_at, appointment.business.timezone)

  return (
    <div className="screen flex min-h-[100dvh] flex-col items-center justify-center text-center page-enter">
      <div className="flex h-20 w-20 items-center justify-center rounded-full border border-white-24">
        <CheckCircle2 size={44} strokeWidth={1.2} className="text-white" />
      </div>
      <p className="eyebrow mt-8 text-faint">Готово</p>
      <h1 className="display-title mt-2 max-w-[330px] text-[34px] text-white">Запись создана</h1>
      <p className="mt-4 max-w-[320px] text-[14px] leading-6 text-muted">
        {formattedDate}
        <br />
        <span className="mono text-white">{formattedTime}</span>
        {' · '}
        {appointment.service.name}
        <br />
        {appointment.master.name}
      </p>
      <div className="mt-8 w-full max-w-[320px] space-y-2.5">
        <Link
          to="/appointments"
          className="btn btn-primary w-full"
          onClick={() => bridge.haptic('light')}
        >
          Мои записи
        </Link>
        <Link to="/" className="btn btn-secondary w-full">
          На главную
        </Link>
      </div>
    </div>
  )
}
