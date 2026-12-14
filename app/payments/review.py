"""Explainable review signals. They never change a payment's recorded outcome."""

from collections import defaultdict, deque
from collections.abc import Iterable
from datetime import UTC, timedelta
from enum import StrEnum

from pydantic import BaseModel

from app.models import PaymentEvent, PaymentStatus


class Reason(StrEnum):
    RAPID_REPEAT = "rapid_repeat"
    REPEATED_FAILURES = "repeated_failures"
    ZERO_AMOUNT = "zero_amount"


class Review(BaseModel):
    payment: PaymentEvent
    reason: Reason
    related_ids: tuple[str, ...] = ()


def detect_suspicious(events: Iterable[PaymentEvent]) -> list[Review]:
    """Scan a time interval of distinct payment attempts in chronological order."""
    seen = set()
    last_charge = {}
    failures = defaultdict(deque)
    reviews = []
    for event in sorted(events, key=lambda e: e.occurred_at.astimezone(UTC)):
        if event.payment_id in seen:
            continue
        seen.add(event.payment_id)
        now = event.occurred_at.astimezone(UTC)
        customer = event.customer
        if event.status == PaymentStatus.SUCCEEDED:
            if not event.amount:
                reviews.append(Review(payment=event, reason=Reason.ZERO_AMOUNT))
            if not customer:
                continue
            failures.pop(customer, None)
            if event.amount:
                key = (customer, event.currency, event.amount)
                previous = last_charge.get(key)
                if previous and now - previous.occurred_at.astimezone(UTC) <= timedelta(minutes=2):
                    reviews.append(
                        Review(
                            payment=event,
                            reason=Reason.RAPID_REPEAT,
                            related_ids=(previous.payment_id,),
                        )
                    )
                last_charge[key] = event
        elif event.status == PaymentStatus.FAILED and customer:
            recent = failures[customer]
            while recent and now - recent[0][0] > timedelta(minutes=10):
                recent.popleft()
            recent.append((now, event.payment_id))
            if len(recent) == 3:
                reviews.append(
                    Review(
                        payment=event,
                        reason=Reason.REPEATED_FAILURES,
                        related_ids=(recent[0][1], recent[1][1]),
                    )
                )
    return reviews
