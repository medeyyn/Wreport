"""Service interfaces (Protocols) between the Telegram layer and the backend layer.

The bot and scheduler depend ONLY on these Protocols, never on concrete
classes. Alexander implements them; `app/services.py` picks mock vs. real
implementations based on `USE_MOCK_DATA`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable

from app.models.payments import PaymentEvent
from app.models.reports import AnalyticsReport, ReportPeriod


@runtime_checkable
class AnalyticsProvider(Protocol):
    async def get_report(
        self, period: ReportPeriod, *, now: datetime | None = None
    ) -> AnalyticsReport:
        """Build an aggregated report for `period`.

        `now` is the timezone-aware reference time (defaults to current time in
        the configured TIMEZONE). Must not raise for "no data" — return zeros.
        Raise `BackendUnavailableError` if the upstream system can't be reached.
        """
        ...


@runtime_checkable
class PaymentMonitor(Protocol):
    async def poll_events(self) -> list[PaymentEvent]:
        """Return payment events that appeared since the previous call.

        Must be idempotent across restarts as far as practical (i.e. don't
        re-emit events that were already returned). Called by the scheduler
        every PAYMENT_POLL_INTERVAL_SECONDS.
        """
        ...


@runtime_checkable
class Closeable(Protocol):
    async def aclose(self) -> None: ...


class BackendUnavailableError(RuntimeError):
    """Raised by backend implementations when the upstream API is unreachable.

    The bot catches this and shows a friendly "data temporarily unavailable"
    message instead of a stack trace.
    """
