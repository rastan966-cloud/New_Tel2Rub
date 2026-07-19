"""Entrypoint: wire config, Telegram, Rubika, media handler and queue."""
import asyncio

from aiogram import Bot

from config import Config
from media_handler import MediaHandler
from queue_manager import QueueManager
from rubika_client import RubikaClient
from telegram_bot import TelegramBridge
from utils import get_logger, setup_logging


async def main() -> None:
    cfg = Config.load()
    setup_logging(cfg.log_level)
    log = get_logger("main")
    log.info("Bridge starting (max file size = %d MB)",
             cfg.max_download_size_bytes // (1024 * 1024))

    bot = Bot(token=cfg.telegram_bot_token)
    rubika = RubikaClient(cfg.rubika_auth, cfg.rubika_chat_id)
    await rubika.start()

    media = MediaHandler(
        bot=bot,
        download_dir=cfg.download_dir,
        max_size_bytes=cfg.max_download_size_bytes,
        timeout=cfg.download_timeout,
    )

    bridge = TelegramBridge(bot, cfg, rubika, media)
    queue = QueueManager(bridge.process_job)
    bridge.queue = queue
    await queue.start()

    try:
        await bridge.start_polling()
    finally:
        await queue.stop()
        await rubika.close()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
