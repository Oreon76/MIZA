import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, Scissors } from 'lucide-react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'

import { ApiError } from '../api/client'
import { getPublicMasters, getPublicServices } from '../api/catalog'
import type { PublicMaster } from '../api/types'
import type { BookingRouteState } from '../booking/draft'
import { Button } from '../components/ui/Button'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { Skeleton } from '../components/ui/Skeleton'
import { formatPriceMinor, masterReviewsLabel } from '../services/format'
import { useTenant } from '../tenant/useTenant'

function MasterIdentity({ master }: { master: PublicMaster }) {
  return (
    <section className="card flex items-center gap-4 p-4">
      <div className="flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded-[14px] border border-line bg-elevated text-[24px] text-white-72">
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
      <div className="min-w-0">
        <p className="eyebrow text-ghost">Мастер</p>
        <h1 className="display-title mt-1 text-[26px] text-white">{master.name}</h1>
        {master.specialization ? (
          <p className="mt-1 text-[12px] text-faint">{master.specialization}</p>
        ) : null}
        <p className="mt-1 text-[11px] text-white-72">
          {masterReviewsLabel(master.rating_average, master.reviews_count)}
        </p>
      </div>
    </section>
  )
}

export function MasterProfilePage() {
  const { masterId = '' } = useParams()
  const { slug } = useTenant()
  const navigate = useNavigate()
  const location = useLocation()
  const draft = (location.state as BookingRouteState | null)?.bookingDraft

  const masters = useQuery({
    queryKey: ['public-masters', slug],
    queryFn: () => getPublicMasters(slug),
    enabled: Boolean(slug),
  })
  const services = useQuery({
    queryKey: ['public-services', slug],
    queryFn: () => getPublicServices(slug),
    enabled: Boolean(slug),
  })

  const master = masters.data?.find((item) => item.id === masterId) ?? null
  const goBack = () => {
    navigate('/booking', {
      replace: true,
      state: draft ? ({ bookingDraft: draft } satisfies BookingRouteState) : undefined,
    })
  }

  const masterServices = master
    ? (master.services ?? []).map((name) => ({
        name,
        service: services.data?.find((item) => item.name === name) ?? null,
      }))
    : []

  return (
    <div className="screen page-enter">
      <PageHeader title="Мастер" back onBack={goBack} />

      {masters.isLoading ? (
        <div className="space-y-3">
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-8 w-2/3" />
          <Skeleton className="h-24 w-full" />
        </div>
      ) : masters.isError ? (
        <ErrorState
          error={masters.error instanceof ApiError ? masters.error : null}
          onRetry={() => void masters.refetch()}
        />
      ) : master ? (
        <>
          <MasterIdentity master={master} />

          {master.bio ? (
            <section className="card mt-5 px-4 py-4">
              <p className="eyebrow mb-2 text-faint">Описание</p>
              <p className="text-[13px] leading-5 text-muted">{master.bio}</p>
            </section>
          ) : null}

          <section className="card mt-4 px-4 py-4">
            <p className="eyebrow text-faint">Специализация</p>
            <p className="mt-2 text-[14px] text-white">{master.specialization ?? 'Мастер MIZA'}</p>
          </section>

          {masterServices.length > 0 ? (
            <section className="mt-5" aria-labelledby="master-services-title">
              <h2 id="master-services-title" className="mb-2 text-[15px] text-white">
                Услуги
              </h2>
              <div className="card divide-y divide-line">
                {masterServices.map(({ name, service }) => (
                  <div key={name} className="flex items-center gap-3 px-4 py-3">
                    <Scissors size={16} strokeWidth={1.4} className="shrink-0 text-faint" />
                    <div className="min-w-0 flex-1">
                      <p className="text-[13px] text-white">{name}</p>
                      {service ? (
                        <p className="mt-1 text-[11px] text-faint">
                          {formatPriceMinor(
                            service.price_minor,
                            service.currency,
                            service.price_from,
                          )}{' '}
                          · {service.duration_minutes} мин
                        </p>
                      ) : null}
                    </div>
                  </div>
                ))}
              </div>
            </section>
          ) : null}

          <Button
            fullWidth
            variant="secondary"
            className="mt-6"
            icon={<ArrowLeft size={16} strokeWidth={1.5} />}
            onClick={goBack}
          >
            Вернуться к записи
          </Button>
        </>
      ) : (
        <EmptyState
          icon={Scissors}
          eyebrow="Мастер"
          title="Мастер не найден"
          description="Возможно, карточка мастера устарела. Вернитесь к записи и выберите другого мастера."
          action={
            <Button fullWidth variant="secondary" onClick={goBack}>
              Вернуться к записи
            </Button>
          }
        />
      )}
    </div>
  )
}
