"""Synthetic vending transactions, reproducible by local business date."""

import random
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.analytics.sales import Line, Order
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
    return sorted(orders, key=lambda order: order.payment.occurred_at)
