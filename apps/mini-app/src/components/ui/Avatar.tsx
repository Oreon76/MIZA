import { cx } from '../../services/cx'

interface AvatarProps {
  src?: string | null
  name?: string
  size?: 'md' | 'lg'
}

function initials(name?: string): string {
  if (!name) return 'М'
  const parts = name.trim().split(/\s+/).slice(0, 2)
  return parts.map((part) => part[0]?.toUpperCase()).join('')
}

export function Avatar({ src, name, size = 'lg' }: AvatarProps) {
  const dimension = size === 'lg' ? 'h-20 w-20' : 'h-12 w-12'
  if (src) {
    return (
      <img
        src={src}
        alt={name ? `Фото ${name}` : 'Аватар'}
        className={cx(dimension, 'rounded-full border border-line object-cover')}
        referrerPolicy="no-referrer"
      />
    )
  }
  return (
    <div
      className={cx(
        dimension,
        'flex items-center justify-center rounded-full border border-line bg-elevated font-display text-[20px] text-white-72',
      )}
      aria-hidden="true"
    >
      {initials(name)}
    </div>
  )
}
