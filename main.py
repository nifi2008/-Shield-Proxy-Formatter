import asyncio
import html
import logging
import os
import re
import sqlite3
import time
from pathlib import Path
from urllib.parse import urlparse

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import Application, ContextTypes, MessageHandler, CommandHandler, filters

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
OWNER_ID_RAW = os.getenv("OWNER_ID", "").strip()
OWNER_ID = int(OWNER_ID_RAW) if OWNER_ID_RAW else None
CHECK_INTERVAL = 3600
BATCH_SIZE = 20
DB_PATH = Path(os.getenv("DB_PATH", "shield_proxy.db"))

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("shield-proxy-formatter")

SCHEME_PATTERN = re.compile(
    r"(?i)\b(?:vmess|vless|trojan|ss|ssr|socks4|socks5|socks|hysteria|hysteria2|tuic|wireguard|https?|tg)://[^\s<>\u200b]+"
)
TRAILING = ".,;:!?)]}،؛؟»”’"


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS incoming (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            body TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            processed INTEGER NOT NULL DEFAULT 0
        )"""
    )
    conn.commit()
    return conn


def extract_proxies(text: str) -> list[str]:
    found = []
    seen = set()
    for match in SCHEME_PATTERN.findall(text or ""):
        link = match.rstrip(TRAILING)
        if link and link not in seen:
            seen.add(link)
            found.append(link)
    return found


def is_allowed(update: Update) -> bool:
    if OWNER_ID is None:
        return True
    return bool(update.effective_user and update.effective_user.id == OWNER_ID)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return
    await update.effective_message.reply_text(
        "🛡 Shield Proxy Formatter فعال است.\n"
        "پیام حاوی پروکسی را همین‌جا بفرست؛ هر یک ساعت یک‌بار بررسی و خروجی سپری ارسال می‌شود."
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return
    with db() as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM incoming WHERE processed = 0"
        ).fetchone()[0]
    await update.effective_message.reply_text(
        f"🛡 وضعیت: فعال\nپیام‌های در انتظار پردازش: {count}\nفاصله بررسی: هر ۱ ساعت"
    )


async def receive_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return
    msg = update.effective_message
    if not msg or not msg.text:
        return
    if not extract_proxies(msg.text):
        await msg.reply_text("لینک پروکسی معتبری در این پیام پیدا نکردم.")
        return
    with db() as conn:
        conn.execute(
            "INSERT INTO incoming(chat_id, user_id, body, created_at) VALUES (?, ?, ?, ?)",
            (msg.chat_id, update.effective_user.id, msg.text, int(time.time())),
        )
    await msg.reply_text("دریافت شد؛ در نوبت بررسی ساعتی قرار گرفت. 🛡")


def shield_message(links: list[str], batch_no: int, total_batches: int) -> str:
    # Rows of 4/4/4/4/2/2 form a compact shield silhouette.
    rows = [4, 4, 4, 4, 2, 2]
    items = []
    for i, link in enumerate(links, start=1):
        safe_url = html.escape(link, quote=True)
        items.append(f'<a href="{safe_url}">[{i:02d}]</a>')
    lines = []
    cursor = 0
    for row_index, width in enumerate(rows):
        if cursor >= len(items):
            break
        row = items[cursor:cursor + width]
        cursor += width
        indent = "　" * (2 if row_index >= 4 else 0)
        lines.append(indent + "　".join(row))
    heading = (
        "🛡 <b>SHIELD PROXY FORMATTER</b>\n"
        f"<i>PROXY COLLECTION • {len(links)} LINKS</i>\n\n"
    )
    footer = f"\n\n<b>Batch {batch_no}/{total_batches}</b> • لینک‌ها را لمس کن"
    return heading + "<code> </code>".join(lines) + footer


async def process_pending(app: Application):
    with db() as conn:
        rows = conn.execute(
            "SELECT id, chat_id, body FROM incoming WHERE processed = 0 ORDER BY id"
        ).fetchall()

    if not rows:
        log.info("No pending messages.")
        return

    grouped: dict[int, list[str]] = {}
    row_ids: list[int] = []
    for row_id, chat_id, body in rows:
        row_ids.append(row_id)
        grouped.setdefault(chat_id, []).extend(extract_proxies(body))

    for chat_id, all_links in grouped.items():
        unique = list(dict.fromkeys(all_links))
        if not unique:
            continue
        chunks = [unique[i:i + BATCH_SIZE] for i in range(0, len(unique), BATCH_SIZE)]
        total = len(chunks)
        for batch_no, chunk in enumerate(chunks, start=1):
            try:
                await app.bot.send_message(
                    chat_id=chat_id,
                    text=shield_message(chunk, batch_no, total),
                    parse_mode=ParseMode.HTML,
                    disable_web_page_preview=True,
                )
            except Exception:
                log.exception("Failed sending batch to chat %s", chat_id)
                return

    with db() as conn:
        conn.executemany("UPDATE incoming SET processed = 1 WHERE id = ?", [(x,) for x in row_ids])


async def hourly_worker(app: Application):
    await asyncio.sleep(CHECK_INTERVAL)
    while True:
        try:
            await process_pending(app)
        except Exception:
            log.exception("Hourly processing failed")
        await asyncio.sleep(CHECK_INTERVAL)


async def post_init(app: Application):
    app.create_task(hourly_worker(app))


def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN environment variable is required")
    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .build()
    )
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("status", status))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, receive_text))
    log.info("Shield Proxy Formatter is starting")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
