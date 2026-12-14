"""Guards the shared interfaces between the Telegram and backend modules."""

from datetime import date
from decimal import Decimal

import pytest

from app.analytics.mock import MockAnalyticsProvider
from app.analytics.service import VboxAnalyticsProvider
from app.models import (
    AnalyticsProvider,
    DateRange,
    PaymentMonitor,
    PaymentStats,
    ReportPeriod,
    SalesMetrics,
    resolve_period,
)
from app.payments.mock import MockPaymentMonitor, sample_events
from app.payments.monitor import VboxPaymentMonitor
from app.services import build_services
from tests.conftest import FIXED_NOW, TZ


def test_mock_and_real_implementations_satisfy_protocols():
    assert isinstance(MockAnalyticsProvider(tz=TZ), AnalyticsProvider)
    assert isinstance(MockPaymentMonitor([]), PaymentMonitor)
    assert isinstance(VboxAnalyticsProvider(client=None, tz=TZ), AnalyticsProvider)  # type: ignore[arg-type]
    assert isinstance(VboxPaymentMonitor(client=None), PaymentMonitor)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("period", "start", "end"),
    [
        (ReportPeriod.TODAY, date(2026, 12, 14), date(2026, 12, 14)),
        (ReportPeriod.YESTERDAY, date(2026, 12, 13), date(2026, 12, 13)),
        (ReportPeriod.WEEK, date(2026, 12, 8), date(2026, 12, 14)),
        (ReportPeriod.MONTH, date(2026, 11, 15), date(2026, 12, 14)),
    ],
)
def test_resolve_period(period, start, end):
    assert resolve_period(period, date(2026, 12, 14)) == DateRange(start=start, end=end)


def test_date_range_rejects_inverted():
    with pytest.raises(ValueError):
        DateRange(start=date(2026, 1, 2), end=date(2026, 1, 1))


def test_derived_metrics():
    s = SalesMetrics(revenue=Decimal("1000"), orders_count=3, refunds_amount=Decimal("100"))
    assert s.average_check == Decimal("333.33")
    assert s.net_revenue == Decimal("900")
    assert SalesMetrics(revenue=Decimal("0"), orders_count=0).average_check == 0
    assert PaymentStats(successful=3, failed=1, pending=5).success_rate == 0.75
    assert PaymentStats(successful=0, failed=0, pending=0).success_rate == 0.0


async def test_mock_analytics_is_deterministic(analytics):
    a = await analytics.get_report(ReportPeriod.WEEK, now=FIXED_NOW)
    b = await analytics.get_report(ReportPeriod.WEEK, now=FIXED_NOW)
    assert a == b
    assert a.period is ReportPeriod.WEEK
    assert a.date_range == resolve_period(ReportPeriod.WEEK, FIXED_NOW.date())
    assert sum(p.revenue for p in a.top_products) == a.sales.revenue


async def test_mock_payment_monitor_emits_each_event_once():
    monitor = MockPaymentMonitor(sample_events(TZ))
    seen = [e for _ in range(5) for e in await monitor.poll_events()]
    assert [e.payment_id for e in seen] == ["mock-0001", "mock-0002"]


def test_build_services_selects_mock(settings):
    services = build_services(settings)
    assert isinstance(services.analytics, MockAnalyticsProvider)
    assert isinstance(services.payments, MockPaymentMonitor)


async def test_build_services_selects_real(settings):
    services = build_services(settings.model_copy(update={"use_mock_data": False}))
    assert isinstance(services.analytics, VboxAnalyticsProvider)
    assert isinstance(services.payments, VboxPaymentMonitor)
    await services.aclose()
