import { vi } from 'vitest'

import type {
  Appointment,
  AuthResponse,
  Availability,
  PublicBusiness,
  PublicMaster,
  PublicService,
} from '../api/types'
import type { TelegramWebApp } from '../types/telegram'

export const authResponse: AuthResponse = {
  access_token: 'access-token',
  refresh_token: 'refresh-token',
  token_type: 'bearer',
  expires_in: 3600,
  refresh_expires_in: 2592000,
  user: {
    id: 'user-id',
    telegram_id: 123456789,
    first_name: 'Иван',
    last_name: 'Петров',
    username: 'ivan',
    photo_url: null,
    language_code: 'ru',
  },
  business: {
    id: 'business-id',
    slug: 'miza',
    name: 'МИЗА',
    timezone: 'Europe/Moscow',
    currency: 'RUB',
  },
  role: 'CLIENT',
  business_role: 'CLIENT',
  is_main_developer: false,
  memberships: [],
}

export const publicBusiness: PublicBusiness = {
  ...authResponse.business,
  description: 'Барбершоп в центре',
  address: 'Москва, ул. Примерная, 1',
  phone: '+7 (999) 123-45-67',
  telegram_username: 'miza_barbershop',
  instagram_url: null,
  map_url: null,
  latitude: 55.75,
  longitude: 37.62,
  hours: [{ weekday: 1, starts_at: '10:00:00', ends_at: '22:00:00', is_closed: false }],
}

export const publicService: PublicService = {
  id: 'service-id',
  slug: 'haircut',
  name: 'Мужская стрижка',
  description: 'Классическая форма',
  price_minor: 300000,
  price_from: false,
  currency: 'RUB',
  duration_minutes: 60,
  image_url: null,
  category: { id: 'category-id', slug: 'hair', name: 'Стрижки' },
}

export const publicMaster: PublicMaster = {
  id: 'master-id',
  slug: 'ivan',
  name: 'Иван Петров',
  photo_url: null,
  specialization: 'Топ-мастер',
  bio: 'Эксперт по мужским стрижкам',
  rating_average: 5.0,
  reviews_count: 26,
  service_ids: ['service-id'],
  services: ['Мужская стрижка'],
}

export const availability: Availability = {
  timezone: 'Europe/Moscow',
  service_id: publicService.id,
  master_id: publicMaster.id,
  days: [
    {
      date: '2026-12-07',
      is_available: true,
      slots: [
        { start_at: '2026-12-07T10:00:00+03:00', end_at: '2026-12-07T11:00:00+03:00' },
        { start_at: '2026-12-07T12:00:00+03:00', end_at: '2026-12-07T13:00:00+03:00' },
      ],
      reason: null,
    },
  ],
}

export const appointment: Appointment = {
  id: 'appointment-id',
  status: 'CONFIRMED',
  start_at: '2026-12-07T10:00:00+03:00',
  end_at: '2026-12-07T11:00:00+03:00',
  duration_minutes: 60,
  price_minor: 300000,
  currency: 'RUB',
  client_comment: null,
  cancellation_reason: null,
  cancelled_at: null,
  service: {
    id: publicService.id,
    name: publicService.name,
    price_minor: publicService.price_minor,
    currency: publicService.currency,
    duration_minutes: publicService.duration_minutes,
  },
  master: { id: publicMaster.id, name: publicMaster.name },
  business: {
    id: authResponse.business.id,
    slug: authResponse.business.slug,
    name: authResponse.business.name,
    timezone: authResponse.business.timezone,
    address: publicBusiness.address,
  },
  can_cancel: true,
  can_reschedule: true,
  rescheduled_from_id: null,
  created_at: '2026-11-27T12:00:00Z',
}

export function fakeWebApp(overrides: Partial<TelegramWebApp> = {}): TelegramWebApp {
  return {
    initData: 'auth_date=1&hash=test',
    initDataUnsafe: {
      user: {
        id: 123456789,
        first_name: 'Иван',
        last_name: 'Петров',
        username: 'ivan',
      },
      start_param: undefined,
    },
    version: '8.0',
    platform: 'ios',
    colorScheme: 'dark',
    themeParams: {},
    viewportHeight: 800,
    viewportStableHeight: 844,
    isExpanded: true,
    isActive: true,
    safeAreaInset: { top: 0, bottom: 24, left: 0, right: 0 },
    contentSafeAreaInset: { top: 0, bottom: 8, left: 0, right: 0 },
    BackButton: {
      isVisible: false,
      show: vi.fn(),
      hide: vi.fn(),
      onClick: vi.fn(),
      offClick: vi.fn(),
    },
    MainButton: {
      text: '',
      isVisible: false,
      show: vi.fn(),
      hide: vi.fn(),
      setText: vi.fn(),
      onClick: vi.fn(),
      offClick: vi.fn(),
      enable: vi.fn(),
      disable: vi.fn(),
      showProgress: vi.fn(),
      hideProgress: vi.fn(),
    },
    HapticFeedback: {
      impactOccurred: vi.fn(),
      notificationOccurred: vi.fn(),
      selectionChanged: vi.fn(),
    },
    ready: vi.fn(),
    expand: vi.fn(),
    close: vi.fn(),
    setHeaderColor: vi.fn(),
    setBackgroundColor: vi.fn(),
    setBottomBarColor: vi.fn(),
    isVersionAtLeast: vi.fn(() => true),
    onEvent: vi.fn(),
    offEvent: vi.fn(),
    openLink: vi.fn(),
    openTelegramLink: vi.fn(),
    requestWriteAccess: vi.fn(),
    ...overrides,
  } as TelegramWebApp
}
