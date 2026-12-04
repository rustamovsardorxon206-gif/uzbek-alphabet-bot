from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from bot.keyboards.menu import conversion_menu
from core.converter import convert_text
from core.detector import detect_script
from core.splitter import split_message

router = Router()
# MVP uchun tanlangan rejimlar xotirada saqlanadi.
# Bot qayta ishga tushsa, foydalanuvchi rejimni qayta tanlaydi.
user_modes: dict[int, str] = {}

MODE_LABELS = {
    "cyrillic_to_new": "Кирилл → Yangi lotin",
    "old_to_new": "Eski lotin → Yangi lotin",
    "new_to_old": "Yangi lotin → Eski lotin",
    "auto": "Avtomatik aniqlash",
}

@router.callback_query(F.data.startswith("mode:"))
async def choose_mode(callback: CallbackQuery):
    mode = callback.data.split(":", 1)[1]
    if mode not in MODE_LABELS:
        await callback.answer("Noma’lum rejim", show_alert=True)
        return
    user_modes[callback.from_user.id] = mode
    await callback.answer("Rejim tanlandi")
    if callback.message:
        await callback.message.answer(
            f"Tanlangan rejim: {MODE_LABELS[mode]}.\nEndi matnni yuboring."
        )

@router.message(F.text)
async def text_handler(message: Message):
    text = message.text or ""
    if text.startswith("/"):
        return

    mode = user_modes.get(message.from_user.id)
    if not mode:
        await message.answer(
            "Avval konvertatsiya yo‘nalishini tanlang:",
            reply_markup=conversion_menu(),
        )
        return

    if len(text) > 4000:
        await message.answer("Matn juda uzun. Iltimos, 4000 belgidan qisqa matn yuboring.")
        return

    selected_mode = mode
    if mode == "auto":
        detected = detect_script(text)
        if detected == "cyrillic":
            selected_mode = "cyrillic_to_new"
        elif detected == "new_latin":
            selected_mode = "new_to_old"
        elif detected == "old_latin":
            selected_mode = "old_to_new"
        else:
            await message.answer(
                "Matn yozuv turini aniq ajratish uchun yetarli belgi bermadi "
                "yoki aralash yozuv aniqlandi. Iltimos, yo‘nalishni qo‘lda tanlang:",
                reply_markup=conversion_menu(),
            )
            return

    try:
        result = convert_text(text, selected_mode)
    except ValueError as exc:
        await message.answer(f"Konvertatsiya bajarilmadi: {exc}")
        return

    if result == text:
        result = "Matnda o‘zgartiriladigan belgi topilmadi.\n\n" + result

    # Natija kirishdan uzun bo‘lishi mumkin (Ş → Sh), Telegram esa 4096 belgidan oshiq xabar qabul qilmaydi.
    parts = [part for part in split_message(result) if part.strip()]
    for part in parts or ["Natija bo‘sh."]:
        await message.answer(part)
