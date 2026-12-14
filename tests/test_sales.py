from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.analytics.mock import MockAnalyticsProvider
from app.analytics.sales import compare, percent_change, summarize
from app.integrations.records import Line, Order
from app.models import PaymentEvent, PaymentStatus, ReportPeriod
from tests.conftest import FIXED_NOW, TZ


def order(location, *lines, status=PaymentStatus.SUCCEEDED):
    payment = PaymentEvent(
        payment_id=location,
        status=status,
        occurred_at=FIXED_NOW,
        amount=sum(line.price * line.quantity for line in lines),
    )
    return Order(location, lines, payment)


def test_multiline_refund_and_rankings():
    coffee = Line(product="Coffee", price="3.35", cost="1.20", quantity=2, returned=1)
    tea = Line(product="Tea", price="2.05", cost="1", quantity=1, returned=1)
    result = summarize(
        [
            order("B", coffee, tea),
            order("A", coffee),
            order("C", tea, status=PaymentStatus.FAILED),
            order("D", tea, status=PaymentStatus.PENDING),
        ]
    )
    assert result.sales.orders_count == result.sales.refunds_count == 2
    assert result.sales.revenue == Decimal("15.45")
    assert result.sales.refunds_amount == Decimal("8.75")
    assert result.cost_of_goods == Decimal("2.40")
    assert result.gross_profit == Decimal("4.30")
    assert [row.name for row in result.locations] == ["B", "A"]
    assert [(p.name, p.quantity, p.returned) for p in result.products] == [
        ("Coffee", 4, 2),
        ("Tea", 1, 1),
    ]
    assert result.payments.total == 4
    assert result.payments.successful == 2
    assert result.payments.failed == result.payments.pending == 1


def test_empty_data_losses_and_ties():
    empty = summarize([])
    assert empty.sales.average_check == empty.gross_profit == 0
    assert not empty.products and not empty.locations
    item = Line(product="A", price=1, cost=2, quantity=1)
    result = summarize([order("B", item), order("A", item)])
    assert result.gross_profit == -2
    assert [row.name for row in result.locations] == ["A", "B"]
    assert compare(result.sales, empty.sales).orders_pct is None
    assert compare(empty.sales, result.sales).revenue_pct == -100
    assert percent_change(-1, -2) == 50
    with pytest.raises(ValidationError):
        Line(product="A", price=1, cost=1, quantity=1, returned=2)


@pytest.mark.parametrize("period", list(ReportPeriod))
async def test_daily_totals_match_rankings_and_adjacent_periods(analytics, period):
    details = await analytics.get_details(period, now=FIXED_NOW)
    report = details.report
    assert details.previous_range.end + timedelta(days=1) == report.date_range.start
    assert (details.previous_range.end - details.previous_range.start).days + 1 == len(
        details.daily
    )
    assert sum(day.revenue for day in details.daily) == report.sales.revenue
    for rows in (details.current.products, details.current.locations):
        assert sum(row.gross_profit for row in rows) == details.current.gross_profit
        assert sum(row.revenue for row in rows) == report.sales.revenue
    assert report.delta == compare(details.current.sales, details.previous.sales)


async def test_periods_share_actual_transactions(analytics):
    today = await analytics.get_details(ReportPeriod.TODAY, now=FIXED_NOW)
    yesterday = await analytics.get_details(ReportPeriod.YESTERDAY, now=FIXED_NOW)
    week = await analytics.get_details(ReportPeriod.WEEK, now=FIXED_NOW)
    assert today.previous == yesterday.current
    assert week.daily[-2:] == yesterday.daily + today.daily


async def test_local_midnight_and_currency():
    provider = MockAnalyticsProvider(tz=TZ, currency="KZT")
    midnight = datetime(2026, 12, 31, 21, tzinfo=UTC)
    data = await provider.get_details(ReportPeriod.TODAY, now=midnight)
    assert data.report.date_range.start == date(2027, 1, 1)
    assert data.report.currency == "KZT"
    assert data.report.sales.orders_count == 0
    assert data.previous.sales.orders_count > 0
    with pytest.raises(ValueError):
        await provider.get_report(ReportPeriod.MONTH, now=midnight.replace(tzinfo=None))
