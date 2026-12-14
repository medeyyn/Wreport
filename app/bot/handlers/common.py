"""/start, /help, /stop. Owner: Medina."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from app.bot.formatters.texts import HELP_TEXT, START_TEXT, STOP_TEXT
from app.bot.keyboards import period_keyboard
from app.config import Settings
from app.database import Database

router = Router(name="common")


@router.message(CommandStart())
async def cmd_start(message: Message, db: Database) -> None:
    username = message.from_user.username if message.from_user else None
    await db.upsert_subscriber(message.chat.id, username)
    await message.answer(START_TEXT, reply_markup=period_keyboard())


@router.message(Command("help"))
async def cmd_help(message: Message, settings: Settings) -> None:
    await message.answer(
        HELP_TEXT.format(
            report_time=settings.daily_report_time.strftime("%H:%M"),
            timezone=settings.timezone,
        )
    )


@router.message(Command("stop"))
async def cmd_stop(message: Message, db: Database) -> None:
    await db.unsubscribe(message.chat.id)
    await message.answer(STOP_TEXT)
