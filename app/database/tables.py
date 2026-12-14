"""ORM tables. Shared: Medina owns `Subscriber`; Alexander adds backend tables
(e.g. payment cursors, cached aggregates) here or in a sibling module that
imports `Base`.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Subscriber(Base):
    """A Telegram chat that receives scheduled reports and payment alerts."""

    __tablename__ = "subscribers"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[str | None] = mapped_column(String(64))
    daily_report: Mapped[bool] = mapped_column(Boolean, default=True)
    payment_alerts: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
