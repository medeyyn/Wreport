"""Bot + Dispatcher factory. Owner: Medina."""

from __future__ import annotations

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from app.bot.handlers import build_root_router
from app.bot.middlewares import AdminOnlyMiddleware
from app.config import Settings
from app.database import Database
from app.services import Services

BOT_COMMANDS = [
    BotCommand(command="start", description="Подписаться и открыть меню"),
    BotCommand(command="report", description="Отчёт о продажах"),
    BotCommand(command="today", description="Отчёт за сегодня"),
    BotCommand(command="stop", description="Отписаться"),
    BotCommand(command="help", description="Справка"),
]


def create_bot(settings: Settings) -> Bot:
    return Bot(
        token=settings.bot_token.get_secret_value(),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


def create_dispatcher(settings: Settings, db: Database, services: Services) -> Dispatcher:
    # Everything passed here is injected into handlers by parameter name.
    dp = Dispatcher(
        settings=settings,
        db=db,
        analytics=services.analytics,
        payments=services.payments,
    )
    admin_only = AdminOnlyMiddleware(settings)
    dp.message.outer_middleware(admin_only)
    dp.callback_query.outer_middleware(admin_only)
    dp.include_router(build_root_router())
    return dp
