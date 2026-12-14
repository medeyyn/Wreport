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
