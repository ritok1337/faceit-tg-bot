"""Telegram bot that turns FACEIT video links into native inline videos.

Add the bot to a group, disable Privacy Mode in BotFather (or make it a
group admin), and it will repost any faceit.com/.../videos/<id> link as a
playable video right in the chat.

Config via environment variables:
  BOT_TOKEN         (required) token from @BotFather
  DELETE_ORIGINAL   set to "1" to delete the message containing the link
                    (bot needs "delete messages" admin right in the group)
"""

import asyncio
import logging
import os
import tempfile

import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.types import FSInputFile, Message

from clip_resolver import extract_clip_ids, head_content_length, resolve_clip

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("faceit-tg-bot")

BOT_TOKEN = os.environ["BOT_TOKEN"]
DELETE_ORIGINAL = os.getenv("DELETE_ORIGINAL", "0") == "1"

# Telegram Bot API limits: servers fetch a video by URL only up to 20 MB,
# and a bot can upload a local file only up to 50 MB.
MAX_URL_BYTES = 20 * 1024 * 1024
MAX_UPLOAD_BYTES = 49 * 1024 * 1024

UA = {"User-Agent": "faceit-tg-bot/1.0"}

bot = Bot(BOT_TOKEN)
dp = Dispatcher()


def build_caption(clip: dict) -> str:
    parts = [clip["title"]]
    details = []
    if clip.get("map"):
        details.append(f"map: {clip['map']}")
    if clip.get("round"):
        details.append(f"round: {clip['round']}")
    if details:
        parts.append("(" + ", ".join(details) + ")")
    return " ".join(parts)[:1024]


async def send_clip(message: Message, session: aiohttp.ClientSession, clip: dict) -> None:
    url = clip["url"]
    caption = build_caption(clip)
    size = await head_content_length(session, url)

    if size is not None and size > MAX_UPLOAD_BYTES:
        await message.reply(
            f"Клип слишком жирный для телеги ({size / 1024 / 1024:.0f} МБ), "
            f"вот прямая ссылка на mp4:\n{url}"
        )
        return

    if size is None or size <= MAX_URL_BYTES:
        # Small enough — let Telegram servers fetch it themselves.
        try:
            await message.reply_video(url, caption=caption, supports_streaming=True)
            return
        except Exception:
            log.warning("URL pass-through failed for %s, falling back to upload", url)

    # Fallback / large files: download and upload as a file.
    with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
        async with session.get(url) as resp:
            resp.raise_for_status()
            async for chunk in resp.content.iter_chunked(1 << 16):
                tmp.write(chunk)
        tmp.flush()
        await message.reply_video(
            FSInputFile(tmp.name, filename=f"{clip['title']}.mp4"),
            caption=caption,
            supports_streaming=True,
        )


@dp.message(F.text)
async def handle_message(message: Message) -> None:
    clip_ids = extract_clip_ids(message.text)
    if not clip_ids:
        return

    async with aiohttp.ClientSession(headers=UA) as session:
        for clip_id in clip_ids:
            try:
                clip = await resolve_clip(session, clip_id)
            except Exception:
                log.exception("Failed to resolve clip %s", clip_id)
                continue
            if clip is None:
                log.info("Clip %s not found or not processed yet", clip_id)
                continue
            try:
                await send_clip(message, session, clip)
            except Exception:
                log.exception("Failed to send clip %s", clip_id)

    if DELETE_ORIGINAL:
        try:
            await message.delete()
        except Exception:
            log.warning("Could not delete original message (admin right missing?)")


async def main() -> None:
    log.info("Bot started")
    await dp.start_polling(bot, allowed_updates=["message"])


if __name__ == "__main__":
    asyncio.run(main())
