from __future__ import annotations

import asyncio
import sys

import structlog

from app.bot.runtime import run_polling
from app.core.config import BotMode, get_settings
from app.core.logging import configure_logging

logger = structlog.get_logger(__name__)


def main() -> int:
    settings = get_settings()
    configure_logging(settings)
    if settings.bot_mode is not BotMode.polling:
        logger.error(
            "bot_polling_not_started",
            reason="BOT_MODE must be polling",
            mode=settings.bot_mode.value,
        )
        return 2
    try:
        asyncio.run(run_polling(settings))
    except KeyboardInterrupt:
        logger.info("bot_polling_interrupted")
    except Exception as exc:
        logger.error("bot_polling_failed", error_type=type(exc).__name__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
