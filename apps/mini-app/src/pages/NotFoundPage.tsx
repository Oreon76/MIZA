import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'

import { BrandMark } from '../components/ui/BrandMark'

export function NotFoundPage() {
  return (
    <div className="screen flex min-h-[100dvh] flex-col items-center justify-center text-center">
      <BrandMark />
      <p className="eyebrow mt-10 text-faint">404</p>
      <h1 className="display-title mt-2 text-[30px] text-white">Страница не найдена</h1>
      <p className="mt-3 max-w-[300px] text-[14px] leading-6 text-muted">
        Возможно, ссылка устарела. Вернитесь на главную.
      </p>
      <Link to="/" className="btn btn-primary mt-7">
        <ArrowLeft size={16} strokeWidth={1.5} />
        На главную
      </Link>
    </div>
  )
}
