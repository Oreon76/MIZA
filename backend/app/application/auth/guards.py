from __future__ import annotations

import hashlib

from redis.exceptions import RedisError

from app.application.auth.errors import AuthError
from app.infrastructure.redis.client import RedisStore


def _unavailable() -> AuthError:
    return AuthError(
        code="AUTH_UNAVAILABLE",
        detail="Авторизация временно недоступна. Повторите позже.",
        status_code=503,
        title="Authentication unavailable",
    )


class ReplayGuard:
    """Atomically consume a raw initData fingerprint for JWT exchange."""

    def __init__(self, redis: RedisStore, *, ttl_seconds: int) -> None:
        self._redis = redis
        self._ttl = ttl_seconds

    async def consume(self, fingerprint: str) -> None:
        key = f"auth:init_data:{fingerprint}"
        try:
            accepted = await self._redis.set(key, "1", nx=True, ex=self._ttl)
        except RedisError as exc:
            raise _unavailable() from exc
        if not accepted:
            raise AuthError(
                code="INIT_DATA_REPLAY",
                detail="Данные Telegram уже использованы. Откройте Mini App заново.",
            )


class RateLimiter:
    """Small fixed-window limiter for auth endpoints.

    Fails closed when Redis is unavailable: auth must not silently lose
    replay/rate protection.
    """

    def __init__(self, redis: RedisStore, *, window_seconds: int = 60) -> None:
        self._redis = redis
        self._window = window_seconds

    async def check(
        self,
        *,
        scope: str,
        identifier: str,
        limit: int,
    ) -> None:
        digest = hashlib.sha256(identifier.encode("utf-8")).hexdigest()[:32]
        key = f"auth:rate:{scope}:{digest}"
        try:
            count = await self._redis.incr(key)
            if count == 1:
                await self._redis.expire(key, self._window)
        except RedisError as exc:
            raise _unavailable() from exc

        if count > limit:
            raise AuthError(
                code="RATE_LIMITED",
                detail="Слишком много попыток. Попробуйте позже.",
                status_code=429,
                title="Too many requests",
            )
