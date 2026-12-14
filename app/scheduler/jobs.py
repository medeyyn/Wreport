"""Scheduled jobs: daily report broadcast and payment-alert polling. Owner: Medina.

Jobs depend on the backend only through the shared Protocols.
"""

from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from app.bot.formatters import format_payment_event
from app.bot.handlers.reports import build_report_text
from app.config import Settings
from app.database import Database
from app.models import AnalyticsProvider, PaymentMonitor, ReportPeriod

logger = logging.getLogger(__name__)


async def _recipients(db: Database, settings: Settings, *, alerts: bool) -> list[int]:
    from_db = await (db.payment_alert_chat_ids() if alerts else db.daily_report_chat_ids())
    return list(dict.fromkeys([*settings.report_chat_ids, *from_db]))  # de-dup, keep order


async def _broadcast(bot: Bot, chat_ids: list[int], text: str) -> int:
    sent = 0
    for chat_id in chat_ids:
        try:
            await bot.send_message(chat_id, text)
            sent += 1
        except TelegramAPIError as exc:
            logger.warning("Failed to send to chat %s: %s", chat_id, exc)
    return sent


async def send_daily_report(
    bot: Bot, db: Database, settings: Settings, analytics: AnalyticsProvider
) -> None:
    chat_ids = await _recipients(db, settings, alerts=False)
    if not chat_ids:
        logger.info("Daily report: no recipients")
        return
    # Daily report summarises the finished day, like most sales-analytics bots.
    text = await build_report_text(analytics, ReportPeriod.YESTERDAY)
    sent = await _broadcast(bot, chat_ids, text)
    logger.info("Daily report sent to %d/%d chats", sent, len(chat_ids))


async def poll_payments(
    bot: Bot, db: Database, settings: Settings, payments: PaymentMonitor
) -> None:
    try:
        events = await payments.poll_events()
    except NotImplementedError:
        logger.debug("Payment monitor not implemented yet; skipping")
        return
    except Exception:
        logger.exception("Payment polling failed")
        return
    if not events:
        return
    chat_ids = await _recipients(db, settings, alerts=True)
    for event in events:
        await _broadcast(bot, chat_ids, format_payment_event(event))
