"""HTTP client for the upstream backend API.

Owner: Alexander. TODO(Alexander): add endpoint methods — see docs/BACKEND_GUIDE.md.

Only connection plumbing is provided here; no endpoints are implemented.
"""

from __future__ import annotations

import httpx

from app.config import Settings


class VboxClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    @classmethod
    def from_settings(cls, settings: Settings) -> VboxClient:
        headers: dict[str, str] = {"Accept": "application/json"}
        if settings.vbox_api_token is not None:
            headers["Authorization"] = f"Bearer {settings.vbox_api_token.get_secret_value()}"
        http = httpx.AsyncClient(
            base_url=settings.vbox_api_base_url,
            headers=headers,
            timeout=settings.vbox_api_timeout_seconds,
        )
        return cls(http)

    async def aclose(self) -> None:
        await self._http.aclose()

    # TODO(Alexander): endpoint methods, e.g.
    #   async def list_orders(self, start: date, end: date) -> list[RawOrder]: ...
    #   async def list_payments(self, since: datetime) -> list[RawPayment]: ...
    # Wrap httpx.HTTPError / timeouts in app.models.BackendUnavailableError.
