from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qsl

from app.application.auth.errors import AuthError

MAX_INIT_DATA_BYTES = 16_384
MAX_CLOCK_SKEW_SECONDS = 60
START_PARAM_RE = re.compile(r"^[A-Za-z0-9_-]{0,512}$")
BUSINESS_PARAM_RE = re.compile(r"^b_([a-z0-9][a-z0-9-]{0,63})(?:__[A-Za-z0-9_-]+)?$")
HASH_RE = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class TelegramUser:
    id: int
    first_name: str
    last_name: str | None
    username: str | None
    language_code: str | None
    photo_url: str | None
    allows_write_to_pm: bool | None


def business_slug_from_start_param(start_param: str | None) -> str | None:
    """Extract a tenant routing hint from a Telegram start parameter.

    This is never an authorization signal: membership and role are resolved
    from the database after the signed initData is validated.
    """
    if not start_param:
        return None
    match = BUSINESS_PARAM_RE.fullmatch(start_param)
    return match.group(1) if match else None


@dataclass(frozen=True)
class ValidatedInitData:
    auth_date: int
    query_id: str | None
    user: TelegramUser
    start_param: str | None
    hash: str
    fingerprint: str

    def business_slug_from_start_param(self) -> str | None:
        return business_slug_from_start_param(self.start_param)


def _invalid(detail: str = "Некорректные данные Telegram.") -> AuthError:
    return AuthError(code="INIT_DATA_INVALID", detail=detail)


def _parse_pairs(raw: str) -> dict[str, str]:
    if not raw or not raw.strip():
        raise _invalid("Пустые данные Telegram.")
    if len(raw.encode("utf-8")) > MAX_INIT_DATA_BYTES:
        raise _invalid("Слишком большой объём данных Telegram.")

    parsed = parse_qsl(raw, keep_blank_values=True, strict_parsing=False)
    if len(parsed) != len({key for key, _ in parsed}):
        raise _invalid("Дублирующиеся поля Telegram.")

    pairs = dict(parsed)
    if not pairs.get("hash"):
        raise _invalid("Отсутствует подпись Telegram.")
    return pairs


def _check_signature(pairs: dict[str, str], bot_token: str) -> str:
    if not bot_token:
        raise AuthError(
            code="AUTH_UNAVAILABLE",
            detail="Авторизация временно недоступна.",
            status_code=503,
            title="Authentication unavailable",
        )

    received = pairs["hash"].lower()
    if not HASH_RE.fullmatch(received):
        raise _invalid("Некорректная подпись Telegram.")

    data_check_string = "\n".join(
        f"{key}={value}" for key, value in sorted(pairs.items()) if key != "hash"
    )
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    expected = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(expected, received):
        raise _invalid()
    return received


def _parse_auth_date(pairs: dict[str, str], ttl_seconds: int, now: float) -> int:
    raw = pairs.get("auth_date")
    if raw is None:
        raise _invalid("Отсутствует дата авторизации.")
    try:
        auth_date = int(raw)
    except (TypeError, ValueError) as exc:
        raise _invalid("Некорректная дата авторизации.") from exc

    current = int(now)
    if auth_date > current + MAX_CLOCK_SKEW_SECONDS:
        raise _invalid("Дата авторизации в будущем.")
    if current - auth_date > ttl_seconds:
        raise AuthError(
            code="INIT_DATA_EXPIRED",
            detail="Данные Telegram устарели. Откройте Mini App заново.",
        )
    if auth_date <= 0:
        raise _invalid("Некорректная дата авторизации.")
    return auth_date


def _optional_str(value: Any, *, max_length: int) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise _invalid("Некорректное поле профиля Telegram.")
    if len(value) > max_length:
        raise _invalid("Слишком длинное поле профиля Telegram.")
    return value


def _parse_user(raw_user: str | None) -> TelegramUser:
    if not raw_user:
        raise _invalid("Отсутствует пользователь Telegram.")
    try:
        data = json.loads(raw_user)
    except (TypeError, ValueError) as exc:
        raise _invalid("Некорректный профиль Telegram.") from exc
    if not isinstance(data, dict):
        raise _invalid("Некорректный профиль Telegram.")

    telegram_id = data.get("id")
    if isinstance(telegram_id, bool) or not isinstance(telegram_id, int):
        raise _invalid("Некорректный Telegram ID.")
    if telegram_id <= 0 or telegram_id > 2**52:
        raise _invalid("Некорректный Telegram ID.")
    if data.get("is_bot") is True:
        raise _invalid("Боты не могут авторизоваться как клиенты.")

    first_name = data.get("first_name")
    if not isinstance(first_name, str) or not first_name.strip():
        raise _invalid("Отсутствует имя пользователя Telegram.")
    if len(first_name) > 255:
        raise _invalid("Слишком длинное имя пользователя.")

    allows_write = data.get("allows_write_to_pm")
    if allows_write is not None and not isinstance(allows_write, bool):
        raise _invalid("Некорректное разрешение на сообщения.")

    photo_url = _optional_str(data.get("photo_url"), max_length=2048)
    if photo_url and not photo_url.startswith(("https://", "http://")):
        raise _invalid("Некорректная ссылка на фото.")

    return TelegramUser(
        id=telegram_id,
        first_name=first_name.strip(),
        last_name=_optional_str(data.get("last_name"), max_length=255),
        username=_optional_str(data.get("username"), max_length=64),
        language_code=_optional_str(data.get("language_code"), max_length=10),
        photo_url=photo_url,
        allows_write_to_pm=allows_write,
    )


def _parse_start_param(pairs: dict[str, str]) -> str | None:
    start_param = pairs.get("start_param")
    if start_param is None or start_param == "":
        return None
    if not START_PARAM_RE.fullmatch(start_param):
        raise _invalid("Некорректный start_param.")
    return start_param


def validate_init_data(
    raw: str,
    *,
    bot_token: str,
    ttl_seconds: int,
    now: float | None = None,
) -> ValidatedInitData:
    """Validate Telegram Mini App initData using the official HMAC algorithm.

    The raw string is never logged. Any parsing/validation failure is returned
    as a stable public auth error.
    """
    pairs = _parse_pairs(raw)
    received_hash = _check_signature(pairs, bot_token)
    auth_date = _parse_auth_date(pairs, ttl_seconds, now or time.time())
    user = _parse_user(pairs.get("user"))
    start_param = _parse_start_param(pairs)
    query_id = pairs.get("query_id")
    if query_id is not None and (not query_id or len(query_id) > 128):
        raise _invalid("Некорректный query_id.")

    return ValidatedInitData(
        auth_date=auth_date,
        query_id=query_id,
        user=user,
        start_param=start_param,
        hash=received_hash,
        fingerprint=hashlib.sha256(raw.encode("utf-8")).hexdigest(),
    )
