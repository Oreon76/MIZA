import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

interface EmptyStateProps {
  icon: LucideIcon
  eyebrow?: string
  title: string
  description: string
  action?: ReactNode
}

export function EmptyState({ icon: Icon, eyebrow, title, description, action }: EmptyStateProps) {
  return (
    <div className="card flex flex-col items-center px-6 py-10 text-center">
      <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-full border border-line bg-black/30 text-white-72">
        <Icon size={24} strokeWidth={1.5} aria-hidden="true" />
      </div>
      {eyebrow ? <p className="eyebrow mb-2 text-faint">{eyebrow}</p> : null}
      <h2 className="display-title text-[24px] text-white">{title}</h2>
      <p className="mt-3 max-w-[300px] text-[14px] leading-6 text-muted">{description}</p>
      {action ? <div className="mt-6 w-full max-w-[260px]">{action}</div> : null}
    </div>
  )
}
