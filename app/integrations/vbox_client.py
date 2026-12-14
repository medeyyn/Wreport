"""HTTP boundary for normalized demo feeds. No production routes are assumed."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import httpx
from pydantic import TypeAdapter

from app.config import Settings
from app.integrations.records import Order, PaymentChange
from app.models import BackendUnavailableError, DateRange, PaymentStatus


@dataclass(frozen=True)
class FeedPaths:
    orders: str
    payments: str


_ORDERS = TypeAdapter(list[Order])
_CHANGES = TypeAdapter(list[PaymentChange])


class VboxClient:
    def __init__(self, http: httpx.AsyncClient, *, paths: FeedPaths | None = None) -> None:
        self._http = http
        self._paths = paths

    @classmethod
    def from_settings(cls, settings: Settings) -> VboxClient:
        headers: dict[str, str] = {"Accept": "application/json"}
        if settings.vbox_api_token is not None:
            headers["Authorization"] = f"Bearer {settings.vbox_api_token.get_secret_value()}"
        http = httpx.AsyncClient(
            base_url=settings.vbox_api_base_url,
            headers=headers,
            timeout=settings.vbox_api_timeout_seconds,
        )
        return cls(http)

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _read[T](self, path: str, params: dict[str, str], adapter: TypeAdapter[T]) -> T:
        try:
            response = await self._http.get(path, params=params)
            response.raise_for_status()
            return adapter.validate_python(json.loads(response.content, parse_float=Decimal))
        except (httpx.HTTPError, ValueError) as exc:
            raise BackendUnavailableError("Cannot read backend feed") from exc

    async def list_orders(self, start: date, end: date) -> list[Order]:
        """Each demo basket includes the payment snapshot and returned units."""
        if self._paths is None:
            raise BackendUnavailableError("Order source has not been configured")
        span = DateRange(start=start, end=end)
        orders = await self._read(self._paths.orders, span.model_dump(mode="json"), _ORDERS)
        seen = set()
        for order in orders:
            payment = order.payment
            if (
                not order.lines
                or not payment.payment_id
                or payment.payment_id in seen
                or payment.occurred_at.utcoffset() is None
                or payment.status == PaymentStatus.REFUNDED
            ):
                raise BackendUnavailableError("Invalid order snapshot")
            seen.add(payment.payment_id)
        return orders

    async def list_payments(
        self, *, period: DateRange | None = None, after: int = 0
    ) -> list[PaymentChange]:
        """Read a complete demo batch after an exclusive change sequence."""
        if self._paths is None:
            raise BackendUnavailableError("Payment source has not been configured")
        params = period.model_dump(mode="json") if period else {}
        params["after"] = str(after)
        changes = await self._read(self._paths.payments, params, _CHANGES)
        unique: dict[int, PaymentChange] = {}
        for change in changes:
            if change.sequence <= after:
                continue
            if not change.event.payment_id or change.event.occurred_at.utcoffset() is None:
                raise BackendUnavailableError("Invalid payment event")
            if unique.setdefault(change.sequence, change) != change:
                raise BackendUnavailableError("Conflicting events at the same position")
        return sorted(unique.values(), key=lambda item: item.sequence)
