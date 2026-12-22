from fastapi import APIRouter, Request

from app.api.auth import router as auth_router
from app.api.booking import router as booking_router
from app.api.businesses import router as businesses_router
from app.api.developer import router as developer_router
from app.api.media import router as media_router
from app.api.notifications import router as notifications_router
from app.api.telegram import router as telegram_router

router = APIRouter(prefix="/api/v1")
router.include_router(auth_router)
router.include_router(businesses_router)
router.include_router(developer_router)
router.include_router(media_router)
router.include_router(booking_router)
router.include_router(notifications_router)
router.include_router(telegram_router)


@router.get("/meta", tags=["meta"])
async def meta(request: Request) -> dict[str, str]:
    settings = request.app.state.settings
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env.value,
    }
