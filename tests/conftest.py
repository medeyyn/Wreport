from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app.analytics.mock import MockAnalyticsProvider
from app.config import Settings
from app.database import Database

TZ = ZoneInfo("Europe/Moscow")
FIXED_NOW = datetime(2026, 12, 14, 12, 0, tzinfo=TZ)


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,  # never read a developer's real .env in tests
        bot_token="123456:TEST-token",
        database_url="sqlite+aiosqlite:///:memory:",
        timezone="Europe/Moscow",
    )


@pytest.fixture
async def db():
    database = Database("sqlite+aiosqlite:///:memory:")
    await database.init()
    yield database
    await database.dispose()


@pytest.fixture
def analytics() -> MockAnalyticsProvider:
    return MockAnalyticsProvider(tz=TZ)
