from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.auth.errors import AuthError
from app.application.auth.service import AuthContext, AuthService
from app.core.config import Settings
from app.infrastructure.db.session import Database

bearer_scheme = HTTPBearer(auto_error=False)


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    database: Database = request.app.state.db
    async with database.session_factory() as session:
        yield session


async def get_current_auth(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AuthContext:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthError(
            code="AUTH_REQUIRED",
            detail="Требуется авторизация.",
            title="Authentication required",
        )
    service = AuthService(
        session=session,
        settings=request.app.state.settings,
        redis=request.app.state.redis,
    )
    return await service.load_context(credentials.credentials)


async def require_owner(
    auth: Annotated[AuthContext, Depends(get_current_auth)],
) -> AuthContext:
    if auth.business_role != "OWNER":
        raise AuthError(
            code="ROLE_REQUIRED",
            detail="Недостаточно прав.",
            status_code=403,
            title="Forbidden",
        )
    return auth


def _developer_forbidden() -> AuthError:
    return AuthError(
        code="FORBIDDEN",
        detail="Доступ запрещён.",
        status_code=403,
        title="Forbidden",
    )


async def require_main_developer(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AuthContext:
    """Developer API: any missing, invalid or foreign token is a plain 403."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _developer_forbidden()
    service = AuthService(
        session=session,
        settings=request.app.state.settings,
        redis=request.app.state.redis,
    )
    try:
        auth = await service.load_context(credentials.credentials)
    except AuthError as exc:
        raise _developer_forbidden() from exc
    if not auth.is_main_developer:
        raise _developer_forbidden()
    return auth
