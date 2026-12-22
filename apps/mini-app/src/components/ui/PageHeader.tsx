import { ArrowLeft } from 'lucide-react'
import { useNavigate } from 'react-router-dom'

import { cx } from '../../services/cx'

interface PageHeaderProps {
  title: string
  eyebrow?: string
  back?: boolean
  onBack?: () => void
  className?: string
  right?: React.ReactNode
}

export function PageHeader({
  title,
  eyebrow,
  back = false,
  onBack,
  className,
  right,
}: PageHeaderProps) {
  const navigate = useNavigate()
  return (
    <header className={cx('mb-6 flex items-start justify-between gap-4', className)}>
      <div className="flex items-start gap-3">
        {back ? (
          <button
            type="button"
            onClick={onBack ?? (() => navigate(-1))}
            className="-ml-2 mt-0.5 flex h-11 w-11 items-center justify-center rounded-full text-muted transition hover:text-white"
            aria-label="Назад"
          >
            <ArrowLeft size={21} strokeWidth={1.5} />
          </button>
        ) : null}
        <div>
          {eyebrow ? <p className="eyebrow mb-1.5 text-faint">{eyebrow}</p> : null}
          <h1 className="display-title text-[34px] text-white">{title}</h1>
        </div>
      </div>
      {right}
    </header>
  )
}
