# MIZA Mini App

Telegram Mini App foundation: React 19, TypeScript, Vite 8, Tailwind CSS 4, official `telegram-web-app.js` + typed bridge.

## Run

```powershell
npm install
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
npm run dev
```

`http://127.0.0.1:5173`; Vite proxies `/api` to `http://127.0.0.1:8000`.

Without Telegram the app runs in **Dev Preview** and is not authenticated. Inside Telegram, `initData` is validated by `POST /api/v1/auth/telegram`.

The SDK is served locally from `public/telegram-web-app.js`, and the bridge also reads `#tgWebAppData` directly from the launch URL. Authentication therefore keeps working when `telegram.org` is blocked, when Telegram Desktop injects the SDK late, or when the tunnel keeps the fragment but the SDK does not load.

## Checks

```powershell
npm run typecheck
npm run lint
npm run format:check
npm run test
npm run build
```

## Structure

- `src/telegram` — official SDK bridge and context.
- `src/auth` — auth provider, session guard, memory-only tokens.
- `src/tenant` — `start_param` parsing and default tenant.
- `src/api` — typed fetch client, auth, public business.
- `src/pages` — Home, Services, Masters, Booking, Appointments, appointment details, reschedule, Profile, Contacts, Promos.
- `src/components/ui` — local primitives and states.
- `src/styles` — Tailwind 4 tokens and globals.

Booking wizard uses the public services/masters/availability API and authenticated create/cancel/reschedule endpoints. Availability is rechecked by the backend; the client is never the source of truth.
