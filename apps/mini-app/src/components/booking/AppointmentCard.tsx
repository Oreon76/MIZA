import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'

import type { Appointment } from '../../api/types'
import {
  formatAppointmentDate,
  formatAppointmentTime,
  formatPriceMinor,
  statusLabel,
} from '../../services/format'

export function StatusBadge({ status }: { status: string }) {
  return (
    <span className="rounded-full border border-line px-2.5 py-1 text-[9px] font-bold uppercase tracking-[0.1em] text-white-72">
      {statusLabel(status)}
    </span>
  )
}

export function AppointmentCard({ appointment }: { appointment: Appointment }) {
  const date = new Date(appointment.start_at)
  const day = new Intl.DateTimeFormat('ru-RU', {
    timeZone: appointment.business.timezone,
    day: 'numeric',
  }).format(date)
  const month = new Intl.DateTimeFormat('ru-RU', {
    timeZone: appointment.business.timezone,
    month: 'short',
  })
    .format(date)
    .replace('.', '')

  return (
    <Link
      to={`/appointments/${appointment.id}`}
      className="card flex items-center gap-4 p-4 transition hover:border-line-strong"
    >
      <div className="flex w-12 shrink-0 flex-col items-center border-r border-line pr-3 text-center">
        <span className="display-title text-[24px] leading-none text-white">{day}</span>
        <span className="mt-1 text-[10px] font-bold uppercase tracking-[0.08em] text-faint">
          {month}
        </span>
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-start justify-between gap-2">
          <p className="truncate text-[14px] text-white">{appointment.service.name}</p>
          <StatusBadge status={appointment.status} />
        </div>
        <p className="mono mt-1 text-[12px] text-white-72">
          {formatAppointmentTime(appointment.start_at, appointment.business.timezone)}
        </p>
        <p className="mt-0.5 truncate text-[11px] text-faint">{appointment.master.name}</p>
      </div>
      <div className="flex shrink-0 flex-col items-end gap-2">
        <span className="mono text-[11px] text-white-72">
          {formatPriceMinor(appointment.price_minor, appointment.currency)}
        </span>
        <ChevronRight size={16} className="text-ghost" aria-hidden="true" />
      </div>
    </Link>
  )
}

export function AppointmentHistoryDate({ appointment }: { appointment: Appointment }) {
  return (
    <span className="text-[11px] text-faint">
      {formatAppointmentDate(appointment.start_at, appointment.business.timezone)}
    </span>
  )
}
