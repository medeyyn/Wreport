"""Async engine/session management and schema initialization."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database.tables import Base, Subscriber


class Database:
    def __init__(self, url: str) -> None:
        self._ensure_sqlite_dir(url)
        self.engine = create_async_engine(url)
        self.session: async_sessionmaker[AsyncSession] = async_sessionmaker(
            self.engine, expire_on_commit=False
        )

    @staticmethod
    def _ensure_sqlite_dir(url: str) -> None:
        parsed = make_url(url)
        if parsed.get_backend_name() == "sqlite" and parsed.database not in (None, "", ":memory:"):
            Path(parsed.database).parent.mkdir(parents=True, exist_ok=True)

    async def init(self) -> None:
        """Create tables if missing. Replace with Alembic once the schema stabilizes."""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def dispose(self) -> None:
        await self.engine.dispose()

    # --- Subscriber repository (Medina) ---

    async def upsert_subscriber(self, chat_id: int, username: str | None) -> Subscriber:
        async with self.session() as s, s.begin():
            sub = await s.get(Subscriber, chat_id)
            if sub is None:
                sub = Subscriber(chat_id=chat_id, username=username)
                s.add(sub)
            else:
                sub.username = username
                sub.daily_report = True
                sub.payment_alerts = True
            return sub

    async def unsubscribe(self, chat_id: int) -> bool:
        async with self.session() as s, s.begin():
            sub = await s.get(Subscriber, chat_id)
            if sub is None:
                return False
            sub.daily_report = False
            sub.payment_alerts = False
            return True

    async def daily_report_chat_ids(self) -> list[int]:
        async with self.session() as s:
            rows = await s.scalars(select(Subscriber.chat_id).where(Subscriber.daily_report))
            return list(rows)

    async def payment_alert_chat_ids(self) -> list[int]:
        async with self.session() as s:
            rows = await s.scalars(select(Subscriber.chat_id).where(Subscriber.payment_alerts))
            return list(rows)
