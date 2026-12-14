"""Shared report projection and HTTP-backed provider for the offline contract tests."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.analytics.sales import Summary, compare, summarize
from app.integrations.vbox_client import VboxClient
from app.models import (
    AnalyticsReport,
    BackendUnavailableError,
    DateRange,
    ReportPeriod,
    TopProduct,
    resolve_period,
)


def local_time(now: datetime | None, tz: ZoneInfo) -> datetime:
    if now is not None and now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    return now.astimezone(tz) if now else datetime.now(tz)


def previous_period(span: DateRange) -> DateRange:
    end = span.start - timedelta(days=1)
    return DateRange(start=end - (span.end - span.start), end=end)


def build_report(
    period: ReportPeriod,
    span: DateRange,
    now: datetime,
    currency: str,
    current: Summary,
    previous: Summary,
) -> AnalyticsReport:
    return AnalyticsReport(
        period=period,
        date_range=span,
        generated_at=now,
        currency=currency,
        sales=current.sales,
        payments=current.payments,
        top_products=[
            TopProduct(name=row.name, quantity=row.quantity, revenue=row.revenue)
            for row in current.products
        ],
        delta=compare(current.sales, previous.sales),
    )


class VboxAnalyticsProvider:
    def __init__(self, client: VboxClient, *, tz: ZoneInfo, currency: str = "KZT") -> None:
        self._client = client
        self._tz = tz
        self._currency = currency

    async def get_report(
        self, period: ReportPeriod, *, now: datetime | None = None
    ) -> AnalyticsReport:
        now = local_time(now, self._tz)
        span = resolve_period(period, now.date())
        previous = previous_period(span)
        orders = await self._client.list_orders(previous.start, span.end)
        current_orders = []
        previous_orders = []
        for order in orders:
            paid_at = order.payment.occurred_at.astimezone(self._tz)
            if not previous.start <= paid_at.date() <= span.end or paid_at > now:
                continue
            if order.payment.currency != self._currency:
                raise BackendUnavailableError("Cannot aggregate different currencies")
            if paid_at.date() < span.start:
                previous_orders.append(order)
            else:
                current_orders.append(order)
        return build_report(
            period,
            span,
            now,
            self._currency,
            summarize(current_orders),
            summarize(previous_orders),
        )
