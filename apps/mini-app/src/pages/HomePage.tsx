import { ArrowUpRight, MapPin, Scissors, Tag, Users } from 'lucide-react'
import { Link } from 'react-router-dom'

import heroTeam from '../assets/hero-team.jpg'
import { BrandMark } from '../components/ui/BrandMark'
import { useTelegram } from '../telegram/useTelegram'

const tiles = [
  { to: '/services', label: 'Услуги', icon: Scissors },
  { to: '/masters', label: 'Мастера', icon: Users },
  { to: '/promos', label: 'Акции', icon: Tag },
  { to: '/contacts', label: 'Контакты', icon: MapPin },
]

export function HomePage() {
  const { bridge } = useTelegram()

  return (
    <section className="home-screen" aria-labelledby="home-title">
      <div className="hero">
        <img src={heroTeam} alt="" className="hero-photo" aria-hidden="true" />
        <div className="hero-content page-enter">
          <BrandMark className="-ml-4" />
          <h1 id="home-title" className="sr-only">
            МИЗА — барбершоп
          </h1>
          <p className="-ml-4 mt-6 max-w-[290px] border-y border-white/70 py-3 text-[21px] font-extrabold uppercase leading-[1.12] tracking-[-0.01em] text-white">
            Профессиональная
            <br />
            стрижка и уход
          </p>
        </div>

        <div className="hero-footer">
          <Link
            to="/booking"
            className="btn btn-primary w-full"
            onClick={() => bridge.haptic('light')}
          >
            Записаться на сеанс
            <ArrowUpRight size={17} strokeWidth={1.6} aria-hidden="true" />
          </Link>

          <div className="mt-4 grid grid-cols-4 gap-2.5">
            {tiles.map(({ to, label, icon: Icon }) => (
              <Link
                key={to}
                to={to}
                className="tile flex aspect-square flex-col items-center justify-center gap-2 px-1"
                onClick={() => bridge.haptic('selection')}
              >
                <Icon size={21} strokeWidth={1.4} aria-hidden="true" />
                <span className="text-[10px] leading-none text-white-72">{label}</span>
              </Link>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}
