import re

# Telegram bitta xabarda 4096 belgigacha (UTF-16 birligida) ruxsat beradi.
TELEGRAM_LIMIT = 4096


def _size(text: str) -> int:
    """Telegram hisobi: UTF-16 birliklari (emoji 2 ta hisoblanadi)."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def _hard_split(token: str, limit: int):
    """Bo‘shliqsiz juda uzun bo‘lakni belgilar bo‘yicha kesadi."""
    part: list[str] = []
    size = 0
    for char in token:
        char_size = _size(char)
        if size + char_size > limit:
            yield "".join(part)
            part, size = [], 0
        part.append(char)
        size += char_size
    if part:
        yield "".join(part)


def _pieces(text: str, limit: int):
    """Matnni limitdan oshmaydigan kichik bo‘laklarga ajratadi: avval qatorlar, keyin so‘zlar."""
    for line in text.splitlines(keepends=True):
        if _size(line) <= limit:
            yield line
            continue
        for token in re.split(r"(\s+)", line):
            if not token:
                continue
            if _size(token) <= limit:
                yield token
            else:
                yield from _hard_split(token, limit)


def split_message(text: str, limit: int = TELEGRAM_LIMIT) -> list[str]:
    """Matnni Telegram limitiga mos bo‘laklarga bo‘ladi (imkon qadar qator va so‘z chegarasida).

    Bo‘laklar ketma-ket birlashtirilsa, asl matn aynan qaytadi.
    """
    if _size(text) <= limit:
        return [text]

    chunks: list[str] = []
    current = ""
    current_size = 0
    for piece in _pieces(text, limit):
        piece_size = _size(piece)
        if current and current_size + piece_size > limit:
            chunks.append(current)
            current, current_size = "", 0
        current += piece
        current_size += piece_size
    if current:
        chunks.append(current)
    return chunks
