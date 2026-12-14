"""Render shared DTOs into Telegram HTML messages. Owner: Medina.

Pure functions only (no I/O) so they're trivially unit-testable.
"""

from __future__ import annotations

from decimal import Decimal
from html import escape

from app.models import AnalyticsReport, PaymentEvent, PaymentStatus, ReportPeriod

PERIOD_TITLES: dict[ReportPeriod, str] = {
    ReportPeriod.TODAY: "Today",
    ReportPeriod.YESTERDAY: "Yesterday",
    ReportPeriod.WEEK: "Last 7 days",
    ReportPeriod.MONTH: "Last 30 days",
}

CURRENCY_SYMBOLS = {"RUB": "₽", "USD": "$", "EUR": "€"}


def format_money(amount: Decimal, currency: str) -> str:
    """1234567.5 -> '1 234 567.50 ₽' (thin-space grouping, 2 decimals if needed)."""
    quantized = amount.quantize(Decimal("0.01"))
    text = f"{quantized:,.2f}".replace(",", " ")
    if text.endswith(".00"):
        text = text[:-3]
    symbol = CURRENCY_SYMBOLS.get(currency, currency)
    return f"{text} {symbol}"


def format_delta(pct: float | None) -> str:
    if pct is None:
        return ""
    arrow = "▲" if pct > 0 else "▼" if pct < 0 else "•"
    return f" <i>{arrow} {pct:+.1f}%</i>"


def format_report(report: AnalyticsReport) -> str:
    cur = report.currency
    s, p = report.sales, report.payments
    dr = report.date_range
    dates = (
        dr.start.strftime("%d.%m.%Y")
        if dr.start == dr.end
        else f"{dr.start:%d.%m} – {dr.end:%d.%m.%Y}"
    )
    delta = report.delta

    lines = [
        f"📊 <b>Report: {PERIOD_TITLES[report.period]}</b>",
        f"<i>{dates}</i>",
        "",
        "<b>💰 Sales</b>",
        f"Revenue: <b>{format_money(s.revenue, cur)}</b>"
        + format_delta(delta.revenue_pct if delta else None),
        f"Orders: <b>{s.orders_count}</b>" + format_delta(delta.orders_pct if delta else None),
        f"Average check: {format_money(s.average_check, cur)}",
    ]
    if s.refunds_count:
        lines.append(f"Refunds: {s.refunds_count} ({format_money(s.refunds_amount, cur)})")
        lines.append(f"Net revenue: {format_money(s.net_revenue, cur)}")

    lines += [
        "",
        "<b>💳 Payments</b>",
        f"✅ Successful: {p.successful}",
        f"❌ Failed: {p.failed}",
        f"⏳ Pending: {p.pending}",
        f"Success rate: {p.success_rate:.0%}",
    ]

    if report.top_products:
        lines += ["", "<b>🏆 Top products</b>"]
        for i, prod in enumerate(report.top_products, start=1):
            lines.append(
                f"{i}. {escape(prod.name)} — {prod.quantity} pcs, {format_money(prod.revenue, cur)}"
            )

    lines += ["", f"<i>Updated {report.generated_at:%d.%m.%Y %H:%M}</i>"]
    return "\n".join(lines)


_STATUS_HEADERS = {
    PaymentStatus.SUCCEEDED: "✅ <b>New payment</b>",
    PaymentStatus.FAILED: "❌ <b>Payment failed</b>",
    PaymentStatus.PENDING: "⏳ <b>Payment pending</b>",
    PaymentStatus.REFUNDED: "↩️ <b>Refund</b>",
}


def format_payment_event(event: PaymentEvent) -> str:
    lines = [
        _STATUS_HEADERS[event.status],
        f"Amount: <b>{format_money(event.amount, event.currency)}</b>",
    ]
    if event.description:
        lines.append(f"Product: {escape(event.description)}")
    if event.customer:
        lines.append(f"Customer: {escape(event.customer)}")
    if event.failure_reason:
        lines.append(f"Reason: {escape(event.failure_reason)}")
    lines.append(f"<i>{event.occurred_at:%d.%m.%Y %H:%M} · ID {escape(event.payment_id)}</i>")
    return "\n".join(lines)


BACKEND_UNAVAILABLE_TEXT = "⚠️ Data is temporarily unavailable. Please try again in a few minutes."
