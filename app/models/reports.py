"""Shared DTOs for analytics reports.

These are the *contract* between Alexander's analytics layer (producer) and
Medina's Telegram/formatting layer (consumer). Change them only by agreement
of both owners — see README "Changing shared interfaces".
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ReportPeriod(StrEnum):
    TODAY = "today"
    YESTERDAY = "yesterday"
    WEEK = "week"      # last 7 days including today
    MONTH = "month"    # last 30 days including today


class DateRange(BaseModel):
    model_config = ConfigDict(frozen=True)

    start: date
    end: date  # inclusive

    @model_validator(mode="after")
    def _check_order(self) -> DateRange:
        if self.end < self.start:
            raise ValueError("DateRange.end must be >= start")
        return self


def resolve_period(period: ReportPeriod, today: date) -> DateRange:
    """Shared definition of what each period means, so both sides agree."""
    match period:
        case ReportPeriod.TODAY:
            return DateRange(start=today, end=today)
        case ReportPeriod.YESTERDAY:
            day = today - timedelta(days=1)
            return DateRange(start=day, end=day)
        case ReportPeriod.WEEK:
            return DateRange(start=today - timedelta(days=6), end=today)
        case ReportPeriod.MONTH:
            return DateRange(start=today - timedelta(days=29), end=today)
    raise ValueError(f"Unknown period: {period!r}")


class SalesMetrics(BaseModel):
    model_config = ConfigDict(frozen=True)

    revenue: Decimal = Field(ge=0, description="Gross revenue in report currency")
    orders_count: int = Field(ge=0)
    refunds_amount: Decimal = Field(default=Decimal("0"), ge=0)
    refunds_count: int = Field(default=0, ge=0)

    @property
    def average_check(self) -> Decimal:
        if self.orders_count == 0:
            return Decimal("0")
        return (self.revenue / self.orders_count).quantize(Decimal("0.01"))

    @property
    def net_revenue(self) -> Decimal:
        return self.revenue - self.refunds_amount


class PaymentStats(BaseModel):
    model_config = ConfigDict(frozen=True)

    successful: int = Field(ge=0)
    failed: int = Field(ge=0)
    pending: int = Field(ge=0)

    @property
    def total(self) -> int:
        return self.successful + self.failed + self.pending

    @property
    def success_rate(self) -> float:
        finished = self.successful + self.failed
        return 0.0 if finished == 0 else self.successful / finished


class TopProduct(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    quantity: int = Field(ge=0)
    revenue: Decimal = Field(ge=0)


class MetricDelta(BaseModel):
    """Change vs. the previous equivalent period (e.g. today vs. yesterday)."""

    model_config = ConfigDict(frozen=True)

    revenue_pct: float | None = None
    orders_pct: float | None = None


class AnalyticsReport(BaseModel):
    """Everything the bot needs to render one report message."""

    model_config = ConfigDict(frozen=True)

    period: ReportPeriod
    date_range: DateRange
    generated_at: datetime
    currency: str = "KZT"
    sales: SalesMetrics
    payments: PaymentStats
    top_products: list[TopProduct] = Field(default_factory=list)
    delta: MetricDelta | None = None
