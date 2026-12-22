import { cx } from '../../services/cx'

export function Skeleton({ className }: { className?: string }) {
  return <div className={cx('skeleton rounded-card', className)} aria-hidden="true" />
}
