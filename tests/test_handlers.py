"""Handler and job tests using lightweight fakes (no Telegram network calls)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.bot.formatters import BACKEND_UNAVAILABLE_TEXT
from app.bot.handlers.common import cmd_help, cmd_start, cmd_stop
from app.bot.handlers.reports import cmd_today, on_period_selected
from app.bot.keyboards import ReportCallback
from app.bot.setup import create_bot, create_dispatcher
from app.models import BackendUnavailableError, ReportPeriod
from app.payments.mock import MockPaymentMonitor, sample_events
from app.scheduler.jobs import poll_payments, send_daily_report
from app.scheduler.setup import create_scheduler
from app.services import build_services
from tests.conftest import TZ


def fake_message(chat_id: int = 1, username: str | None = "medina"):
    return SimpleNamespace(
        chat=SimpleNamespace(id=chat_id),
        from_user=SimpleNamespace(id=chat_id, username=username),
        answer=AsyncMock(),
    )


async def test_start_subscribes_and_greets(db):
    msg = fake_message(chat_id=7)
    await cmd_start(msg, db=db)
    assert await db.daily_report_chat_ids() == [7]
    text = msg.answer.await_args.args[0]
    assert "Добро пожаловать в Wreport" in text
    assert msg.answer.await_args.kwargs["reply_markup"] is not None


async def test_help_lists_commands(settings):
    msg = fake_message()
    await cmd_help(msg, settings=settings)
    text = msg.answer.await_args.args[0]
    for command in ("/start", "/help", "/report", "/today", "/stop"):
        assert command in text
    assert "09:00" in text


async def test_stop_unsubscribes(db):
    await db.upsert_subscriber(7, None)
    msg = fake_message(chat_id=7)
    await cmd_stop(msg, db=db)
    assert await db.daily_report_chat_ids() == []


async def test_today_uses_analytics(analytics):
    msg = fake_message()
    await cmd_today(msg, analytics=analytics)
    assert "Отчёт: Сегодня" in msg.answer.await_args.args[0]


async def test_backend_unavailable_shows_friendly_message():
    failing = SimpleNamespace(get_report=AsyncMock(side_effect=BackendUnavailableError()))
    msg = fake_message()
    await cmd_today(msg, analytics=failing)
    assert msg.answer.await_args.args[0] == BACKEND_UNAVAILABLE_TEXT


async def test_period_callback(analytics):
    query = SimpleNamespace(message=fake_message(), answer=AsyncMock())
    await on_period_selected(
        query, callback_data=ReportCallback(period=ReportPeriod.MONTH), analytics=analytics
    )
    assert "30 дней" in query.message.answer.await_args.args[0]
    query.answer.assert_awaited_once()


def test_callback_data_roundtrip():
    packed = ReportCallback(period=ReportPeriod.WEEK).pack()
    assert ReportCallback.unpack(packed).period is ReportPeriod.WEEK


async def test_daily_report_job_broadcasts(db, settings, analytics):
    await db.upsert_subscriber(1, None)
    s = settings.model_copy(update={"report_chat_ids": [1, 2]})
    bot = SimpleNamespace(send_message=AsyncMock())
    await send_daily_report(bot, db, s, analytics)
    assert [c.args[0] for c in bot.send_message.await_args_list] == [1, 2]
    assert "Вчера" in bot.send_message.await_args.args[1]


async def test_payment_job_sends_alerts(db, settings):
    await db.upsert_subscriber(5, None)
    bot = SimpleNamespace(send_message=AsyncMock())
    monitor = MockPaymentMonitor(sample_events(TZ))
    await poll_payments(bot, db, settings, monitor)
    assert "Новый платёж" in bot.send_message.await_args.args[1]


async def test_payment_job_tolerates_unimplemented_monitor(db, settings):
    bot = SimpleNamespace(send_message=AsyncMock())
    monitor = SimpleNamespace(poll_events=AsyncMock(side_effect=NotImplementedError))
    await poll_payments(bot, db, settings, monitor)
    bot.send_message.assert_not_awaited()


async def test_full_wiring(db, settings):
    services = build_services(settings)
    bot = create_bot(settings)
    dp = create_dispatcher(settings, db, services)
    scheduler = create_scheduler(bot, db, settings, services)
    assert {j.id for j in scheduler.get_jobs()} == {"daily_report", "payment_poll"}
    assert dp["analytics"] is services.analytics
    await bot.session.close()
