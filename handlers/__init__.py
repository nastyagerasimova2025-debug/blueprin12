from aiogram import Router

from . import admin, analyze, niche, start, subscription


def build_main_router() -> Router:
    router = Router(name="main")
    router.include_router(start.router)
    router.include_router(analyze.router)
    router.include_router(niche.router)
    router.include_router(subscription.router)
    router.include_router(admin.router)
    return router


__all__ = ["build_main_router"]
