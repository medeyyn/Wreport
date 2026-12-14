"""Report commands and period-picker callbacks. Owner: Medina.

Talks to the backend ONLY through `AnalyticsProvider` (injected by the dispatcher).
"""

from __future__ import annotations

import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from app.bot.formatters import BACKEND_UNAVAILABLE_TEXT, format_report
from app.bot.formatters.texts import CHOOSE_PERIOD_TEXT
from app.bot.keyboards import ReportCallback, period_keyboard
from app.models import AnalyticsProvider, BackendUnavailableError, ReportPeriod

logger = logging.getLogger(__name__)
router = Router(name="reports")


async def build_report_text(analytics: AnalyticsProvider, period: ReportPeriod) -> str:
    try:
        report = await analytics.get_report(period)
    except BackendUnavailableError:
        logger.warning("Backend unavailable while building %s report", period)
        return BACKEND_UNAVAILABLE_TEXT
    return format_report(report)


@router.message(Command("report"))
async def cmd_report(message: Message) -> None:
    await message.answer(CHOOSE_PERIOD_TEXT, reply_markup=period_keyboard())


@router.message(Command("today"))
async def cmd_today(message: Message, analytics: AnalyticsProvider) -> None:
    text = await build_report_text(analytics, ReportPeriod.TODAY)
    await message.answer(text, reply_markup=period_keyboard())


@router.callback_query(ReportCallback.filter())
async def on_period_selected(
    query: CallbackQuery, callback_data: ReportCallback, analytics: AnalyticsProvider
) -> None:
    text = await build_report_text(analytics, callback_data.period)
    if query.message is not None:
        await query.message.answer(text, reply_markup=period_keyboard())  # type: ignore[union-attr]
    await query.answer()
