"""Access control: when ADMIN_IDS is set, only those users may use the bot."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from app.bot.formatters.texts import ACCESS_DENIED_TEXT
from app.config import Settings


class AdminOnlyMiddleware(BaseMiddleware):
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if self._settings.is_admin(user.id if user else None):
            return await handler(event, data)
        if isinstance(event, Message):
            await event.answer(ACCESS_DENIED_TEXT)
        elif isinstance(event, CallbackQuery):
            await event.answer(ACCESS_DENIED_TEXT, show_alert=True)
        return None
