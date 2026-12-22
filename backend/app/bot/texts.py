from __future__ import annotations

from html import escape

from app.bot.services.business import BusinessContext


def _business_line(business: BusinessContext | None) -> str:
    if business is None:
        return ""
    return f"\n\nБарбершоп: <b>{escape(business.name)}</b>"


def start_greeting() -> str:
    return (
        "Добро пожаловать в MIZA ✂️\n\n"
        "Рады видеть тебя!\n\n"
        "Здесь ты можешь выбрать своего мастера, подобрать услугу и записаться на удобное "
        "время — без лишних звонков и ожидания.\n\n"
        "Чтобы начать:\n\n"
        "1. Нажми кнопку «MIZA» внизу чата.\n"
        "2. Дождись загрузки приложения.\n"
        "3. Выбери услугу и мастера.\n"
        "4. Подбери удобное время и оформи запись.\n\n"
        "Всё просто — выбирай свой стиль и приходи за свежим образом.\n\n"
        "До встречи в MIZA 🤍"
    )


def help_text() -> str:
    return (
        "Что умеет MIZA:\n\n"
        "/start — открыть MIZA\n"
        "/menu — главное меню\n"
        "/help — эта справка\n"
        "/cancel — отменить текущее действие\n\n"
        "Запись, услуги и история визитов — в мини-приложении. "
        "Если что-то не работает, напишите администратору барбершопа."
    )


def menu_text(business: BusinessContext | None) -> str:
    return f"Главное меню.{_business_line(business)}\n\nВыберите действие."


def cancel_text() -> str:
    return "Действие отменено. Можно продолжить с главного меню."


def mini_app_unavailable_text() -> str:
    return "Мини-приложение ещё не подключено. Мы сообщим, когда оно откроется."


def unknown_text() -> str:
    return "Не понял сообщение. Откройте /help или вернитесь в /menu."


def error_text() -> str:
    return "Что-то пошло не так. Попробуйте ещё раз или откройте /help."


def account_unavailable_text() -> str:
    return "Не удалось открыть профиль. Попробуйте позже."
