import type { PublicMaster, PublicService, Slot } from '../api/types'

export type BookingStep = 1 | 2 | 3 | 4 | 5

export interface BookingDraft {
  service: PublicService | null
  master: PublicMaster | null
  selectedDay: string | null
  selectedSlot: Slot | null
  step: BookingStep
  activeMonth: string | null
  comment: string
  idempotencyKey: string
}

export interface BookingRouteState {
  bookingDraft?: BookingDraft
}
