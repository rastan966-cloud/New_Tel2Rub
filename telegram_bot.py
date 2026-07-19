"""Telegram side: receive updates, enqueue, and bridge to Rubika."""
from aiogram import Bot, Dispatcher
from aiogram.types import Message

from utils import build_header, combine_text, get_logger, human_size

log = get_logger("telegram")


class TelegramBridge:
    def __init__(self, bot: Bot, cfg, rubika, media):
        self.bot = bot
        self.cfg = cfg
        self.rubika = rubika
        self.media = media
        self.dp = Dispatcher()
        self.queue = None  # injected by main before polling
        self._register()

    def _register(self) -> None:
        self.dp.message()(self.on_message)

    async def on_message(self, message: Message) -> None:
        # Only enqueue; actual work happens in the sequential worker.
        if self.queue is None:
            log.error("Queue not initialized; dropping message")
            return
        await self.queue.put(message)

    async def process_job(self, message: Message) -> None:
        header = build_header(message)
        caption = message.caption or message.text or ""
        full_text = combine_text(header, caption)

        descriptor = self.media.describe(message)

        # Text-only message.
        if descriptor is None:
            if message.text:
                await self.rubika.send_text(full_text)
            else:
                log.info("Unknown/unsupported message type (id=%s), skipped",
                         message.message_id)
            return

        # Enforce the hard 500MB cap.
        if self.media.exceeds_limit(descriptor.file_size):
            warn = (
                f"File rejected: {descriptor.file_name} "
                f"({human_size(descriptor.file_size)}) exceeds limit "
                f"{human_size(self.media.max_size_bytes)}."
            )
            log.warning(warn)
            await self._notify(message, warn, header)
            return

        path = await self.media.download(descriptor.file_id, descriptor.file_name)
        if not path:
            warn = f"Download failed for {descriptor.file_name}."
            log.error(warn)
            await self._notify(message, warn, header)
            return

        try:
            await self.rubika.send_file(
                file_path=path,
                rb_type=descriptor.rb_type,
                caption=full_text or None,
                file_name=descriptor.file_name,
            )
        except Exception:  # noqa: BLE001
            log.exception("Failed to send file to Rubika: %s", descriptor.file_name)
            await self._notify(message, f"Failed to forward {descriptor.file_name}.", header)
        finally:
            self.media.cleanup(path)

    async def _notify(self, message: Message, warn: str, header: str) -> None:
        # Report to Rubika channel (admin visibility).
        try:
            await self.rubika.send_text(combine_text(header, "[WARN] " + warn))
        except Exception:  # noqa: BLE001
            log.exception("Failed to send warning to Rubika")
        # Best-effort reply to the Telegram user.
        try:
            await message.reply("[WARN] " + warn)
        except Exception:  # noqa: BLE001
            log.debug("Could not reply to Telegram user")

    async def start_polling(self) -> None:
        await self.bot.delete_webhook(drop_pending_updates=True)
        log.info("Starting Telegram polling")
        await self.dp.start_polling(self.bot)
