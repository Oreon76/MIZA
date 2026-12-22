from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

import jwt
import uuid6

from app.application.auth.errors import AuthError

TokenKind = Literal["access", "refresh"]


@dataclass(frozen=True)
class IssuedToken:
    token: str
    jti: str
    expires_at: datetime


@dataclass(frozen=True)
class AccessClaims:
    sub: UUID
    tid: int
    bid: UUID
    role: str
    ver: int
    jti: str
    exp: int


@dataclass(frozen=True)
class RefreshClaims:
    sub: UUID
    bid: UUID
    fam: UUID
    ver: int
    jti: str
    exp: int


class TokenError(AuthError):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(code=code, detail=detail)


def _token_error(code: str, detail: str) -> TokenError:
    return TokenError(code, detail)


class JwtService:
    def __init__(
        self,
        *,
        secret: str,
        issuer: str,
        audience: str,
        access_ttl_seconds: int,
        refresh_ttl_days: int,
    ) -> None:
        if len(secret) < 32:
            raise ValueError("JWT secret must be at least 32 characters")
        self._secret = secret
        self._issuer = issuer
        self._audience = audience
        self._access_ttl_seconds = access_ttl_seconds
        self._refresh_ttl_seconds = refresh_ttl_days * 24 * 60 * 60

    @property
    def access_ttl_seconds(self) -> int:
        return self._access_ttl_seconds

    @property
    def refresh_ttl_seconds(self) -> int:
        return self._refresh_ttl_seconds

    def issue_access(
        self,
        *,
        user_id: UUID,
        telegram_id: int,
        business_id: UUID,
        role: str,
        auth_version: int,
        now: datetime | None = None,
        ttl_seconds: int | None = None,
    ) -> IssuedToken:
        issued_at = now or datetime.now(UTC)
        ttl = self._access_ttl_seconds if ttl_seconds is None else ttl_seconds
        expires_at = issued_at + timedelta(seconds=ttl)
        jti = str(uuid6.uuid7())
        payload: dict[str, Any] = {
            "iss": self._issuer,
            "aud": self._audience,
            "sub": str(user_id),
            "tid": telegram_id,
            "bid": str(business_id),
            "role": role,
            "ver": auth_version,
            "jti": jti,
            "iat": int(issued_at.timestamp()),
            "exp": int(expires_at.timestamp()),
            "typ": "access",
        }
        return IssuedToken(
            token=jwt.encode(payload, self._secret, algorithm="HS256"),
            jti=jti,
            expires_at=expires_at,
        )

    def issue_refresh(
        self,
        *,
        user_id: UUID,
        business_id: UUID,
        family_id: UUID,
        auth_version: int,
        now: datetime | None = None,
        ttl_seconds: int | None = None,
    ) -> IssuedToken:
        issued_at = now or datetime.now(UTC)
        ttl = self._refresh_ttl_seconds if ttl_seconds is None else ttl_seconds
        expires_at = issued_at + timedelta(seconds=ttl)
        jti = str(uuid6.uuid7())
        payload: dict[str, Any] = {
            "iss": self._issuer,
            "aud": self._audience,
            "sub": str(user_id),
            "bid": str(business_id),
            "fam": str(family_id),
            "ver": auth_version,
            "jti": jti,
            "iat": int(issued_at.timestamp()),
            "exp": int(expires_at.timestamp()),
            "typ": "refresh",
        }
        return IssuedToken(
            token=jwt.encode(payload, self._secret, algorithm="HS256"),
            jti=jti,
            expires_at=expires_at,
        )

    def decode_access(self, token: str) -> AccessClaims:
        payload = self._decode(token, expected_type="access")
        try:
            return AccessClaims(
                sub=UUID(str(payload["sub"])),
                tid=int(payload["tid"]),
                bid=UUID(str(payload["bid"])),
                role=str(payload["role"]),
                ver=int(payload["ver"]),
                jti=str(payload["jti"]),
                exp=int(payload["exp"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise _token_error("TOKEN_INVALID", "Некорректный токен.") from exc

    def decode_refresh(self, token: str) -> RefreshClaims:
        payload = self._decode(token, expected_type="refresh")
        try:
            return RefreshClaims(
                sub=UUID(str(payload["sub"])),
                bid=UUID(str(payload["bid"])),
                fam=UUID(str(payload["fam"])),
                ver=int(payload["ver"]),
                jti=str(payload["jti"]),
                exp=int(payload["exp"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise _token_error("TOKEN_INVALID", "Некорректный токен.") from exc

    def _decode(self, token: str, *, expected_type: TokenKind) -> dict[str, Any]:
        if not token or len(token) > 4096:
            raise _token_error("TOKEN_INVALID", "Некорректный токен.")
        try:
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=["HS256"],
                audience=self._audience,
                issuer=self._issuer,
                options={"require": ["exp", "iat", "sub", "iss", "aud"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise _token_error("TOKEN_EXPIRED", "Срок действия токена истёк.") from exc
        except jwt.InvalidTokenError as exc:
            raise _token_error("TOKEN_INVALID", "Некорректный токен.") from exc

        if not isinstance(payload, dict) or payload.get("typ") != expected_type:
            raise _token_error("TOKEN_INVALID", "Некорректный токен.")
        return payload
