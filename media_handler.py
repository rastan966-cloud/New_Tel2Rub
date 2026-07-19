"""Detect, validate, download and clean up Telegram media."""
import asyncio
import os

from utils import get_logger, human_size, safe_filename, unique_name

log = get_logger("media")


class MediaDescriptor:
    def __init__(self, rb_type, file_id, file_size, file_name):
        self.rb_type = rb_type
        self.file_id = file_id
        self.file_size = file_size
        self.file_name = file_name


class MediaHandler:
    def __init__(self, bot, download_dir: str, max_size_bytes: int, timeout: int = 300):
        self.bot = bot
        self.download_dir = download_dir
        self.max_size_bytes = max_size_bytes
        self.timeout = timeout
        os.makedirs(self.download_dir, exist_ok=True)

    def describe(self, message) -> MediaDescriptor | None:
        """Return a descriptor for the media in a message, or None if text-only."""
        if getattr(message, "photo", None):
            p = message.photo[-1]
            return MediaDescriptor("Image", p.file_id, p.file_size,
                                   unique_name("photo", ".jpg"))
        if getattr(message, "video", None):
            v = message.video
            name = safe_filename(getattr(v, "file_name", "")) or unique_name("video", ".mp4")
            return MediaDescriptor("Video", v.file_id, v.file_size, name)
        if getattr(message, "animation", None):
            a = message.animation
            name = safe_filename(getattr(a, "file_name", "")) or unique_name("anim", ".mp4")
            return MediaDescriptor("Gif", a.file_id, a.file_size, name)
        if getattr(message, "video_note", None):
            vn = message.video_note
            return MediaDescriptor("Video", vn.file_id, vn.file_size,
                                   unique_name("vnote", ".mp4"))
        if getattr(message, "voice", None):
            vo = message.voice
            return MediaDescriptor("Voice", vo.file_id, vo.file_size,
                                   unique_name("voice", ".ogg"))
        if getattr(message, "audio", None):
            au = message.audio
            name = safe_filename(getattr(au, "file_name", "")) or unique_name("audio", ".mp3")
            return MediaDescriptor("Music", au.file_id, au.file_size, name)
        if getattr(message, "sticker", None):
            s = message.sticker
            # Animated/video stickers are not renderable on Rubika -> send as File.
            if getattr(s, "is_animated", False):
                return MediaDescriptor("File", s.file_id, s.file_size,
                                       unique_name("sticker", ".tgs"))
            if getattr(s, "is_video", False):
                return MediaDescriptor("File", s.file_id, s.file_size,
                                       unique_name("sticker", ".webm"))
            return MediaDescriptor("Image", s.file_id, s.file_size,
                                   unique_name("sticker", ".webp"))
        if getattr(message, "document", None):
            d = message.document
            name = safe_filename(getattr(d, "file_name", "")) or unique_name("file", ".bin")
            return MediaDescriptor("File", d.file_id, d.file_size, name)
        return None

    def exceeds_limit(self, file_size) -> bool:
        return bool(file_size) and file_size > self.max_size_bytes

    async def download(self, file_id: str, file_name: str) -> str | None:
        os.makedirs(self.download_dir, exist_ok=True)
        path = os.path.join(self.download_dir, file_name)
        try:
            await asyncio.wait_for(
                self.bot.download(file_id, destination=path),
                timeout=self.timeout,
            )
            log.info("Downloaded %s (%s)", file_name, human_size(os.path.getsize(path)))
            return path
        except asyncio.TimeoutError:
            log.error("Download timed out after %ss: %s", self.timeout, file_name)
        except Exception:  # noqa: BLE001
            log.exception("Download failed: %s", file_name)
        self.cleanup(path)
        return None

    def cleanup(self, path: str | None) -> None:
        if path and os.path.exists(path):
            try:
                os.remove(path)
                log.debug("Removed temp file %s", path)
            except OSError:
                log.warning("Could not remove temp file %s", path)
