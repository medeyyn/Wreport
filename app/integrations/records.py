"""Internal demo records. The upstream schema is not yet known."""

from dataclasses import dataclass
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models import PaymentEvent


class Line(BaseModel):
    model_config = ConfigDict(frozen=True)

    product: str
    price: Decimal = Field(ge=0)
    cost: Decimal = Field(ge=0)
    quantity: int = Field(gt=0)
    returned: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _check_returns(self) -> "Line":
        if self.returned > self.quantity:
            raise ValueError("Returned quantity exceeds sold quantity")
        return self


@dataclass(frozen=True)
class Order:
    location: str
    lines: tuple[Line, ...]
    payment: PaymentEvent


class PaymentChange(BaseModel):
    """A feed position identifies a change, not the payment itself."""

    sequence: int = Field(gt=0, strict=True)
    event: PaymentEvent
