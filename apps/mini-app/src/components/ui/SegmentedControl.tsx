import { useId } from 'react'

import { cx } from '../../services/cx'

interface SegmentedControlProps<T extends string> {
  value: T
  options: Array<{ value: T; label: string }>
  onChange: (value: T) => void
  label: string
}

export function SegmentedControl<T extends string>({
  value,
  options,
  onChange,
  label,
}: SegmentedControlProps<T>) {
  const id = useId()
  return (
    <div className="flex items-center gap-2" role="tablist" aria-label={label}>
      {options.map((option) => {
        const active = option.value === value
        return (
          <button
            key={option.value}
            id={`${id}-${option.value}`}
            role="tab"
            aria-selected={active}
            tabIndex={active ? 0 : -1}
            onClick={() => onChange(option.value)}
            onKeyDown={(event) => {
              if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return
              const index = options.findIndex((item) => item.value === option.value)
              const next =
                event.key === 'ArrowRight'
                  ? options[(index + 1) % options.length]
                  : options[(index - 1 + options.length) % options.length]
              onChange(next.value)
            }}
            className={cx(
              'min-h-10 rounded-full px-5 text-[12px] font-medium transition',
              active ? 'bg-white text-black' : 'text-muted hover:text-white',
            )}
          >
            {option.label}
          </button>
        )
      })}
    </div>
  )
}
