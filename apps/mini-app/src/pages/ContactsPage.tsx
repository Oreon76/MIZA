import { useQuery } from '@tanstack/react-query'
import { Clock3, ExternalLink, MapPin, MessageCircle, Navigation, Phone } from 'lucide-react'

import { ApiError } from '../api/client'
import { getPublicBusiness } from '../api/business'
import type { BusinessHours } from '../api/types'
import { useAuth } from '../auth/context'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { Skeleton } from '../components/ui/Skeleton'
import { formatTime, formatWeekdayLong, todayWeekday } from '../services/format'
import { useTenant } from '../tenant/useTenant'
import { useTelegram } from '../telegram/useTelegram'

function hoursForDay(hours: BusinessHours[], weekday: number): string {
  const entries = hours.filter((entry) => entry.weekday === weekday)
  if (entries.length === 0) return 'Выходной'
  if (entries.every((entry) => entry.is_closed)) return 'Выходной'
  return entries
    .filter((entry) => !entry.is_closed)
    .map((entry) => `${formatTime(entry.starts_at)}–${formatTime(entry.ends_at)}`)
    .join(', ')
}

function phoneHref(phone: string): string {
  return `tel:${phone.replace(/[^\d+]/g, '')}`
}

export function ContactsPage() {
  const { slug } = useTenant()
  const { business } = useAuth()
  const { bridge } = useTelegram()
  const query = useQuery({
    queryKey: ['business', slug],
    queryFn: () => getPublicBusiness(slug),
    enabled: Boolean(slug),
    retry: 1,
  })

  const businessName = query.data?.name || business?.name || 'МИЗА'
  const address = query.data?.address
  const phone = query.data?.phone
  const telegram = query.data?.telegram_username?.replace(/^@/, '')
  const mapLink =
    query.data?.map_url ||
    (address ? `https://yandex.ru/maps/?text=${encodeURIComponent(address)}` : undefined)

  const openExternal = (url: string) => {
    bridge.haptic('light')
    if (bridge.isAvailable) bridge.openLink(url)
    else window.open(url, '_blank', 'noopener,noreferrer')
  }

  return (
    <div className="screen page-enter">
      <PageHeader title="Контакты" back />

      {query.isLoading ? (
        <div className="space-y-3">
          <Skeleton className="h-44 w-full" />
          <Skeleton className="h-20 w-full" />
          <Skeleton className="h-52 w-full" />
        </div>
      ) : query.isError ? (
        <ErrorState
          error={query.error instanceof ApiError ? query.error : null}
          onRetry={() => {
            void query.refetch()
          }}
        />
      ) : (
        <>
          <div className="relative h-44 overflow-hidden rounded-card border border-line bg-[#0e0e0f]">
            <div
              className="absolute inset-0 opacity-40"
              style={{
                backgroundImage:
                  'linear-gradient(rgba(255,255,255,.12) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,.12) 1px, transparent 1px)',
                backgroundSize: '28px 28px',
              }}
              aria-hidden="true"
            />
            <div
              className="absolute inset-0"
              style={{
                background:
                  'radial-gradient(ellipse at center, transparent 0%, rgba(8,8,8,.78) 78%)',
              }}
            />
            <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
              <MapPin size={34} strokeWidth={1.2} className="text-white" aria-hidden="true" />
              <p className="mt-3 max-w-[280px] px-6 text-[13px] leading-5 text-white-72">
                {address || 'Адрес уточняется'}
              </p>
            </div>
          </div>

          <section className="mt-5 space-y-1">
            <div className="flex items-start gap-3 px-1 py-3">
              <MapPin size={18} strokeWidth={1.5} className="mt-0.5 text-faint" />
              <div>
                <p className="text-[14px] text-white">{address || 'Адрес уточняется'}</p>
                <p className="mt-0.5 text-[11px] text-faint">{businessName}</p>
              </div>
            </div>
          </section>

          <section className="card mt-3 overflow-hidden" aria-labelledby="hours-title">
            <div className="flex items-center gap-2 border-b border-line px-4 py-3.5">
              <Clock3 size={17} strokeWidth={1.5} className="text-faint" aria-hidden="true" />
              <h2 id="hours-title" className="text-[14px] text-white">
                График работы
              </h2>
            </div>
            <div className="divide-y divide-line">
              {query.data?.hours.length ? (
                Array.from({ length: 7 }, (_, weekday) => {
                  const today = weekday === todayWeekday()
                  return (
                    <div
                      key={weekday}
                      className={`flex items-center justify-between px-4 py-3 ${
                        today ? 'bg-elevated' : ''
                      }`}
                    >
                      <span className={`text-[13px] ${today ? 'text-white' : 'text-muted'}`}>
                        {formatWeekdayLong(weekday)}
                      </span>
                      <span className={`mono text-[11px] ${today ? 'text-white' : 'text-faint'}`}>
                        {hoursForDay(query.data.hours, weekday)}
                      </span>
                    </div>
                  )
                })
              ) : (
                <p className="px-4 py-5 text-[13px] text-muted">График уточняется.</p>
              )}
            </div>
          </section>

          <div className="mt-5 space-y-2.5">
            {mapLink ? (
              <button
                type="button"
                className="btn btn-primary w-full"
                onClick={() => openExternal(mapLink)}
              >
                <Navigation size={16} strokeWidth={1.6} aria-hidden="true" />
                Построить маршрут
              </button>
            ) : null}

            {phone ? (
              <a href={phoneHref(phone)} className="card flex items-center gap-3 px-4 py-4">
                <Phone size={17} strokeWidth={1.5} className="text-faint" aria-hidden="true" />
                <span className="flex-1 text-[14px] text-white">{phone}</span>
                <ExternalLink size={15} strokeWidth={1.5} className="text-ghost" />
              </a>
            ) : (
              <div className="card flex items-center gap-3 px-4 py-4 text-faint">
                <Phone size={17} strokeWidth={1.5} aria-hidden="true" />
                <span className="text-[13px]">Телефон уточняется</span>
              </div>
            )}

            {telegram ? (
              <button
                type="button"
                className="card flex w-full items-center gap-3 px-4 py-4 text-left"
                onClick={() => openExternal(`https://t.me/${telegram}`)}
              >
                <MessageCircle
                  size={17}
                  strokeWidth={1.5}
                  className="text-faint"
                  aria-hidden="true"
                />
                <span className="flex-1 text-[14px] text-white">@{telegram}</span>
                <ExternalLink size={15} strokeWidth={1.5} className="text-ghost" />
              </button>
            ) : (
              <div className="card flex items-center gap-3 px-4 py-4 text-faint">
                <MessageCircle size={17} strokeWidth={1.5} aria-hidden="true" />
                <span className="text-[13px]">Telegram уточняется</span>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  )
}
