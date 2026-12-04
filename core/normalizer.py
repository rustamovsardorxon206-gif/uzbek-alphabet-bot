import unicodedata

# Turli apostrof ko‘rinishlarini ichki standartga keltiramiz.
APOSTROPHE_VARIANTS = {
    "'", "’", "‘", "ʻ", "ʼ", "`", "´", "ʹ", "＇"
}
STANDARD_APOSTROPHE = "ʻ"

def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    return "".join(
        STANDARD_APOSTROPHE if char in APOSTROPHE_VARIANTS else char
        for char in text
    )
