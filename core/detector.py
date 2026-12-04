import re

from core.normalizer import normalize_text

CYRILLIC_RE = re.compile(r"[\u0400-\u04FF]")
NEW_LATIN_CHARS = set("ÖöĞğŞşÇç")

# Aralash matnda bitta yozuvning harflari shu ulushdan kam bo‘lmasa, o‘sha yozuv ustun hisoblanadi.
DOMINANT_SHARE = 0.7

def detect_script(text: str) -> str:
    """Return cyrillic, new_latin, old_latin, mixed or ambiguous."""
    # Oddiy ', ‘, ’ apostroflar ham ʻ ga keltiriladi, aks holda O'zbek eski lotin deb topilmaydi.
    text = normalize_text(text)

    cyrillic = len(CYRILLIC_RE.findall(text))
    latin = sum(1 for c in text if ("A" <= c <= "Z") or ("a" <= c <= "z") or c in NEW_LATIN_CHARS)

    if cyrillic and latin:
        total = cyrillic + latin
        if cyrillic / total >= DOMINANT_SHARE:
            return "cyrillic"
        if latin / total < DOMINANT_SHARE:
            return "mixed"
        # Lotin ustun: bir-ikkita Kirill so‘z hisobga olinmaydi, eski/yangi quyida aniqlanadi.
    elif cyrillic:
        return "cyrillic"

    if any(c in NEW_LATIN_CHARS for c in text):
        return "new_latin"

    # Oʻ/oʻ va Gʻ/gʻ eski lotin yozuvini ko‘rsatadigan kuchli belgilar.
    if re.search(r"[OoGg]ʻ", text):
        return "old_latin"

    # Sh/Ch birikmalari ham eski imloga xos bo‘lishi mumkin,
    # ammo inglizcha matnda ham uchrashi sababli avtomatik xulosa qilmaymiz.
    return "ambiguous"
