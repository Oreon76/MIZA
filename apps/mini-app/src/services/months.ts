import type { AvailabilityDay } from '../api/types'
import { formatMonth } from './format'

export interface MonthOption {
  key: string
  label: string
}

export function monthsFromDays(days: AvailabilityDay[]): MonthOption[] {
  const keys = [...new Set(days.map((day) => day.date.slice(0, 7)))]
  return keys.map((key) => ({ key, label: formatMonth(`${key}-01`) }))
}
