from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter(tags=["health"])


@router.get("/health/live")
async def live(request: Request) -> dict[str, str]:
    settings = request.app.state.settings
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
    }


@router.get("/health/worker")
async def worker_ready(request: Request) -> JSONResponse:
    redis = getattr(request.app.state, "redis", None)
    if redis is None:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "checks": {"redis": "not_configured"}},
        )
    try:
        heartbeat = await redis.get("notification:worker:heartbeat")
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "checks": {"worker": "error"}},
        )
    if not heartbeat:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "checks": {"worker": "no_heartbeat"}},
        )
    return JSONResponse(
        status_code=200,
        content={"status": "ready", "checks": {"worker": "ok"}},
    )


@router.get("/health/ready")
async def ready(request: Request) -> JSONResponse:
    checks: dict[str, str] = {}
    database = request.app.state.db
    try:
        await database.check()
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "error"

    redis = getattr(request.app.state, "redis", None)
    if redis is None:
        checks["redis"] = "not_configured"
    else:
        try:
            await redis.ping()
            checks["redis"] = "ok"
        except Exception:
            checks["redis"] = "error"

    is_ready = checks.get("database") == "ok" and checks.get("redis") == "ok"
    return JSONResponse(
        status_code=200 if is_ready else 503,
        content={
            "status": "ready" if is_ready else "not_ready",
            "checks": checks,
        },
    )
