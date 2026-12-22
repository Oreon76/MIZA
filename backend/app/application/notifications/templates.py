from __future__ import annotations

import html
import re
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.db.models import NotificationTemplate

_TEMPLATE_RE = re.compile(r"\{\{([a-z0-9_]+)\}\}")

DEFAULT_TEMPLATES: dict[str, str] = {
    "booking_confirmed_client": (
        "Запись создана\n\n"
        "{{date}}, {{time}}\n"
        "{{service_name}}\n"
        "Мастер: {{master_name}}\n"
        "{{business_name}}\n"
        "{{address_line}}\n"
        "Стоимость: {{price}}"
    ),
    "booking_created_owner": (
        "🆕 Новая запись в MIZA!\n\n"
        "👤 Клиент: {{client_name}}\n"
        "💈 Мастер: {{master_name}}\n"
        "✂️ Услуга: {{service_name}}\n"
        "📅 Дата: {{date}}\n"
        "🕒 Время: {{time}}\n"
        "💰 Стоимость: {{price}}\n\n"
        "Запись успешно создана."
    ),
    "new_client_owner": (
        "🆕 Новая запись в MIZA!\n\n"
        "👤 Клиент: {{client_name}}\n"
        "💈 Мастер: {{master_name}}\n"
        "✂️ Услуга: {{service_name}}\n"
        "📅 Дата: {{date}}\n"
        "🕒 Время: {{time}}\n"
        "💰 Стоимость: {{price}}\n\n"
        "Запись успешно создана."
    ),
    "reminder_24h_client": (
        "Напоминаем о визите\n\n"
        "{{date}}, {{time}}\n"
        "{{service_name}}\n"
        "Мастер: {{master_name}}\n"
        "{{business_name}}\n"
        "{{address_line}}\n\n"
        "Если планы изменились, откройте Mini App."
    ),
    "reminder_2h_client": (
        "Скоро визит\n\n"
        "Сегодня в {{time}}\n"
        "{{service_name}}\n"
        "Мастер: {{master_name}}\n"
        "{{business_name}}\n"
        "{{address_line}}"
    ),
    "booking_cancelled_client": (
        "Запись отменена\n\n{{date}}, {{time}}\n{{service_name}}\nМастер: {{master_name}}"
    ),
    "booking_cancelled_owner": (
        "❌ Запись отменена\n\n"
        "👤 Клиент: {{client_name}}\n"
        "💈 Мастер: {{master_name}}\n"
        "✂️ Услуга: {{service_name}}\n"
        "📅 Дата: {{date}}\n"
        "🕒 Время: {{time}}{{reason_line}}"
    ),
    "booking_rescheduled_client": (
        "Запись перенесена\n\n"
        "Было: {{old_date}}, {{old_time}}\n"
        "Стало: {{date}}, {{time}}\n"
        "{{service_name}}\n"
        "Мастер: {{master_name}}\n"
        "{{business_name}}\n"
        "{{address_line}}"
    ),
    "booking_rescheduled_owner": (
        "🔄 Запись перенесена\n\n"
        "👤 Клиент: {{client_name}}\n"
        "💈 Мастер: {{master_name}}\n"
        "✂️ Услуга: {{service_name}}\n\n"
        "Было:\n"
        "📅 {{old_date}}\n"
        "🕒 {{old_time}}\n\n"
        "Стало:\n"
        "📅 {{date}}\n"
        "🕒 {{time}}"
    ),
    "notification_failed_owner": (
        "Не удалось отправить уведомление\n\n"
        "Тип: {{notification_type}}\n"
        "Получатель: {{recipient_name}}"
    ),
}


def _safe(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=False)


def render_default(notification_type: str, payload: dict[str, Any]) -> str:
    template = DEFAULT_TEMPLATES.get(notification_type)
    if template is None:
        raise ValueError(f"Unknown notification template: {notification_type}")

    values = {key: _safe(value) for key, value in payload.items()}
    values.setdefault("address_line", "")
    values.setdefault("reason_line", "")
    values.setdefault("client_name", "")
    values.setdefault("recipient_name", "")

    def replace(match: re.Match[str]) -> str:
        return values.get(match.group(1), "")

    return _TEMPLATE_RE.sub(replace, template)


async def render_notification(
    session: AsyncSession,
    *,
    business_id: UUID,
    notification_type: str,
    payload: dict[str, Any],
) -> str:
    template = await session.scalar(
        select(NotificationTemplate)
        .where(
            NotificationTemplate.type == notification_type,
            NotificationTemplate.locale == "ru",
            NotificationTemplate.is_enabled.is_(True),
            (NotificationTemplate.business_id == business_id)
            | (NotificationTemplate.business_id.is_(None)),
        )
        .order_by(NotificationTemplate.business_id.is_(None))
        .limit(1)
    )
    if template is not None:
        values = {key: _safe(value) for key, value in payload.items()}
        values.setdefault("address_line", "")
        values.setdefault("reason_line", "")
        values.setdefault("client_name", "")
        values.setdefault("recipient_name", "")
        return _TEMPLATE_RE.sub(lambda match: values.get(match.group(1), ""), template.body)
    return render_default(notification_type, payload)
