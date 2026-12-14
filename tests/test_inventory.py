from datetime import timedelta

import pytest

from app.analytics.inventory import Lot, analyze_inventory
from app.integrations.records import Line, Order
from app.models import PaymentEvent, PaymentStatus, ReportPeriod
from tests.conftest import FIXED_NOW

DAY = FIXED_NOW.date()


def lot(quantity, days, location="A"):
    return Lot(
        location=location, product="Tea", quantity=quantity, expires_on=DAY + timedelta(days=days)
    )


def sold(quantity, status=PaymentStatus.SUCCEEDED):
    line = Line(product="Tea", quantity=quantity + 1, returned=1, price=10, cost=4)
    payment = PaymentEvent(
        payment_id="p",
        status=status,
        amount=line.quantity * line.price,
        occurred_at=FIXED_NOW - timedelta(days=1),
    )
    return Order("A", (line,), payment)


def test_expiry_inclusive_last_day_and_new_stock_used_last():
    lots = [lot(2, 3), lot(8, 0), lot(5, -1), lot(0, -1)]
    report = analyze_inventory(DAY, lots, [sold(14)])
    assert report.expiry_alerts == (lot(5, -1), lot(8, 0))
    (row,) = report.rows
    assert (row.expired, row.expiring, row.available) == (5, 8, 10)
    # Two per day. Only two short-dated units can be used today.
    assert row.restock == 2


def test_zero_stock_slow_sales_and_location_isolation():
    result = analyze_inventory(
        DAY, [lot(0, 8), lot(3, 2, "B")], [sold(1), sold(30, PaymentStatus.FAILED)]
    )
    assert [(r.location, r.demand, r.restock) for r in result.rows] == [("A", 1, 1), ("B", 0, 0)]
    assert result.expiry_alerts == (lot(3, 2, "B"),)
    assert not analyze_inventory(DAY, [], []).rows


@pytest.mark.parametrize("quantity, expected", [(0, 6), (3, 3), (6, 0), (100, 0)])
def test_restock_never_negative(quantity, expected):
    (row,) = analyze_inventory(DAY, [lot(quantity, 7)], [sold(14)]).rows
    assert row.restock == expected


async def test_snapshot_uses_last_report_day_and_independent_history(analytics):
    today = await analytics.get_details(ReportPeriod.TODAY, now=FIXED_NOW)
    week = await analytics.get_details(ReportPeriod.WEEK, now=FIXED_NOW)
    yesterday = await analytics.get_details(ReportPeriod.YESTERDAY, now=FIXED_NOW)
    assert today.inventory == week.inventory
    assert yesterday.inventory.as_of == DAY - timedelta(days=1)
    assert any(row.expired > 0 for row in today.inventory.rows)
    assert any(row.available == 0 and row.restock > 0 for row in today.inventory.rows)
