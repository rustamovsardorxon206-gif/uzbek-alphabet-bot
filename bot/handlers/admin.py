import asyncio
import io
import time
from datetime import datetime, timezone

from aiogram import Bot, F, Router
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.filters import BaseFilter, Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)
from openpyxl import Workbook

from bot.config import ADMIN_IDS
from bot.handlers.convert import user_modes
from bot.storage import (
    add_ad_message,
    clear_all_phones,
    count_phones,
    count_users,
    get_all_user_ids,
    get_all_users,
    upsert_user,
)

router = Router()

MAX_TTL_MINUTES = 2880  # Telegram shaxsiy chatda xabarni 48 soatgacha o'chirishga ruxsat beradi


class AdminFilter(BaseFilter):
    async def __call__(self, event: Message | CallbackQuery) -> bool:
        return bool(event.from_user and event.from_user.id in ADMIN_IDS)


class AdState(StatesGroup):
    waiting_post = State()
    waiting_ttl = State()
    waiting_custom_minutes = State()
    confirming = State()


def _safe_excel_text(value: str | None) -> str:
    if not value:
        return ""
    if value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{value}"
    return value


def _admin_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📢 Reklama joylash", callback_data="admin:ad")],
            [
                InlineKeyboardButton(text="📊 Statistika", callback_data="admin:stats"),
                InlineKeyboardButton(text="👥 Foydalanuvchilar", callback_data="admin:users"),
            ],
            [InlineKeyboardButton(text="📥 Excel yuklash (7770)", callback_data="admin:export")],
            [InlineKeyboardButton(text="🗑 Raqamlarni o'chirish (7007)", callback_data="admin:clear_phones")],
        ]
    )


def _ttl_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="♾ Cheksiz (o'chmasin)", callback_data="ad_ttl:0")],
            [
                InlineKeyboardButton(text="1 soat", callback_data="ad_ttl:3600"),
                InlineKeyboardButton(text="6 soat", callback_data="ad_ttl:21600"),
            ],
            [
                InlineKeyboardButton(text="12 soat", callback_data="ad_ttl:43200"),
                InlineKeyboardButton(text="24 soat", callback_data="ad_ttl:86400"),
            ],
            [
                InlineKeyboardButton(text="48 soat", callback_data="ad_ttl:172800"),
                InlineKeyboardButton(text="⏱ Boshqa (daqiqa)", callback_data="ad_ttl:custom"),
            ],
            [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="ad_ttl:cancel")],
        ]
    )


def _format_ttl(seconds: int) -> str:
    if seconds <= 0:
        return "Cheksiz (o'chirilmaydi)"
    mins = seconds // 60
    if mins < 60:
        return f"{mins} daqiqa"
    hours, rem = divmod(mins, 60)
    return f"{hours} soat {rem} daqiqa" if rem else f"{hours} soat"


def _chunk_lines(lines: list[str], limit: int = 3800) -> list[str]:
    chunks: list[str] = []
    buf: list[str] = []
    size = 0
    for line in lines:
        if buf and size + len(line) + 1 > limit:
            chunks.append("\n".join(buf))
            buf = [line]
            size = len(line)
        else:
            buf.append(line)
            size += len(line) + 1
    if buf:
        chunks.append("\n".join(buf))
    return chunks


def _build_users_lines() -> list[str]:
    users = get_all_users()
    lines = [f"👥 Jami foydalanuvchilar: {len(users)}", ""]
    if not users:
        lines.append("Hozircha foydalanuvchilar yo'q.")
        return lines
    for idx, (uid, username, full_name, phone, _first, last_seen, msg_cnt) in enumerate(users, 1):
        uname = f"@{username}" if username else "yo'q"
        name = full_name or "Noma'lum"
        tel = phone or "kiritilmagan"
        lines.append(
            f"{idx}. {name} | ID: {uid} | {uname} | Tel: {tel} | Xabar: {msg_cnt} | {last_seen} UTC"
        )
    return lines


def _build_stats_text() -> str:
    total_db = count_users()
    total_phones = count_phones()
    by_mode: dict[str, int] = {}
    for m in user_modes.values():
        by_mode[m] = by_mode.get(m, 0) + 1
    lines = [
        "📊 Bot statistikasi:",
        f"- Jami foydalanuvchilar: {total_db}",
        f"- Raqam yuborganlar: {total_phones}",
        f"- Raqamsizlar: {total_db - total_phones}",
        f"- Hozirgi sessiyada rejim tanlaganlar: {len(user_modes)}",
    ]
    for k, v in by_mode.items():
        lines.append(f"  • {k}: {v}")
    return "\n".join(lines)


def _build_excel_bytes() -> bytes:
    wb = Workbook()

    ws_users = wb.active
    ws_users.title = "Foydalanuvchilar"
    ws_users.append(
        [
            "#",
            "User ID",
            "Username",
            "Ism-familiya",
            "Telefon raqam",
            "Birinchi kirish (UTC)",
            "Oxirgi faollik (UTC)",
            "Xabarlar soni",
            "Hozirgi rejim",
        ]
    )

    users = get_all_users()
    total_messages = 0
    for idx, (uid, username, full_name, phone, first_seen, last_seen, msg_cnt) in enumerate(users, 1):
        total_messages += int(msg_cnt or 0)
        ws_users.append(
            [
                idx,
                uid,
                _safe_excel_text(f"@{username}" if username else ""),
                _safe_excel_text(full_name or ""),
                phone or "",
                first_seen,
                last_seen,
                msg_cnt,
                user_modes.get(uid, ""),
            ]
        )
        phone_cell = ws_users.cell(row=idx + 1, column=5)
        phone_cell.number_format = "@"

    ws_stats = wb.create_sheet(title="Statistika")
    ws_stats.append(["Ko'rsatkich", "Qiymat"])
    total_db = len(users)
    total_phones = sum(1 for u in users if u[3])
    ws_stats.append(["Jami foydalanuvchilar", total_db])
    ws_stats.append(["Telefon raqam ulashganlar", total_phones])
    ws_stats.append(["Telefon raqamsizlar", total_db - total_phones])
    ws_stats.append(["Jami xabarlar soni", total_messages])
    ws_stats.append(["Sessiyada faol rejimlar", len(user_modes)])
    ws_stats.append(
        ["Eksport vaqti (UTC)", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")]
    )

    by_mode: dict[str, int] = {}
    for m in user_modes.values():
        by_mode[m] = by_mode.get(m, 0) + 1
    for mode_name, cnt in by_mode.items():
        ws_stats.append([f"Rejim: {mode_name}", cnt])

    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()


async def _ask_clear_phones(target: Message) -> None:
    cnt = count_phones()
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Ha, o'chirish", callback_data="confirm_clear_phones:yes"
                ),
                InlineKeyboardButton(
                    text="❌ Bekor qilish", callback_data="confirm_clear_phones:no"
                ),
            ]
        ]
    )
    await target.answer(
        f"⚠️ Tasdiqlash (7007):\nBazadagi barcha telefon raqamlar ({cnt} ta) butunlay o'chirilsinmi?",
        reply_markup=kb,
    )


async def _send_excel_export(target: Message) -> None:
    data = _build_excel_bytes()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
    doc = BufferedInputFile(data, filename=f"uzbek_alphabet_bot_{stamp}.xlsx")
    await target.answer_document(
        doc,
        caption="📥 Botdagi barcha foydalanuvchilar va statistika (Excel).",
    )


# --- Admin asosiy buyruqlari ---


@router.message(Command("admin"), AdminFilter())
async def cmd_admin(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        f"🔐 Admin panel\n"
        f"Foydalanuvchilar: {count_users()} | Raqamlar: {count_phones()}\n\n"
        "Tezkor kodlar:\n"
        "• 7770 — barcha ma'lumotlarni Excel faylida yuklash\n"
        "• 7007 — telefon raqamlarni tozalash (tasdiqlash bilan)\n"
        "• /ad — reklama yuborish\n"
        "• /cancel — amalni bekor qilish",
        reply_markup=_admin_menu_kb(),
    )


@router.message(Command("cancel"), AdminFilter())
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Amal bekor qilindi.", reply_markup=_admin_menu_kb())


@router.message(Command("users"), AdminFilter())
async def cmd_users(message: Message):
    for chunk in _chunk_lines(_build_users_lines()):
        await message.answer(chunk)


@router.message(Command("stats"), AdminFilter())
async def cmd_stats(message: Message):
    await message.answer(_build_stats_text())


@router.message(StateFilter(None), F.text.func(lambda t: t.strip() == "7007"), AdminFilter())
async def code_clear_phones(message: Message):
    await _ask_clear_phones(message)


@router.message(StateFilter(None), F.text.func(lambda t: t.strip() == "7770"), AdminFilter())
async def code_export_excel(message: Message):
    await _send_excel_export(message)


# --- Admin inline tugmalari ---


@router.callback_query(F.data == "admin:stats", AdminFilter())
async def cb_stats(callback: CallbackQuery):
    await callback.answer()
    if callback.message:
        await callback.message.answer(_build_stats_text())


@router.callback_query(F.data == "admin:users", AdminFilter())
async def cb_users(callback: CallbackQuery):
    await callback.answer()
    if callback.message:
        for chunk in _chunk_lines(_build_users_lines()):
            await callback.message.answer(chunk)


@router.callback_query(F.data == "admin:export", AdminFilter())
async def cb_export(callback: CallbackQuery):
    await callback.answer("Excel tayyorlanmoqda...")
    if callback.message:
        await _send_excel_export(callback.message)


@router.callback_query(F.data == "admin:clear_phones", AdminFilter())
async def cb_clear_phones(callback: CallbackQuery):
    await callback.answer()
    if callback.message:
        await _ask_clear_phones(callback.message)


@router.callback_query(F.data.startswith("confirm_clear_phones:"), AdminFilter())
async def cb_confirm_clear_phones(callback: CallbackQuery):
    choice = callback.data.split(":", 1)[1]
    if choice == "yes":
        cleared = clear_all_phones()
        await callback.answer("O'chirildi!")
        if callback.message:
            await callback.message.edit_text(
                f"✅ {cleared} ta foydalanuvchining telefon raqami o'chirildi."
            )
    else:
        await callback.answer("Bekor qilindi.")
        if callback.message:
            await callback.message.edit_text("❌ Telefon raqamlarni o'chirish bekor qilindi.")


# --- Reklama joylash (Broadcast + TTL) ---


@router.message(Command("ad"), AdminFilter())
async def cmd_ad(message: Message, state: FSMContext):
    await state.set_state(AdState.waiting_post)
    await message.answer(
        "📢 Reklama postini yuboring (matn, rasm, video yoki fayl).\n"
        "Bekor qilish uchun /cancel yozing."
    )


@router.callback_query(F.data == "admin:ad", AdminFilter())
async def cb_ad(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await state.set_state(AdState.waiting_post)
    if callback.message:
        await callback.message.answer(
            "📢 Reklama postini yuboring (matn, rasm, video yoki fayl).\n"
            "Bekor qilish uchun /cancel yozing."
        )


@router.message(AdState.waiting_post, AdminFilter())
async def ad_receive_post(message: Message, state: FSMContext):
    await state.update_data(src_chat_id=message.chat.id, src_msg_id=message.message_id)
    await state.set_state(AdState.waiting_ttl)
    await message.answer(
        "⏱ Reklama foydalanuvchilarda qancha vaqt tursin?\n"
        "(Avto-o'chirish Telegram limiti: maks. 48 soat)",
        reply_markup=_ttl_kb(),
    )


async def _show_ad_confirm(target: Message, state: FSMContext, ttl_seconds: int) -> None:
    await state.update_data(ttl_seconds=ttl_seconds)
    await state.set_state(AdState.confirming)
    total = count_users()
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Hammaga yuborish", callback_data="ad_send:confirm"
                ),
                InlineKeyboardButton(
                    text="❌ Bekor qilish", callback_data="ad_send:cancel"
                ),
            ]
        ]
    )
    await target.answer(
        f"📢 Reklamani yuborishni tasdiqlang:\n"
        f"- Qabul qiluvchilar: {total} nafar\n"
        f"- Turish vaqti: {_format_ttl(ttl_seconds)}",
        reply_markup=kb,
    )


@router.callback_query(AdState.waiting_ttl, F.data.startswith("ad_ttl:"), AdminFilter())
async def ad_choose_ttl(callback: CallbackQuery, state: FSMContext):
    val = callback.data.split(":", 1)[1]
    await callback.answer()
    if val == "cancel":
        await state.clear()
        if callback.message:
            await callback.message.edit_text("❌ Reklama bekor qilindi.")
        return
    if val == "custom":
        await state.set_state(AdState.waiting_custom_minutes)
        if callback.message:
            await callback.message.edit_text(
                f"Reklama necha daqiqa tursin? (1 dan {MAX_TTL_MINUTES} gacha son yozing, masalan: 30)"
            )
        return

    ttl_seconds = int(val)
    if callback.message:
        await _show_ad_confirm(callback.message, state, ttl_seconds)


@router.message(AdState.waiting_custom_minutes, AdminFilter())
async def ad_custom_minutes(message: Message, state: FSMContext):
    raw = (message.text or "").strip()
    if not raw.isdigit():
        await message.answer("Faqat butun son kiriting (daqiqada), masalan: 15")
        return
    mins = int(raw)
    if mins < 1 or mins > MAX_TTL_MINUTES:
        await message.answer(
            f"Qiymat 1 dan {MAX_TTL_MINUTES} daqiqagacha (48 soat) bo'lishi kerak."
        )
        return
    await _show_ad_confirm(message, state, mins * 60)


@router.callback_query(AdState.confirming, F.data.startswith("ad_send:"), AdminFilter())
async def ad_send_execute(callback: CallbackQuery, state: FSMContext, bot: Bot):
    action = callback.data.split(":", 1)[1]
    data = await state.get_data()
    await state.clear()

    if action != "confirm":
        await callback.answer("Bekor qilindi.")
        if callback.message:
            await callback.message.edit_text("❌ Reklama yuborish bekor qilindi.")
        return

    await callback.answer("Yuborish boshlandi...")
    src_chat_id = data["src_chat_id"]
    src_msg_id = data["src_msg_id"]
    ttl_seconds = int(data.get("ttl_seconds", 0))
    user_ids = get_all_user_ids()

    if callback.message:
        await callback.message.edit_text(
            f"⏳ Reklama yuborilmoqda ({len(user_ids)} nafar foydalanuvchiga)..."
        )

    sent_ok = 0
    failed = 0
    delete_at = int(time.time()) + ttl_seconds if ttl_seconds > 0 else 0

    for uid in user_ids:
        try:
            sent = await bot.copy_message(
                chat_id=uid, from_chat_id=src_chat_id, message_id=src_msg_id
            )
            sent_ok += 1
            if delete_at:
                add_ad_message(uid, sent.message_id, delete_at)
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after)
            try:
                sent = await bot.copy_message(
                    chat_id=uid, from_chat_id=src_chat_id, message_id=src_msg_id
                )
                sent_ok += 1
                if delete_at:
                    add_ad_message(uid, sent.message_id, delete_at)
            except Exception:
                failed += 1
        except (TelegramForbiddenError, TelegramBadRequest):
            failed += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)

    if callback.message:
        await callback.message.answer(
            f"✅ Reklama yakunlandi!\n"
            f"- Yetkazildi: {sent_ok}\n"
            f"- Yetkazilmadi (blok/xato): {failed}\n"
            f"- Turish vaqti: {_format_ttl(ttl_seconds)}"
        )


# --- Admin ham o'z raqamini saqlab sinab ko'rishi uchun /phone ---


@router.message(Command("phone"))
async def cmd_phone(message: Message):
    kb = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Telefon raqamni yuborish", request_contact=True)]
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
    await message.answer(
        "Raqamingizni ulashish uchun pastdagi tugmani bosing:", reply_markup=kb
    )


@router.message(F.contact, AdminFilter())
async def handle_admin_contact(message: Message):
    if not message.from_user or not message.contact:
        return
    if message.contact.user_id != message.from_user.id:
        await message.answer("Faqat o'zingizning raqamingizni yuborishingiz mumkin.")
        return
    upsert_user(
        user_id=message.from_user.id,
        username=message.from_user.username,
        full_name=message.from_user.full_name,
        phone=message.contact.phone_number,
    )
    await message.answer("✅ Raqamingiz saqlandi.", reply_markup=ReplyKeyboardRemove())
