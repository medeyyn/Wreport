"""Shared DTOs for payment monitoring (producer: Alexander, consumer: Medina)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class PaymentStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    PENDING = "pending"
    REFUNDED = "refunded"


class PaymentEvent(BaseModel):
    """A single payment state change the bot should notify about."""

    model_config = ConfigDict(frozen=True)

    payment_id: str
    status: PaymentStatus
    amount: Decimal = Field(ge=0)
    currency: str = "RUB"
    occurred_at: datetime
    customer: str | None = None
    description: str | None = None
    failure_reason: str | None = None
