import { useQuery } from '@tanstack/react-query'
import {
  ArrowLeft,
  Banknote,
  BarChart3,
  Building2,
  CalendarDays,
  ChevronRight,
  Users,
} from 'lucide-react'
import { Link } from 'react-router-dom'

import { ApiError } from '../../api/client'
import { getDeveloperBusinesses, getDeveloperOverview } from '../../api/developer'
import { DeveloperAccessDenied } from '../../components/developer/DeveloperAccessDenied'
import { ErrorState } from '../../components/ui/ErrorState'
import { PageHeader } from '../../components/ui/PageHeader'
import { Skeleton } from '../../components/ui/Skeleton'

const numberFormat = new Intl.NumberFormat('ru-RU')

function formatMoney(minor: number, currency: string): string {
  return new Intl.NumberFormat('ru-RU', {
    style: 'currency',
    currency,
    maximumFractionDigits: 0,
  }).format(minor / 100)
}

function formatStatsSince(value: string): string {
  return new Intl.DateTimeFormat('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value))
}

const STATUS_LABELS: Record<string, string> = {
  active: 'Активен',
  suspended: 'Приостановлен',
  draft: 'Черновик',
}

function Metric({
  label,
  value,
  hint,
  loading,
  format,
  wide,
}: {
  label: string
  value: number | undefined
  hint?: string
  loading: boolean
  format?: (value: number) => string
  wide?: boolean
}) {
  return (
    <div className={`card px-4 py-4 ${wide ? 'col-span-2' : ''}`}>
      <p className="text-[10px] font-bold uppercase tracking-[0.12em] text-faint">{label}</p>
      {loading ? (
        <Skeleton className="mt-2 h-8 w-20" />
      ) : (
        <p className="mono mt-2 text-[26px] leading-none text-white">
          {value === undefined ? '—' : format ? format(value) : numberFormat.format(value)}
        </p>
      )}
      {hint ? <p className="mt-2 text-[11px] leading-4 text-ghost">{hint}</p> : null}
    </div>
  )
}

function BusinessStatus({ status }: { status: string }) {
  return (
    <span className="inline-flex rounded-full border border-line px-2.5 py-1 text-[9px] font-bold uppercase tracking-[0.1em] text-white-72">
      {STATUS_LABELS[status] ?? status}
    </span>
  )
}

export function DeveloperDashboardPage() {
  const overview = useQuery({
    queryKey: ['developer-overview'],
    queryFn: getDeveloperOverview,
  })
  const businesses = useQuery({
    queryKey: ['developer-businesses'],
    queryFn: getDeveloperBusinesses,
  })

  const forbidden = [overview.error, businesses.error].some(
    (error) => error instanceof ApiError && error.status === 403,
  )
  if (forbidden) return <DeveloperAccessDenied />

  return (
    <div className="screen page-enter">
      <PageHeader title="Developer Panel" eyebrow="Платформа" />
      <p className="mb-2 max-w-[420px] text-[13px] leading-6 text-muted">
        Системная статистика всех подключённых барбершопов. Доступ определяется на сервере по
        Telegram ID главного разработчика.
      </p>
      {overview.data?.stats_since ? (
        <p className="mb-4 max-w-[420px] text-[11px] leading-5 text-faint">
          Новый отсчёт с {formatStatsSince(overview.data.stats_since)}. Старые данные не удалены, но
          скрыты из статистики.
        </p>
      ) : null}
      <Link
        to="/"
        className="mb-6 inline-flex items-center gap-1.5 text-[11px] text-faint transition hover:text-white"
      >
        <ArrowLeft size={13} strokeWidth={1.5} aria-hidden="true" />В приложение
      </Link>

      <div className="space-y-8">
        <section aria-labelledby="developer-overview-title">
          <div className="mb-3 flex items-end justify-between gap-4">
            <h2
              id="developer-overview-title"
              className="flex items-center gap-2 text-[15px] text-white"
            >
              <BarChart3 size={16} strokeWidth={1.5} aria-hidden="true" />
              Общая статистика
            </h2>
          </div>
          {overview.isError ? (
            <ErrorState
              error={overview.error instanceof ApiError ? overview.error : null}
              onRetry={() => void overview.refetch()}
              title="Статистика недоступна"
            />
          ) : (
            <div className="grid grid-cols-2 gap-3">
              <Metric
                label="Барбершопы"
                value={overview.data?.businesses}
                loading={overview.isLoading}
              />
              <Metric
                label="Пользователи"
                value={overview.data?.users}
                loading={overview.isLoading}
              />
              <Metric
                label="Всего записей"
                value={overview.data?.appointments}
                hint="Без RESCHEDULED-заглушек"
                loading={overview.isLoading}
              />
              <Metric
                label="Активные"
                value={overview.data?.active_appointments}
                loading={overview.isLoading}
              />
              <Metric
                label="Отменённые"
                value={overview.data?.cancelled_appointments}
                loading={overview.isLoading}
              />
              <Metric
                label="Завершённые"
                value={overview.data?.completed_appointments}
                loading={overview.isLoading}
              />
              <Metric
                label="Выручка"
                value={overview.data?.revenue_minor}
                hint="Подтверждённые и завершённые записи"
                format={(value) => formatMoney(value, overview.data?.currency ?? 'RUB')}
                wide
                loading={overview.isLoading}
              />
            </div>
          )}
        </section>

        <section aria-labelledby="developer-businesses-title">
          <div className="mb-3 flex items-end justify-between gap-4">
            <div>
              <h2
                id="developer-businesses-title"
                className="flex items-center gap-2 text-[15px] text-white"
              >
                <Building2 size={16} strokeWidth={1.5} aria-hidden="true" />
                Барбершопы
              </h2>
              <p className="mt-1 text-[11px] text-faint">
                {businesses.data
                  ? `${numberFormat.format(businesses.data.length)} подключено`
                  : '—'}
              </p>
            </div>
          </div>

          {businesses.isError ? (
            <ErrorState
              error={businesses.error instanceof ApiError ? businesses.error : null}
              onRetry={() => void businesses.refetch()}
              title="Список барбершопов недоступен"
            />
          ) : businesses.isLoading ? (
            <div className="space-y-3">
              {[0, 1, 2].map((item) => (
                <Skeleton key={item} className="h-16 w-full" />
              ))}
            </div>
          ) : businesses.data?.length ? (
            <>
              <div className="space-y-3">
                {businesses.data.map((business) => (
                  <Link
                    key={business.id}
                    to={`/developer/businesses/${business.id}`}
                    className="card block px-4 py-4 transition hover:border-line-strong"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="truncate text-[14px] text-white">{business.name}</p>
                        <p className="mono mt-0.5 truncate text-[10px] text-ghost">
                          @{business.slug}
                        </p>
                      </div>
                      <BusinessStatus status={business.status} />
                    </div>
                    <p className="mono mt-3 truncate text-[10px] text-faint" title={business.id}>
                      {business.id}
                    </p>
                    <div className="mt-3 flex flex-wrap items-center gap-4 text-[11px] text-faint">
                      <span className="flex items-center gap-1.5">
                        <Users size={13} strokeWidth={1.5} aria-hidden="true" />
                        <span className="mono text-white-72">
                          {numberFormat.format(business.users_count)}
                        </span>
                      </span>
                      <span className="flex items-center gap-1.5">
                        <CalendarDays size={13} strokeWidth={1.5} aria-hidden="true" />
                        <span className="mono text-white-72">
                          {numberFormat.format(business.appointments_count)}
                        </span>
                      </span>
                      <span className="flex items-center gap-1.5">
                        <Banknote size={13} strokeWidth={1.5} aria-hidden="true" />
                        <span className="mono text-white-72">
                          {formatMoney(business.revenue_minor, business.currency)}
                        </span>
                      </span>
                      <ChevronRight
                        size={14}
                        strokeWidth={1.5}
                        className="ml-auto text-ghost"
                        aria-hidden="true"
                      />
                    </div>
                  </Link>
                ))}
              </div>
            </>
          ) : (
            <div className="card px-5 py-8 text-center">
              <p className="text-[13px] text-white">Барбершопов пока нет</p>
              <p className="mt-1 text-[11px] text-faint">Подключённые tenant появятся здесь.</p>
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
