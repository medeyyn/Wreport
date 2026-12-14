from datetime import UTC, timedelta

import httpx
import pytest
from pydantic import TypeAdapter

from app.analytics.sample import day_orders
from app.analytics.service import VboxAnalyticsProvider
from app.integrations.records import Order
from app.models import BackendUnavailableError, DateRange, ReportPeriod
from tests.conftest import FIXED_NOW, TZ
from tests.test_vbox_client import EVENT, ORDER, client_for


@pytest.mark.parametrize("period", list(ReportPeriod))
async def test_http_report_matches_offline_report(analytics, period):
    details = await analytics.get_details(period, now=FIXED_NOW)

    def handle(request):
        span = DateRange.model_validate(dict(request.url.params))
        assert span.start == details.previous_range.start
        assert span.end == details.report.date_range.end
        orders = []
        for i in range((span.end - span.start).days + 1):
            orders.extend(day_orders(span.start + timedelta(days=i), TZ, "KZT"))
        return httpx.Response(200, content=TypeAdapter(list[Order]).dump_json(orders))

    client = client_for(handle)
    try:
        provider = VboxAnalyticsProvider(client, tz=TZ)
        report = await provider.get_report(period, now=FIXED_NOW.astimezone(UTC))
        assert report == details.report
    finally:
        await client.aclose()


async def test_no_orders_is_a_valid_report():
    client = client_for(lambda req: httpx.Response(200, json=[]))
    try:
        provider = VboxAnalyticsProvider(client, tz=TZ)
        report = await provider.get_report(ReportPeriod.TODAY, now=FIXED_NOW)
        assert report.sales.revenue == report.payments.total == 0
        assert report.top_products == []
        assert report.delta.revenue_pct is None
    finally:
        await client.aclose()


async def test_reject_mixed_currency():
    row = {**ORDER, "payment": {**EVENT, "currency": "EUR"}}
    client = client_for(
        lambda req: httpx.Response(
            200, json=[ORDER, row | {"payment": {**row["payment"], "payment_id": "2"}}]
        )
    )
    try:
        provider = VboxAnalyticsProvider(client, tz=TZ)
        with pytest.raises(BackendUnavailableError, match="currencies"):
            await provider.get_report(ReportPeriod.TODAY, now=FIXED_NOW)
    finally:
        await client.aclose()
