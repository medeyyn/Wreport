"""Inline keyboards. Owner: Medina."""

from __future__ import annotations

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.bot.formatters.reports import PERIOD_TITLES
from app.models import ReportPeriod


class ReportCallback(CallbackData, prefix="report"):
    period: ReportPeriod


def period_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for period in ReportPeriod:
        builder.button(text=PERIOD_TITLES[period], callback_data=ReportCallback(period=period))
    builder.adjust(2)
    return builder.as_markup()
