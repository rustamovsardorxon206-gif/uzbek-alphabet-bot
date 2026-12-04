import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()

if not BOT_TOKEN:
    raise RuntimeError(
        "BOT_TOKEN topilmadi. .env faylini yarating va BOT_TOKEN qiymatini kiriting."
    )


def _parse_admin_ids(raw: str) -> set[int]:
    ids: set[int] = set()
    for part in raw.split(","):
        item = part.strip()
        if not item:
            continue
        try:
            ids.add(int(item))
        except ValueError:
            continue
    return ids


ADMIN_IDS: set[int] = _parse_admin_ids(os.getenv("ADMIN_IDS", ""))
REQUIRED_CHANNEL = os.getenv("REQUIRED_CHANNEL", "@instagram_sardor_256").strip()
REQUIRED_CHANNEL_URL = os.getenv(
    "REQUIRED_CHANNEL_URL", "https://t.me/instagram_sardor_256"
).strip()
