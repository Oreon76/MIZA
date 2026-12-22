import { afterEach, describe, expect, it, vi } from 'vitest'

import { createTelegramBridge, resolveAppHeight } from './bridge'
import { fakeWebApp } from '../test/fixtures'

describe('resolveAppHeight', () => {
  it('never lets a stale stable height exceed the visible WebView', () => {
    expect(resolveAppHeight(1000, 260)).toBe(260)
    expect(resolveAppHeight(844, 844)).toBe(844)
    expect(resolveAppHeight(844, 500)).toBe(500)
    expect(resolveAppHeight(0, 260)).toBe(260)
    expect(resolveAppHeight(844, 0)).toBe(844)
  })
})

describe('TelegramBridge', () => {
  afterEach(() => {
    window.history.replaceState({}, '', '/')
  })

  it('initializes the official WebApp and sets black chrome', () => {
    const webApp = fakeWebApp()
    const bridge = createTelegramBridge({ webApp, mock: false })

    bridge.ready()

    expect(bridge.isAvailable).toBe(true)
    expect(webApp.ready).toHaveBeenCalled()
    expect(webApp.expand).toHaveBeenCalled()
    expect(webApp.setHeaderColor).toHaveBeenCalledWith('#000000')
    expect(webApp.setBackgroundColor).toHaveBeenCalledWith('#080808')
    expect(webApp.setBottomBarColor).toHaveBeenCalledWith('#000000')
  })

  it('reads initData and start_param without using unsafe data for auth', () => {
    const webApp = fakeWebApp({
      initDataUnsafe: { start_param: 'b_miza__book', user: { id: 1, first_name: 'Иван' } },
    })
    const bridge = createTelegramBridge({ webApp, mock: false })

    expect(bridge.initData()).toBe('auth_date=1&hash=test')
    expect(bridge.startParam()).toBe('b_miza__book')
    expect(bridge.user()?.first_name).toBe('Иван')
  })

  it('manages BackButton and MainButton lifecycle', () => {
    const webApp = fakeWebApp()
    const bridge = createTelegramBridge({ webApp, mock: false })
    const back = vi.fn()
    const main = vi.fn()

    const closeBack = bridge.showBackButton(back)
    expect(webApp.BackButton.onClick).toHaveBeenCalledWith(back)
    expect(webApp.BackButton.show).toHaveBeenCalled()
    closeBack()
    expect(webApp.BackButton.offClick).toHaveBeenCalledWith(back)
    expect(webApp.BackButton.hide).toHaveBeenCalled()

    const closeMain = bridge.showMainButton({ text: 'Далее', onClick: main })
    expect(webApp.MainButton.setText).toHaveBeenCalledWith('Далее')
    expect(webApp.MainButton.onClick).toHaveBeenCalledWith(main)
    expect(webApp.MainButton.show).toHaveBeenCalled()
    closeMain()
    expect(webApp.MainButton.hide).toHaveBeenCalled()
  })

  it('returns viewport and safe areas with fallbacks', () => {
    const bridge = createTelegramBridge({ webApp: fakeWebApp(), mock: false })
    expect(bridge.viewport().stableHeight).toBe(844)
    expect(bridge.safeArea().bottom).toBe(24)
    expect(bridge.contentSafeArea().bottom).toBe(8)
  })

  it('resolves dev mock without pretending to be authenticated', () => {
    window.history.replaceState({}, '', '/?tgWebAppStartParam=b_barber')
    const bridge = createTelegramBridge({ webApp: undefined, mock: true })

    expect(bridge.isAvailable).toBe(false)
    expect(bridge.isMock).toBe(true)
    expect(bridge.initData()).toBe('')
    expect(bridge.startParam()).toBe('b_barber')
    expect(bridge.user()).toBeNull()
  })

  it('stays unauthorized in production when Telegram is absent', () => {
    const bridge = createTelegramBridge({ webApp: undefined, mock: false })
    expect(bridge.isAvailable).toBe(false)
    expect(bridge.isMock).toBe(false)
    expect(bridge.initData()).toBe('')
  })

  it('reads signed initData from the Telegram launch hash without the WebApp script', () => {
    const raw = 'auth_date=1&user=%7B%22id%22%3A7%2C%22first_name%22%3A%22Иван%22%7D&hash=test'
    window.history.replaceState({}, '', '/#tgWebAppData=' + encodeURIComponent(raw))

    const bridge = createTelegramBridge({ webApp: undefined, mock: false })

    expect(bridge.isAvailable).toBe(true)
    expect(bridge.isMock).toBe(false)
    expect(bridge.initData()).toBe(raw)
    expect(bridge.user()?.first_name).toBe('Иван')
  })

  it('uses the launch hash when Telegram exposes an empty WebApp initData', () => {
    const raw = 'auth_date=1&hash=test'
    window.history.replaceState({}, '', '/#tgWebAppData=' + encodeURIComponent(raw))

    const bridge = createTelegramBridge({ webApp: fakeWebApp({ initData: '' }), mock: false })

    expect(bridge.initData()).toBe(raw)
  })

  it('wraps requestWriteAccess in a promise', async () => {
    const webApp = fakeWebApp({
      requestWriteAccess: (callback: (granted: boolean) => void) => callback(true),
    })
    const bridge = createTelegramBridge({ webApp, mock: false })
    await expect(bridge.requestWriteAccess()).resolves.toBe(true)
  })
})
