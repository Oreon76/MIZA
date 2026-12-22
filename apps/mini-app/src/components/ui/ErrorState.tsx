import { RotateCcw, TriangleAlert } from 'lucide-react'

import type { ApiError } from '../../api/client'
import { Button } from './Button'

interface ErrorStateProps {
  error: ApiError | null
  onRetry?: () => void
  title?: string
}

export function ErrorState({
  error,
  onRetry,
  title = 'Не удалось загрузить данные',
}: ErrorStateProps) {
  return (
    <div className="card flex flex-col items-center px-6 py-10 text-center" role="alert">
      <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-full border border-line text-white-72">
        <TriangleAlert size={24} strokeWidth={1.5} aria-hidden="true" />
      </div>
      <p className="eyebrow mb-2 text-faint">Ошибка</p>
      <h2 className="display-title text-[24px] text-white">{title}</h2>
      <p className="mt-3 max-w-[300px] text-[14px] leading-6 text-muted">
        {error?.detail || 'Проверьте соединение и повторите попытку.'}
      </p>
      {error?.requestId ? (
        <p className="mono mt-3 text-[10px] text-ghost">ID: {error.requestId}</p>
      ) : null}
      {onRetry ? (
        <Button
          variant="secondary"
          size="sm"
          className="mt-6"
          icon={<RotateCcw size={15} strokeWidth={1.6} />}
          onClick={onRetry}
        >
          Повторить
        </Button>
      ) : null}
    </div>
  )
}
