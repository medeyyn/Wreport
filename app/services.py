"""Composition root: chooses mock vs. real backend implementations.

Shared file — changes here affect both developers.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.config import Settings
from app.models import AnalyticsProvider, Closeable, PaymentMonitor


@dataclass
class Services:
    analytics: AnalyticsProvider
    payments: PaymentMonitor
    _closeables: list[Closeable] = field(default_factory=list)

    async def aclose(self) -> None:
        for resource in self._closeables:
            await resource.aclose()


def build_services(settings: Settings) -> Services:
    if settings.use_mock_data:
        from app.analytics.mock import MockAnalyticsProvider
        from app.payments.mock import MockPaymentMonitor, sample_events

        return Services(
            analytics=MockAnalyticsProvider(tz=settings.tz, currency=settings.report_currency),
            payments=MockPaymentMonitor(sample_events(settings.tz, settings.report_currency)),
        )

    from app.analytics.service import VboxAnalyticsProvider
    from app.integrations.vbox_client import VboxClient
    from app.payments.monitor import VboxPaymentMonitor

    client = VboxClient.from_settings(settings)
    return Services(
        analytics=VboxAnalyticsProvider(client, tz=settings.tz, currency=settings.report_currency),
        payments=VboxPaymentMonitor(client),
        _closeables=[client],
    )
