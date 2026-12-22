export function formatPrice(value: number, currency = 'RUB', from = false): string {
  const formatted = new Intl.NumberFormat('ru-RU', {
    style: 'currency',
    currency,
    maximumFractionDigits: 0,
    useGrouping: false,
  }).format(value)
  return from ? `от ${formatted}` : formatted
}

export function formatPriceMinor(value: number, currency = 'RUB', from = false): string {
  return formatPrice(value / 100, currency, from)
}

export function todayIsoDate(timezone: string): string {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: timezone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date())
}

export function addDaysIso(value: string, days: number): string {
  const date = new Date(`${value}T12:00:00Z`)
  date.setUTCDate(date.getUTCDate() + days)
  return date.toISOString().slice(0, 10)
}

export function formatTime(value: string): string {
  return value.slice(0, 5)
}

export function formatWeekday(weekday: number): string {
  return ['Вс', 'Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб'][weekday] ?? ''
}

export function formatWeekdayLong(weekday: number): string {
  return (
    ['Воскресенье', 'Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота'][weekday] ??
    ''
  )
}

export function todayWeekday(): number {
  return new Date().getDay()
}

export function displayName(firstName?: string | null, lastName?: string | null): string {
  return [firstName, lastName].filter(Boolean).join(' ') || 'Гость'
}

function reviewsWord(count: number): string {
  const lastTwo = count % 100
  const last = count % 10
  if (lastTwo >= 11 && lastTwo <= 14) return 'отзывов'
  if (last === 1) return 'отзыв'
  if (last >= 2 && last <= 4) return 'отзыва'
  return 'отзывов'
}

export function formatMasterRating(rating: number | null, count: number): string | null {
  if (count <= 0 || rating === null) return null
  return `★ ${rating.toFixed(1)} · ${count} ${reviewsWord(count)}`
}

export function masterReviewsLabel(rating: number | null, count: number): string {
  return formatMasterRating(rating, count) ?? 'Нет отзывов'
}

export function formatAppointmentDate(value: string, timezone: string): string {
  return new Intl.DateTimeFormat('ru-RU', {
    timeZone: timezone,
    day: 'numeric',
    month: 'long',
    weekday: 'long',
  }).format(new Date(value))
}

export function formatAppointmentTime(value: string, timezone: string): string {
  return new Intl.DateTimeFormat('ru-RU', {
    timeZone: timezone,
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value))
}

export function formatDayNumber(value: string): string {
  return new Intl.DateTimeFormat('ru-RU', {
    timeZone: 'UTC',
    day: 'numeric',
  }).format(new Date(`${value}T12:00:00Z`))
}

export function formatWeekdayShort(value: string): string {
  return new Intl.DateTimeFormat('ru-RU', {
    timeZone: 'UTC',
    weekday: 'short',
  })
    .format(new Date(`${value}T12:00:00Z`))
    .replace('.', '')
}

export function formatMonth(value: string): string {
  return new Intl.DateTimeFormat('ru-RU', {
    timeZone: 'UTC',
    month: 'long',
    year: 'numeric',
  }).format(new Date(`${value}T12:00:00Z`))
}

export function notificationTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    booking_confirmed_client: 'Подтверждение записи',
    booking_created_owner: 'Новая запись',
    new_client_owner: 'Новый клиент',
    reminder_24h_client: 'Напоминание за 24 часа',
    reminder_2h_client: 'Напоминание за 2 часа',
    booking_cancelled_client: 'Отмена записи',
    booking_cancelled_owner: 'Клиент отменил запись',
    booking_rescheduled_client: 'Перенос записи',
    booking_rescheduled_owner: 'Запись перенесена',
  }
  return labels[type] ?? type
}

export function notificationStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    PENDING: 'Ожидает',
    PROCESSING: 'Отправляется',
    SENT: 'Отправлено',
    FAILED: 'Ошибка',
    CANCELLED: 'Отменено',
    DEAD: 'Не доставлено',
    SKIPPED: 'Пропущено',
    SENDING: 'Отправляется',
  }
  return labels[status] ?? status
}

export function statusLabel(status: string): string {
  const labels: Record<string, string> = {
    CONFIRMED: 'Подтверждена',
    COMPLETED: 'Завершена',
    CANCELLED_BY_CLIENT: 'Отменена',
    CANCELLED_BY_OWNER: 'Отменена барбершопом',
    NO_SHOW: 'Неявка',
    RESCHEDULED: 'Перенесена',
  }
  return labels[status] ?? status
}
