"""Synthetic vending transactions, reproducible by local business date."""

import random
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.analytics.inventory import Lot
from app.integrations.records import Line, Order
from app.models import PaymentEvent, PaymentStatus

LOCATIONS = ("БЦ Орбита", "Кампус", "Вокзал", "Сити Парк")
# Prices and purchase costs are illustrative amounts in the selected currency.
CATALOG = (
    ("Капучино", 850, 360),
    ("Вода", 350, 145),
    ("Сэндвич", 1250, 770),
    ("Батончик", 550, 285),
    ("Сок", 650, 340),
    ("Йогурт", 700, 420),
)


def day_orders(day: date, tz: ZoneInfo, currency: str) -> list[Order]:
    rng = random.Random(day.isoformat())
    start = datetime.combine(day, time(7), tz)
    orders = []
    for index, location in enumerate(LOCATIONS):
        count = rng.randint(18, 34) + index * 3
        if day.weekday() >= 5 and index < 2:
            count //= 2
        for i in range(count):
            status = rng.choices(
                [PaymentStatus.SUCCEEDED, PaymentStatus.FAILED, PaymentStatus.PENDING],
                weights=[94, 5, 1],
            )[0]
            lines = []
            for name, price, cost in rng.sample(CATALOG, 1 + (rng.random() < 0.23)):
                lines.append(
                    Line(
                        product=name,
                        price=Decimal(price),
                        cost=Decimal(cost),
                        quantity=rng.choice((1, 1, 1, 2)),
                        returned=int(status == PaymentStatus.SUCCEEDED and rng.random() < 0.025),
                    )
                )
            event = PaymentEvent(
                payment_id=f"demo-{day}-{index}-{i}",
                status=status,
                amount=sum(line.price * line.quantity for line in lines),
                currency=currency,
                occurred_at=start + timedelta(minutes=rng.randrange(900)),
                customer=f"demo-{rng.randrange(500):03d}",
            )
            orders.append(Order(location, tuple(lines), event))
    # Script occasional incidents alongside normal traffic for the offline demo.
    if day.day % 3 == 2:
        orders.extend(_review_scenario(day, start, currency, PaymentStatus.SUCCEEDED, 2))
    if day.day % 5 == 4:
        orders.extend(_review_scenario(day, start, currency, PaymentStatus.FAILED, 3))
    return sorted(orders, key=lambda order: order.payment.occurred_at)


def _review_scenario(
    day: date, start: datetime, currency: str, status: PaymentStatus, count: int
) -> list[Order]:
    name, price, cost = CATALOG[0]
    line = Line(product=name, price=price, cost=cost, quantity=1)
    return [
        Order(
            LOCATIONS[1],
            (line,),
            PaymentEvent(
                payment_id=f"demo-{day}-{status}-{i}",
                status=status,
                amount=price,
                occurred_at=start + timedelta(hours=2, minutes=i),
                currency=currency,
                customer=f"demo-scenario-{status}",
            ),
        )
        for i in range(count)
    ]


def stock_snapshot(day: date) -> list[Lot]:
    """Independent mock stock counts, including a stockout and short-dated batches."""
    rng = random.Random(f"stock-{day}")
    lots = []
    for index, location in enumerate(LOCATIONS):
        for product, _, _ in CATALOG:
            quantity = 0 if index == 0 and product == "Вода" else rng.randint(8, 36)
            lots.append(
                Lot(
                    location=location,
                    product=product,
                    quantity=quantity,
                    expires_on=day + timedelta(days=rng.randint(4, 30)),
                )
            )
            if product in ("Сэндвич", "Йогурт"):
                lots.append(
                    Lot(
                        location=location,
                        product=product,
                        quantity=rng.randint(1, 6),
                        expires_on=day + timedelta(days=index - 1),
                    )
                )
    return lots
