"""Offline analytics using the same transactions for every overlapping period."""

from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict

from app.analytics.sales import Summary, compare, percent_change, summarize
from app.analytics.sample import day_orders
from app.models import AnalyticsReport, DateRange, ReportPeriod, TopProduct, resolve_period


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


class MockAnalyticsProvider:
    def __init__(self, *, tz: ZoneInfo, currency: str = "RUB") -> None:
        self._tz = tz
        self._currency = currency

    async def get_report(
        self, period: ReportPeriod, *, now: datetime | None = None
    ) -> AnalyticsReport:
        return (await self.get_details(period, now=now)).report

    async def get_details(
        self, period: ReportPeriod, *, now: datetime | None = None
    ) -> ReportDetails:
        if now is not None and now.utcoffset() is None:
            raise ValueError("now must be timezone-aware")
        now = now.astimezone(self._tz) if now else datetime.now(self._tz)
        span = resolve_period(period, now.date())
        length = (span.end - span.start).days + 1
        previous_range = DateRange(
            start=span.start - timedelta(days=length), end=span.start - timedelta(days=1)
        )
        previous_orders = []
        orders = []
        daily = []
        for offset in range(length):
            previous_orders.extend(
                day_orders(previous_range.start + timedelta(days=offset), self._tz, self._currency)
            )
            day = span.start + timedelta(days=offset)
            batch = [
                order
                for order in day_orders(day, self._tz, self._currency)
                if order.payment.occurred_at <= now
            ]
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
        report = AnalyticsReport(
            period=period,
            date_range=span,
            generated_at=now,
            currency=self._currency,
            sales=current.sales,
            payments=current.payments,
            top_products=[
                TopProduct(name=row.name, quantity=row.quantity, revenue=row.revenue)
                for row in current.products
            ],
            delta=compare(current.sales, previous.sales),
        )
        return ReportDetails(
            report=report,
            current=current,
            previous_range=previous_range,
            previous=previous,
            gross_profit_pct=percent_change(current.gross_profit, previous.gross_profit),
            daily=tuple(daily),
        )
