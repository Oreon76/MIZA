import { useQuery } from '@tanstack/react-query'
import { ChevronRight, Users } from 'lucide-react'
import { Link } from 'react-router-dom'

import { ApiError } from '../api/client'
import { getPublicMasters } from '../api/catalog'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { PortraitPlaceholder } from '../components/ui/PortraitPlaceholder'
import { Skeleton } from '../components/ui/Skeleton'
import { useTenant } from '../tenant/useTenant'

export function MastersPage() {
  const { slug } = useTenant()
  const query = useQuery({
    queryKey: ['masters', slug],
    queryFn: () => getPublicMasters(slug),
    enabled: Boolean(slug),
  })

  return (
    <div className="screen page-enter">
      <PageHeader title="Мастера" back />

      {query.isLoading ? (
        <div className="grid grid-cols-2 gap-3">
          {[0, 1].map((item) => (
            <Skeleton key={item} className="aspect-[4/5] w-full" />
          ))}
        </div>
      ) : query.isError ? (
        <ErrorState
          error={query.error instanceof ApiError ? query.error : null}
          onRetry={() => void query.refetch()}
        />
      ) : query.data?.length ? (
        <div className="space-y-3">
          {query.data.map((master, index) => (
            <Link
              key={master.id}
              to="/booking"
              className="card flex items-center gap-4 p-3 transition hover:border-line-strong"
            >
              <div className="h-24 w-20 shrink-0 overflow-hidden rounded-control border border-line bg-elevated">
                {master.photo_url ? (
                  <img
                    src={master.photo_url}
                    alt={master.name}
                    className="h-full w-full object-cover"
                    loading="lazy"
                  />
                ) : (
                  <PortraitPlaceholder
                    index={index}
                    className="h-full w-full rounded-none border-0"
                  />
                )}
              </div>
              <div className="min-w-0 flex-1">
                <h2 className="text-[16px] text-white">{master.name}</h2>
                {master.specialization ? (
                  <p className="mt-1 text-[12px] text-faint">{master.specialization}</p>
                ) : null}
                {master.bio ? (
                  <p className="mt-2 line-clamp-2 text-[12px] leading-5 text-ghost">{master.bio}</p>
                ) : null}
                <p className="mt-3 text-[11px] font-bold uppercase tracking-[0.08em] text-white-72">
                  Записаться
                </p>
              </div>
              <ChevronRight size={17} className="text-ghost" aria-hidden="true" />
            </Link>
          ))}
        </div>
      ) : (
        <EmptyState
          icon={Users}
          eyebrow="Команда"
          title="Мастера пока не добавлены"
          description="Барбершоп ещё не настроил команду. Загляните позже или свяжитесь с ним."
          action={
            <Link to="/contacts" className="btn btn-secondary w-full">
              Контакты барбершопа
            </Link>
          }
        />
      )}
    </div>
  )
}
