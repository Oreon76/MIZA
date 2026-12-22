import { useQuery } from '@tanstack/react-query'
import { CalendarDays } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { ApiError } from '../api/client'
import { listAppointments } from '../api/appointments'
import { AppointmentCard } from '../components/booking/AppointmentCard'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { PageHeader } from '../components/ui/PageHeader'
import { SegmentedControl } from '../components/ui/SegmentedControl'
import { Skeleton } from '../components/ui/Skeleton'

type Tab = 'upcoming' | 'past'

const options: Array<{ value: Tab; label: string }> = [
  { value: 'upcoming', label: 'Предстоящие' },
  { value: 'past', label: 'История' },
]

export function AppointmentsPage() {
  const [tab, setTab] = useState<Tab>('upcoming')
  const query = useQuery({
    queryKey: ['appointments', tab],
    queryFn: () => listAppointments(tab),
    retry: 1,
  })

  return (
    <div className="screen page-enter">
      <PageHeader title="Мои записи" />

      <div className="mb-6">
        <SegmentedControl value={tab} options={options} onChange={setTab} label="Фильтр записей" />
      </div>

      {query.isLoading ? (
        <div className="space-y-3">
          {[0, 1, 2].map((item) => (
            <Skeleton key={item} className="h-[88px] w-full" />
          ))}
        </div>
      ) : query.isError ? (
        <ErrorState
          error={query.error instanceof ApiError ? query.error : null}
          onRetry={() => void query.refetch()}
        />
      ) : query.data?.items.length ? (
        <div className="space-y-3">
          {query.data.items.map((appointment) => (
            <AppointmentCard key={appointment.id} appointment={appointment} />
          ))}
        </div>
      ) : (
        <EmptyState
          icon={CalendarDays}
          eyebrow={tab === 'upcoming' ? 'Предстоящие' : 'История'}
          title="Пока нет записей"
          description={
            tab === 'upcoming'
              ? 'Выберите услугу и мастера — запись займёт несколько шагов.'
              : 'Завершённые визиты и отмены появятся здесь.'
          }
          action={
            tab === 'upcoming' ? (
              <Link to="/booking" className="btn btn-primary w-full">
                Записаться
              </Link>
            ) : (
              <Link to="/booking" className="btn btn-secondary w-full">
                Записаться снова
              </Link>
            )
          }
        />
      )}
    </div>
  )
}
