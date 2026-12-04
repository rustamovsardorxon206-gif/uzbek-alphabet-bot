from __future__ import annotations
import re
import unicodedata
from core.normalizer import normalize_text

# Eski lotindagi Oʻ/Gʻ va digraflar yangi yozuvga o‘tkaziladi.
OLD_TO_NEW = {
    "Oʻ": "Ö", "oʻ": "ö", "Gʻ": "Ğ", "gʻ": "ğ",
    "Sh": "Ş", "SH": "Ş", "sh": "ş",
    "Ch": "Ç", "CH": "Ç", "ch": "ç",
}

# Yangi lotindagi harflarning eski lotindagi shakli.
NEW_TO_OLD = {
    "Ö": "Oʻ", "ö": "oʻ", "Ğ": "Gʻ", "ğ": "gʻ",
    "Ş": "Sh", "ş": "sh", "Ç": "Ch", "ç": "ch",
}

# Kirilldan yangi lotinga. Digraflar va maxsus harflar bir belgili xaritada beriladi.
CYRILLIC_MAP = {
    "А":"A", "а":"a", "Б":"B", "б":"b", "В":"V", "в":"v",
    "Г":"G", "г":"g", "Ғ":"Ğ", "ғ":"ğ", "Д":"D", "д":"d",
    "Е":"E", "е":"e", "Ё":"Yo", "ё":"yo", "Ж":"J", "ж":"j",
    "З":"Z", "з":"z", "И":"I", "и":"i", "Й":"Y", "й":"y",
    "К":"K", "к":"k", "Л":"L", "л":"l", "М":"M", "м":"m",
    "Н":"N", "н":"n", "О":"O", "о":"o", "П":"P", "п":"p",
    "Р":"R", "р":"r", "С":"S", "с":"s", "Т":"T", "т":"t",
    "У":"U", "у":"u", "Ф":"F", "ф":"f", "Х":"X", "х":"x",
    "Ц":"Ts", "ц":"ts", "Ч":"Ç", "ч":"ç", "Ш":"Ş", "ш":"ş",
    "Щ":"Şç", "щ":"şç", "Ъ":"ʻ", "ъ":"ʻ", "Ы":"I", "ы":"i",
    "Ь":"", "ь":"", "Э":"E", "э":"e", "Ю":"Yu", "ю":"yu",
    "Я":"Ya", "я":"ya", "Ў":"Ö", "ў":"ö", "Қ":"Q", "қ":"q",
    "Ҳ":"H", "ҳ":"h",
}

def _is_cased(char: str) -> bool:
    return char.lower() != char.upper()

def _is_caps_context(text: str, start: int, end: int) -> bool:
    """text[start:end] KATTA HARFLI so‘z ichida turibdimi? (SH, CH, YA kabi chiqishlar uchun)"""
    if end < len(text) and _is_cased(text[end]):
        return text[end].isupper()
    if start > 0 and _is_cased(text[start - 1]):
        return text[start - 1].isupper()
    return False

def _replace_longest(text: str, mapping: dict[str, str]) -> str:
    """Uzun kalitlarni oldin almashtiradi; KATTA harfli so‘zda ko‘p belgili chiqish ham katta bo‘ladi."""
    keys = sorted(mapping, key=len, reverse=True)
    pattern = re.compile("|".join(re.escape(k) for k in keys))

    def replace(match: re.Match) -> str:
        source = match.group(0)
        value = mapping[source]
        if source[0].isupper() and len(value) > 1 and _is_caps_context(match.string, match.start(), match.end()):
            return value.upper()
        return value

    return pattern.sub(replace, text)

def old_to_new(text: str) -> str:
    text = normalize_text(text)
    return unicodedata.normalize("NFC", _replace_longest(text, OLD_TO_NEW))

def new_to_old(text: str) -> str:
    text = normalize_text(text)
    return unicodedata.normalize("NFC", _replace_longest(text, NEW_TO_OLD))

def _is_cyrillic_letter(char: str) -> bool:
    return "\\u0400" <= char <= "\\u04FF"

def cyrillic_to_new(text: str) -> str:
    text = normalize_text(text)
    result = []
    for index, char in enumerate(text):
        if char in CYRILLIC_MAP:
            replacement = CYRILLIC_MAP[char]
            # Е/е so‘z boshida yoki unli/ь/ъ dan keyin ko‘pincha Ye/ye tarzida beriladi.
            if char in ("Е", "е"):
                previous = text[index - 1] if index > 0 else " "
                if index == 0 or previous.isspace() or previous in "АаЕеЁёИиОоУуЎўЫыЭэЮюЯяЪъЬь":
                    replacement = "Ye" if char == "Е" else "ye"
            # KATTA harfli so‘zda ko‘p belgili chiqish ham katta bo‘ladi: YAXŞI, YER.
            if char.isupper() and len(replacement) > 1 and _is_caps_context(text, index, index + 1):
                replacement = replacement.upper()
            result.append(replacement)
        else:
            result.append(char)
    return unicodedata.normalize("NFC", "".join(result))

def convert_text(text: str, mode: str) -> str:
    converters = {
        "old_to_new": old_to_new,
        "new_to_old": new_to_old,
        "cyrillic_to_new": cyrillic_to_new,
    }
    if mode not in converters:
        raise ValueError(f"Noma’lum konvertatsiya rejimi: {mode}")
    return converters[mode](text)
