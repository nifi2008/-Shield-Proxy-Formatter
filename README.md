# 🛡 Shield Proxy Formatter

A GitHub Actions-powered Telegram bot. It checks for new messages about once an hour and formats proxy URLs into clickable shield-style batches in the same chat.

## Setup (no separate hosting required)

1. Create a Telegram bot with [@BotFather](https://t.me/BotFather) and copy its token.
2. Open this repository's **Settings → Secrets and variables → Actions**.
3. Add a repository secret named `BOT_TOKEN` and paste the bot token.
4. (Recommended) Add a secret named `OWNER_ID` containing your numeric Telegram user ID. This restricts processing to you. If omitted, anyone who messages the bot can use it.
5. Open **Actions**, enable workflows if GitHub asks, then run **Shield Proxy Formatter → Run workflow** once to test.
6. Open the bot in Telegram and send `/start`, then send proxy links.

## How it works

- GitHub Actions starts the script on an hourly schedule (UTC; GitHub may delay scheduled runs).
- The script calls Telegram's `getUpdates` to retrieve messages sent to the bot since the previous run.
- Supported proxy links are extracted, de-duplicated and sent back to the same chat.
- Each output contains up to 20 clickable proxy entries.
- `telegram_offset.txt` is committed by the workflow to remember which Telegram updates have already been handled.

## Important limitations

- GitHub Actions is not a real-time or guaranteed exact-hour service. Scheduled workflows can be delayed, and public repositories may have usage/availability constraints.
- Telegram keeps unconsumed updates for a limited period (typically up to 24 hours), so long workflow outages can cause missed messages.
- Do not run another polling process for this same bot token at the same time; Telegram's getUpdates polling must have a single consumer.
- Never put your bot token in source code. Store it only as the `BOT_TOKEN` Actions secret.
- This repository does not need a VPS or always-on host.

## Manual run

Use **Actions → Shield Proxy Formatter → Run workflow** to check immediately without waiting for the hourly schedule.
