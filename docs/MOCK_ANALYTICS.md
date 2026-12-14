# Offline analytics demo

From the repo root, install the existing requirements, then run

```sh
python -m app.analytics.demo > data/demo.json
python -m pytest -q
```

The export always uses synthetic data. It ignores .env and never starts the bot,
connects to VBOX or opens a database. The default snapshot is the end of
14 December 2026 in Asia/Almaty. Override with `--date YYYY-MM-DD`,
`--timezone Europe/Moscow` or `--currency RUB`. Currency labels the sample
prices without conversion. The bot still uses its own configured settings.

The four keys are `today`, `yesterday`, `week` and `month`. Money is serialized
as decimal strings. For example, inspect `week.current.locations`,
`week.inventory.rows` and `week.reviews`. The default date includes a repeat
charge, a burst of declines, expired stock and a sellable stockout.

## Demo assumptions

- Each attempt has one payment and one basket. Only successful baskets count.
  A returned unit reverses its original price and cost on the sale date.
  Refund count is the number of affected orders. Gross profit equals revenue
  less refunds and the cost of units kept. Rankings use gross revenue, then name.
- The previous period is the immediately preceding equal number of calendar
  days. The bot cuts off the current day at local `now` and compares against
  full prior days. A zero baseline gives no percentage. Profit changes use the
  absolute baseline, so a smaller loss is an improvement.
- Independent stock snapshots are keyed by the final report date. They are
  illustrative counts, not a simulated warehouse ledger. Demand is the net
  units sold at that location over the preceding seven complete days.
  Forecast three days including the snapshot date, rounding cumulative
  demand up to whole units. Consume earliest expiry first. The printed expiry
  date is the last sellable day. Alerts include expired lots and those expiring
  in this three-day window. An explicit zero represents a stockout.
- Review candidates include zero-value captures, the same customer's repeated
  successful charge of the same amount and currency within two minutes, or
  three failures in ten minutes. A success resets the failure window.
  Detection runs within each report, assumes distinct attempt IDs and never
  blocks payments or deducts flagged charges. The scheduler's existing scripted
  notification examples remain independent.

## Boundary with the Telegram layer

`MockAnalyticsProvider.get_report` returns the unchanged shared
`AnalyticsReport`. Use `await provider.get_details(period, now=...)` on the
mock provider for the full backend result. Normal bot messages automatically
get the computed sales, payment stats, product rankings and deltas.

For review with Medina before changing shared files, agree on optional fields
for cost, profit, location rows, inventory and review signals, or a separate
details protocol. Agree on which fields to format, how to paginate, and whether
review signals need alerts. No shared contract or Telegram changes are included.
The production client, provider and payment monitor remain unconnected.
Validate the formulas and thresholds against the Vbox Pro reference when available.

## Offline client and monitor checks

Keep `USE_MOCK_DATA=true`. Run the client, report reconciliation and restart
scenarios without Telegram credentials or a running server.

```sh
python -m pytest -q tests/test_vbox_client.py tests/test_analytics_service.py tests/test_payment_monitor.py
```

The only feed paths are injected by tests using `httpx.MockTransport`.
`VboxClient.from_settings` has no agreed routes and fails before any HTTP
request. The tests exercise a provisional, internal data format.

- The order feed returns a complete list for an inclusive local date range.
  Each basket has lines, a location and one payment snapshot with an aware
  timestamp. Refunds are represented by returned quantities. The provider
  reads both periods together, filters by local time and rejects mixed currencies.
- Payment changes have a positive, increasing sequence independent of payment
  ID. The source must deliver a complete batch after the cursor. The first
  poll starts at zero. Replayed changes keep their sequence, and new statuses
  receive new sequences. Tests cover overlapping polls and SQLite restarts.
- Import `app.payments.monitor` before `Database.init()` to register its table
  on the existing Base. Pass `sessions=db.session` to `VboxPaymentMonitor` and
  use a distinct feed key per source. The cursor advances before events are
  returned. A crash during Telegram delivery can still lose an alert.

Before enabling a live adapter, confirm the source, authentication, response
examples, order identity, partial refunds, pagination, change ordering and
initial backfill policy. Coordinate session injection in `app/services.py` and
startup with Medina. The offline exporter and the running mock bot need none
of these changes.
