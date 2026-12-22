import { Component, type ErrorInfo, type ReactNode } from 'react'

interface State {
  hasError: boolean
}

export class AppErrorBoundary extends Component<{ children: ReactNode }, State> {
  state: State = { hasError: false }

  static getDerivedStateFromError(): State {
    return { hasError: true }
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error('MIZA app crashed', error.name, error.message, info.componentStack)
  }

  render(): ReactNode {
    if (!this.state.hasError) return this.props.children

    return (
      <div
        style={{
          minHeight: '100dvh',
          background: '#080808',
          color: '#fff',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          padding: '24px',
          textAlign: 'center',
          fontFamily: 'system-ui, sans-serif',
        }}
      >
        <p style={{ fontSize: '11px', letterSpacing: '0.16em', color: 'rgba(255,255,255,0.42)' }}>
          MIZA
        </p>
        <h1 style={{ marginTop: '12px', fontSize: '24px', fontWeight: 700 }}>
          Не удалось открыть приложение
        </h1>
        <p
          style={{
            marginTop: '12px',
            maxWidth: '320px',
            fontSize: '13px',
            lineHeight: 1.6,
            color: 'rgba(255,255,255,0.64)',
          }}
        >
          Обновите страницу. Если ошибка повторяется, закройте Mini App и откройте его снова через
          бота.
        </p>
        <button
          type="button"
          onClick={() => window.location.reload()}
          style={{
            marginTop: '24px',
            minHeight: '48px',
            padding: '0 28px',
            borderRadius: '999px',
            border: 0,
            background: '#fff',
            color: '#000',
            fontWeight: 600,
            fontSize: '13px',
            cursor: 'pointer',
          }}
        >
          Обновить
        </button>
      </div>
    )
  }
}
