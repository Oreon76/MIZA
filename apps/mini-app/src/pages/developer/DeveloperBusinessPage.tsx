import { useQuery } from '@tanstack/react-query'
import { Building2, CalendarDays } from 'lucide-react'
import { useNavigate, useParams } from 'react-router-dom'

import { ApiError } from '../../api/client'
import { getDeveloperBusiness } from '../../api/developer'
import { DeveloperAccessDenied } from '../../components/developer/DeveloperAccessDenied'
import { ErrorState } from '../../components/ui/ErrorState'
import { PageHeader } from '../../components/ui/PageHeader'
import { Skeleton } from '../../components/ui/Skeleton'

const numberFormat = new Intl.NumberFormat('ru-RU')

const STATUS_LABELS: Record<string, string> = {
  active: 'Активен',
  suspended: 'Приостановлен',
  draft: 'Черновик',
}

function formatCreatedAt(value: string): string {
  return new Intl.DateTimeFormat('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  }).format(new Date(value))
}

function formatMoney(minor: number, currency: string): string {
  return new Intl.NumberFormat('ru-RU', {
    style: 'currency',
    currency,
    maximumFractionDigits: 0,
  }).format(minor / 100)
}

function Metric({
  label,
  value,
  format,
}: {
  label: string
  value: number
  format?: (value: number) => string
}) {
  return (
    <div className="card px-4 py-4">
      <p className="text-[10px] font-bold uppercase tracking-[0.12em] text-faint">{label}</p>
      <p className="mono mt-2 text-[24px] leading-none text-white">
        {format ? format(value) : numberFormat.format(value)}
      </p>
    </div>
  )
}

function Row({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="flex items-start justify-between gap-4 border-b border-line px-4 py-3 last:border-0">
      <span className="text-[12px] text-faint">{label}</span>
      <span
        className={`max-w-[65%] text-right text-[12px] text-white ${mono ? 'mono break-all' : ''}`}
      >
        {value}
      </span>
    </div>
  )
}

export function DeveloperBusinessPage() {
  const { businessId = '' } = useParams()
  const navigate = useNavigate()
  const query = useQuery({
    queryKey: ['developer-business', businessId],
    queryFn: () => getDeveloperBusiness(businessId),
    enabled: Boolean(businessId),
  })

  if (query.error instanceof ApiError && query.error.status === 403) {
    return <DeveloperAccessDenied />
  }

  const header = <PageHeader title="Барбершоп" back onBack={() => navigate('/developer')} />

  if (query.isLoading) {
    return (
      <div className="screen">
        {header}
        <div className="space-y-3">
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-40 w-full" />
        </div>
      </div>
    )
  }

  if (query.isError || !query.data) {
    return (
      <div className="screen">
        {header}
        <ErrorState
          error={query.error instanceof ApiError ? query.error : null}
          onRetry={() => void query.refetch()}
          title="Барбершоп не найден"
        />
      </div>
    )
  }

  return (
    <div className="screen page-enter">
      {header}

      <div className="space-y-6">
        <section className="card px-5 py-5">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex min-w-0 items-start gap-3">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-line text-white-72">
                <Building2 size={18} strokeWidth={1.5} aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p className="eyebrow text-faint">Барбершоп</p>
                <h2 className="display-title mt-1 text-[28px] text-white md:text-[34px]">
                  {query.data.name}
                </h2>
                <p className="mono mt-1 text-[11px] text-ghost">@{query.data.slug}</p>
              </div>
            </div>
            <span className="inline-flex rounded-full border border-line px-3 py-1 text-[9px] font-bold uppercase tracking-[0.1em] text-white-72">
              {STATUS_LABELS[query.data.status] ?? query.data.status}
            </span>
          </div>
        </section>

        <section aria-labelledby="developer-business-metrics">
          <h2
            id="developer-business-metrics"
            className="mb-3 flex items-center gap-2 text-[15px] text-white"
          >
            <CalendarDays size={16} strokeWidth={1.5} aria-hidden="true" />
            Записи
          </h2>
          <div className="grid grid-cols-2 gap-3">
            <Metric label="Всего" value={query.data.appointments_count} />
            <Metric label="Активные" value={query.data.active_appointments} />
            <Metric label="Отменённые" value={query.data.cancelled_appointments} />
            <Metric label="Завершённые" value={query.data.completed_appointments} />
            <Metric
              label="Выручка"
              value={query.data.revenue_minor}
              format={(value) => formatMoney(value, query.data.currency)}
            />
          </div>
        </section>

        <section className="grid gap-4">
          <div className="card overflow-hidden">
            <p className="border-b border-line px-4 py-3 text-[10px] font-bold uppercase tracking-[0.12em] text-faint">
              Системная информация
            </p>
            <Row label="ID tenant" value={query.data.id} mono />
            <Row label="Статус" value={STATUS_LABELS[query.data.status] ?? query.data.status} />
            <Row label="Timezone" value={query.data.timezone} mono />
            <Row label="Валюта" value={query.data.currency} mono />
            <Row label="Создан" value={formatCreatedAt(query.data.created_at)} />
          </div>

          <div className="card overflow-hidden">
            <p className="border-b border-line px-4 py-3 text-[10px] font-bold uppercase tracking-[0.12em] text-faint">
              Люди и каталог
            </p>
            <Row label="Пользователи" value={numberFormat.format(query.data.users_count)} />
            <Row label="Клиенты" value={numberFormat.format(query.data.clients_count)} />
            <Row label="Команда" value={numberFormat.format(query.data.members_count)} />
            <Row label="Услуги" value={numberFormat.format(query.data.services_count)} />
            <Row label="Мастера" value={numberFormat.format(query.data.masters_count)} />
          </div>
        </section>
      </div>
    </div>
  )
}
