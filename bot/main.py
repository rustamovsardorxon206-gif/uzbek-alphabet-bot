import asyncio
import logging
import time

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

    cleanup_task = asyncio.create_task(ad_cleanup_worker(bot))
    try:
        await dp.start_polling(bot)
    finally:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
