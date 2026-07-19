"""Rubika Bot API adapter (https://rubika.ir/botapi).

Send flow for files:
  1) requestSendFile  -> returns upload_url
  2) POST file to upload_url (multipart 'file') -> returns file_id
  3) sendFile with chat_id + file_id + optional text

NOTE: RUBIKA_AUTH is the bot token issued by @BotFather-equivalent on Rubika.
      RUBIKA_CHAT_ID is the target chat/channel guid.
If the official field names change, adjust only this file.
"""
import os

import aiohttp

from utils import get_logger

log = get_logger("rubika")

BASE_URL = "https://botapi.rubika.ir/v3"

# Telegram-side logical type -> Rubika file type.
RUBIKA_FILE_TYPES = {"Image", "Video", "Voice", "Music", "Gif", "File"}


class RubikaClient:
    def __init__(self, token: str, default_chat_id: str, timeout: int = 180):
        self.token = token
        self.default_chat_id = default_chat_id
        self._timeout = aiohttp.ClientTimeout(total=timeout)
        self._session: aiohttp.ClientSession | None = None

    async def start(self) -> None:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(timeout=self._timeout)

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    def _url(self, method: str) -> str:
        return f"{BASE_URL}/{self.token}/{method}"

    async def _post_json(self, method: str, payload: dict) -> dict:
        assert self._session is not None, "call start() first"
        async with self._session.post(self._url(method), json=payload) as resp:
            data = await resp.json(content_type=None)
            status = (data or {}).get("status")
            if status and status != "OK":
                log.warning("Rubika %s returned status=%s: %s", method, status, data)
            return data or {}

    async def send_text(self, text: str, chat_id: str | None = None) -> dict:
        chat_id = chat_id or self.default_chat_id
        payload = {"chat_id": chat_id, "text": text or ""}
        log.info("Rubika sendMessage -> %s (%d chars)", chat_id, len(text or ""))
        return await self._post_json("sendMessage", payload)

    async def _request_upload_url(self, rb_type: str) -> str | None:
        data = await self._post_json("requestSendFile", {"type": rb_type})
        return (data.get("data") or {}).get("upload_url")

    async def _upload(self, upload_url: str, file_path: str, file_name: str) -> str | None:
        assert self._session is not None
        with open(file_path, "rb") as fh:
            form = aiohttp.FormData()
            form.add_field("file", fh, filename=file_name,
                           content_type="application/octet-stream")
            async with self._session.post(upload_url, data=form) as resp:
                data = await resp.json(content_type=None)
        return ((data or {}).get("data") or {}).get("file_id")

    async def send_file(
        self,
        file_path: str,
        rb_type: str,
        caption: str | None = None,
        chat_id: str | None = None,
        file_name: str | None = None,
    ) -> dict:
        chat_id = chat_id or self.default_chat_id
        file_name = file_name or os.path.basename(file_path)

        if rb_type not in RUBIKA_FILE_TYPES:
            log.warning("Unknown rubika type '%s', falling back to 'File'", rb_type)
            rb_type = "File"

        upload_url = await self._request_upload_url(rb_type)
        if not upload_url:
            # Fallback: at least deliver a text notice so nothing is lost silently.
            log.error("requestSendFile failed for type=%s file=%s", rb_type, file_name)
            return await self.send_text(
                (caption or "") + f"\n[WARN] Could not upload file: {file_name}"
            )

        file_id = await self._upload(upload_url, file_path, file_name)
        if not file_id:
            log.error("Upload returned no file_id for %s", file_name)
            return await self.send_text(
                (caption or "") + f"\n[WARN] Upload failed for file: {file_name}"
            )

        payload = {"chat_id": chat_id, "file_id": file_id}
        if caption:
            payload["text"] = caption
        log.info("Rubika sendFile -> %s (%s, %s)", chat_id, rb_type, file_name)
        return await self._post_json("sendFile", payload)
