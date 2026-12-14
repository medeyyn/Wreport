"""Shared typed interfaces. Import from here in both bot and backend code."""

from app.models.contracts import (
    AnalyticsProvider,
    BackendUnavailableError,
    Closeable,
    PaymentMonitor,
)
from app.models.payments import PaymentEvent, PaymentStatus
from app.models.reports import (
    AnalyticsReport,
    DateRange,
    MetricDelta,
    PaymentStats,
    ReportPeriod,
    SalesMetrics,
    TopProduct,
    resolve_period,
)

__all__ = [
    "AnalyticsProvider",
    "AnalyticsReport",
    "BackendUnavailableError",
    "Closeable",
    "DateRange",
    "MetricDelta",
    "PaymentEvent",
    "PaymentMonitor",
    "PaymentStats",
    "PaymentStatus",
    "ReportPeriod",
    "SalesMetrics",
    "TopProduct",
    "resolve_period",
]
