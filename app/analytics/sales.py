"""Sales accounting for a single currency, with returned units booked at original cost."""

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models import MetricDelta, PaymentEvent, PaymentStats, PaymentStatus, SalesMetrics


class Line(BaseModel):
    model_config = ConfigDict(frozen=True)

    product: str
    price: Decimal = Field(ge=0)
    cost: Decimal = Field(ge=0)
    quantity: int = Field(gt=0)
    returned: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _check_returns(self) -> "Line":
        if self.returned > self.quantity:
            raise ValueError("Returned quantity exceeds sold quantity")
        return self


@dataclass(frozen=True)
class Order:
    location: str
    lines: tuple[Line, ...]
    payment: PaymentEvent


class Ranking(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    quantity: int
    returned: int
    revenue: Decimal
    refunds: Decimal
    gross_profit: Decimal


class Summary(BaseModel):
    model_config = ConfigDict(frozen=True)

    sales: SalesMetrics
    payments: PaymentStats
    cost_of_goods: Decimal
    gross_profit: Decimal
    products: tuple[Ranking, ...]
    locations: tuple[Ranking, ...]


@dataclass
class _Totals:
    quantity: int = 0
    returned: int = 0
    revenue: Decimal = Decimal(0)
    refunds: Decimal = Decimal(0)
    cost: Decimal = Decimal(0)

    def add(self, line: Line) -> None:
        self.quantity += line.quantity
        self.returned += line.returned
        self.revenue += line.price * line.quantity
        self.refunds += line.price * line.returned
        self.cost += line.cost * (line.quantity - line.returned)

    @property
    def gross_profit(self) -> Decimal:
        return self.revenue - self.refunds - self.cost


def _rank(groups: dict[str, _Totals]) -> tuple[Ranking, ...]:
    rows = [
        Ranking(
            name=name,
            quantity=t.quantity,
            returned=t.returned,
            revenue=t.revenue,
            refunds=t.refunds,
            gross_profit=t.gross_profit,
        )
        for name, t in groups.items()
    ]
    return tuple(sorted(rows, key=lambda row: (-row.revenue, row.name)))


def summarize(orders: list[Order]) -> Summary:
    """One payment attempt per order. Only captured orders contribute to sales."""
    total = _Totals()
    products = defaultdict(_Totals)
    locations = defaultdict(_Totals)
    paid = failed = pending = refunds = 0
    for order in orders:
        match order.payment.status:
            case PaymentStatus.FAILED:
                failed += 1
                continue
            case PaymentStatus.PENDING:
                pending += 1
                continue
            case PaymentStatus.REFUNDED:
                raise ValueError("Represent refunds on the original paid order lines")
            case PaymentStatus.SUCCEEDED:
                paid += 1

        refunds += any(line.returned for line in order.lines)
        for line in order.lines:
            total.add(line)
            products[line.product].add(line)
            locations[order.location].add(line)

    return Summary(
        sales=SalesMetrics(
            revenue=total.revenue,
            orders_count=paid,
            refunds_amount=total.refunds,
            refunds_count=refunds,
        ),
        payments=PaymentStats(successful=paid, failed=failed, pending=pending),
        cost_of_goods=total.cost,
        gross_profit=total.gross_profit,
        products=_rank(products),
        locations=_rank(locations),
    )


def percent_change(value: Decimal | int, baseline: Decimal | int) -> float | None:
    if not baseline:
        return None
    return float(Decimal(value - baseline) * 100 / abs(baseline))


def compare(current: SalesMetrics, previous: SalesMetrics) -> MetricDelta:
    return MetricDelta(
        revenue_pct=percent_change(current.revenue, previous.revenue),
        orders_pct=percent_change(current.orders_count, previous.orders_count),
    )
