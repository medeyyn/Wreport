"""Offline analytics using the same transactions for every overlapping period."""

import asyncio
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict

from app.analytics.inventory import HISTORY_DAYS, Inventory, analyze_inventory
from app.analytics.sales import Summary, percent_change, summarize
from app.analytics.sample import day_orders, stock_snapshot
from app.analytics.service import build_report, local_time, previous_period
from app.integrations.records import Order
from app.models import (
    AnalyticsReport,
    DateRange,
    ReportPeriod,
    resolve_period,
)
from app.payments.review import Review, detect_suspicious


class DailySales(BaseModel):
    day: date
    revenue: Decimal
    gross_profit: Decimal
    orders_count: int


class ReportDetails(BaseModel):
    """Backend-only data until extra Telegram fields are agreed with Medina."""

    model_config = ConfigDict(frozen=True)

    report: AnalyticsReport
    current: Summary
    previous_range: DateRange
    previous: Summary
    gross_profit_pct: float | None
    daily: tuple[DailySales, ...]
    inventory: Inventory
    reviews: tuple[Review, ...]


class MockAnalyticsProvider:
    def __init__(self, *, tz: ZoneInfo, currency: str = "KZT") -> None:
        self._tz = tz
        self._currency = currency

    async def get_report(
        self, period: ReportPeriod, *, now: datetime | None = None
    ) -> AnalyticsReport:
        return (await self.get_details(period, now=now)).report

    async def get_details(
        self, period: ReportPeriod, *, now: datetime | None = None
    ) -> ReportDetails:
        now = local_time(now, self._tz)
        return await asyncio.to_thread(self._build, period, now)

    def _build(self, period: ReportPeriod, now: datetime) -> ReportDetails:
        span = resolve_period(period, now.date())
        length = (span.end - span.start).days + 1
        previous_range = previous_period(span)
        first_day = min(previous_range.start, span.end - timedelta(days=HISTORY_DAYS))
        batches: dict[date, list[Order]] = {}
        day = first_day
        while day <= span.end:
            batches[day] = [
                order
                for order in day_orders(day, self._tz, self._currency)
                if order.payment.occurred_at <= now
            ]
            day += timedelta(days=1)

        inventory = analyze_inventory(
            span.end,
            stock_snapshot(span.end),
            (
                order
                for offset in range(1, HISTORY_DAYS + 1)
                for order in batches[span.end - timedelta(days=offset)]
            ),
        )
        previous_orders = []
        orders = []
        daily = []
        for offset in range(length):
            previous_orders.extend(batches[previous_range.start + timedelta(days=offset)])
            day = span.start + timedelta(days=offset)
            batch = batches[day]
            orders.extend(batch)
            totals = summarize(batch)
            daily.append(
                DailySales(
                    day=day,
                    revenue=totals.sales.revenue,
                    gross_profit=totals.gross_profit,
                    orders_count=totals.sales.orders_count,
                )
            )

        current = summarize(orders)
        previous = summarize(previous_orders)
        report = build_report(period, span, now, self._currency, current, previous)
        return ReportDetails(
            report=report,
            current=current,
            previous_range=previous_range,
            previous=previous,
            gross_profit_pct=percent_change(current.gross_profit, previous.gross_profit),
            daily=tuple(daily),
            inventory=inventory,
            reviews=tuple(detect_suspicious(order.payment for order in orders)),
        )
