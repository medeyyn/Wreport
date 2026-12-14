# Wreport

Telegram analytics bot: on-demand and scheduled sales reports plus real-time
payment alerts, modelled on the Vbox Pro analytics bot.

**Stack:** Python 3.12+ · aiogram 3 · APScheduler 3 · SQLAlchemy 2 (async) · Pydantic 2 · httpx · pytest

## Quick start

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # then put your BotFather token in BOT_TOKEN
python -m app.main --check      # validates config, creates the DB, wires everything, exits
python -m app.main              # starts polling
pytest                          # runs the test suite
```

With `USE_MOCK_DATA=true` (the default) the bot works end-to-end on
deterministic mock data — no backend needed.

### Docker

```bash
cp .env.example .env   # fill in BOT_TOKEN
docker compose up --build -d
docker compose logs -f bot
```

SQLite lives in the `wreport-data` volume.

## Bot commands

| Command   | What it does                                                    |
|-----------|-----------------------------------------------------------------|
| `/start`  | Subscribes the chat to daily reports + payment alerts, shows the period menu |
| `/help`   | Lists commands and the daily report schedule                    |
| `/report` | Period picker (Today / Yesterday / Last 7 days / Last 30 days)  |
| `/today`  | Today's report                                                  |
| `/stop`   | Unsubscribes the chat                                           |

Scheduled jobs: **daily report** (yesterday's numbers) at `DAILY_REPORT_TIME`
in `TIMEZONE`, and **payment polling** every `PAYMENT_POLL_INTERVAL_SECONDS`.
If `ADMIN_IDS` is set, only those Telegram users can use the bot.

## Architecture

```
            Telegram                                   Upstream backend API
               │                                               ▲
┌──────────────▼──────────────┐                 ┌──────────────┴──────────────┐
│ app/bot  (handlers,         │                 │ app/integrations            │
│   keyboards, formatters)    │                 │   VboxClient (httpx)        │
│ app/scheduler (APScheduler) │                 └──────────────▲──────────────┘
└──────────────┬──────────────┘                                │
               │ depends ONLY on                 ┌─────────────┴───────────────┐
               ▼                                 │ app/analytics  → AnalyticsProvider
┌─────────────────────────────┐   implemented by │ app/payments   → PaymentMonitor
│ app/models  (shared         │◄─────────────────┤  (mock.py = mock data,      │
│   contract: DTOs+Protocols) │                  │   service.py/monitor.py = real)
└─────────────────────────────┘                  └─────────────────────────────┘
               ▲
     app/services.py  — composition root: picks mock vs. real by USE_MOCK_DATA
     app/database     — async SQLAlchemy engine, tables, init
     app/config.py    — typed settings from env / .env
     app/main.py      — entry point
```

The Telegram side never imports concrete backend classes; it receives
`analytics: AnalyticsProvider` and `payments: PaymentMonitor` via aiogram's
dependency injection (see `app/bot/setup.py`). That's what lets both of us work
in parallel: Medina builds against the mocks, Alexander swaps in real
implementations without touching bot code.

## Shared interfaces (`app/models/`)

| Type | Kind | Purpose |
|------|------|---------|
| `ReportPeriod` | enum | `today`, `yesterday`, `week` (7 days), `month` (30 days) |
| `resolve_period(period, today) -> DateRange` | function | Single shared definition of each period's dates |
| `AnalyticsReport` | DTO | `period`, `date_range`, `generated_at`, `currency`, `sales`, `payments`, `top_products`, `delta` |
| `SalesMetrics` | DTO | `revenue`, `orders_count`, `refunds_*`; derived `average_check`, `net_revenue` |
| `PaymentStats` | DTO | `successful`, `failed`, `pending`; derived `total`, `success_rate` |
| `TopProduct`, `MetricDelta`, `DateRange` | DTO | Report parts |
| `PaymentEvent`, `PaymentStatus` | DTO / enum | One payment state change to alert about |
| `AnalyticsProvider` | Protocol | `async get_report(period, *, now=None) -> AnalyticsReport` |
| `PaymentMonitor` | Protocol | `async poll_events() -> list[PaymentEvent]` |
| `BackendUnavailableError` | exception | Raise when upstream is down → bot shows a friendly message |

All DTOs are frozen Pydantic models; money is `Decimal`, datetimes are timezone-aware.

### Changing shared interfaces

`app/models/`, `app/services.py` and `app/database/tables.py` are co-owned.
Changes go through a PR reviewed by **both** developers, and
`tests/test_contracts.py` must keep passing (extend it when you extend the contract).
Prefer additive changes (new optional fields) over renames.

## Module ownership

| Path | Owner | Notes |
|------|-------|-------|
| `app/bot/` (handlers, keyboards, formatters, middlewares) | **Medina** | Telegram UI and report formatting |
| `app/scheduler/` | **Medina** | Jobs and triggers |
| `app/config.py`, `app/main.py` | **Medina** | Alexander may add settings to the "Backend" block |
| `app/database/engine.py` | **Medina** | Engine, init, subscriber repository |
| `app/analytics/` | **Alexander** | Aggregation logic (`service.py`), mock data (`mock.py`) |
| `app/integrations/` | **Alexander** | Backend API client |
| `app/payments/` | **Alexander** | Payment monitoring |
| `app/models/`, `app/services.py`, `app/database/tables.py` | **Shared** | Contract — both review |
| Infra (`Dockerfile`, `docker-compose.yml`, `requirements*.txt`) | Medina | Alexander may add dependencies |

Backend developer onboarding: **[docs/BACKEND_GUIDE.md](docs/BACKEND_GUIDE.md)**.

## Configuration

All settings come from environment variables (or `.env`); see
[`.env.example`](.env.example) for the full list with comments. Real
credentials go only in `.env`, which is git-ignored.

## Workflow

- `main` is always runnable: `pytest` green and `python -m app.main --check` passes.
- Work on feature branches (`feature/<area>-<short-name>`), open PRs into `main`.
- Database schema is created with `create_all` for now; switch to Alembic
  once the schema stabilizes (before the first production deploy).
