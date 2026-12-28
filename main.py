import html
import json
import logging
import os
import random
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

TOKEN = os.environ.get("BOT_TOKEN", "").strip()
OWNER_ID = os.environ.get("OWNER_ID", "").strip()
OFFSET_FILE = Path("telegram_offset.txt")
BATCH_SIZE = 50
CHANNEL_URL = "https://t.me/NetiShield"
API = f"https://api.telegram.org/bot{TOKEN}/"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("shield-proxy")

PROXY_RE = re.compile(
    r"(?i)(?:tg://proxy|https?://t\.me/proxy)\?[^\s<>\u200b]+"
)
TRAILING = ".,;:!?)]}،؛؟»”’"


def api(method: str, payload: dict | None = None):
    data = urllib.parse.urlencode(payload or {}).encode()
    req = urllib.request.Request(API + method, data=data)
    try:
        with urllib.request.urlopen(req, timeout=45) as response:
            result = json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        raise RuntimeError(f"Telegram API {method} failed: {detail}") from exc
    if not result.get("ok"):
        raise RuntimeError(f"Telegram API {method} failed: {result}")
    return result["result"]


def extract(text: str, entities: list | None = None) -> list[str]:
    """Extract proxy URLs from message text and hidden Telegram text links."""
    candidates = list(PROXY_RE.findall(text or ""))
    for entity in entities or []:
        if entity.get("type") == "text_link":
            url = entity.get("url", "")
            if PROXY_RE.match(url):
                candidates.append(url)

    links, seen = [], set()
    for item in candidates:
        link = item.rstrip(TRAILING)
        if link and link not in seen:
            seen.add(link)
            links.append(link)
    return links


def proxy_message(links: list[str]) -> str:
    """Show every entry as PROXY; randomly redirect two labels to the channel."""
    channel_positions = set(random.sample(range(len(links)), min(2, len(links))))
    labels = []
    for index, link in enumerate(links):
        target = CHANNEL_URL if index in channel_positions else link
        labels.append(f'<a href="{html.escape(target, quote=True)}">PROXY</a>')

    # Two neat columns, keeping the visible label identical for every entry.
    rows = []
    for index in range(0, len(labels), 2):
        rows.append("     ".join(labels[index:index + 2]))
    return "\n".join(rows)


def send(chat_id: int, text: str):
    api("sendMessage", {
        "chat_id": str(chat_id),
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": "true",
    })


def main():
    if not TOKEN:
        raise SystemExit("Missing BOT_TOKEN GitHub Actions secret.")

    saved_offset = OFFSET_FILE.read_text().strip() if OFFSET_FILE.exists() else ""
    offset = int(saved_offset) if saved_offset else 0
    updates = api("getUpdates", {
        "offset": str(offset),
        "timeout": "0",
        "allowed_updates": json.dumps(["message", "channel_post"]),
    })
    log.info("Received %s new update(s)", len(updates))

    for update in updates:
        next_offset = int(update["update_id"]) + 1
        message = update.get("message") or update.get("channel_post") or {}
        text = message.get("text") or message.get("caption") or ""
        entities = message.get("entities") or message.get("caption_entities") or []
        chat_id = message.get("chat", {}).get("id")
        user_id = message.get("from", {}).get("id")

        if chat_id and text and (not OWNER_ID or str(user_id) == OWNER_ID):
            if text.startswith("/start"):
                send(chat_id, "🛡 ربات Shield Proxy Formatter آماده است.\nپروکسی‌ها را همین‌جا بفرست؛ خروجی در اجرای زمان‌بندی‌شده بعدی ارسال می‌شود.")
            elif text.startswith("/status"):
                send(chat_id, "🛡 ربات فعال است. بررسی خودکار با GitHub Actions انجام می‌شود.")
            else:
                links = extract(text, entities)
                if links:
                    for start in range(0, len(links), BATCH_SIZE):
                        batch = links[start:start + BATCH_SIZE]
                        send(chat_id, proxy_message(batch))
                else:
                    log.info("Message had no supported proxy URL; skipping.")

        offset = next_offset

    OFFSET_FILE.write_text(str(offset) + "\n")
    log.info("Saved Telegram update offset: %s", offset)


if __name__ == "__main__":
    main()
