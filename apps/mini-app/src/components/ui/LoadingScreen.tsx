import { BrandMark } from './BrandMark'

export function LoadingScreen({ label = 'Загружаем MIZA' }: { label?: string }) {
  return (
    <div className="screen flex min-h-[100dvh] flex-col items-center justify-center gap-8">
      <BrandMark />
      <div className="flex items-center gap-3 text-[11px] font-bold uppercase tracking-[0.18em] text-faint">
        <span className="spinner" aria-hidden="true" />
        {label}
      </div>
    </div>
  )
}
