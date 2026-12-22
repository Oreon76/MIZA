import type { Appointment, PublicMaster, PublicService, Slot } from '../../api/types'
import {
  formatAppointmentDate,
  formatAppointmentTime,
  formatPriceMinor,
} from '../../services/format'

export function BookingSummary({
  businessName,
  service,
  master,
  day,
  slot,
  timezone,
}: {
  businessName: string
  service: PublicService
  master: PublicMaster
  day: string
  slot: Slot
  timezone: string
}) {
  return (
    <div className="card divide-y divide-line">
      <div className="flex items-center justify-between px-4 py-3.5">
        <span className="text-[12px] text-faint">Барбершоп</span>
        <span className="text-[13px] text-white">{businessName}</span>
      </div>
      <div className="flex items-center justify-between px-4 py-3.5">
        <span className="text-[12px] text-faint">Услуга</span>
        <span className="text-right text-[13px] text-white">{service.name}</span>
      </div>
      <div className="flex items-center justify-between px-4 py-3.5">
        <span className="text-[12px] text-faint">Мастер</span>
        <span className="text-[13px] text-white">{master.name}</span>
      </div>
      <div className="flex items-center justify-between px-4 py-3.5">
        <span className="text-[12px] text-faint">Дата</span>
        <span className="text-[13px] text-white">
          {formatAppointmentDate(`${day}T12:00:00Z`, timezone)}
        </span>
      </div>
      <div className="flex items-center justify-between px-4 py-3.5">
        <span className="text-[12px] text-faint">Время</span>
        <span className="mono text-[13px] text-white">
          {formatAppointmentTime(slot.start_at, timezone)}
        </span>
      </div>
      <div className="flex items-center justify-between px-4 py-3.5">
        <span className="text-[12px] text-faint">Длительность</span>
        <span className="mono text-[13px] text-white">{service.duration_minutes} мин</span>
      </div>
      <div className="flex items-center justify-between px-4 py-3.5">
        <span className="text-[12px] text-faint">Стоимость</span>
        <span className="mono text-[14px] text-white">
          {formatPriceMinor(service.price_minor, service.currency)}
        </span>
      </div>
    </div>
  )
}

export function AppointmentSummary({ appointment }: { appointment: Appointment }) {
  return (
    <div className="card divide-y divide-line">
      <div className="px-4 py-4">
        <p className="eyebrow text-faint">Когда</p>
        <p className="mt-1 text-[15px] text-white">
          {formatAppointmentDate(appointment.start_at, appointment.business.timezone)}
        </p>
        <p className="mono mt-0.5 text-[14px] text-white-72">
          {formatAppointmentTime(appointment.start_at, appointment.business.timezone)}
          {' · '}
          {appointment.duration_minutes} мин
        </p>
      </div>
      <div className="px-4 py-4">
        <p className="eyebrow text-faint">Услуга</p>
        <p className="mt-1 text-[15px] text-white">{appointment.service.name}</p>
        <p className="mt-1 text-[12px] text-faint">Мастер: {appointment.master.name}</p>
      </div>
      <div className="flex items-center justify-between px-4 py-3.5">
        <span className="text-[12px] text-faint">Стоимость</span>
        <span className="mono text-[14px] text-white">
          {formatPriceMinor(appointment.price_minor, appointment.currency)}
        </span>
      </div>
      {appointment.business.address ? (
        <div className="px-4 py-3.5">
          <p className="eyebrow text-faint">Адрес</p>
          <p className="mt-1 text-[13px] text-white-72">{appointment.business.address}</p>
        </div>
      ) : null}
      {appointment.client_comment ? (
        <div className="px-4 py-3.5">
          <p className="eyebrow text-faint">Комментарий</p>
          <p className="mt-1 text-[13px] leading-5 text-white-72">{appointment.client_comment}</p>
        </div>
      ) : null}
    </div>
  )
}
