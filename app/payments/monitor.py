"""Real payment monitor.

Owner: Alexander. TODO(Alexander): implement — see docs/BACKEND_GUIDE.md.

Must satisfy `app.models.PaymentMonitor`.
"""

from __future__ import annotations

from app.integrations.vbox_client import VboxClient
from app.models import PaymentEvent


class VboxPaymentMonitor:
    def __init__(self, client: VboxClient) -> None:
        self._client = client

    async def poll_events(self) -> list[PaymentEvent]:
        # TODO(Alexander): fetch payments changed since the last cursor,
        # convert to PaymentEvent, persist the cursor (e.g. in the DB) so
        # restarts don't re-send alerts.
        raise NotImplementedError("VboxPaymentMonitor.poll_events — owned by Alexander")
