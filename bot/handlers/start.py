from aiogram import Router
from aiogram.filters import CommandStart, Command
from aiogram.types import Message
from bot.keyboards.menu import conversion_menu

router = Router()

WELCOME = (
    "Assalomu alaykum! Men Uzbek Alphabet Botman.\n\n"
    "Matnni qaysi yo‘nalishda o‘girishni tanlang. "
    "So‘ng matnni yuboring."
)

@router.message(CommandStart())
async def start_handler(message: Message):
    await message.answer(WELCOME, reply_markup=conversion_menu())

@router.message(Command("help"))
async def help_handler(message: Message):
    await message.answer(
        "1. Menyudan konvertatsiya yo‘nalishini tanlang.\n"
        "2. O‘girilishi kerak bo‘lgan matnni yuboring.\n"
        "3. Natijani nusxalab olishingiz mumkin.\n\n"
        "Eslatma: oddiy lotin matnining eski yoki yangi yozuv ekanini "
        "har doim avtomatik aniqlab bo‘lmaydi. Bunday holatda yo‘nalishni "
        "qo‘lda tanlang.",
        reply_markup=conversion_menu(),
    )
