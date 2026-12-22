import type { ApiError } from '../api/client'
import { ErrorState } from '../components/ui/ErrorState'
import { BrandMark } from '../components/ui/BrandMark'

interface SessionErrorPageProps {
  error: ApiError | null
  onRetry: () => void
}

export function SessionErrorPage({ error, onRetry }: SessionErrorPageProps) {
  return (
    <div className="screen flex min-h-[100dvh] flex-col items-center justify-center">
      <BrandMark />
      <div className="mt-10 w-full">
        <ErrorState
          error={error}
          onRetry={onRetry}
          title={error?.code === 'BUSINESS_SUSPENDED' ? 'Барбершоп недоступен' : undefined}
        />
      </div>
      <p className="mt-5 text-center text-[11px] leading-5 text-ghost">
        Если ошибка повторяется, закройте Mini App и откройте его снова.
      </p>
    </div>
  )
}
