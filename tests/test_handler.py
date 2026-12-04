import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bot.handlers import convert as convert_handler


@pytest.fixture(autouse=True)
def clean_modes():
    convert_handler.user_modes.clear()
    yield
    convert_handler.user_modes.clear()


def _send(text: str, mode: str, user_id: int = 1) -> list[str]:
    convert_handler.user_modes[user_id] = mode
    message = SimpleNamespace(
        text=text,
        from_user=SimpleNamespace(id=user_id),
        answer=AsyncMock(),
    )
    asyncio.run(convert_handler.text_handler(message))
    return [call.args[0] for call in message.answer.await_args_list]


def test_long_result_is_split_into_telegram_sized_messages():
    sent = _send("Ş" * 4000, "new_to_old")  # natija 8000 belgi bo‘ladi
    assert len(sent) >= 2
    assert all(len(part) <= 4096 for part in sent)
    assert "".join(sent) == "SH" * 4000  # katta harfli matn: SH, Sh emas


def test_auto_mode_understands_plain_apostrophe():
    assert _send("O'zbekiston", "auto") == ["Özbekiston"]


def test_empty_result_still_gets_a_reply():
    assert _send("ь", "cyrillic_to_new") == ["Natija bo‘sh."]
