"""Real analytics implementation.

Owner: Alexander. TODO(Alexander): implement — see docs/BACKEND_GUIDE.md.

Must satisfy `app.models.AnalyticsProvider`.
"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from app.integrations.vbox_client import VboxClient
from app.models import AnalyticsReport, ReportPeriod


class VboxAnalyticsProvider:
    def __init__(self, client: VboxClient, *, tz: ZoneInfo, currency: str = "RUB") -> None:
        self._client = client
        self._tz = tz
        self._currency = currency

    async def get_report(
        self, period: ReportPeriod, *, now: datetime | None = None
    ) -> AnalyticsReport:
        # TODO(Alexander): fetch raw data via self._client, aggregate it into
        # SalesMetrics / PaymentStats / TopProduct and return AnalyticsReport.
        # Use app.models.resolve_period() to convert `period` into dates.
        raise NotImplementedError("VboxAnalyticsProvider.get_report — owned by Alexander")
