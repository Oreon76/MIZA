import { useEffect, useRef } from 'react'

import type { AvailabilityDay, Slot } from '../../api/types'
import { formatDayNumber, formatMonth, formatWeekdayShort } from '../../services/format'
import type { MonthOption } from '../../services/months'

export function MonthStrip({
  months,
  active,
  onChange,
}: {
  months: MonthOption[]
  active: string | null
  onChange: (month: string) => void
}) {
  const activeRef = useRef<HTMLButtonElement | null>(null)

  useEffect(() => {
    activeRef.current?.scrollIntoView?.({
      block: 'nearest',
      inline: 'center',
      behavior: 'smooth',
    })
  }, [active])

  return (
    <div className="-mx-5 flex gap-2 overflow-x-auto px-5 pb-2 [scrollbar-width:none] [touch-action:pan-x] [overscroll-behavior-x:contain]">
      {months.map((month) => {
        const isActive = month.key === active
        const shortLabel = month.label.replace(/\s+\d{4}.*$/, '')
        return (
          <button
            key={month.key}
            ref={isActive ? activeRef : undefined}
            type="button"
            onClick={() => onChange(month.key)}
            aria-pressed={isActive}
            className={`h-8 shrink-0 rounded-full border px-3 text-[11px] transition ${
              isActive
                ? 'border-white bg-white text-black'
                : 'border-line bg-panel text-white-72 hover:border-line-strong hover:text-white'
            }`}
          >
            {shortLabel}
          </button>
        )
      })}
    </div>
  )
}

export function DateStrip({
  days,
  selected,
  onSelect,
  months,
  activeMonth,
  onMonthChange,
}: {
  days: AvailabilityDay[]
  selected: string | null
  onSelect: (day: AvailabilityDay) => void
  months?: MonthOption[]
  activeMonth?: string | null
  onMonthChange?: (month: string) => void
}) {
  const selectedRef = useRef<HTMLButtonElement | null>(null)
  const activeLabel =
    months?.find((month) => month.key === activeMonth)?.label ??
    (days[0]?.date ? formatMonth(days[0].date) : null)

  useEffect(() => {
    selectedRef.current?.scrollIntoView?.({
      block: 'nearest',
      inline: 'center',
      behavior: 'smooth',
    })
  }, [selected, activeMonth])

  return (
    <section aria-labelledby="date-title">
      <div className="mb-2 flex items-baseline justify-between gap-4">
        <h2 id="date-title" className="text-[15px] text-white">
          Дата
        </h2>
        {activeLabel ? (
          <span className="text-[11px] leading-none text-faint">{activeLabel}</span>
        ) : null}
      </div>
      {months && months.length > 1 && activeMonth && onMonthChange ? (
        <MonthStrip months={months} active={activeMonth} onChange={onMonthChange} />
      ) : null}
      <div className="-mx-5 flex gap-2 overflow-x-auto px-5 pb-1 [scrollbar-width:none] [touch-action:pan-x] [overscroll-behavior-x:contain]">
        {days.map((day) => {
          const active = day.date === selected
          return (
            <button
              key={day.date}
              ref={active ? selectedRef : undefined}
              type="button"
              disabled={!day.is_available}
              aria-pressed={active}
              aria-label={`${formatWeekdayShort(day.date)} ${formatDayNumber(day.date)}`}
              onClick={() => onSelect(day)}
              className={`flex min-h-[60px] w-[48px] shrink-0 flex-col items-center justify-center gap-0.5 rounded-control border transition ${
                active
                  ? 'border-white bg-white text-black'
                  : day.is_available
                    ? 'border-line bg-panel text-white hover:border-line-strong'
                    : 'cursor-not-allowed border-transparent bg-elevated text-ghost'
              }`}
            >
              <span className="text-[9px] font-bold uppercase tracking-[0.06em]">
                {formatWeekdayShort(day.date)}
              </span>
              <span className="display-title text-[19px] leading-none">
                {formatDayNumber(day.date)}
              </span>
            </button>
          )
        })}
      </div>
      {days.length > 0 && days.every((day) => !day.is_available) ? (
        <p className="mt-2 text-[12px] leading-5 text-faint">В этом месяце свободных дат нет.</p>
      ) : null}
    </section>
  )
}

const GROUPS = [
  { label: 'Утро', from: 0, to: 12 },
  { label: 'День', from: 12, to: 17 },
  { label: 'Вечер', from: 17, to: 24 },
]

export function SlotGrid({
  slots,
  selected,
  onSelect,
  timezone,
}: {
  slots: Slot[]
  selected: string | null
  onSelect: (slot: Slot) => void
  timezone: string
}) {
  const formatter = new Intl.DateTimeFormat('ru-RU', {
    timeZone: timezone,
    hour: '2-digit',
    minute: '2-digit',
  })

  return (
    <div className="space-y-5">
      {GROUPS.map((group) => {
        const groupSlots = slots.filter((slot) => {
          const hour = Number(
            new Intl.DateTimeFormat('en-GB', {
              timeZone: timezone,
              hour: '2-digit',
              hour12: false,
            }).format(new Date(slot.start_at)),
          )
          return hour >= group.from && hour < group.to
        })
        if (groupSlots.length === 0) return null
        return (
          <section key={group.label}>
            <p className="eyebrow mb-2 text-faint">{group.label}</p>
            <div className="grid grid-cols-3 gap-2">
              {groupSlots.map((slot) => {
                const active = slot.start_at === selected
                return (
                  <button
                    key={slot.start_at}
                    type="button"
                    aria-pressed={active}
                    onClick={() => onSelect(slot)}
                    className={`mono min-h-11 rounded-control border text-[13px] transition ${
                      active
                        ? 'border-white bg-white text-black'
                        : 'border-line bg-panel text-white hover:border-line-strong'
                    }`}
                  >
                    {formatter.format(new Date(slot.start_at))}
                  </button>
                )
              })}
            </div>
          </section>
        )
      })}
    </div>
  )
}
