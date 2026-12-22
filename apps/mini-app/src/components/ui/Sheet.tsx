import { X } from 'lucide-react'
import { useEffect, type ReactNode } from 'react'

interface SheetProps {
  open: boolean
  title: string
  description?: string
  onClose: () => void
  children: ReactNode
  footer?: ReactNode
}

export function Sheet({ open, title, description, onClose, children, footer }: SheetProps) {
  useEffect(() => {
    if (!open) return undefined
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [open, onClose])

  if (!open) return null

  return (
    <div className="fixed inset-0 z-[70] flex items-end justify-center bg-black/75 px-3 pb-3">
      <button
        type="button"
        className="absolute inset-0 cursor-default"
        aria-label="Закрыть"
        onClick={onClose}
      />
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="sheet-title"
        className="relative w-full max-w-[480px] rounded-t-sheet border border-line bg-elevated px-5 pb-[calc(20px+var(--tg-safe-area-inset-bottom))] pt-3"
      >
        <div className="mx-auto mb-4 h-1 w-9 rounded-full bg-white-24" aria-hidden="true" />
        <div className="mb-4 flex items-start justify-between gap-4">
          <div>
            <h2 id="sheet-title" className="display-title text-[24px] text-white">
              {title}
            </h2>
            {description ? (
              <p className="mt-2 text-[13px] leading-5 text-muted">{description}</p>
            ) : null}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-line text-white-72"
            aria-label="Закрыть"
          >
            <X size={18} strokeWidth={1.5} />
          </button>
        </div>
        <div className="max-h-[60vh] overflow-y-auto">{children}</div>
        {footer ? <div className="mt-5">{footer}</div> : null}
      </section>
    </div>
  )
}
