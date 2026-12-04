from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def conversion_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Кирилл → Yangi lotin", callback_data="mode:cyrillic_to_new"),
        ],
        [
            InlineKeyboardButton(text="Eski lotin → Yangi lotin", callback_data="mode:old_to_new"),
        ],
        [
            InlineKeyboardButton(text="Yangi lotin → Eski lotin", callback_data="mode:new_to_old"),
        ],
        [
            InlineKeyboardButton(text="Avtomatik aniqlash", callback_data="mode:auto"),
        ],
    ])
