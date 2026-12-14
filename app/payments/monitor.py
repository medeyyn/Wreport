"""Poll an ordered change feed, persisting only its position in the demo SQLite DB."""

from __future__ import annotations

from sqlalchemy import BigInteger, String, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.integrations.vbox_client import VboxClient
from app.models import BackendUnavailableError, PaymentEvent


class PaymentCursor(Base):
    __tablename__ = "payment_cursors"

    feed: Mapped[str] = mapped_column(String(128), primary_key=True)
    position: Mapped[int] = mapped_column(BigInteger)


class VboxPaymentMonitor:
    def __init__(
        self,
        client: VboxClient,
        *,
        sessions: async_sessionmaker[AsyncSession] | None = None,
        feed: str = "demo",
    ) -> None:
        self._client = client
        self._sessions = sessions
        self._feed = feed

    async def poll_events(self) -> list[PaymentEvent]:
        if self._sessions is None:
            raise BackendUnavailableError("Payment cursor store has not been configured")
        try:
            async with self._sessions() as session:
                position = (
                    await session.scalar(
                        select(PaymentCursor.position).where(PaymentCursor.feed == self._feed)
                    )
                    or 0
                )

            # No database transaction stays open while waiting on the source.
            changes = await self._client.list_payments(after=position)
            if not changes:
                return []

            # Only the poller still holding the observed position can claim the batch.
            end = changes[-1].sequence
            advance = insert(PaymentCursor).values(feed=self._feed, position=end)
            advance = advance.on_conflict_do_update(
                index_elements=[PaymentCursor.feed],
                set_={"position": end},
                where=PaymentCursor.position == position,
            ).returning(PaymentCursor.position)
            async with self._sessions.begin() as session:
                if await session.scalar(advance) is None:
                    return []
            return [change.event for change in changes]
        except SQLAlchemyError as exc:
            raise BackendUnavailableError("Cannot persist payment cursor") from exc
