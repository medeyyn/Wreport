"""APScheduler configuration. Owner: Medina."""

from __future__ import annotations

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.config import Settings
from app.database import Database
from app.scheduler.jobs import poll_payments, send_daily_report
from app.services import Services


def create_scheduler(
    bot: Bot, db: Database, settings: Settings, services: Services
) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone=settings.tz)
    scheduler.add_job(
        send_daily_report,
        CronTrigger(
            hour=settings.daily_report_time.hour,
            minute=settings.daily_report_time.minute,
            timezone=settings.tz,
        ),
        kwargs={"bot": bot, "db": db, "settings": settings, "analytics": services.analytics},
        id="daily_report",
        replace_existing=True,
        misfire_grace_time=3600,
        coalesce=True,
    )
    scheduler.add_job(
        poll_payments,
        IntervalTrigger(seconds=settings.payment_poll_interval_seconds),
        kwargs={"bot": bot, "db": db, "settings": settings, "payments": services.payments},
        id="payment_poll",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    return scheduler
