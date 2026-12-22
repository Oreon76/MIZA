from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_auth, get_session
from app.application.auth.service import AuthContext, AuthResult, AuthService
from app.schemas.auth import (
    AuthResponse,
    BusinessOut,
    DevAuthRequest,
    LogoutRequest,
    MembershipOut,
    MeResponse,
    RefreshRequest,
    TelegramAuthRequest,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    settings = request.app.state.settings
    if settings.trust_proxy_headers:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",", 1)[0].strip() or "unknown"
    return request.client.host if request.client else "unknown"


def _service(request: Request, session: AsyncSession) -> AuthService:
    return AuthService(
        session=session,
        settings=request.app.state.settings,
        redis=request.app.state.redis,
    )


def _user_out(ctx: AuthContext) -> UserOut:
    return UserOut(
        id=ctx.user.id,
        telegram_id=ctx.user.telegram_id,
        first_name=ctx.user.first_name,
        last_name=ctx.user.last_name,
        username=ctx.user.username,
        photo_url=ctx.user.photo_url,
        language_code=ctx.user.language_code,
    )


def _business_out(ctx: AuthContext) -> BusinessOut:
    return BusinessOut(
        id=ctx.business.id,
        slug=ctx.business.slug,
        name=ctx.business.name,
        timezone=ctx.business.timezone,
        currency=ctx.business.currency,
    )


def _memberships_out(ctx: AuthContext) -> list[MembershipOut]:
    return [
        MembershipOut(
            business_id=item.business_id,
            slug=item.slug,
            name=item.name,
            role=item.role,
        )
        for item in ctx.memberships
    ]


def _auth_response(result: AuthResult) -> AuthResponse:
    return AuthResponse(
        access_token=result.tokens.access_token,
        refresh_token=result.tokens.refresh_token,
        expires_in=result.tokens.access_expires_in,
        refresh_expires_in=result.tokens.refresh_expires_in,
        user=UserOut(
            id=result.user.id,
            telegram_id=result.user.telegram_id,
            first_name=result.user.first_name,
            last_name=result.user.last_name,
            username=result.user.username,
            photo_url=result.user.photo_url,
            language_code=result.user.language_code,
        ),
        business=BusinessOut(
            id=result.business.id,
            slug=result.business.slug,
            name=result.business.name,
            timezone=result.business.timezone,
            currency=result.business.currency,
        ),
        role=result.role,
        business_role=result.business_role,
        is_main_developer=result.is_main_developer,
        memberships=[
            MembershipOut(
                business_id=item.business_id,
                slug=item.slug,
                name=item.name,
                role=item.role,
            )
            for item in result.memberships
        ],
    )


@router.post("/telegram", response_model=AuthResponse)
async def telegram_auth(
    payload: TelegramAuthRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AuthResponse:
    service = _service(request, session)
    result = await service.login(
        init_data=payload.init_data,
        business_slug=payload.business_slug,
        client_ip=_client_ip(request),
    )
    return _auth_response(result)


@router.post("/dev", response_model=AuthResponse, include_in_schema=False)
async def dev_auth(
    payload: DevAuthRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AuthResponse:
    service = _service(request, session)
    result = await service.login_dev(business_slug=payload.business_slug)
    return _auth_response(result)


@router.post("/refresh", response_model=AuthResponse)
async def refresh_auth(
    payload: RefreshRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AuthResponse:
    service = _service(request, session)
    result = await service.refresh(
        refresh_token=payload.refresh_token,
        client_ip=_client_ip(request),
    )
    return _auth_response(result)


@router.post("/logout", status_code=204)
async def logout(
    payload: LogoutRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    service = _service(request, session)
    await service.logout(
        refresh_token=payload.refresh_token,
        client_ip=_client_ip(request),
    )
    return Response(status_code=204)


@router.get("/me", response_model=MeResponse)
async def me(
    auth: Annotated[AuthContext, Depends(get_current_auth)],
) -> MeResponse:
    return MeResponse(
        user=_user_out(auth),
        business=_business_out(auth),
        role=auth.role,
        business_role=auth.business_role,
        is_main_developer=auth.is_main_developer,
        memberships=_memberships_out(auth),
    )
