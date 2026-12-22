from __future__ import annotations

import hmac

import structlog
from aiogram.types import Update
from fastapi import APIRouter, Request
from pydantic import ValidationError

from app.core.config import BotMode
from app.core.errors import AppError

router = APIRouter(prefix="/telegram", tags=["telegram"])
logger = structlog.get_logger(__name__)

SECRET_HEADER = "X-Telegram-Bot-Api-Secret-Token"


def _disabled() -> AppError:
    return AppError(
        code="WEBHOOK_DISABLED",
        title="Webhook disabled",
        detail="Webhook is not enabled.",
        status_code=404,
    )


@router.post("/webhook")
async def telegram_webhook(request: Request) -> dict[str, bool]:
    settings = request.app.state.settings
    if settings.bot_mode is not BotMode.webhook:
        raise _disabled()

    secret = settings.bot_webhook_secret
    provided = request.headers.get(SECRET_HEADER)
    if not secret or not provided or not hmac.compare_digest(provided, secret):
        raise AppError(
            code="WEBHOOK_UNAUTHORIZED",
            title="Webhook unauthorized",
            detail="Webhook request rejected.",
            status_code=403,
        )

    dispatcher = getattr(request.app.state, "bot_dispatcher", None)
    bot = getattr(request.app.state, "bot", None)
    if dispatcher is None or bot is None:
        raise AppError(
            code="WEBHOOK_UNAVAILABLE",
            title="Webhook unavailable",
            detail="Bot is not configured.",
            status_code=503,
        )

    try:
        payload = await request.json()
    except ValueError as exc:
        raise AppError(
            code="WEBHOOK_INVALID",
            title="Invalid webhook payload",
            detail="Invalid update payload.",
            status_code=400,
        ) from exc

    try:
        update = Update.model_validate(payload)
    except ValidationError as exc:
        raise AppError(
            code="WEBHOOK_INVALID",
            title="Invalid webhook payload",
            detail="Invalid update payload.",
            status_code=400,
        ) from exc

    try:
        await dispatcher.feed_update(bot, update)
    except Exception as exc:
        # Telegram retries non-2xx responses; aiogram's error router handles
        # expected handler failures, so this is only an unexpected transport bug.
        logger.error(
            "telegram_webhook_failed",
            update_id=update.update_id,
            error_type=type(exc).__name__,
        )
        raise
    return {"ok": True}
