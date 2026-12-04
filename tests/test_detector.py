import pytest

from core.detector import detect_script


@pytest.mark.parametrize("text", [
    "O'zbekiston",   # oddiy apostrof
    "O‘zbekiston",   # U+2018
    "O’zbekiston",   # U+2019
    "G'alaba kuni",
])
def test_plain_apostrophes_are_old_latin(text):
    assert detect_script(text) == "old_latin"


def test_cyrillic_with_one_latin_word_is_cyrillic():
    assert detect_script("Мен Telegram орқали ёзяпман ва фойдаланаман") == "cyrillic"


def test_latin_with_one_cyrillic_word_is_not_mixed():
    assert detect_script("Oʻzbekiston Respublikasi poytaxti Toshkent — Москва") == "old_latin"


def test_balanced_mix_is_mixed():
    assert detect_script("Салом Hello") == "mixed"
