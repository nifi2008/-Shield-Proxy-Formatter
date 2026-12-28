import html
import json
import logging
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

TOKEN = os.environ.get("BOT_TOKEN", "").strip()
OWNER_ID = os.environ.get("OWNER_ID", "").strip()
OFFSET_FILE = Path("telegram_offset.txt")
BATCH_SIZE = 20
API = f"https://api.telegram.org/bot{TOKEN}/"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("shield-proxy")

# Support both direct MTProto links and Telegram's t.me/proxy links.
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
    """Extract visible proxy URLs and URLs hidden behind Telegram text links."""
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


def shield_text(links: list[str], batch: int, total: int) -> str:
    # Rows 4/4/4/4/2/2 make a shield-like silhouette.
    widths = [4, 4, 4, 4, 2, 2]
    anchors = [
        f'<a href="{html.escape(link, quote=True)}">[{i:02d}]</a>'
        for i, link in enumerate(links, 1)
    ]
    rows, pos = [], 0
    for index, width in enumerate(widths):
        if pos >= len(anchors):
            break
        row = anchors[pos:pos + width]
        pos += width
        indent = "　" * (2 if index >= 4 else 0)
        rows.append(indent + "　".join(row))
    return (
        "🛡 <b>SHIELD PROXY FORMATTER</b>\n"
        f"<i>PROXY COLLECTION • {len(links)} LINKS</i>\n\n"
        + "\n".join(rows)
        + f"\n\n<b>Batch {batch}/{total}</b> • برای اتصال روی شماره بزن"
    )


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

    offset = int(OFFSET_FILE.read_text().strip()) if OFFSET_FILE.exists() and OFFSET_FILE.read_text().strip() else 0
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
        chat = message.get("chat", {})
        user = message.get("from", {})
        chat_id = chat.get("id")
        user_id = user.get("id")

        if chat_id and text and (not OWNER_ID or str(user_id) == OWNER_ID):
            if text.startswith("/start"):
                send(chat_id, "🛡 ربات Shield Proxy Formatter آماده است.\nپروکسی‌ها را همین‌جا بفرست؛ خروجی در اجرای زمان‌بندی‌شده بعدی ارسال می‌شود.")
            elif text.startswith("/status"):
                send(chat_id, "🛡 ربات فعال است. بررسی خودکار تقریباً هر یک ساعت با GitHub Actions انجام می‌شود.")
            else:
                links = extract(text, entities)
                if links:
                    batches = [links[i:i + BATCH_SIZE] for i in range(0, len(links), BATCH_SIZE)]
                    for number, batch in enumerate(batches, 1):
                        send(chat_id, shield_text(batch, number, len(batches)))
                else:
                    log.info("Message had no supported proxy URL; skipping.")

        offset = next_offset

    OFFSET_FILE.write_text(str(offset) + "\n")
    log.info("Saved Telegram update offset: %s", offset)


if __name__ == "__main__":
    main()
