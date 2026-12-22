# MIZA Backend

FastAPI + aiogram 3 backend for MIZA. See the repository root `README.md` for setup.

## Commands

```powershell
..\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
..\.venv\Scripts\python.exe -m app.bot          # BOT_MODE=polling
..\.venv\Scripts\python.exe -m app.worker       # notification worker + scheduler
..\.venv\Scripts\alembic.exe upgrade head
..\.venv\Scripts\pytest.exe -q
..\.venv\Scripts\ruff.exe check .
..\.venv\Scripts\mypy.exe app
```

## Layers

- `app/api` — HTTP routes, auth deps, Telegram webhook, notification preferences/history.
- `app/application/auth` — initData, JWT, refresh rotation, tenant/role logic.
- `app/application/booking` — availability, create/cancel/reschedule, outbox writes.
- `app/application/notifications` — templates and transactional outbox service.
- `app/bot` — aiogram factory, routers, handlers, keyboards, middlewares, services.
- `app/core` — settings, logging, errors, middleware.
- `app/domain` — enums and pure business rules.
- `app/infrastructure/db` — engine, sessions, SQLAlchemy models.
- `app/worker` — notification worker, reminder scheduler, heartbeat loop.
- `alembic` — migrations (`0001` schema, `0002` auth, `0003` notifications).

Owner Panel and payment code are not present yet.
