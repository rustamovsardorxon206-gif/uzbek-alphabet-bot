# Uzbek Alphabet Bot

Telegram bot for converting Uzbek text between:
- Cyrillic → updated Latin
- Traditional Latin → updated Latin
- Updated Latin → traditional Latin
- Automatic script detection where unambiguous

The converter runs locally using deterministic Python rules. No AI API or database is required.

## Requirements
- Python 3.11+
- A Telegram bot token from [@BotFather](https://t.me/BotFather)

## Windows + VS Code setup

Open PowerShell in this folder:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Create `.env` from `.env.example` and enter your token:

```env
BOT_TOKEN=your_telegram_bot_token
```

Run:

```powershell
python -m bot.main
```

Stop with `Ctrl+C`.

## Notes
- The bot does not save submitted text.
- Do not commit `.env` or share your bot token.
- Automatic detection intentionally asks the user to choose when plain ASCII Latin text is ambiguous.
- In mixed-script text, automatic detection uses the dominant script (70% or more of the letters); otherwise it asks the user to choose.
- Results longer than Telegram's 4096-character limit are sent as several messages.
- Transliteration is rule-based. Context-sensitive Cyrillic `Е` is handled with a practical heuristic; proper names and unusual spellings should be reviewed.
- This is an initial MVP, not a certified legal/linguistic implementation. Verify the final official alphabet table and orthographic rules before public release.

## Tests

```powershell
pip install -r requirements.txt
pytest -q
```
