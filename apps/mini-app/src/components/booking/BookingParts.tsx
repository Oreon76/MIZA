import { CheckCircle2, Circle, Info } from 'lucide-react'

import type { PublicMaster, PublicService } from '../../api/types'
import { formatPriceMinor, masterReviewsLabel } from '../../services/format'

export function BookingProgress({ step }: { step: number }) {
  const current = Math.min(step, 5)
  return (
    <div
      className="mb-5"
      role="progressbar"
      aria-label={`Шаг ${current} из 5`}
      aria-valuemin={1}
      aria-valuemax={5}
      aria-valuenow={current}
    >
      <span className="eyebrow mb-2 block text-faint">Шаг {current} из 5</span>
      <div className="grid grid-cols-5 gap-1.5" aria-hidden="true">
        {[1, 2, 3, 4, 5].map((item) => (
          <span
            key={item}
            className={`h-2.5 w-full rounded-[3px] transition-colors duration-200 ${
              item <= current ? 'bg-white' : 'bg-white-24'
            }`}
          />
        ))}
      </div>
    </div>
  )
}

function MasterAvatar({ master, size = 48 }: { master: PublicMaster; size?: number }) {
  return (
    <div
      className="shrink-0 overflow-hidden rounded-control border border-line bg-elevated"
      style={{ width: size, height: size }}
    >
      {master.photo_url ? (
        <img
          src={master.photo_url}
          alt={master.name}
          className="h-full w-full object-cover"
          loading="lazy"
        />
      ) : (
        <div className="flex h-full w-full items-center justify-center text-[16px] text-white-72">
          {master.name.slice(0, 1)}
        </div>
      )}
    </div>
  )
}

export function MasterSummaryCard({
  master,
  onChange,
  onInfo,
}: {
  master: PublicMaster
  onChange: () => void
  onInfo: () => void
}) {
  return (
    <div className="card relative flex items-center gap-3 p-3">
      <button
        type="button"
        onClick={onChange}
        className="flex min-w-0 flex-1 items-center gap-3 pr-9 text-left"
        aria-label="Выбрать другого мастера"
      >
        <MasterAvatar master={master} />
        <span className="min-w-0 flex-1">
          <span className="block truncate text-[14px] text-white">{master.name}</span>
          {master.specialization ? (
            <span className="mt-0.5 block truncate text-[11px] text-faint">
              {master.specialization}
            </span>
          ) : null}
          <span className="mt-0.5 block truncate text-[11px] text-white-72">
            {masterReviewsLabel(master.rating_average, master.reviews_count)}
          </span>
        </span>
      </button>
      <button
        type="button"
        onClick={onInfo}
        className="absolute right-2 top-2 flex h-8 w-8 items-center justify-center rounded-full border border-line text-white-72 transition hover:border-line-strong hover:text-white"
        aria-label="Информация о мастере"
      >
        <Info size={15} strokeWidth={1.6} />
      </button>
    </div>
  )
}

export function ServiceOptionCard({
  service,
  selected,
  onSelect,
}: {
  service: PublicService
  selected: boolean
  onSelect: () => void
}) {
  return (
    <button
      type="button"
      onClick={onSelect}
      className={`card flex w-full items-center gap-4 p-3 text-left transition ${
        selected ? 'border-white' : 'hover:border-line-strong'
      }`}
      aria-pressed={selected}
    >
      {service.image_url ? (
        <div className="flex h-[88px] w-[88px] shrink-0 items-center justify-center overflow-hidden rounded-[14px] border border-line bg-elevated">
          <img
            src={service.image_url}
            alt=""
            className="h-full w-full object-cover"
            loading="lazy"
          />
        </div>
      ) : null}
      <div className="flex min-w-0 flex-1 flex-col justify-center">
        {service.category ? (
          <p className="eyebrow mb-1.5 text-ghost">{service.category.name}</p>
        ) : null}
        <div className="flex items-start justify-between gap-3">
          <h3 className="text-[16px] leading-5 text-white">{service.name}</h3>
          {selected ? (
            <CheckCircle2 size={18} className="shrink-0 text-white" aria-hidden="true" />
          ) : (
            <Circle size={18} className="shrink-0 text-ghost" aria-hidden="true" />
          )}
        </div>
        {service.description ? (
          <p className="mt-1 line-clamp-2 text-[12px] leading-5 text-faint">
            {service.description}
          </p>
        ) : null}
        <div className="mt-2 flex items-baseline gap-3">
          <span className="mono text-[13px] text-white">
            {formatPriceMinor(service.price_minor, service.currency, service.price_from)}
          </span>
          <span className="text-[11px] text-faint">{service.duration_minutes} мин</span>
        </div>
      </div>
    </button>
  )
}

export function MasterOptionCard({
  master,
  selected,
  onSelect,
  onInfo,
}: {
  master: PublicMaster
  selected: boolean
  onSelect: () => void
  onInfo: () => void
}) {
  return (
    <div
      className={`card flex w-full items-center gap-2 p-3 transition ${
        selected ? 'border-white' : 'hover:border-line-strong'
      }`}
    >
      <button
        type="button"
        onClick={onSelect}
        className="flex min-w-0 flex-1 items-center gap-4 text-left"
        aria-pressed={selected}
      >
        <div className="flex h-[88px] w-[88px] shrink-0 items-center justify-center overflow-hidden rounded-[14px] border border-line bg-elevated text-[18px] text-white-72">
          {master.photo_url ? (
            <img
              src={master.photo_url}
              alt={master.name}
              className="h-full w-full object-cover"
              loading="lazy"
            />
          ) : (
            master.name.slice(0, 1)
          )}
        </div>
        <div className="min-w-0 flex-1">
          <h3 className="text-[16px] text-white">{master.name}</h3>
          {master.specialization ? (
            <p className="mt-1 text-[12px] text-faint">{master.specialization}</p>
          ) : null}
          <p className="mt-1 text-[11px] text-white-72">
            {masterReviewsLabel(master.rating_average, master.reviews_count)}
          </p>
          {master.bio ? (
            <p className="mt-1 line-clamp-1 text-[11px] text-ghost">{master.bio}</p>
          ) : null}
        </div>
      </button>
      <button
        type="button"
        onClick={onInfo}
        className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-line text-white-72 transition hover:border-line-strong hover:text-white"
        aria-label="Информация о мастере"
      >
        <Info size={15} strokeWidth={1.6} />
      </button>
      {selected ? (
        <CheckCircle2 size={18} className="shrink-0 text-white" aria-hidden="true" />
      ) : (
        <Circle size={18} className="shrink-0 text-ghost" aria-hidden="true" />
      )}
    </div>
  )
}
