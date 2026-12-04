import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    TelegramObject,
)
from bot.config import ADMIN_IDS, REQUIRED_CHANNEL, REQUIRED_CHANNEL_URL
from bot.storage import has_phone, upsert_user

logger = logging.getLogger(__name__)
VALID_SUB_STATUSES = {"member", "administrator", "creator"}


def _sub_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📢 Kanalga obuna bo'lish", url=REQUIRED_CHANNEL_URL)],
            [InlineKeyboardButton(text="✅ Obunani tekshirish", callback_data="check_sub")],
        ]
    )


def _phone_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Telefon raqamni yuborish", request_contact=True)]
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


async def _is_subscribed(bot: Bot, user_id: int) -> bool:
    if not REQUIRED_CHANNEL:
        return True
    try:
        member = await bot.get_chat_member(REQUIRED_CHANNEL, user_id)
        if member.status in VALID_SUB_STATUSES:
            return True
        if member.status == "restricted" and getattr(member, "is_member", False):
            return True
        return False
    except TelegramAPIError as exc:
        logger.error(
            "Kanal obunasini tekshirib bo'lmadi (%s): %s. Bot kanalga ADMIN qilinganini tekshiring.",
            REQUIRED_CHANNEL,
            exc,
        )
        return False


class AccessGateMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        bot: Bot | None = data.get("bot")
        is_msg = isinstance(event, Message)
        is_cb = isinstance(event, CallbackQuery)

        user = event.from_user if (is_msg or is_cb) else None
        if not user or user.is_bot:
            return await handler(event, data)

        incoming_phone = None
        if is_msg and event.contact and event.contact.user_id == user.id:
            incoming_phone = event.contact.phone_number

        upsert_user(
            user_id=user.id,
            username=user.username,
            full_name=user.full_name,
            phone=incoming_phone,
            inc_messages=is_msg,
        )

        if user.id in ADMIN_IDS:
            return await handler(event, data)

        # 1. Majburiy kanal obunasi
        if bot and REQUIRED_CHANNEL:
            if is_cb and event.data == "check_sub":
                if await _is_subscribed(bot, user.id):
                    await event.answer("Obuna tasdiqlandi!")
                    if event.message:
                        if not has_phone(user.id):
                            await event.message.answer(
                                "✅ Obuna tasdiqlandi! Endi davom etish uchun telefon raqamingizni yuboring:",
                                reply_markup=_phone_keyboard(),
                            )
                        else:
                            await event.message.answer(
                                "✅ Obuna tasdiqlandi! Botdan foydalanish uchun /start bosing."
                            )
                else:
                    await event.answer(
                        "Siz hali kanalga obuna bo'lmadingiz!", show_alert=True
                    )
                return

            if not await _is_subscribed(bot, user.id):
                text = (
                    "Botdan foydalanish uchun avval kanalimizga obuna bo'ling "
                    "va «✅ Obunani tekshirish» tugmasini bosing:"
                )
                if is_msg:
                    await event.answer(text, reply_markup=_sub_keyboard())
                elif is_cb:
                    await event.answer("Avval kanalga obuna bo'ling!", show_alert=True)
                    if event.message:
                        await event.message.answer(text, reply_markup=_sub_keyboard())
                return

        # 2. Majburiy telefon raqam
        if is_msg and event.contact:
            if event.contact.user_id != user.id:
                await event.answer(
                    "Faqat o'zingizning telefon raqamingizni pastdagi tugma orqali yuboring.",
                    reply_markup=_phone_keyboard(),
                )
                return
            await event.answer(
                "✅ Raqamingiz saqlandi! Endi botdan foydalanishingiz mumkin (/start).",
                reply_markup=ReplyKeyboardRemove(),
            )
            return

        if not has_phone(user.id):
            prompt = (
                "Botdan foydalanishdan oldin pastdagi tugma orqali "
                "telefon raqamingizni yuboring:"
            )
            if is_msg:
                await event.answer(prompt, reply_markup=_phone_keyboard())
            elif is_cb:
                await event.answer("Avval telefon raqamingizni yuboring!", show_alert=True)
                if event.message:
                    await event.message.answer(prompt, reply_markup=_phone_keyboard())
            return

        return await handler(event, data)
