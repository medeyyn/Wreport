from decimal import Decimal

import httpx
import pytest

from app.integrations.vbox_client import FeedPaths, VboxClient
from app.models import BackendUnavailableError, ReportPeriod, resolve_period
from tests.conftest import FIXED_NOW

SPAN = resolve_period(ReportPeriod.WEEK, FIXED_NOW.date())
PATHS = FeedPaths(orders="/mock/orders", payments="/mock/payments")
EVENT = dict(payment_id="1", status="succeeded", amount="9.50", occurred_at=FIXED_NOW.isoformat())
ORDER = dict(
    location="A", lines=[dict(product="Tea", quantity=1, price="9.50", cost="4")], payment=EVENT
)


def client_for(handler):
    http = httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="https://mock.invalid"
    )
    return VboxClient(http, paths=PATHS)


async def test_no_routes_means_no_network(settings):
    client = VboxClient.from_settings(settings)
    try:
        with pytest.raises(BackendUnavailableError, match="not been configured"):
            await client.list_orders(SPAN.start, SPAN.end)
        with pytest.raises(BackendUnavailableError, match="not been configured"):
            await client.list_payments()
    finally:
        await client.aclose()


async def test_request_ranges_and_payment_sequence():
    def handle(request):
        params = dict(request.url.params)
        assert request.method == "GET"
        if request.url.path == PATHS.orders:
            assert params == SPAN.model_dump(mode="json")
            return httpx.Response(200, json=[ORDER])
        assert request.url.path == PATHS.payments
        assert params == {**SPAN.model_dump(mode="json"), "after": "42"}
        return httpx.Response(200, json=[{"sequence": n, "event": EVENT} for n in [44, 42, 43, 44]])

    client = client_for(handle)
    try:
        (order,) = await client.list_orders(SPAN.start, SPAN.end)
        assert isinstance(order.lines[0].price, Decimal)
        assert order.lines[0].price == Decimal("9.50")
        assert [x.sequence for x in await client.list_payments(period=SPAN, after=42)] == [43, 44]
    finally:
        await client.aclose()


@pytest.mark.parametrize(
    "response",
    [
        httpx.ReadTimeout("timeout"),
        httpx.ConnectError("offline"),
        httpx.Response(503),
        httpx.Response(200, text="not json"),
        httpx.Response(200, json=[{}]),
        httpx.Response(200, json=[ORDER, ORDER]),
        httpx.Response(
            200, json=[{**ORDER, "payment": {**EVENT, "occurred_at": "2026-12-14T10:00:00"}}]
        ),
    ],
)
async def test_upstream_errors_are_distinct_from_no_sales(response):
    def handle(request):
        if isinstance(response, Exception):
            raise response
        return response

    client = client_for(handle)
    try:
        with pytest.raises(BackendUnavailableError):
            await client.list_orders(SPAN.start, SPAN.end)
    finally:
        await client.aclose()
