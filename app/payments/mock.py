"""Mock payment monitor for local development and tests.

Owner: Alexander (initial version provided by Medina). Emits a scripted
sequence of events, one per poll, then nothing.
"""

from __future__ import annotations

from collections import deque
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.models import PaymentEvent, PaymentStatus


def sample_events(tz: ZoneInfo, currency: str = "KZT") -> list[PaymentEvent]:
    now = datetime.now(tz)
    return [
        PaymentEvent(
            payment_id="mock-0001",
            status=PaymentStatus.SUCCEEDED,
            amount=Decimal("1990"),
            currency=currency,
            occurred_at=now,
            customer="@demo_user",
            description="Подписка на 1 месяц",
        ),
        PaymentEvent(
            payment_id="mock-0002",
            status=PaymentStatus.FAILED,
            amount=Decimal("17990"),
            currency=currency,
            occurred_at=now,
            customer="@another_user",
            description="Подписка на 1 год",
            failure_reason="Недостаточно средств",
        ),
    ]


class MockPaymentMonitor:
    def __init__(self, events: list[PaymentEvent]) -> None:
        self._queue: deque[PaymentEvent] = deque(events)

    async def poll_events(self) -> list[PaymentEvent]:
        return [self._queue.popleft()] if self._queue else []
