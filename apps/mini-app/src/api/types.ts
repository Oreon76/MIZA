export interface ApiProblem {
  type?: string
  title?: string
  status?: number
  code?: string
  detail?: string
  request_id?: string
}

export interface AuthUser {
  id: string
  telegram_id: number
  first_name: string
  last_name: string | null
  username: string | null
  photo_url: string | null
  language_code: string | null
}

export interface BusinessSummary {
  id: string
  slug: string
  name: string
  timezone: string
  currency: string
}

export interface Membership {
  business_id: string
  slug: string
  name: string
  role: string
}

export interface AuthResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  refresh_expires_in: number
  user: AuthUser
  business: BusinessSummary
  role: string
  business_role: string
  is_main_developer: boolean
  memberships: Membership[]
}

export interface MeResponse {
  user: AuthUser
  business: BusinessSummary
  role: string
  business_role: string
  is_main_developer: boolean
  memberships: Membership[]
}

export interface BusinessHours {
  weekday: number
  starts_at: string
  ends_at: string
  is_closed: boolean
}

export interface PublicBusiness extends BusinessSummary {
  description: string | null
  address: string | null
  phone: string | null
  telegram_username: string | null
  instagram_url: string | null
  map_url: string | null
  latitude: number | null
  longitude: number | null
  hours: BusinessHours[]
}

export interface PublicCategory {
  id: string
  slug: string
  name: string
}

export interface PublicService {
  id: string
  slug: string
  name: string
  description: string | null
  price_minor: number
  price_from: boolean
  currency: string
  duration_minutes: number
  image_url: string | null
  category: PublicCategory | null
}

export interface PublicMaster {
  id: string
  slug: string
  name: string
  photo_url: string | null
  specialization: string | null
  bio: string | null
  rating_average: number | null
  reviews_count: number
  service_ids: string[]
  services: string[]
}

export interface Slot {
  start_at: string
  end_at: string
}

export interface AvailabilityDay {
  date: string
  is_available: boolean
  slots: Slot[]
  reason: string | null
}

export interface Availability {
  timezone: string
  service_id: string
  master_id: string
  days: AvailabilityDay[]
}

export interface AppointmentService {
  id: string
  name: string
  price_minor: number
  currency: string
  duration_minutes: number
}

export interface AppointmentMaster {
  id: string
  name: string
}

export interface AppointmentBusiness {
  id: string
  slug: string
  name: string
  timezone: string
  address: string | null
}

export interface Appointment {
  id: string
  status: string
  start_at: string
  end_at: string
  duration_minutes: number
  price_minor: number
  currency: string
  client_comment: string | null
  cancellation_reason: string | null
  cancelled_at: string | null
  service: AppointmentService
  master: AppointmentMaster
  business: AppointmentBusiness
  can_cancel: boolean
  can_reschedule: boolean
  rescheduled_from_id: string | null
  created_at: string
}

export interface AppointmentList {
  items: Appointment[]
}

export interface AppointmentStats {
  appointments: number
  visits: number
}

export interface DeveloperOverview {
  businesses: number
  users: number
  appointments: number
  active_appointments: number
  cancelled_appointments: number
  completed_appointments: number
  revenue_minor: number
  currency: string
  stats_since: string | null
}

export interface DeveloperBusiness {
  id: string
  slug: string
  name: string
  status: string
  created_at: string
  currency: string
  users_count: number
  clients_count: number
  members_count: number
  appointments_count: number
  revenue_minor: number
}

export interface DeveloperBusinessDetail extends DeveloperBusiness {
  timezone: string
  active_appointments: number
  cancelled_appointments: number
  completed_appointments: number
  services_count: number
  masters_count: number
}

export interface CreateAppointmentInput {
  service_id: string
  master_id: string
  start_at: string
  client_comment?: string | null
}

export interface NotificationPreferences {
  reminders_enabled: boolean
  reminder_24h_enabled: boolean
  reminder_2h_enabled: boolean
  service_enabled: boolean
  promos_enabled: boolean
}

export interface NotificationHistoryItem {
  id: string
  type: string
  channel: string
  status: string
  timezone: string
  appointment_id: string | null
  scheduled_at: string
  sent_at: string | null
  attempts: number
  last_error: string | null
  created_at: string
}

export interface NotificationHistory {
  items: NotificationHistoryItem[]
}
