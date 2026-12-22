import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

import { AppRoutes } from './AppRoutes'
import { Providers } from './Providers'
import {
  appointment,
  authResponse,
  availability,
  publicBusiness,
  publicMaster,
  publicService,
} from '../test/fixtures'
import { fakeWebApp } from '../test/fixtures'

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  })
}

function renderApp(route = '/') {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  return render(
    <QueryClientProvider client={client}>
      <Providers>
        <MemoryRouter initialEntries={[route]}>
          <AppRoutes />
        </MemoryRouter>
      </Providers>
    </QueryClientProvider>,
  )
}

describe('Mini App bootstrap and auth flow', () => {
  it('falls back to a clearly marked development preview when dev auth is disabled', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ code: 'NOT_FOUND' }, 404))
    vi.stubGlobal('fetch', fetchMock)
    renderApp()

    expect(await screen.findByText('Dev preview')).toBeInTheDocument()
    expect(screen.getByText('Записаться на сеанс')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(fetchMock.mock.calls[0][0]).toContain('/auth/dev')
  })

  it('authenticates with initData and stores tokens only in memory', async () => {
    window.Telegram = {
      WebApp: fakeWebApp({
        initDataUnsafe: { start_param: 'b_miza', user: { id: 1, first_name: 'Иван' } },
      }),
    }
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(authResponse))
    vi.stubGlobal('fetch', fetchMock)

    renderApp()
    expect(await screen.findByText('Записаться на сеанс')).toBeInTheDocument()

    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toContain('/auth/telegram')
    expect(JSON.parse(options.body)).toEqual({
      init_data: 'auth_date=1&hash=test',
      business_slug: 'miza',
    })
    expect(window.localStorage.length).toBe(0)
    expect(window.sessionStorage.length).toBe(0)
  })

  it('falls back to the default tenant for an unknown start_param', async () => {
    window.Telegram = {
      WebApp: fakeWebApp({
        initDataUnsafe: { start_param: 'b_unknown', user: { id: 1, first_name: 'Иван' } },
      }),
    }
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ code: 'BUSINESS_NOT_FOUND', detail: 'Не найден' }, 404))
      .mockResolvedValueOnce(jsonResponse(authResponse))
    vi.stubGlobal('fetch', fetchMock)

    renderApp()
    expect(await screen.findByText('Записаться на сеанс')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(JSON.parse(fetchMock.mock.calls[1][1].body).business_slug).toBe('miza')
  })

  it('shows a neutral unauthorized screen without initData outside dev preview', async () => {
    vi.stubEnv('VITE_TELEGRAM_MOCK', '0')
    window.Telegram = { WebApp: fakeWebApp({ initData: '', initDataUnsafe: {} }) }
    renderApp()

    expect(await screen.findByText('Откройте MIZA через Telegram')).toBeInTheDocument()
  })

  it('shows a retryable backend error', async () => {
    window.Telegram = {
      WebApp: fakeWebApp({ initDataUnsafe: { user: { id: 1, first_name: 'Иван' } } }),
    }
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue(
          jsonResponse(
            { code: 'AUTH_UNAVAILABLE', detail: 'Авторизация временно недоступна.' },
            503,
          ),
        ),
    )

    renderApp()
    expect(await screen.findByText('Не удалось загрузить данные')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Повторить/ })).toBeInTheDocument()
  })

  it('renders public business contacts from the backend', async () => {
    window.Telegram = {
      WebApp: fakeWebApp({
        initDataUnsafe: { start_param: 'b_miza', user: { id: 1, first_name: 'Иван' } },
      }),
    }
    const fetchMock = vi.fn().mockImplementation((url: string) => {
      if (url.includes('/b/')) return Promise.resolve(jsonResponse(publicBusiness))
      return Promise.resolve(jsonResponse(authResponse))
    })
    vi.stubGlobal('fetch', fetchMock)

    renderApp('/contacts')

    expect((await screen.findAllByText('Москва, ул. Примерная, 1')).length).toBeGreaterThan(0)
    expect(screen.getByText('+7 (999) 123-45-67')).toBeInTheDocument()
    expect(screen.getByText('@miza_barbershop')).toBeInTheDocument()
    expect(screen.getByText('Понедельник')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Построить маршрут/ })).toBeInTheDocument()
  })

  it('loads the profile and logs out', async () => {
    window.Telegram = {
      WebApp: fakeWebApp({
        initDataUnsafe: { start_param: 'b_miza', user: { id: 1, first_name: 'Иван' } },
      }),
    }
    const fetchMock = vi.fn().mockImplementation((url: string) => {
      if (url.includes('/auth/logout')) return Promise.resolve(new Response(null, { status: 204 }))
      if (url.includes('/me/appointments/stats')) {
        return Promise.resolve(jsonResponse({ appointments: 0, visits: 0 }))
      }
      return Promise.resolve(jsonResponse(authResponse))
    })
    vi.stubGlobal('fetch', fetchMock)
    const user = userEvent.setup()

    renderApp()
    await screen.findByText('Записаться на сеанс')
    await user.click(screen.getByRole('link', { name: /Профиль/ }))

    expect(await screen.findByText('Иван Петров')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /Выйти/ }))

    await waitFor(() => {
      expect(screen.getByText('Откройте MIZA через Telegram')).toBeInTheDocument()
    })
  })

  it('shows the real appointment and visit counts in the profile', async () => {
    window.Telegram = {
      WebApp: fakeWebApp({
        initDataUnsafe: { start_param: 'b_miza', user: { id: 1, first_name: 'Иван' } },
      }),
    }
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) => {
        if (url.includes('/me/appointments/stats')) {
          return Promise.resolve(jsonResponse({ appointments: 3, visits: 1 }))
        }
        return Promise.resolve(jsonResponse(authResponse))
      }),
    )

    renderApp('/profile')

    expect(await screen.findByText('Иван Петров')).toBeInTheDocument()
    await waitFor(() => {
      expect(screen.getByText('Записей').previousElementSibling).toHaveTextContent('3')
      expect(screen.getByText('Посещений').previousElementSibling).toHaveTextContent('1')
    })
  })

  it('does not show an invented count when appointment stats are unavailable', async () => {
    window.Telegram = {
      WebApp: fakeWebApp({
        initDataUnsafe: { start_param: 'b_miza', user: { id: 1, first_name: 'Иван' } },
      }),
    }
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) => {
        if (url.includes('/me/appointments/stats')) {
          return Promise.resolve(
            jsonResponse({ code: 'STATS_UNAVAILABLE', detail: 'Счётчик недоступен.' }, 503),
          )
        }
        return Promise.resolve(jsonResponse(authResponse))
      }),
    )

    renderApp('/profile')

    expect(await screen.findByText('Иван Петров')).toBeInTheDocument()
    await waitFor(() => {
      expect(screen.getByText('Записей').previousElementSibling).toHaveTextContent('—')
      expect(screen.getByText('Посещений').previousElementSibling).toHaveTextContent('—')
    })
  })
})

describe('Developer Panel', () => {
  const overview = {
    businesses: 2,
    users: 14,
    appointments: 27,
    active_appointments: 9,
    cancelled_appointments: 4,
    completed_appointments: 14,
    revenue_minor: 1200000,
    currency: 'RUB',
    stats_since: '2026-12-08T21:35:00+05:00',
  }
  const business = {
    id: 'business-1',
    slug: 'miza',
    name: 'МИЗА Барбершоп',
    status: 'active',
    created_at: '2026-11-01T10:00:00+00:00',
    currency: 'RUB',
    users_count: 12,
    clients_count: 10,
    members_count: 2,
    appointments_count: 21,
    revenue_minor: 630000,
  }
  const developerAuth = {
    ...authResponse,
    role: 'MAIN_DEVELOPER',
    is_main_developer: true,
  }

  it('opens the panel for the main developer and renders platform data', async () => {
    window.Telegram = {
      WebApp: fakeWebApp({
        initDataUnsafe: { start_param: 'b_miza', user: { id: 1, first_name: 'Иван' } },
      }),
    }
    const fetchMock = vi.fn((url: string) => {
      if (url.includes('/developer/overview')) return Promise.resolve(jsonResponse(overview))
      if (url.includes('/developer/businesses')) {
        return Promise.resolve(jsonResponse([business]))
      }
      return Promise.resolve(jsonResponse(developerAuth))
    })
    vi.stubGlobal('fetch', fetchMock)

    renderApp('/developer')

    expect(await screen.findByRole('heading', { name: 'Developer Panel' })).toBeInTheDocument()
    expect(screen.getByRole('navigation', { name: 'Основная навигация' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Главная/ })).toBeInTheDocument()
    expect((await screen.findAllByText('МИЗА Барбершоп')).length).toBeGreaterThan(0)
    expect(
      screen
        .getAllByText('Пользователи')
        .some((element) => element.nextElementSibling?.textContent === '14'),
    ).toBe(true)
    expect(screen.getByText('Всего записей').nextElementSibling).toHaveTextContent('27')
    expect(screen.getAllByText('@miza').length).toBeGreaterThan(0)
  })

  it.each(['OWNER', 'CLIENT'])('blocks %s from the panel', async (role) => {
    window.Telegram = {
      WebApp: fakeWebApp({
        initDataUnsafe: { start_param: 'b_miza', user: { id: 1, first_name: 'Иван' } },
      }),
    }
    const fetchMock = vi.fn((url: string) => {
      if (url.includes('/developer/')) return Promise.resolve(jsonResponse(overview))
      return Promise.resolve(jsonResponse({ ...authResponse, role }))
    })
    vi.stubGlobal('fetch', fetchMock)

    renderApp('/developer')

    expect(await screen.findByText('Доступ запрещён')).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes('/developer/'))).toBe(false)
  })

  it('shows the unauthorized screen for guests', async () => {
    vi.stubEnv('VITE_TELEGRAM_MOCK', '0')
    window.Telegram = { WebApp: fakeWebApp({ initData: '', initDataUnsafe: {} }) }
    renderApp('/developer')

    expect(await screen.findByText('Откройте MIZA через Telegram')).toBeInTheDocument()
  })
})

describe('Mini App notifications', () => {
  it('loads preferences and saves a reminder toggle', async () => {
    const prefs = {
      reminders_enabled: true,
      reminder_24h_enabled: true,
      reminder_2h_enabled: true,
      service_enabled: true,
      promos_enabled: false,
    }
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      if (url.includes('/me/notification-preferences') && init?.method === 'PATCH') {
        return Promise.resolve(jsonResponse({ ...prefs, reminder_2h_enabled: false }))
      }
      if (url.includes('/me/notification-preferences')) return Promise.resolve(jsonResponse(prefs))
      if (url.includes('/me/notifications')) return Promise.resolve(jsonResponse({ items: [] }))
      return Promise.resolve(jsonResponse({}))
    })
    vi.stubGlobal('fetch', fetchMock)
    renderApp('/notifications')
    const user = userEvent.setup()

    expect(await screen.findByText('Напоминания о визите')).toBeInTheDocument()
    await user.click(screen.getByRole('switch', { name: 'За 2 часа' }))
    const patch = fetchMock.mock.calls.find(
      ([url, init]) =>
        String(url).includes('/me/notification-preferences') && init?.method === 'PATCH',
    )
    expect(patch).toBeTruthy()
    expect(JSON.parse(String(patch?.[1]?.body))).toEqual({ reminder_2h_enabled: false })
  })
})

describe('Mini App booking', () => {
  it('opens appointment details and cancels it', async () => {
    const cancelled = {
      ...appointment,
      status: 'CANCELLED_BY_CLIENT',
      can_cancel: false,
      can_reschedule: false,
    }
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith('/cancel') && init?.method === 'POST') {
        return Promise.resolve(jsonResponse(cancelled))
      }
      if (url.includes('/me/appointments/appointment-id')) {
        return Promise.resolve(jsonResponse(appointment))
      }
      return Promise.resolve(jsonResponse({ items: [] }))
    })
    vi.stubGlobal('fetch', fetchMock)
    renderApp('/appointments/appointment-id')
    const user = userEvent.setup()

    expect(await screen.findByText('Мужская стрижка')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /Отменить запись/ }))
    await user.click(screen.getByRole('button', { name: /Подтвердить отмену/ }))
    expect(await screen.findByText('Запись отменена.')).toBeInTheDocument()
  })

  it('reschedules an appointment atomically from the UI', async () => {
    const moved = {
      ...appointment,
      id: 'moved-id',
      start_at: '2026-12-07T12:00:00+03:00',
      end_at: '2026-12-07T13:00:00+03:00',
      rescheduled_from_id: appointment.id,
    }
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith('/reschedule') && init?.method === 'POST') {
        return Promise.resolve(jsonResponse(moved))
      }
      if (url.includes('/me/appointments/appointment-id')) {
        return Promise.resolve(jsonResponse(appointment))
      }
      if (url.includes('/me/appointments/moved-id')) {
        return Promise.resolve(jsonResponse(moved))
      }
      if (url.includes('/availability')) return Promise.resolve(jsonResponse(availability))
      return Promise.resolve(jsonResponse({ items: [] }))
    })
    vi.stubGlobal('fetch', fetchMock)
    renderApp('/appointments/appointment-id/reschedule')
    const user = userEvent.setup()

    expect(await screen.findByText('Текущая запись')).toBeInTheDocument()
    await user.click(await screen.findByRole('button', { name: /пн 7/ }))
    await user.click(await screen.findByRole('button', { name: '12:00' }))
    await user.click(screen.getByRole('button', { name: /Подтвердить перенос/ }))

    expect(await screen.findByText('Запись перенесена.')).toBeInTheDocument()
  })

  it('opens master information without losing the selected date flow', async () => {
    const fetchMock = vi.fn((url: string) => {
      if (url.includes('/services')) return Promise.resolve(jsonResponse([publicService]))
      if (url.includes('/masters')) return Promise.resolve(jsonResponse([publicMaster]))
      if (url.includes('/availability')) return Promise.resolve(jsonResponse(availability))
      return Promise.resolve(jsonResponse({ items: [] }))
    })
    vi.stubGlobal('fetch', fetchMock)
    renderApp('/booking')
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Информация о мастере' }))

    expect(await screen.findByRole('heading', { name: 'Мастер' })).toBeInTheDocument()
    expect(screen.getAllByText('Иван Петров').length).toBeGreaterThan(0)
    expect(screen.getByText('Услуги')).toBeInTheDocument()
    expect(screen.getByText('Мужская стрижка')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Вернуться к записи/ }))
    expect(await screen.findByRole('heading', { name: 'Выберите мастера' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Иван Петров/ }))
    expect(screen.getByRole('heading', { name: 'Выберите услугу' })).toBeInTheDocument()
  })

  it('preserves the selected date when returning from the master profile', async () => {
    const fetchMock = vi.fn((url: string) => {
      if (url.includes('/services')) return Promise.resolve(jsonResponse([publicService]))
      if (url.includes('/masters')) return Promise.resolve(jsonResponse([publicMaster]))
      if (url.includes('/availability')) return Promise.resolve(jsonResponse(availability))
      return Promise.resolve(jsonResponse({ items: [] }))
    })
    vi.stubGlobal('fetch', fetchMock)
    renderApp('/booking')
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: /Иван Петров/ }))
    await user.click(await screen.findByRole('button', { name: /Мужская стрижка/ }))
    await user.click(await screen.findByRole('button', { name: 'пн 7' }))
    expect(await screen.findByRole('heading', { name: 'Выберите время' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Информация о мастере' }))
    await user.click(await screen.findByRole('button', { name: /Вернуться к записи/ }))

    expect(await screen.findByRole('heading', { name: 'Выберите время' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'пн 7' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('preserves the selected time when returning from the master profile', async () => {
    const fetchMock = vi.fn((url: string) => {
      if (url.includes('/services')) return Promise.resolve(jsonResponse([publicService]))
      if (url.includes('/masters')) return Promise.resolve(jsonResponse([publicMaster]))
      if (url.includes('/availability')) return Promise.resolve(jsonResponse(availability))
      return Promise.resolve(jsonResponse({ items: [] }))
    })
    vi.stubGlobal('fetch', fetchMock)
    renderApp('/booking')
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: /Иван Петров/ }))
    await user.click(await screen.findByRole('button', { name: /Мужская стрижка/ }))
    await user.click(await screen.findByRole('button', { name: 'пн 7' }))
    await user.click(await screen.findByRole('button', { name: '10:00' }))
    expect(await screen.findByRole('heading', { name: 'Подтверждение' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Назад' }))
    await user.click(screen.getByRole('button', { name: 'Информация о мастере' }))
    await user.click(await screen.findByRole('button', { name: /Вернуться к записи/ }))

    expect(await screen.findByRole('heading', { name: 'Выберите время' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: '10:00' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('goes from service to confirmed appointment', async () => {
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      if (url.includes('/services')) return Promise.resolve(jsonResponse([publicService]))
      if (url.includes('/masters')) return Promise.resolve(jsonResponse([publicMaster]))
      if (url.includes('/availability')) return Promise.resolve(jsonResponse(availability))
      if (url.endsWith('/appointments') && init?.method === 'POST') {
        return Promise.resolve(jsonResponse(appointment, 201))
      }
      if (url.includes('/me/appointments')) return Promise.resolve(jsonResponse({ items: [] }))
      return Promise.resolve(jsonResponse({}))
    })
    vi.stubGlobal('fetch', fetchMock)
    renderApp('/booking')
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: /Иван Петров/ }))
    await user.click(await screen.findByRole('button', { name: /Мужская стрижка/ }))
    await user.click(await screen.findByRole('button', { name: /пн 7/ }))
    await user.click(await screen.findByRole('button', { name: '10:00' }))

    expect(await screen.findByRole('heading', { name: 'Подтверждение' })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /Подтвердить запись/ }))

    expect(await screen.findByText('Запись создана')).toBeInTheDocument()
    const post = fetchMock.mock.calls.find(
      ([url, init]) => String(url).endsWith('/appointments') && init?.method === 'POST',
    )
    expect(post).toBeTruthy()
    expect(post?.[1]?.headers).toMatchObject({ 'Idempotency-Key': expect.any(String) })
    const body = JSON.parse(String(post?.[1]?.body))
    expect(body).toMatchObject({
      service_id: publicService.id,
      master_id: publicMaster.id,
      start_at: availability.days[0].slots[0].start_at,
    })
  })
})

describe('Mini App navigation', () => {
  it('navigates between the four bottom tabs', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) => {
        if (url.includes('/services')) return Promise.resolve(jsonResponse([publicService]))
        if (url.includes('/masters')) return Promise.resolve(jsonResponse([publicMaster]))
        if (url.includes('/availability')) return Promise.resolve(jsonResponse(availability))
        if (url.includes('/me/appointments/stats')) {
          return Promise.resolve(jsonResponse({ appointments: 0, visits: 0 }))
        }
        if (url.includes('/me/appointments')) return Promise.resolve(jsonResponse({ items: [] }))
        return Promise.resolve(jsonResponse({}))
      }),
    )
    renderApp()
    const user = userEvent.setup()
    await screen.findByText('Записаться на сеанс')

    await user.click(screen.getByRole('link', { name: /Запись/ }))
    expect(await screen.findByRole('heading', { name: /Выберите мастера/ })).toBeInTheDocument()

    await user.click(screen.getByRole('link', { name: /Мои записи/ }))
    expect(await screen.findByText('Пока нет записей')).toBeInTheDocument()

    await user.click(screen.getByRole('link', { name: /Профиль/ }))
    expect(await screen.findByText('Гость')).toBeInTheDocument()

    await user.click(screen.getByRole('link', { name: /Главная/ }))
    expect(await screen.findByText('Записаться на сеанс')).toBeInTheDocument()
  })
})
