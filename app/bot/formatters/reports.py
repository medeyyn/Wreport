"""Render shared DTOs into Telegram HTML messages. Owner: Medina.

Pure functions only (no I/O) so they're trivially unit-testable.
"""

from __future__ import annotations

from decimal import Decimal
from html import escape

from app.models import AnalyticsReport, PaymentEvent, PaymentStatus, ReportPeriod

PERIOD_TITLES: dict[ReportPeriod, str] = {
    ReportPeriod.TODAY: "Сегодня",
    ReportPeriod.YESTERDAY: "Вчера",
    ReportPeriod.WEEK: "7 дней",
    ReportPeriod.MONTH: "30 дней",
}

CURRENCY_SYMBOLS = {"KZT": "₸", "RUB": "₽", "USD": "$", "EUR": "€"}


def format_money(amount: Decimal, currency: str) -> str:
    """1234567.5 -> '1 234 567.50 ₽' (narrow-space grouping, comma decimals, Russian style)."""
    quantized = amount.quantize(Decimal("0.01"))
    text = f"{quantized:,.2f}".replace(",", " ")
    text = text.replace(".", ",")
    if text.endswith(",00"):
        text = text[:-3]
    symbol = CURRENCY_SYMBOLS.get(currency, currency)
    return f"{text} {symbol}"


def format_delta(pct: float | None) -> str:
    if pct is None:
        return ""
    arrow = "▲" if pct > 0 else "▼" if pct < 0 else "•"
    value = f"{pct:+.1f}".replace(".", ",")
    return f" <i>{arrow} {value}%</i>"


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
        f"📊 <b>Отчёт: {PERIOD_TITLES[report.period]}</b>",
        f"<i>{dates}</i>",
        "",
        "<b>💰 Продажи</b>",
        f"Выручка: <b>{format_money(s.revenue, cur)}</b>"
        + format_delta(delta.revenue_pct if delta else None),
        f"Заказы: <b>{s.orders_count}</b>" + format_delta(delta.orders_pct if delta else None),
        f"Средний чек: {format_money(s.average_check, cur)}",
    ]
    if s.refunds_count:
        lines.append(f"Возвраты: {s.refunds_count} ({format_money(s.refunds_amount, cur)})")
        lines.append(f"Чистая выручка: {format_money(s.net_revenue, cur)}")

    lines += [
        "",
        "<b>💳 Платежи</b>",
        f"✅ Успешные: {p.successful}",
        f"❌ Неуспешные: {p.failed}",
        f"⏳ В обработке: {p.pending}",
        f"Доля успешных: {p.success_rate:.0%}",
    ]

    if report.top_products:
        lines += ["", "<b>🏆 Топ товаров</b>"]
        for i, prod in enumerate(report.top_products, start=1):
            lines.append(
                f"{i}. {escape(prod.name)} — {prod.quantity} шт., {format_money(prod.revenue, cur)}"
            )

    lines += ["", f"<i>Обновлено {report.generated_at:%d.%m.%Y %H:%M}</i>"]
    return "\n".join(lines)


_STATUS_HEADERS = {
    PaymentStatus.SUCCEEDED: "✅ <b>Новый платёж</b>",
    PaymentStatus.FAILED: "❌ <b>Платёж не прошёл</b>",
    PaymentStatus.PENDING: "⏳ <b>Платёж в обработке</b>",
    PaymentStatus.REFUNDED: "↩️ <b>Возврат</b>",
}


def format_payment_event(event: PaymentEvent) -> str:
    lines = [
        _STATUS_HEADERS[event.status],
        f"Сумма: <b>{format_money(event.amount, event.currency)}</b>",
    ]
    if event.description:
        lines.append(f"Товар: {escape(event.description)}")
    if event.customer:
        lines.append(f"Клиент: {escape(event.customer)}")
    if event.failure_reason:
        lines.append(f"Причина: {escape(event.failure_reason)}")
    lines.append(f"<i>{event.occurred_at:%d.%m.%Y %H:%M} · ID {escape(event.payment_id)}</i>")
    return "\n".join(lines)


BACKEND_UNAVAILABLE_TEXT = "⚠️ Данные временно недоступны. Попробуйте через несколько минут."
