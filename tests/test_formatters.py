from datetime import datetime
from decimal import Decimal

from app.bot.formatters import format_money, format_payment_event, format_report
from app.models import PaymentEvent, PaymentStatus, ReportPeriod
from tests.conftest import FIXED_NOW, TZ


def test_format_money():
    assert format_money(Decimal("1234567"), "RUB") == "1 234 567 ₽"
    assert format_money(Decimal("99.5"), "USD") == "99,50 $"
    assert format_money(Decimal("5"), "GBP") == "5 GBP"


async def test_report_contains_key_metrics(analytics):
    report = await analytics.get_report(ReportPeriod.TODAY, now=FIXED_NOW)
    text = format_report(report)
    assert "Отчёт: Сегодня" in text
    assert "14.12.2026" in text
    assert str(report.sales.orders_count) in text
    assert format_money(report.sales.revenue, "KZT") in text
    assert "₸" in text
    assert "Топ товаров" in text


async def test_range_report_shows_both_dates(analytics):
    text = format_report(await analytics.get_report(ReportPeriod.WEEK, now=FIXED_NOW))
    assert "08.12 – 14.12.2026" in text


def test_payment_event_escapes_html():
    event = PaymentEvent(
        payment_id="p1",
        status=PaymentStatus.FAILED,
        amount=Decimal("10"),
        occurred_at=datetime(2026, 12, 14, 9, 5, tzinfo=TZ),
        customer="@secret_customer",
        description="<script>",
        failure_reason="Card declined",
    )
    text = format_payment_event(event)
    assert "Платёж не прошёл" in text
    assert "&lt;script&gt;" in text
    assert "@secret_customer" not in text  # customer is intentionally not shown
    assert "Card declined" in text
