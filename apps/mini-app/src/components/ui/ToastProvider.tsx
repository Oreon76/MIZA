import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'

import { ToastContext, type ToastContextValue } from './toast-context'

export function ToastProvider({ children }: { children: ReactNode }) {
  const [message, setMessage] = useState<string | null>(null)
  const timer = useRef<number | null>(null)

  const show = (next: string) => {
    setMessage(next)
    if (timer.current) window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setMessage(null), 3200)
  }

  useEffect(
    () => () => {
      if (timer.current) window.clearTimeout(timer.current)
    },
    [],
  )

  const value = useMemo<ToastContextValue>(() => ({ show }), [])

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        className="pointer-events-none fixed inset-x-0 z-[60] flex justify-center px-4"
        style={{
          bottom: 'calc(var(--nav-height) + 20px + var(--tg-safe-area-inset-bottom))',
        }}
        aria-live="polite"
        aria-atomic="true"
      >
        {message ? (
          <div className="pointer-events-auto max-w-[420px] rounded-control border border-line-strong bg-elevated px-4 py-3 text-[13px] text-white shadow-none">
            {message}
          </div>
        ) : null}
      </div>
    </ToastContext.Provider>
  )
}
