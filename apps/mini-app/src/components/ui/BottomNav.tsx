import { NavLink } from 'react-router-dom'
import { CalendarDays, CalendarPlus, House, UserRound } from 'lucide-react'

const items = [
  { to: '/', label: 'Главная', icon: House, end: true },
  { to: '/booking', label: 'Запись', icon: CalendarPlus, end: false },
  { to: '/appointments', label: 'Мои записи', icon: CalendarDays, end: false },
  { to: '/profile', label: 'Профиль', icon: UserRound, end: false },
]

export function BottomNav() {
  return (
    <nav className="nav-shell" aria-label="Основная навигация">
      <div className="grid grid-cols-4">
        {items.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) => `nav-item${isActive ? ' is-active' : ''}`}
          >
            <Icon size={21} strokeWidth={1.5} aria-hidden="true" />
            <span>{label}</span>
          </NavLink>
        ))}
      </div>
    </nav>
  )
}
