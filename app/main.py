"""Entry point: `python -m app.main` (add `--check` to validate config without polling)."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from aiogram.exceptions import TelegramUnauthorizedError
from pydantic import ValidationError

from app.bot.setup import BOT_COMMANDS, create_bot, create_dispatcher
from app.config import Settings, get_settings
from app.database import Database
from app.scheduler.setup import create_scheduler
from app.services import build_services

logger = logging.getLogger("wreport")


async def run(settings: Settings, *, check_only: bool = False) -> None:
    db = Database(settings.database_url)
    await db.init()
    services = build_services(settings)
    bot = create_bot(settings)
    dp = create_dispatcher(settings, db, services)
    scheduler = create_scheduler(bot, db, settings, services)
    logger.info(
        "Initialized (mock_data=%s, db=%s, jobs=%s)",
        settings.use_mock_data,
        db.engine.url.render_as_string(hide_password=True),
        [job.id for job in scheduler.get_jobs()],
    )

    try:
        if check_only:
            logger.info("--check passed: configuration, database and wiring are OK")
            return
        await bot.set_my_commands(BOT_COMMANDS)
        scheduler.start()
        logger.info("Starting polling")
        await dp.start_polling(bot)
    finally:
        if scheduler.running:
            scheduler.shutdown(wait=False)
        await services.aclose()
        await bot.session.close()
        await db.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(prog="wreport")
    parser.add_argument("--check", action="store_true", help="validate setup and exit")
    args = parser.parse_args()

    try:
        settings = get_settings()
    except ValidationError as exc:
        print(f"Configuration error — check your .env (see .env.example):\n{exc}", file=sys.stderr)
        sys.exit(2)

    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    )
    try:
        asyncio.run(run(settings, check_only=args.check))
    except TelegramUnauthorizedError:
        logger.error("Telegram rejected BOT_TOKEN — get a valid token from @BotFather")
        sys.exit(3)
    except KeyboardInterrupt:
        logger.info("Stopped")


if __name__ == "__main__":
    main()
