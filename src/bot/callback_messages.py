"""Тексты и разметка для inline-callback (те же данные БД, что и у команд в bot.py)."""

from __future__ import annotations

import json
from typing import Any, Dict, Optional, Tuple

from telegram import InlineKeyboardMarkup

from src.bot.ui import keyboards as kb
from src.db import (
    get_company_by_id,
    get_company_statistics,
    get_user_by_telegram,
    get_user_checks_compat,
)


def _checks_block(telegram_user_id: int, company_name: str, limit: int = 10) -> str:
    checks = get_user_checks_compat(telegram_user_id, limit=limit)
    if not checks:
        return (
            f"📊 У вас пока нет документов в компании «{company_name}».\n"
            "Загрузите PDF через бота или веб-интерфейс (тот же аккаунт).\n"
        )

    response = f"📊 **Ваши документы** ({company_name})\n\n"
    for check in checks:
        auth = check.get("authenticity") or "Неизвестно"
        status_icon = (
            "✅"
            if auth in ("Original", "Оригинальный", "authentic")
            else "⚠️"
            if auth in ("Suspicious", "Подозрительный", "suspicious")
            else "❌"
            if auth in ("Fake", "Поддельный", "fake")
            else "❓"
        )
        fn = check.get("filename") or check.get("original_filename") or "файл"
        response += f"{status_icon} **{fn}**\n"
        response += f"   🏦 Банк: {check.get('issuer_bank') or check.get('extracted_bank') or 'Неизвестно'}\n"
        response += f"   📅 Дата: {check.get('date_str') or 'Не указана'}\n"
        amount = "Не указана"
        if check.get("features_json"):
            try:
                features = json.loads(check["features_json"])
                amount = features.get("amount", amount)
            except (TypeError, json.JSONDecodeError):
                pass
        elif check.get("extracted_amount") is not None:
            amount = str(check["extracted_amount"])
        response += f"   💰 Сумма: {amount}\n"
        response += f"   🎯 Вердикт: {auth}\n\n"
    response += f"📈 Показано: {len(checks)}\n"
    response += "💡 Ещё: команда /my_checks"
    return response


def my_checks_message(telegram_user_id: int) -> Tuple[str, InlineKeyboardMarkup]:
    user = get_user_by_telegram(telegram_user_id)
    if not user:
        return (
            "❌ Нет доступа. Администратор должен привязать ваш Telegram ID в веб-интерфейсе.",
            kb.create_main_menu_keyboard(),
        )
    company = get_company_by_id(user["company_id"])
    text = _checks_block(telegram_user_id, company["name"])
    return text, kb.create_main_menu_keyboard()


def my_stats_message(telegram_user_id: int) -> Tuple[str, InlineKeyboardMarkup]:
    user = get_user_by_telegram(telegram_user_id)
    if not user:
        return (
            "❌ Нет доступа. Администратор должен привязать ваш Telegram ID в веб-интерфейсе.",
            kb.create_main_menu_keyboard(),
        )
    company = get_company_by_id(user["company_id"])
    stats = get_company_statistics(user["company_id"])
    response = f"📊 **Статистика: {company['name']}**\n\n"
    response += f"📄 Всего документов: {stats['total']}\n"
    response += f"✅ Подлинные: {stats['originals']}\n"
    response += f"⚠️ Подозрительные: {stats['suspicious']}\n"
    response += f"❌ Подделки: {stats['fakes']}\n"
    response += f"❓ Без вердикта: {stats['unlabeled']}\n\n"
    if stats.get("banks"):
        response += "🏦 **По банкам:**\n"
        for bank, count in stats["banks"].items():
            response += f"   {bank}: {count}\n"
    response += f"\n📅 Последний документ: {stats.get('last_check_date') or '—'}"
    return response, kb.create_main_menu_keyboard()


def my_dashboard_message(telegram_user_id: int) -> Tuple[str, InlineKeyboardMarkup]:
    """Тот же текст, что сводка по компании; клавиатура — как главное меню + контекст."""
    text, _ = my_stats_message(telegram_user_id)
    user = get_user_by_telegram(telegram_user_id)
    if not user:
        return text, kb.create_main_menu_keyboard()
    stats = get_company_statistics(user["company_id"])
    nav_user: Dict[str, Any] = {
        "is_admin": user.get("role") == "admin" or bool(user.get("is_company_admin")),
        "is_super_admin": False,
    }
    nav_company: Dict[str, Any] = {
        "suspicious_count": stats.get("suspicious", 0),
        "checks_count": stats.get("total", 0),
    }
    markup = kb.create_dashboard_keyboard(nav_user, nav_company)
    return text, markup


def notifications_stub_message(telegram_user_id: int) -> Tuple[str, InlineKeyboardMarkup]:
    """Уведомления: основная логика в /notifications (админ компании)."""
    user = get_user_by_telegram(telegram_user_id)
    if not user:
        return (
            "❌ Нет доступа.",
            kb.create_main_menu_keyboard(),
        )
    is_admin = user.get("role") == "admin" or bool(user.get("is_company_admin"))
    if not is_admin:
        return (
            "🔔 Уведомления настраивает администратор компании.\n"
            "Команда: /notifications",
            kb.create_main_menu_keyboard(),
        )
    ns = user.get("notification_settings") or {}
    if isinstance(ns, dict):
        on = ns.get("telegram_notifications", True)
    else:
        on = True
    lines = [
        "🔔 **Уведомления**",
        "",
        f"Статус Telegram: {'включены' if on else 'выключены'}",
        "",
        "Управление: команда /notifications",
    ]
    return "\n".join(lines), kb.create_main_menu_keyboard()


def company_info_message() -> Tuple[str, InlineKeyboardMarkup]:
    text = (
        "🏢 **Компания**\n\n"
        "Смена компании и создание новых компаний выполняется "
        "администратором в **веб-интерфейсе** (привязка пользователей и компаний).\n\n"
        "В боте доступны загрузка документов и просмотр статистики."
    )
    return text, kb.create_company_menu_keyboard()


def user_profile_message(telegram_user_id: int) -> Tuple[str, InlineKeyboardMarkup]:
    user = get_user_by_telegram(telegram_user_id)
    if not user:
        return "❌ Пользователь не найден.", kb.create_main_menu_keyboard()
    name = f"{user.get('first_name') or ''} {user.get('last_name') or ''}".strip() or "—"
    lines = [
        "👤 **Профиль**",
        "",
        f"Имя: {name}",
        f"Компания ID: {user.get('company_id')}",
        f"Роль: {user.get('role', 'user')}",
    ]
    return "\n".join(lines), kb.create_settings_keyboard(
        {
            "is_admin": user.get("role") == "admin",
            "is_super_admin": False,
        }
    )
