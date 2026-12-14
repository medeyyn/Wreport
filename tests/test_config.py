from datetime import time

import pytest
from pydantic import ValidationError

from app.config import Settings


def test_parses_id_lists_and_time(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "1:x")
    monkeypatch.setenv("ADMIN_IDS", "1, 2,3")
    monkeypatch.setenv("REPORT_CHAT_IDS", "-100500")
    monkeypatch.setenv("DAILY_REPORT_TIME", "08:30")
    s = Settings(_env_file=None)
    assert s.admin_ids == [1, 2, 3]
    assert s.report_chat_ids == [-100500]
    assert s.daily_report_time == time(8, 30)


def test_empty_admin_ids_allows_everyone(settings):
    assert settings.admin_ids == []
    assert settings.is_admin(42)


def test_admin_restriction(settings):
    restricted = settings.model_copy(update={"admin_ids": [1]})
    assert restricted.is_admin(1)
    assert not restricted.is_admin(2)
    assert not restricted.is_admin(None)


def test_missing_token_fails(monkeypatch):
    monkeypatch.delenv("BOT_TOKEN", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_invalid_timezone_fails():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, bot_token="1:x", timezone="Mars/Olympus")
