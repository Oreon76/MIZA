import { cx } from '../../services/cx'

interface PortraitPlaceholderProps {
  index?: number
  className?: string
}

export function PortraitPlaceholder({ index = 0, className }: PortraitPlaceholderProps) {
  const rotate = index % 2 === 0 ? '-3deg' : '4deg'
  return (
    <div
      className={cx(
        'relative overflow-hidden rounded-card border border-line bg-[#121214]',
        className,
      )}
      aria-hidden="true"
    >
      <div
        className="absolute inset-x-0 top-0 h-[72%] opacity-70"
        style={{
          transform: `rotate(${rotate}) scale(1.12)`,
          background:
            'radial-gradient(ellipse 42% 34% at 50% 34%, rgba(255,255,255,.2), transparent 70%), linear-gradient(180deg, transparent 45%, rgba(0,0,0,.85) 100%)',
        }}
      />
      <svg viewBox="0 0 200 250" className="absolute inset-0 h-full w-full" fill="none">
        <g stroke="rgba(255,255,255,.22)" strokeWidth="1.2">
          <path d="M100 76c18 0 32 15 32 34s-14 36-32 36-32-17-32-36 14-34 32-34z" />
          <path d="M58 226c4-45 21-68 42-68s38 23 42 68" />
          <path d="M74 68c8-18 44-26 59 4" opacity=".5" />
        </g>
      </svg>
      <div className="absolute inset-x-0 bottom-0 h-24 bg-linear-to-t from-[#0a0a0b] to-transparent" />
    </div>
  )
}
