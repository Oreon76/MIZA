from __future__ import annotations

import pytest

from app.bot.keyboards.main import build_mini_app_url
from app.bot.services.business import parse_start_param


@pytest.mark.parametrize(
    ("raw", "slug", "action"),
    [
        ("b_miza", "miza", None),
        ("b_miza__book", "miza", "book"),
        ("b_barber-1__appointments", "barber-1", "appointments"),
        ("book", None, "book"),
        ("appointments", None, "appointments"),
        ("owner", None, "owner"),
        ("promo_summer", None, "promo"),
        ("unknown-value", None, None),
        (None, None, None),
        ("", None, None),
        ("../etc/passwd", None, None),
        ("b_", None, None),
    ],
)
def test_parse_start_param(raw: str | None, slug: str | None, action: str | None) -> None:
    parsed = parse_start_param(raw)
    assert parsed.business_slug == slug
    assert parsed.action == action


def test_mini_app_url_keeps_tenant_as_hint_only() -> None:
    url = build_mini_app_url("https://mini.example.test/app?theme=dark", "b_miza__book")
    assert url is not None
    assert "theme=dark" in url
    assert "tgWebAppStartParam=b_miza__book" in url


def test_mini_app_url_rejects_unsafe_param() -> None:
    assert build_mini_app_url("https://mini.example.test/app", "bad param") == (
        "https://mini.example.test/app"
    )
