from __future__ import annotations

import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

_SAFE_START_PARAM = re.compile(r"^[A-Za-z0-9_-]{1,512}$")


def build_mini_app_url(base_url: str | None, start_param: str | None) -> str | None:
    """Attach a routing hint to the configured Mini App URL.

    ``tgWebAppStartParam`` is a UI hint only. The backend still authorizes the
    Mini App through validated ``initData``; it never trusts this URL value.
    """
    if not base_url:
        return None
    if not start_param or not _SAFE_START_PARAM.fullmatch(start_param):
        return base_url

    parts = urlsplit(base_url)
    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key not in {"tgWebAppStartParam", "startapp"}
    ]
    query.append(("tgWebAppStartParam", start_param))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


def _mini_app_button(base_url: str | None, start_param: str | None) -> InlineKeyboardButton:
    url = build_mini_app_url(base_url, start_param)
    if url:
        return InlineKeyboardButton(text="Открыть МИЗА", web_app=WebAppInfo(url=url))
    return InlineKeyboardButton(text="Открыть МИЗА", callback_data="miniapp:unavailable")


def main_menu_keyboard(
    mini_app_url: str | None,
    start_param: str | None = None,
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_mini_app_button(mini_app_url, start_param)],
            [InlineKeyboardButton(text="Помощь", callback_data="menu:help")],
        ]
    )


def help_keyboard(
    mini_app_url: str | None,
    start_param: str | None = None,
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_mini_app_button(mini_app_url, start_param)],
            [InlineKeyboardButton(text="Главное меню", callback_data="menu:main")],
        ]
    )
