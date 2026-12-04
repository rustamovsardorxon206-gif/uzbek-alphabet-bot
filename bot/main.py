import asyncio
import logging
import os
import time
from aiohttp import web

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

from bot.config import BOT_TOKEN
from bot.handlers.admin import router as admin_router
from bot.handlers.convert import router as convert_router
from bot.handlers.start import router as start_router
from bot.middlewares import AccessGateMiddleware
from bot.storage import delete_ad_message_record, get_due_ad_messages, init_db

logger = logging.getLogger(__name__)


async def ad_cleanup_worker(bot: Bot) -> None:
    while True:
        try:
            due = get_due_ad_messages(int(time.time()))
            for rec_id, chat_id, message_id in due:
                try:
                    await bot.delete_message(chat_id=chat_id, message_id=message_id)
                except (TelegramBadRequest, TelegramForbiddenError):
                    pass
                except Exception as exc:
                    logger.warning("Reklamani o'chirishda xato: %s", exc)
                delete_ad_message_record(rec_id)
                await asyncio.sleep(0.05)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.error("ad_cleanup_worker xatosi: %s", exc)
        await asyncio.sleep(15)



async def _health_handler(_request: web.Request) -> web.Response:
    return web.Response(text="OK")


async def start_health_server() -> web.AppRunner | None:
    port_str = os.getenv("PORT", "").strip()
    if not port_str.isdigit():
        return None
    app = web.Application()
    app.router.add_get("/", _health_handler)
    app.router.add_get("/health", _health_handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", int(port_str))
    await site.start()
    logger.info("Health server listening on port %s", port_str)
    return runner


async def main():
    logging.basicConfig(level=logging.INFO)
    init_db()
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.message.outer_middleware(AccessGateMiddleware())
    dp.callback_query.outer_middleware(AccessGateMiddleware())

    dp.include_router(admin_router)
    dp.include_router(start_router)
    dp.include_router(convert_router)

    runner = await start_health_server()
    cleanup_task = asyncio.create_task(ad_cleanup_worker(bot))
    try:
        await dp.start_polling(bot)
    finally:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        if runner is not None:
            await runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
