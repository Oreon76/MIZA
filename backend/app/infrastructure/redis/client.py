from typing import Protocol, cast

from redis.asyncio import Redis


class RedisStore(Protocol):
    """Minimal async Redis surface used by auth.

    FakeRedis and redis.asyncio.Redis both satisfy this protocol.
    """

    async def ping(self) -> bool: ...

    async def set(
        self,
        name: str,
        value: str,
        *,
        nx: bool | None = None,
        ex: int | None = None,
    ) -> bool | None: ...

    async def incr(self, name: str) -> int: ...

    async def expire(self, name: str, time: int) -> bool: ...

    async def delete(self, *names: str) -> int: ...

    async def aclose(self) -> None: ...


def create_redis(url: str) -> RedisStore:
    return cast(
        RedisStore,
        Redis.from_url(
            url,
            decode_responses=True,
            socket_connect_timeout=3,
            socket_timeout=3,
            health_check_interval=30,
        ),
    )
