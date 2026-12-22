from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

import uuid6
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.auth.errors import AuthError
from app.application.auth.guards import RateLimiter, ReplayGuard
from app.application.auth.init_data import ValidatedInitData, validate_init_data
from app.application.auth.tokens import AccessClaims, JwtService, RefreshClaims, TokenError
from app.core.config import Settings
from app.domain.enums import PlatformRole
from app.infrastructure.db.models import (
    Business,
    BusinessMembership,
    RefreshToken,
    User,
)
from app.infrastructure.redis.client import RedisStore


@dataclass(frozen=True)
class MembershipContext:
    business_id: UUID
    slug: str
    name: str
    role: str


@dataclass(frozen=True)
class AuthContext:
    user: User
    business: Business
    role: str
    memberships: list[MembershipContext]
    auth_version: int
    jti: str
    business_role: str = "CLIENT"
    is_main_developer: bool = False


@dataclass(frozen=True)
class AuthTokens:
    access_token: str
    refresh_token: str
    access_expires_in: int
    refresh_expires_in: int


@dataclass(frozen=True)
class AuthResult:
    user: User
    business: Business
    role: str
    memberships: list[MembershipContext]
    tokens: AuthTokens
    business_role: str = "CLIENT"
    is_main_developer: bool = False


def _token_hash(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _unauthorized(code: str, detail: str) -> AuthError:
    return AuthError(code=code, detail=detail)


class AuthService:
    def __init__(
        self,
        *,
        session: AsyncSession,
        settings: Settings,
        redis: RedisStore | None,
    ) -> None:
        self._session = session
        self._settings = settings
        self._jwt = JwtService(
            secret=settings.secret_key,
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            access_ttl_seconds=settings.access_token_ttl_seconds,
            refresh_ttl_days=settings.refresh_token_ttl_days,
        )
        if redis is None:
            self._replay = None
            self._rate = None
        else:
            self._replay = ReplayGuard(redis, ttl_seconds=settings.replay_ttl_seconds)
            self._rate = RateLimiter(redis)

    def _guards(self) -> tuple[ReplayGuard, RateLimiter]:
        if self._replay is None or self._rate is None:
            raise AuthError(
                code="AUTH_UNAVAILABLE",
                detail="Авторизация временно недоступна. Повторите позже.",
                status_code=503,
                title="Authentication unavailable",
            )
        return self._replay, self._rate

    async def login(
        self,
        *,
        init_data: str,
        business_slug: str | None,
        client_ip: str,
    ) -> AuthResult:
        replay, rate = self._guards()
        await rate.check(
            scope="telegram",
            identifier=client_ip,
            limit=self._settings.auth_rate_limit_per_minute,
        )
        validated = validate_init_data(
            init_data,
            bot_token=self._settings.bot_token or "",
            ttl_seconds=self._settings.init_data_ttl_seconds,
        )
        await replay.consume(validated.fingerprint)

        business = await self._resolve_business(self._business_slug(business_slug, validated))
        user = await self._upsert_user(validated)
        business_role, memberships = await self._resolve_memberships(user.id, business.id)
        role, is_main_developer = self._effective_role(user, business_role)
        tokens = await self._issue_tokens(
            user=user,
            business=business,
            role=role,
            family_id=uuid6.uuid7(),
        )
        await self._session.commit()
        return AuthResult(
            user=user,
            business=business,
            role=role,
            memberships=memberships,
            tokens=tokens,
            business_role=business_role,
            is_main_developer=is_main_developer,
        )

    async def login_dev(self, *, business_slug: str | None) -> AuthResult:
        if not self._settings.dev_auth_enabled:
            raise AuthError(
                code="NOT_FOUND",
                detail="Not found.",
                status_code=404,
                title="Not found",
            )

        business = await self._resolve_business(
            (business_slug or self._settings.default_business_slug).strip().lower()
        )
        user = await self._upsert_dev_user()
        business_role, memberships = await self._resolve_memberships(user.id, business.id)
        role, is_main_developer = self._effective_role(user, business_role)
        tokens = await self._issue_tokens(
            user=user,
            business=business,
            role=role,
            family_id=uuid6.uuid7(),
        )
        await self._session.commit()
        return AuthResult(
            user=user,
            business=business,
            role=role,
            memberships=memberships,
            tokens=tokens,
            business_role=business_role,
            is_main_developer=is_main_developer,
        )

    async def _upsert_dev_user(self) -> User:
        telegram_id = self._settings.dev_auth_telegram_id
        user = await self._session.scalar(select(User).where(User.telegram_id == telegram_id))
        now = datetime.now(UTC)
        if user is None:
            user = User(
                telegram_id=telegram_id,
                first_name="Dev Client",
                username="dev_client",
                last_seen_at=now,
            )
            self._session.add(user)
            await self._session.flush()
            return user

        user.last_seen_at = now
        await self._session.flush()
        return user

    async def refresh(self, *, refresh_token: str, client_ip: str) -> AuthResult:
        _, rate = self._guards()
        await rate.check(
            scope="refresh",
            identifier=client_ip,
            limit=self._settings.auth_refresh_rate_limit_per_minute,
        )
        try:
            claims = self._jwt.decode_refresh(refresh_token)
        except TokenError as exc:
            if exc.code == "TOKEN_EXPIRED":
                raise _unauthorized("REFRESH_TOKEN_EXPIRED", "Сессия истекла.") from exc
            raise _unauthorized("REFRESH_TOKEN_INVALID", "Сессия недействительна.") from exc

        now = datetime.now(UTC)
        row = await self._session.scalar(
            select(RefreshToken)
            .where(RefreshToken.token_hash == _token_hash(refresh_token))
            .with_for_update()
        )
        if (
            row is None
            or row.user_id != claims.sub
            or row.business_id != claims.bid
            or row.family_id != claims.fam
        ):
            raise _unauthorized("REFRESH_TOKEN_INVALID", "Сессия недействительна.")

        if row.revoked_at is not None or row.replaced_by_id is not None:
            await self._revoke_family(row.family_id, now)
            await self._session.commit()
            raise _unauthorized("REFRESH_TOKEN_REUSED", "Сессия уже использована.")

        if row.expires_at <= now:
            row.revoked_at = now
            await self._session.commit()
            raise _unauthorized("REFRESH_TOKEN_EXPIRED", "Сессия истекла.")

        user = await self._session.get(User, row.user_id)
        if (
            user is None
            or user.deleted_at is not None
            or user.anonymized_at is not None
            or user.auth_version != row.auth_version
        ):
            await self._revoke_family(row.family_id, now)
            await self._session.commit()
            raise _unauthorized("SESSION_REVOKED", "Сессия отозвана.")

        business = await self._session.get(Business, row.business_id)
        if business is None or business.deleted_at is not None:
            await self._revoke_family(row.family_id, now)
            await self._session.commit()
            raise _unauthorized("SESSION_REVOKED", "Сессия отозвана.")
        if business.status != "active":
            raise AuthError(
                code="BUSINESS_SUSPENDED",
                detail="Барбершоп временно недоступен.",
                status_code=403,
                title="Business suspended",
            )

        business_role, memberships = await self._resolve_memberships(user.id, business.id)
        role, is_main_developer = self._effective_role(user, business_role)
        new_refresh = self._jwt.issue_refresh(
            user_id=user.id,
            business_id=business.id,
            family_id=row.family_id,
            auth_version=user.auth_version,
        )
        access = self._jwt.issue_access(
            user_id=user.id,
            telegram_id=user.telegram_id,
            business_id=business.id,
            role=role,
            auth_version=user.auth_version,
        )
        new_row = RefreshToken(
            id=UUID(new_refresh.jti),
            user_id=user.id,
            business_id=business.id,
            token_hash=_token_hash(new_refresh.token),
            family_id=row.family_id,
            auth_version=user.auth_version,
            expires_at=new_refresh.expires_at,
        )
        row.revoked_at = now
        row.last_used_at = now
        self._session.add(new_row)
        await self._session.flush()
        row.replaced_by_id = new_row.id
        await self._session.commit()

        return AuthResult(
            user=user,
            business=business,
            role=role,
            memberships=memberships,
            tokens=AuthTokens(
                access_token=access.token,
                refresh_token=new_refresh.token,
                access_expires_in=self._settings.access_token_ttl_seconds,
                refresh_expires_in=self._settings.refresh_token_ttl_days * 86400,
            ),
            business_role=business_role,
            is_main_developer=is_main_developer,
        )

    async def logout(self, *, refresh_token: str, client_ip: str) -> None:
        _, rate = self._guards()
        await rate.check(
            scope="logout",
            identifier=client_ip,
            limit=self._settings.auth_logout_rate_limit_per_minute,
        )
        try:
            self._jwt.decode_refresh(refresh_token)
        except TokenError:
            # Logout is idempotent and should not become an oracle.
            return

        row = await self._session.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == _token_hash(refresh_token))
        )
        if row is not None:
            await self._revoke_family(row.family_id, datetime.now(UTC))
            await self._session.commit()

    async def load_context(self, access_token: str) -> AuthContext:
        claims = self._jwt.decode_access(access_token)
        return await self._context_from_claims(claims)

    async def _context_from_claims(self, claims: AccessClaims) -> AuthContext:
        user = await self._session.get(User, claims.sub)
        if user is None or user.deleted_at is not None or user.anonymized_at is not None:
            raise _unauthorized("SESSION_REVOKED", "Сессия отозвана.")
        if user.auth_version != claims.ver:
            raise _unauthorized("SESSION_REVOKED", "Сессия отозвана.")

        business = await self._session.get(Business, claims.bid)
        if business is None or business.deleted_at is not None:
            raise _unauthorized("SESSION_REVOKED", "Сессия отозвана.")
        if business.status != "active":
            raise AuthError(
                code="BUSINESS_SUSPENDED",
                detail="Барбершоп временно недоступен.",
                status_code=403,
                title="Business suspended",
            )

        business_role, memberships = await self._resolve_memberships(user.id, business.id)
        role, is_main_developer = self._effective_role(user, business_role)
        return AuthContext(
            user=user,
            business=business,
            role=role,
            memberships=memberships,
            auth_version=user.auth_version,
            jti=claims.jti,
            business_role=business_role,
            is_main_developer=is_main_developer,
        )

    async def _resolve_business(self, slug: str) -> Business:
        business = await self._session.scalar(
            select(Business).where(
                Business.slug == slug,
                Business.deleted_at.is_(None),
            )
        )
        if business is None:
            raise AuthError(
                code="BUSINESS_NOT_FOUND",
                detail="Барбершоп не найден.",
                status_code=404,
                title="Business not found",
            )
        if business.status != "active":
            raise AuthError(
                code="BUSINESS_SUSPENDED",
                detail="Барбершоп временно недоступен.",
                status_code=403,
                title="Business suspended",
            )
        return business

    def _business_slug(self, requested: str | None, validated: ValidatedInitData) -> str:
        if requested:
            return requested.strip().lower()
        from_start_param = validated.business_slug_from_start_param()
        return (from_start_param or self._settings.default_business_slug).lower()

    async def _upsert_user(self, validated: ValidatedInitData) -> User:
        user = await self._session.scalar(select(User).where(User.telegram_id == validated.user.id))
        now = datetime.now(UTC)
        if user is None:
            user = User(
                telegram_id=validated.user.id,
                first_name=validated.user.first_name,
                last_name=validated.user.last_name,
                username=validated.user.username,
                language_code=validated.user.language_code,
                photo_url=validated.user.photo_url,
                last_seen_at=now,
            )
            self._session.add(user)
            await self._session.flush()
            return user

        if user.deleted_at is not None or user.anonymized_at is not None:
            raise AuthError(
                code="ACCOUNT_UNAVAILABLE",
                detail="Аккаунт недоступен.",
                status_code=403,
                title="Account unavailable",
            )

        user.first_name = validated.user.first_name
        user.last_name = validated.user.last_name
        user.username = validated.user.username
        user.language_code = validated.user.language_code
        user.photo_url = validated.user.photo_url
        user.last_seen_at = now
        await self._session.flush()
        return user

    async def _resolve_memberships(
        self, user_id: UUID, business_id: UUID
    ) -> tuple[str, list[MembershipContext]]:
        rows = (
            await self._session.execute(
                select(BusinessMembership, Business)
                .join(Business, Business.id == BusinessMembership.business_id)
                .where(
                    BusinessMembership.user_id == user_id,
                    BusinessMembership.is_active.is_(True),
                    Business.deleted_at.is_(None),
                )
            )
        ).all()
        memberships = [
            MembershipContext(
                business_id=membership.business_id,
                slug=business.slug,
                name=business.name,
                role=membership.role,
            )
            for membership, business in rows
        ]
        current_roles = {
            membership.role for membership, business in rows if business.id == business_id
        }
        if "OWNER" in current_roles:
            role = "OWNER"
        elif "MASTER" in current_roles:
            role = "MASTER"
        else:
            role = "CLIENT"
        return role, memberships

    def _effective_role(self, user: User, business_role: str) -> tuple[str, bool]:
        if user.telegram_id in self._settings.main_developer_telegram_ids:
            return PlatformRole.main_developer.value, True
        return business_role, False

    async def _issue_tokens(
        self,
        *,
        user: User,
        business: Business,
        role: str,
        family_id: UUID,
    ) -> AuthTokens:
        refresh = self._jwt.issue_refresh(
            user_id=user.id,
            business_id=business.id,
            family_id=family_id,
            auth_version=user.auth_version,
        )
        access = self._jwt.issue_access(
            user_id=user.id,
            telegram_id=user.telegram_id,
            business_id=business.id,
            role=role,
            auth_version=user.auth_version,
        )
        self._session.add(
            RefreshToken(
                id=UUID(refresh.jti),
                user_id=user.id,
                business_id=business.id,
                token_hash=_token_hash(refresh.token),
                family_id=family_id,
                auth_version=user.auth_version,
                expires_at=refresh.expires_at,
            )
        )
        await self._session.flush()
        return AuthTokens(
            access_token=access.token,
            refresh_token=refresh.token,
            access_expires_in=self._settings.access_token_ttl_seconds,
            refresh_expires_in=self._settings.refresh_token_ttl_days * 86400,
        )

    async def _revoke_family(self, family_id: UUID, now: datetime) -> None:
        await self._session.execute(
            update(RefreshToken)
            .where(
                RefreshToken.family_id == family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )

    @property
    def jwt(self) -> JwtService:
        return self._jwt


def access_expiry(claims: AccessClaims) -> datetime:
    return datetime.fromtimestamp(claims.exp, tz=UTC)


def refresh_expiry(claims: RefreshClaims) -> datetime:
    return datetime.fromtimestamp(claims.exp, tz=UTC)


def refresh_expires_in(settings: Settings) -> int:
    return settings.refresh_token_ttl_days * 86400


def refresh_expiry_from_now(settings: Settings) -> datetime:
    return datetime.now(UTC) + timedelta(days=settings.refresh_token_ttl_days)
