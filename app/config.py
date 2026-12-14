"""Application settings loaded from environment variables / `.env`.

Owner: Medina. Alexander's integration settings live under the "Backend" block.
"""

from __future__ import annotations

from datetime import time
from functools import lru_cache
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


def _split_ids(value: object) -> object:
    if isinstance(value, str):
        return [int(part) for part in value.replace(" ", "").split(",") if part]
    if isinstance(value, int):
        return [value]
    return value


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Telegram ---
    bot_token: SecretStr = Field(..., description="Telegram bot token from @BotFather")
    admin_ids: Annotated[list[int], NoDecode] = Field(default_factory=list)
    report_chat_ids: Annotated[list[int], NoDecode] = Field(default_factory=list)

    # --- Scheduling ---
    timezone: str = "Europe/Moscow"
    daily_report_time: time = time(9, 0)
    payment_poll_interval_seconds: int = Field(default=60, ge=5)

    # --- Database ---
    database_url: str = "sqlite+aiosqlite:///./data/wreport.db"

    # --- Backend (Alexander) ---
    use_mock_data: bool = True
    vbox_api_base_url: str = "https://api.example.com"
    vbox_api_token: SecretStr | None = None
    vbox_api_timeout_seconds: float = 15.0

    # --- Misc ---
    log_level: str = "INFO"
    report_currency: str = "RUB"

    @field_validator("admin_ids", "report_chat_ids", mode="before")
    @classmethod
    def _parse_id_list(cls, value: object) -> object:
        return _split_ids(value)

    @field_validator("timezone")
    @classmethod
    def _validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"Unknown timezone: {value!r}") from exc
        return value

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    def is_admin(self, user_id: int | None) -> bool:
        """Empty ADMIN_IDS means the bot is open to everyone."""
        if not self.admin_ids:
            return True
        return user_id is not None and user_id in self.admin_ids


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
