"""Deterministic mock analytics for local development and tests.

Owner: Alexander (initial version provided by Medina so the bot runs end-to-end).
Numbers are generated from the date, so the same period always yields the
same report — handy for screenshots and snapshot tests.
"""

from __future__ import annotations

import random
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.models import (
    AnalyticsReport,
    MetricDelta,
    PaymentStats,
    ReportPeriod,
    SalesMetrics,
    TopProduct,
    resolve_period,
)

MOCK_PRODUCTS = [
    "Vbox Pro — monthly subscription",
    "Vbox Pro — annual subscription",
    "Extra channel",
    "Analytics Premium",
    "Trial",
]


class MockAnalyticsProvider:
    def __init__(self, *, tz: ZoneInfo, currency: str = "RUB") -> None:
        self._tz = tz
        self._currency = currency

    async def get_report(
        self, period: ReportPeriod, *, now: datetime | None = None
    ) -> AnalyticsReport:
        now = now or datetime.now(self._tz)
        date_range = resolve_period(period, now.date())
        rng = random.Random(f"{period}:{date_range.start}:{date_range.end}")
        days = (date_range.end - date_range.start).days + 1

        orders = rng.randint(15, 40) * days
        revenue = Decimal(orders * rng.randint(900, 2500))
        refunds_count = rng.randint(0, max(1, orders // 25))
        refunds_amount = Decimal(refunds_count * rng.randint(500, 1500))

        failed = rng.randint(0, max(1, orders // 10))
        pending = rng.randint(0, 3)

        products = rng.sample(MOCK_PRODUCTS, k=3)
        top = []
        remaining = revenue
        for i, name in enumerate(products):
            share = remaining * Decimal("0.5") if i < len(products) - 1 else remaining
            share = share.quantize(Decimal("1"))
            top.append(TopProduct(name=name, quantity=max(1, orders // (i + 2)), revenue=share))
            remaining -= share

        return AnalyticsReport(
            period=period,
            date_range=date_range,
            generated_at=now,
            currency=self._currency,
            sales=SalesMetrics(
                revenue=revenue,
                orders_count=orders,
                refunds_amount=refunds_amount,
                refunds_count=refunds_count,
            ),
            payments=PaymentStats(successful=orders, failed=failed, pending=pending),
            top_products=top,
            delta=MetricDelta(
                revenue_pct=round(rng.uniform(-25, 35), 1),
                orders_pct=round(rng.uniform(-20, 30), 1),
            ),
        )
