from __future__ import annotations

import hashlib
import hmac
import json
import time
from urllib.parse import urlencode
from uuid import UUID

import asyncpg
import uuid6

TEST_BOT_TOKEN = "123456789:TEST-TOKEN-FOR-MIZA-AUTH-ONLY"
TEST_SECRET = "test-secret-key-for-miza-auth-foundation"


def build_init_data(
    *,
    bot_token: str = TEST_BOT_TOKEN,
    telegram_id: int = 900000001,
    first_name: str = "Test",
    last_name: str | None = "User",
    username: str | None = "test_user",
    language_code: str | None = "ru",
    auth_date: int | None = None,
    query_id: str | None = None,
    start_param: str | None = None,
    allows_write_to_pm: bool = True,
    raw_user: str | None = None,
    omit_hash: bool = False,
    hash_override: str | None = None,
    extra: dict[str, str] | None = None,
) -> str:
    user = {
        "id": telegram_id,
        "first_name": first_name,
        "last_name": last_name,
        "username": username,
        "language_code": language_code,
        "allows_write_to_pm": allows_write_to_pm,
    }
    pairs: dict[str, str] = {
        "auth_date": str(int(time.time()) if auth_date is None else auth_date),
        "query_id": query_id or f"query-{uuid6.uuid7().hex}",
        "user": raw_user
        if raw_user is not None
        else json.dumps(user, separators=(",", ":"), ensure_ascii=False),
    }
    if start_param is not None:
        pairs["start_param"] = start_param
    if extra:
        pairs.update(extra)

    data_check_string = "\n".join(f"{key}={value}" for key, value in sorted(pairs.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    computed = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()

    if not omit_hash:
        pairs["hash"] = hash_override if hash_override is not None else computed
    return urlencode(list(pairs.items()))


def unique_slug(prefix: str) -> str:
    return f"{prefix}-{uuid6.uuid7().hex[:10]}"


def unique_telegram_id() -> int:
    return 1_000_000_000 + (uuid6.uuid7().int % 1_000_000_000)


async def create_business(database_url: str, slug: str, *, status: str = "active") -> UUID:
    business_id = uuid6.uuid7()
    conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
    try:
        await conn.execute(
            "INSERT INTO businesses (id, slug, name, status) VALUES ($1, $2, $3, $4)",
            business_id,
            slug,
            f"Test {slug}",
            status,
        )
    finally:
        await conn.close()
    return business_id


async def create_owner(database_url: str, business_id: UUID, telegram_id: int) -> UUID:
    user_id = uuid6.uuid7()
    conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
    try:
        await conn.execute(
            "INSERT INTO users (id, telegram_id, first_name) VALUES ($1, $2, $3)",
            user_id,
            telegram_id,
            "Owner",
        )
        await conn.execute(
            "INSERT INTO business_memberships (id, business_id, user_id, role, is_active) "
            "VALUES ($1, $2, $3, 'OWNER', true)",
            uuid6.uuid7(),
            business_id,
            user_id,
        )
    finally:
        await conn.close()
    return user_id


async def bump_auth_version(database_url: str, user_id: UUID, version: int = 2) -> None:
    conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
    try:
        await conn.execute(
            "UPDATE users SET auth_version = $1 WHERE id = $2",
            version,
            user_id,
        )
    finally:
        await conn.close()
