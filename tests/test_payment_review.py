from datetime import timedelta

import pytest

from app.models import PaymentEvent, PaymentStatus, ReportPeriod
from app.payments.review import Reason, detect_suspicious
from tests.conftest import FIXED_NOW


def event(seconds, *, status=PaymentStatus.SUCCEEDED, customer="abc", amount=10, currency="KZT"):
    return PaymentEvent(
        payment_id=str(seconds),
        status=status,
        amount=amount,
        currency=currency,
        customer=customer,
        occurred_at=FIXED_NOW + timedelta(seconds=seconds),
    )


def test_sorted_input_replay_and_repeat_window():
    alerts = detect_suspicious([event(120), event(0), event(120), event(241)])
    (alert,) = alerts
    assert alert.reason == Reason.RAPID_REPEAT
    assert alert.payment.payment_id == "120"
    assert alert.related_ids == ("0",)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"currency": "EUR"},
        {"amount": 9},
        {"customer": None},
        {"customer": "def"},
        {"status": PaymentStatus.REFUNDED},
        {"status": PaymentStatus.PENDING},
    ],
)
def test_unrelated_events(kwargs):
    assert not detect_suspicious([event(0), event(1, **kwargs)])


def test_failed_attempts_window_and_success_reset():
    def failed(seconds):
        return event(seconds, status=PaymentStatus.FAILED)

    (alert,) = detect_suspicious([failed(0), failed(300), failed(600)])
    assert alert.reason == Reason.REPEATED_FAILURES
    assert alert.related_ids == ("0", "300")
    assert not detect_suspicious([failed(0), failed(300), failed(601)])
    assert not detect_suspicious([failed(0), failed(1), event(2), failed(3)])


def test_zero_capture_without_customer():
    (alert,) = detect_suspicious([event(0, customer=None, amount=0)])
    assert alert.reason == Reason.ZERO_AMOUNT


async def test_demo_signals_preserve_payment_status(analytics):
    details = await analytics.get_details(ReportPeriod.TODAY, now=FIXED_NOW)
    assert {review.reason for review in details.reviews} >= {
        Reason.RAPID_REPEAT,
        Reason.REPEATED_FAILURES,
    }
    assert details.report.payments.successful == details.report.sales.orders_count
