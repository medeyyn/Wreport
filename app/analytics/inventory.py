"""Per-location inventory and short-term replenishment in whole units."""

from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import date, timedelta

from pydantic import BaseModel, ConfigDict, Field

from app.integrations.records import Order
from app.models import PaymentStatus

HISTORY_DAYS = 7
COVER_DAYS = 3


class Lot(BaseModel):
    model_config = ConfigDict(frozen=True)

    location: str
    product: str
    quantity: int = Field(ge=0)
    expires_on: date  # last sellable day, inclusive


class Stock(BaseModel):
    model_config = ConfigDict(frozen=True)

    location: str
    product: str
    available: int
    expired: int
    expiring: int
    demand: int
    restock: int


class Inventory(BaseModel):
    as_of: date
    rows: tuple[Stock, ...]
    expiry_alerts: tuple[Lot, ...]


def _shortfall(lots: list[Lot], as_of: date, sold: int) -> int:
    """Use the earliest-expiring sellable stock first for each day's demand."""
    remaining = [lot.quantity for lot in lots]
    shortage = forecast = 0
    for offset in range(COVER_DAYS):
        day = as_of + timedelta(days=offset)
        # Round cumulative demand up once, avoiding daily rounding inflation.
        target = (sold * (offset + 1) + HISTORY_DAYS - 1) // HISTORY_DAYS
        needed = target - forecast
        forecast = target
        for i, lot in enumerate(lots):
            if lot.expires_on >= day:
                taken = min(needed, remaining[i])
                remaining[i] -= taken
                needed -= taken
        shortage += needed
    return shortage


def analyze_inventory(as_of: date, lots: list[Lot], history: Iterable[Order]) -> Inventory:
    """History covers the seven full business days immediately before as_of."""
    demand = Counter()
    for order in history:
        if order.payment.status == PaymentStatus.SUCCEEDED:
            for line in order.lines:
                demand[order.location, line.product] += line.quantity - line.returned

    by_item = defaultdict(list)
    alerts = []
    rows = []
    cutoff = as_of + timedelta(days=COVER_DAYS)
    for lot in sorted(lots, key=lambda lot: (lot.expires_on, lot.location, lot.product)):
        by_item[lot.location, lot.product].append(lot)
        if lot.quantity and lot.expires_on < cutoff:
            alerts.append(lot)

    # An explicit zero-quantity lot represents a listed but sold-out product.
    for (location, product), group in by_item.items():
        sold = demand[location, product]
        rows.append(
            Stock(
                location=location,
                product=product,
                available=sum(lot.quantity for lot in group if lot.expires_on >= as_of),
                expired=sum(lot.quantity for lot in group if lot.expires_on < as_of),
                expiring=sum(lot.quantity for lot in group if as_of <= lot.expires_on < cutoff),
                demand=sold,
                restock=_shortfall(group, as_of, sold),
            )
        )
    rows.sort(key=lambda row: (-row.restock, row.location, row.product))
    return Inventory(as_of=as_of, rows=tuple(rows), expiry_alerts=tuple(alerts))
