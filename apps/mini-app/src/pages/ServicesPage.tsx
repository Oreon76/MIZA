import { useQuery } from '@tanstack/react-query'
import { Scissors, Search } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'

import { ApiError } from '../api/client'
import { getPublicServices } from '../api/catalog'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { Skeleton } from '../components/ui/Skeleton'
import { useToast } from '../components/ui/toast-context'
import { formatPriceMinor } from '../services/format'
import { cx } from '../services/cx'
import { useTenant } from '../tenant/useTenant'

export function ServicesPage() {
  const { slug } = useTenant()
  const [category, setCategory] = useState('Все')
  const toast = useToast()
  const query = useQuery({
    queryKey: ['services', slug],
    queryFn: () => getPublicServices(slug),
    enabled: Boolean(slug),
  })

  const categories = useMemo(() => {
    const names = new Set(
      (query.data ?? [])
        .map((service) => service.category?.name)
        .filter((value): value is string => Boolean(value)),
    )
    return ['Все', ...names]
  }, [query.data])

  const services = useMemo(
    () =>
      (query.data ?? []).filter(
        (service) => category === 'Все' || service.category?.name === category,
      ),
    [category, query.data],
  )

  return (
    <div className="screen page-enter">
      <PageHeader
        title="Услуги"
        back
        right={
          <button
            type="button"
            className="flex h-11 w-11 items-center justify-center rounded-full border border-line text-white-72 transition hover:border-line-strong hover:text-white"
            aria-label="Поиск по услугам"
            onClick={() => toast.show('Поиск появится позже.')}
          >
            <Search size={19} strokeWidth={1.5} />
          </button>
        }
      />

      {query.isLoading ? (
        <div className="space-y-3">
          {[0, 1, 2].map((item) => (
            <Skeleton key={item} className="h-[112px] w-full" />
          ))}
        </div>
      ) : query.isError ? (
        <ErrorState
          error={query.error instanceof ApiError ? query.error : null}
          onRetry={() => void query.refetch()}
        />
      ) : services.length === 0 ? (
        <EmptyState
          icon={Scissors}
          eyebrow="Каталог"
          title={category === 'Все' ? 'Услуги пока не добавлены' : 'В этой категории пусто'}
          description="Барбершоп ещё не настроил каталог. Загляните позже или свяжитесь с ним."
          action={
            <Link to="/contacts" className="btn btn-secondary w-full">
              Связаться с барбершопом
            </Link>
          }
        />
      ) : (
        <>
          {categories.length > 1 ? (
            <div className="-mx-5 mb-5 flex gap-2 overflow-x-auto px-5 pb-1 [scrollbar-width:none]">
              {categories.map((item) => (
                <button
                  key={item}
                  type="button"
                  className={cx('chip', category === item && 'chip-active')}
                  aria-pressed={category === item}
                  onClick={() => setCategory(item)}
                >
                  {item}
                </button>
              ))}
            </div>
          ) : null}

          <div className="space-y-3">
            {services.map((service) => (
              <Link
                key={service.id}
                to={`/booking?service=${encodeURIComponent(service.id)}`}
                className="card flex items-center gap-4 p-3 transition hover:border-line-strong"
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
                  <p className="text-[16px] text-white">{service.name}</p>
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
                <span className="shrink-0 rounded-full border border-line px-2.5 py-1 text-[9px] font-bold uppercase tracking-[0.08em] text-white-72">
                  Выбрать
                </span>
              </Link>
            ))}
          </div>
        </>
      )}
    </div>
  )
}
