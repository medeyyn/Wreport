# Backend guide — for Alexander

You own **backend integration, analytics and payment monitoring**. The Telegram
UI, scheduler and formatting are already wired to mock implementations of your
interfaces, so the bot works end-to-end today. Your job is to replace the mocks
with real implementations — without touching `app/bot/` or `app/scheduler/`.

## 1. Set up

```bash
git clone https://github.com/medeyyn/Wreport.git && cd Wreport
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env        # create your own test bot via @BotFather for BOT_TOKEN
pytest                      # should be green
python -m app.main --check
git checkout -b feature/backend-client
```

Use your **own** test bot token so we don't both poll the same bot (Telegram
allows only one poller per token).

Then uncomment your lines in `.github/CODEOWNERS` with your GitHub username.

## 2. What you implement

| File | Class | Contract | Status |
|------|-------|----------|--------|
| `app/integrations/vbox_client.py` | `VboxClient` | — (internal to your modules) | httpx plumbing only; add endpoint methods |
| `app/analytics/service.py` | `VboxAnalyticsProvider` | `AnalyticsProvider` | raises `NotImplementedError` |
| `app/payments/monitor.py` | `VboxPaymentMonitor` | `PaymentMonitor` | raises `NotImplementedError` |
| `app/analytics/mock.py`, `app/payments/mock.py` | mocks | same | working — keep them working, extend if useful |

Search for `TODO(Alexander)` to find every entry point.

Settings for you already exist in `app/config.py` (Backend block):
`USE_MOCK_DATA`, `VBOX_API_BASE_URL`, `VBOX_API_TOKEN`, `VBOX_API_TIMEOUT_SECONDS`.
Add more there if you need them (and to `.env.example`, with placeholder values only).

Set `USE_MOCK_DATA=false` to run the bot against your real implementations —
`app/services.py` switches automatically.

## 3. The contract you must honour

Defined in `app/models/` (read `contracts.py` docstrings):

```python
class AnalyticsProvider(Protocol):
    async def get_report(self, period: ReportPeriod, *, now: datetime | None = None) -> AnalyticsReport: ...

class PaymentMonitor(Protocol):
    async def poll_events(self) -> list[PaymentEvent]: ...
```

Rules:
- **Dates:** use `resolve_period(period, now.date())` so the bot and analytics agree on
  what "week" means. `now` defaults to current time in `settings.tz`.
- **Money:** `Decimal`, never `float`. Currency from `settings.report_currency`.
- **No data ≠ error:** return zeros / empty lists.
- **Upstream down:** raise `BackendUnavailableError` (wrap `httpx.HTTPError`, timeouts).
  The bot catches it and shows "data temporarily unavailable".
- **`poll_events` must not re-emit** events already returned — persist a cursor
  (last seen id / timestamp) in the DB so restarts don't spam alerts.
- **`delta`** (vs. previous period) is optional — `None` hides it in the message.
- If you need a resource cleaned up on shutdown, implement `async aclose()` and
  register it in `Services._closeables` (see `build_services`).

## 4. Database

`app/database/tables.py` holds the declarative `Base`. Add your tables
(e.g. `PaymentCursor`, cached aggregates) there or in a new module that imports
`Base` — make sure that module is imported before `Database.init()` runs
(importing it from `app/database/__init__.py` is simplest). Tables are created
automatically on startup. The `Database` object exposes `session()`
(an `async_sessionmaker`); if your provider needs it, pass it in via
`build_services` (shared file — coordinate with Medina).

## 5. Testing

- Mock HTTP with `httpx.MockTransport` — construct `VboxClient(httpx.AsyncClient(transport=..., base_url=...))`.
  No network calls in tests.
- `tests/test_contracts.py` already checks your classes satisfy the Protocols —
  extend it with tests for your real implementations.
- `asyncio_mode = auto` is on: just write `async def test_...`.

## 6. Out of scope for you / ask Medina

Message wording and layout (`app/bot/formatters/`), new commands/buttons,
job schedules. If you need a new field shown in the report: add it to the DTO
(PR reviewed by both), then Medina renders it.

## 7. Open questions to settle together

- Exact upstream API: base URL, auth scheme, endpoints, pagination, rate limits.
- Which metrics from the Vbox Pro reports we still lack in `AnalyticsReport`.
- Payment monitoring: polling (current design) vs. webhooks from the payment provider.
- Postgres vs. SQLite for production.
