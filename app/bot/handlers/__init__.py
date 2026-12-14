from aiogram import Router

from app.bot.handlers import common, reports


def build_root_router() -> Router:
    root = Router(name="root")
    root.include_routers(common.router, reports.router)
    return root


__all__ = ["build_root_router"]
