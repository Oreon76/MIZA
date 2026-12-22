# Changelog

All notable changes to the MIZA codebase and documentation.

## [0.1.0] — 2026-11-27

### Documentation audit

- Added `02-Architecture/Privacy-Compliance.md` (152-ФЗ, RF data residency, consent, retention, Telegram cross-border).
- Added `07-Decisions/Technology-Stack.md` with final stack and cost/support rationale.
- Added ADR-023 (RF data residency), ADR-024 (tenant-scoped composite FKs), ADR-025 (Python 3.11 minimum).
- Added Q-35…Q-37 (operator details, retention, Roskomnadzor/processors).
- Hardened tenant isolation: `master_services.business_id`, composite FKs for appointments/services/notifications.
- Added consent fields to `users`: `privacy_accepted_at`, `privacy_version`, `deletion_requested_at`, `anonymized_at`.
- Clarified that global `users` data is accessible to an owner only through `business_clients`.

### Foundation

- Created isolated MIZA project at `C:\Users\Mihail\Documents\MIZA`.
- FastAPI app factory, settings, logging, request IDs, problem+json errors.
- PostgreSQL async engine/session and health checks.
- SQLAlchemy models for 23 tables.
- Alembic initial migration with `btree_gist` and the appointment exclusion constraint.
- Docker Compose for PostgreSQL, Redis, API; Caddyfile placeholder.
- CI workflow for lint, types, tests.
- Tests for health, config validation, migrations, exclusion constraint, cross-tenant FK.

### Verification

- `ruff check .` — clean.
- `mypy app` — clean.
- `pytest -q` — 13 passed (PostgreSQL 17.12 local).
- `alembic upgrade head` → `downgrade base` → `upgrade head` — passed.
- `alembic check` — no new upgrade operations.
- Uvicorn smoke — `/health/live`, `/health/ready`, `/` returned 200.
- Docker Compose YAML parsed; containers not run because Docker is not installed.
- GitHub Actions workflow created but not executed on GitHub.

### Telegram Mini App verification

- Checked official Telegram Mini Apps, Bot API and Bots FAQ documentation.
- Added `02-Architecture/Telegram-Mini-App-Technical-Verification.md`.
- Added ADR-026 (official `telegram-web-app.js` + facade), ADR-027 (Main Mini App/Menu Button), ADR-028 (refresh JWT rotation).
- Recorded: one Main Mini App per bot; `initData` empty for keyboard/inline; Attachment Menu restricted; no background Mini App; Bot API 403/429; `requestWriteAccess` is user-gesture only.

### Auth Foundation

- Implemented initData HMAC validation, auth_date, replay protection, JWT access/refresh rotation, hashed refresh tokens, logout, auth_version.
- Added CLIENT/OWNER from DB, owner guard, tenant resolution, seed, `/auth/*` endpoints.
- Added migration `0002_auth_foundation`; 39 tests passed with PostgreSQL + Redis.
- Uvicorn smoke against real PostgreSQL + Redis: `/health/ready`, `/auth/telegram`, `/auth/me` passed.

### Notification Foundation

- `notifications` is a PostgreSQL transactional outbox; booking writes rows in the same transaction.
- Standalone worker: `FOR UPDATE SKIP LOCKED`, retry/backoff, 429/403 handling, stale recovery, DEAD/DLQ.
- Reminder scheduler: 24h/2h rows, dedupe keys, cancellation on cancel/reschedule, re-check before send.
- Client preferences (24h/2h/service) and notification history API with tenant isolation.
- Mini App `/notifications` page, profile entry, loading/error/retry states.
- Worker heartbeat and `GET /health/worker`; Compose `worker` service.
- Migration `0003_notification_foundation`; 104 backend + 36 frontend tests.

### Booking Foundation

- Added public services/masters/availability endpoints.
- Added timezone-aware availability with hours, breaks, exceptions, buffers, lead/horizon.
- Added transactional appointment creation with required `Idempotency-Key` and snapshots.
- Added advisory lock + exclusion constraint double-booking protection.
- Added client cancel and atomic reschedule.
- Added Mini App booking wizard, appointments list/detail, cancel and reschedule.
- Added client/owner notifications after commit; Telegram errors do not roll back bookings.
- Added 16 booking tests; total 94 backend, 35 frontend. ADR-029/030.

### Mini App Foundation

- Added `apps/mini-app` with React 19, TypeScript, Vite 8, Tailwind CSS 4.
- Added official `telegram-web-app.js` + typed TelegramBridge with dev mock.
- Integrated existing `/auth/telegram`, refresh/logout, in-memory tokens, 401/403/503 states.
- Added tenant `start_param`/default/fallback and public `GET /api/v1/b/{slug}`.
- Added 4-tab navigation and screens: Home, Services, Masters, Booking, Appointments, Profile, Contacts, Promos.
- Added design reference analysis and updated Design System tokens.
- 32 frontend tests; typecheck/lint/format/build pass. Backend 78 tests pass.

### Bot Foundation

- Added aiogram 3.32 bot module: factory, dispatcher, routers, handlers, keyboards, middlewares, filters, services, runtime.
- Implemented `/start`, `/help`, `/menu`, `/cancel` in Russian; `/start` resolves tenant from `start_param` or default slug and prepares the Mini App button.
- Added safe Mini App stub when `MINI_APP_URL` is empty; no invented URL.
- Added `setChatMenuButton` / Main Mini App readiness check; one bot has one Main Mini App.
- Added polling runtime (`python -m app.bot`) and FastAPI webhook (`POST /api/v1/telegram/webhook`) with secret validation; modes are mutually exclusive.
- Added outbound Telegram gateway with 403 blocked handling, 429 `retry_after`, network/API errors, 4096-char limit and PII-safe logs.
- Added 76 tests: bot config, handlers, dispatcher, start_param, gateway, webhook.
- Real Telegram/Mini App not called in tests; webhook smoke used a dummy token.
