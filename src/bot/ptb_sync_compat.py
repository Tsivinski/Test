"""
Совместимость синхронного кода бота с python-telegram-bot v20+.

В v20 колбэки обрабатываются как async; синхронные функции после выполнения
дают await None и падают. Старый код вызывает reply_text/get_file без await.

Решение: оборачиваем синхронные колбэки в async-обёртку и патчим методы API,
чтобы корутины либо планировались в текущем loop, либо выполнялись блокирующе
в отдельном потоке (get_file / download).
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import inspect
import logging
from typing import Any, Callable

logger = logging.getLogger(__name__)

_installed = False

# Оригиналы (заполняются при install)
_orig_message_reply_text = None
_orig_cq_answer = None
_orig_cq_edit_message_text = None
_orig_bot_get_file = None
_orig_file_download_to_drive = None
_orig_base_handler_init = None


def _run_coroutine_blocking(coro: Any) -> Any:
    """Выполнить корутину из синхронного кода при уже запущенном event loop."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def _schedule_or_run_message_coro(coro: Any) -> Any:
    """reply_text и аналоги: в async-колбэке — fire-and-forget; иначе — блокирующе."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return _run_coroutine_blocking(coro)
    loop.create_task(coro)
    return None


def _patched_message_reply_text(self, *args: Any, **kwargs: Any):
    coro = _orig_message_reply_text(self, *args, **kwargs)
    return _schedule_or_run_message_coro(coro)


def _patched_cq_answer(self, *args: Any, **kwargs: Any):
    coro = _orig_cq_answer(self, *args, **kwargs)
    return _schedule_or_run_message_coro(coro)


async def _safe_cq_edit_message_text(self, *args: Any, **kwargs: Any):
    from telegram.error import BadRequest

    try:
        return await _orig_cq_edit_message_text(self, *args, **kwargs)
    except BadRequest as e:
        if "message is not modified" in str(e).lower():
            return None
        raise


def _patched_cq_edit_message_text(self, *args: Any, **kwargs: Any):
    coro = _safe_cq_edit_message_text(self, *args, **kwargs)
    return _schedule_or_run_message_coro(coro)


def _patched_bot_get_file(self, *args: Any, **kwargs: Any):
    coro = _orig_bot_get_file(self, *args, **kwargs)
    return _run_coroutine_blocking(coro)


def _patched_file_download(self, custom_path: Any = None, *args: Any, **kwargs: Any):
    """Совместимость с PTB 13: file.download(path)."""
    coro = _orig_file_download_to_drive(self, custom_path, *args, **kwargs)
    return _run_coroutine_blocking(coro)


def _patched_base_handler_init(self, callback: Callable, block: Any = None):
    from telegram._utils.defaultvalue import DEFAULT_TRUE

    if block is None:
        block = DEFAULT_TRUE
    if not inspect.iscoroutinefunction(callback) and not inspect.isasyncgenfunction(
        callback
    ):
        sync_cb = callback

        async def _wrap(update: Any, context: Any):
            return sync_cb(update, context)

        callback = _wrap
    return _orig_base_handler_init(self, callback, block)


def install_ptb_v20_sync_compatibility() -> None:
    global _installed
    global _orig_message_reply_text, _orig_cq_answer, _orig_cq_edit_message_text
    global _orig_bot_get_file, _orig_file_download_to_drive
    global _orig_base_handler_init

    if _installed:
        return

    from telegram import Message, CallbackQuery, Bot, File
    from telegram.ext._handlers.basehandler import BaseHandler

    _orig_message_reply_text = Message.reply_text
    _orig_cq_answer = CallbackQuery.answer
    _orig_cq_edit_message_text = CallbackQuery.edit_message_text
    _orig_bot_get_file = Bot.get_file
    _orig_file_download_to_drive = File.download_to_drive
    _orig_base_handler_init = BaseHandler.__init__

    Message.reply_text = _patched_message_reply_text
    CallbackQuery.answer = _patched_cq_answer
    CallbackQuery.edit_message_text = _patched_cq_edit_message_text
    Bot.get_file = _patched_bot_get_file
    Bot.getFile = _patched_bot_get_file  # алиас PTB 13; иначе остаётся старый get_file
    File.download = _patched_file_download  # type: ignore[attr-defined]

    BaseHandler.__init__ = _patched_base_handler_init

    _installed = True
    logger.debug("PTB v20 sync compatibility layer installed")


def ensure_ptb_v20_sync_compatibility() -> None:
    """Вызов из Celery/утилит до первого обращения к Bot API."""
    install_ptb_v20_sync_compatibility()
