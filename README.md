# MIZA — Auth + Bot + Mini App + Booking + Notification Foundation

> Implemented: FastAPI foundation, PostgreSQL/SQLAlchemy, Alembic, Telegram `initData` validation, JWT access/refresh tokens, Redis replay/rate protection, tenant/role resolution, idempotent seed, aiogram 3 bot, React/Vite Telegram Mini App, booking (availability, create, cancel, reschedule, concurrent protection), and notifications (transactional outbox, worker, 24h/2h reminders, preferences, history). Owner Panel and payments are **not** implemented.

## Project

- **Code:** `C:\Users\Mihail\Documents\MIZA`
- **Documentation:** `D:\obsidian projects\obsidian projects\MIZA\MIZA-INDEX.md`
- **Python:** 3.11+ (production target 3.12)
- **Database:** PostgreSQL 16 target
- **Cache/heartbeat:** Redis 7 target (replay + rate limit + worker heartbeat)
- **Auth doc:** `06-Development/Auth-Foundation.md`
- **Bot doc:** `06-Development/Bot-Foundation.md`
- **Mini App doc:** `06-Development/Mini-App-Foundation.md`
- **Booking doc:** `06-Development/Booking-Foundation.md`
- **Notification doc:** `06-Development/Notification-Foundation.md`
- **Mini App code:** `apps/mini-app`

The project is intentionally separate from OREON. OREON was not modified.

## Local run

### 1. Environment

```powershell
cd C:\Users\Mihail\Documents\MIZA
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e "backend[dev]"
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Edit `.env` for local PostgreSQL/Redis credentials and `BOT_TOKEN`. Do not overwrite an existing `.env`. **Never commit `.env`.**

### 2. Start PostgreSQL and Redis

With Docker:

```powershell
docker compose -f infra/docker-compose.yml up -d postgres redis
```

Without Docker: install PostgreSQL 16/17 and Redis-compatible server locally, then set `DATABASE_URL` and `REDIS_URL`.

### 3. Migrations

```powershell
cd backend
..\.venv\Scripts\alembic.exe upgrade head
```

Or from the repo root:

```powershell
.\.venv\Scripts\alembic.exe -c backend\alembic.ini upgrade head
```

### 4. Seed

Set the owner Telegram ID in `.env` or the process environment:

```powershell
$env:OWNER_TELEGRAM_IDS="[123456789]"
$env:DEFAULT_BUSINESS_SLUG="miza"
cd backend
..\.venv\Scripts\python.exe -m app.scripts.seed
```

Seed is idempotent. If `OWNER_TELEGRAM_IDS` is empty, the business is created but no owner. No public owner registration exists.

### 5. API

```powershell
cd backend
..\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

Health:

- `http://127.0.0.1:8000/health/live`
- `http://127.0.0.1:8000/health/ready` (checks PostgreSQL + Redis)
- `http://127.0.0.1:8000/health/worker` (worker heartbeat)
- `http://127.0.0.1:8000/docs` (development only)

Auth endpoints:

- `POST /api/v1/auth/telegram` — exchange verified `initData` for access + refresh tokens
- `POST /api/v1/auth/refresh` — rotate refresh token
- `POST /api/v1/auth/logout` — revoke refresh-token family
- `GET /api/v1/auth/me` — current user, business, role, memberships

Bot webhook (only when `BOT_MODE=webhook`):

- `POST /api/v1/telegram/webhook` — Telegram updates, protected by `X-Telegram-Bot-Api-Secret-Token`

Booking endpoints:

- `GET /api/v1/b/{slug}/services` — public services
- `GET /api/v1/b/{slug}/masters` — public masters
- `GET /api/v1/b/{slug}/availability` — public slots
- `POST /api/v1/appointments` — create (JWT + `Idempotency-Key`)
- `GET /api/v1/me/appointments` — upcoming/past
- `GET /api/v1/me/appointments/stats` — client appointment/visit counters for the current tenant
- `GET /api/v1/me/appointments/{id}` — details
- `POST /api/v1/appointments/{id}/cancel` — cancel
- `POST /api/v1/appointments/{id}/reschedule` — reschedule

Developer Panel (read-only):

- `GET /api/v1/developer/overview` — platform-wide aggregates
- `GET /api/v1/developer/businesses` — all connected tenant summaries
- `GET /api/v1/developer/businesses/{id}` — tenant system card

Set both numeric Telegram IDs in `.env` (both have identical rights):

```env
MAIN_DEVELOPER_TELEGRAM_ID_1=123456789
MAIN_DEVELOPER_TELEGRAM_ID_2=987654321
```

Empty, missing or invalid values close the corresponding slot. The Developer Panel opens inside the existing Telegram Mini App at `/developer`; access is checked on the backend on every request, and OWNER/CLIENT receive `403`. See `06-Development/Developer-Panel.md` in the Obsidian docs.

`DEVELOPER_STATS_SINCE` starts a new reporting period without deleting anything:

```env
# ISO timestamp with timezone. Empty = all-time statistics.
DEVELOPER_STATS_SINCE=2026-12-08T21:35:00+05:00
```

The overview, business list and per-business appointment/revenue counts only include data created at or after this moment. Revenue is the sum of confirmed and completed appointments in the business currency; cancelled appointments are excluded.

### 6. Notification worker

```powershell
cd backend
..\.venv\Scripts\python.exe -m app.worker
```

The worker needs `BOT_TOKEN`, PostgreSQL and Redis. It sends due `PENDING` rows, plans 24h/2h reminders, writes `notification:worker:heartbeat`, and stops gracefully on SIGINT/SIGTERM.

### 7. Bot (development, long polling)

Polling runs in a separate process, not inside Uvicorn:

```powershell
$env:BOT_MODE="polling"
$env:BOT_TOKEN="<token from BotFather>"
$env:DATABASE_URL="postgresql+asyncpg://..."
$env:REDIS_URL="redis://..."
$env:MINI_APP_URL=""   # empty = safe "not connected" button
cd backend
..\.venv\Scripts\python.exe -m app.bot
```

Bot commands: `/start`, `/help`, `/menu`, `/cancel`.

### 8. Bot (production, webhook)

Set a public HTTPS URL and a strong Telegram secret token:

```powershell
$env:BOT_MODE="webhook"
$env:BOT_WEBHOOK_URL="https://app.example.ru/api/v1/telegram/webhook"
$env:BOT_WEBHOOK_SECRET="<long random secret>"
$env:MINI_APP_URL="https://app.example.ru/"
cd backend
..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

The app registers the webhook on startup and verifies the Telegram secret header. Polling and webhook are mutually exclusive. A public HTTPS URL is required for a real webhook; it is not provisioned yet.

### 9. Mini App (development)

```powershell
cd apps\mini-app
npm install
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
npm run dev
```

Vite runs on `http://127.0.0.1:5173` and proxies `/api` to `http://127.0.0.1:8000`. Without Telegram the app shows a clearly marked **Dev Preview**; it is not real authentication. Inside Telegram, `initData` is validated by the existing backend.

Production build:

```powershell
npm run build
```

`apps/mini-app/dist` is served by Caddy; `MINI_APP_URL` in the bot must point to the same HTTPS origin.

### 10. Tests

Tests require PostgreSQL 16/17 with `btree_gist` and Redis. For local runs:

```powershell
$env:TEST_DATABASE_URL="postgresql+asyncpg://postgres@127.0.0.1:55432/miza_test"
$env:TEST_REDIS_URL="redis://127.0.0.1:6380/15"
cd backend
..\.venv\Scripts\pytest.exe -q
```

If `TEST_REDIS_URL` is omitted, API tests use `fakeredis`; the real-Redis guard test is skipped. Production and normal development always use `REDIS_URL`.

Frontend:

```powershell
cd apps\mini-app
npm run test        # 35 tests
npm run typecheck
npm run lint
npm run format:check
npm run build
```

Backend: 94 tests (including booking concurrency).

## Checks

```powershell
cd backend
..\.venv\Scripts\ruff.exe check .
..\.venv\Scripts\mypy.exe app
..\.venv\Scripts\pytest.exe -q
```

## Structure

```
backend/
  app/
    api/              HTTP routes, auth deps, Telegram webhook
    application/auth  initData, JWT, replay, rate limit, service
    bot/              aiogram factory, routers, handlers, keyboards,
                      middlewares, filters, services, runtime
    core/             config, logging, errors, middleware
    domain/           enums
    infrastructure/   SQLAlchemy engine/models, Redis client
    schemas/          Pydantic request/response contracts
    scripts/          idempotent seed
  alembic/            migrations (0001 schema, 0002 auth)
  tests/              auth, bot, seed, migration, health, tenant constraints
apps/mini-app/        React 19 + Vite + Tailwind Telegram Mini App
apps/owner/           reserved for Owner Panel
packages/             reserved for shared UI / API client
infra/                Docker Compose and Caddy
```

## Security

- `.env` is ignored.
- `.env.example` contains placeholders only.
- No Telegram bot token, JWT secret, DB password, or personal data is committed.
- Production requires `SECRET_KEY`, `BOT_TOKEN`, `REDIS_URL`, a real `DATABASE_URL`, and `DEBUG=false`.
- `initData` is validated server-side; `initDataUnsafe` is never trusted.
- Refresh tokens are stored as SHA-256 hashes, rotated, and revocable.
- Replay/rate protection fails closed when Redis is unavailable.
- Bot webhook requires a strong secret header; bot polling and webhook are mutually exclusive.
- Telegram 403 marks the user as blocked; 429 uses `retry_after`; message text is truncated to 4096.
- Bot logs never contain tokens, raw Telegram ids, or message text.
- Mini App tokens live in memory only; `initDataUnsafe` is display-only; Dev Preview is not authentication.
- Booking is protected by advisory lock + PostgreSQL exclusion constraint; client never sets status.
- Booking writes notification outbox rows in its transaction; worker sends through the existing Telegram gateway and never rolls back a committed booking.
- Notification retries use backoff, 403 marks `is_blocked_bot` and moves to `DEAD`, 429 honors `retry_after`; stale `PROCESSING` rows recover to `PENDING`.
- Personal data must stay in the Russian Federation; see the Obsidian `Privacy-Compliance` document.

## Next

1. Owner Panel — requires separate approval.
2. Marketing/review/retention — later phases.
3. Analytics and production deploy.
