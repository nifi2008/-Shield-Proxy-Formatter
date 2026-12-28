# 🛡 Shield Proxy Formatter

A small Telegram bot that collects proxy links you send in its private chat and formats them into clickable shield-shaped batches.

## What it does

- Accepts proxy links in messages you send to the bot.
- Recognizes common schemes including VMess, VLESS, Trojan, Shadowsocks, SOCKS, Hysteria, TUIC, WireGuard and HTTP(S) subscription URLs.
- Removes duplicate links while preserving their order.
- Every 60 minutes, processes queued messages and sends the formatted result to the same chat.
- Sends up to 20 proxy links per output message.
- Stores pending messages in SQLite so they survive a process restart.

## Run locally or on a VPS

Python 3.11+ is recommended.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set these environment variables before starting:

- `BOT_TOKEN`: token from BotFather.
- `OWNER_ID`: your numeric Telegram user ID. This restricts the bot to you. Do not leave it empty on a public bot.
- `DB_PATH`: optional SQLite file path (default: `shield_proxy.db`).

Export them in the shell (or configure them as service variables on your host), then run:

```bash
export BOT_TOKEN="YOUR_BOT_TOKEN"
export OWNER_ID="YOUR_TELEGRAM_USER_ID"
python main.py
```

Send `/start` to the bot, then send messages containing proxy links. `/status` shows how many messages are waiting.

## Timing

The first automatic check happens one hour after the bot starts; subsequent checks happen every hour. Keep the process running continuously. GitHub stores the source code but does not itself keep a Telegram bot running 24/7.

## Security

Never commit your real bot token or your `.env` file. Configure secrets in your hosting provider. Keep the SQLite database on persistent storage so queued messages are not lost on redeploy.
