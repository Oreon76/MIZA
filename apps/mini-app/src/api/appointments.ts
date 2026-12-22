import { apiRequest } from './client'
import type {
  Appointment,
  AppointmentList,
  AppointmentStats,
  CreateAppointmentInput,
} from './types'

export function createAppointment(
  input: CreateAppointmentInput,
  idempotencyKey: string,
): Promise<Appointment> {
  return apiRequest<Appointment>('/appointments', {
    method: 'POST',
    body: JSON.stringify(input),
    headers: { 'Idempotency-Key': idempotencyKey },
  })
}

export function listAppointments(scope: 'upcoming' | 'past'): Promise<AppointmentList> {
  return apiRequest<AppointmentList>(`/me/appointments?scope=${scope}`)
}

export function getAppointment(id: string): Promise<Appointment> {
  return apiRequest<Appointment>(`/me/appointments/${id}`)
}

export function getAppointmentStats(): Promise<AppointmentStats> {
  return apiRequest<AppointmentStats>('/me/appointments/stats')
}

export function cancelAppointment(id: string, reason?: string | null): Promise<Appointment> {
  return apiRequest<Appointment>(`/appointments/${id}/cancel`, {
    method: 'POST',
    body: JSON.stringify({ reason: reason || null }),
  })
}

export function rescheduleAppointment(id: string, startAt: string): Promise<Appointment> {
  return apiRequest<Appointment>(`/appointments/${id}/reschedule`, {
    method: 'POST',
    body: JSON.stringify({ start_at: startAt }),
  })
}
