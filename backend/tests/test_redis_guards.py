from __future__ import annotations

import os

import pytest

from app.application.auth.errors import AuthError
from app.application.auth.guards import RateLimiter, ReplayGuard
from app.infrastructure.redis.client import create_redis


@pytest.mark.asyncio
async def test_replay_and_rate_limit_on_real_redis() -> None:
    url = os.getenv("TEST_REDIS_URL")
    if not url:
        pytest.skip("TEST_REDIS_URL is not set")
    redis = create_redis(url)
    try:
        replay = ReplayGuard(redis, ttl_seconds=60)
        fingerprint = f"test-{os.urandom(12).hex()}"
        await replay.consume(fingerprint)
        with pytest.raises(AuthError) as error:
            await replay.consume(fingerprint)
        assert error.value.code == "INIT_DATA_REPLAY"

        limiter = RateLimiter(redis, window_seconds=60)
        identifier = f"test-{os.urandom(12).hex()}"
        await limiter.check(scope="test", identifier=identifier, limit=1)
        with pytest.raises(AuthError) as rate_error:
            await limiter.check(scope="test", identifier=identifier, limit=1)
        assert rate_error.value.code == "RATE_LIMITED"
    finally:
        await redis.aclose()
