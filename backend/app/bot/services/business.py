from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.auth.init_data import business_slug_from_start_param
from app.core.config import Settings
from app.infrastructure.db.models import Business

_START_PARAM_RE = re.compile(r"^[A-Za-z0-9_-]{1,512}$")
_ACTION_RE = re.compile(r"^b_[a-z0-9][a-z0-9-]{0,63}__([A-Za-z0-9_-]{1,64})$")


@dataclass(frozen=True)
class BusinessContext:
    id: UUID
    slug: str
    name: str


@dataclass(frozen=True)
class StartParamContext:
    raw: str | None
    business_slug: str | None
    action: str | None


def parse_start_param(raw: str | None) -> StartParamContext:
    """Parse a routing hint without granting any role or tenant privilege."""
    if not raw or not _START_PARAM_RE.fullmatch(raw):
        return StartParamContext(raw=raw, business_slug=None, action=None)

    action_match = _ACTION_RE.fullmatch(raw)
    if action_match:
        action = action_match.group(1)
    elif raw in {"book", "appointments", "owner"}:
        action = raw
    elif raw.startswith("promo_"):
        action = "promo"
    else:
        action = None

    return StartParamContext(
        raw=raw,
        business_slug=business_slug_from_start_param(raw),
        action=action,
    )


async def resolve_business(
    session: AsyncSession,
    settings: Settings,
    start_param: str | None,
) -> BusinessContext | None:
    """Resolve the tenant for a bot message.

    A ``start_param`` is only a hint. Unknown or suspended tenants fall back to
    the configured default tenant; no business data is mixed.
    """
    hint = business_slug_from_start_param(start_param)
    candidates: list[str] = []
    for slug in (hint, settings.default_business_slug):
        normalized = slug.strip().lower() if slug else ""
        if normalized and normalized not in candidates:
            candidates.append(normalized)

    for slug in candidates:
        business = await session.scalar(
            select(Business).where(
                Business.slug == slug,
                Business.status == "active",
                Business.deleted_at.is_(None),
            )
        )
        if business is not None:
            return BusinessContext(id=business.id, slug=business.slug, name=business.name)
    return None
