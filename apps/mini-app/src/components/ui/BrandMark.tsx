import brandLogo from '../../assets/brand-logo.png'
import { cx } from '../../services/cx'

interface BrandMarkProps {
  size?: 'sm' | 'lg'
  className?: string
}

export function BrandMark({ size = 'lg', className }: BrandMarkProps) {
  if (size === 'sm') {
    return (
      <div className={cx('inline-flex', className)}>
        <img src={brandLogo} alt="" aria-hidden="true" className="h-12 w-12" />
      </div>
    )
  }
  return (
    <div className={cx('inline-flex', className)}>
      <img src={brandLogo} alt="" aria-hidden="true" className="h-auto w-[210px]" />
    </div>
  )
}
