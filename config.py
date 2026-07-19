"""Load and validate configuration from .env."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

# Hard, non-negotiable cap requested by spec.
HARD_LIMIT_MB = 500


@dataclass
class Config:
    telegram_bot_token: str
    rubika_auth: str
    rubika_chat_id: str
    log_level: str
    max_download_size_bytes: int
    download_dir: str
    download_timeout: int = 300  # seconds

    @classmethod
    def load(cls, path: str = ".env") -> "Config":
        load_dotenv(path)

        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        auth = os.getenv("RUBIKA_AUTH", "").strip()
        chat = os.getenv("RUBIKA_CHAT_ID", "").strip()
        level = os.getenv("LOG_LEVEL", "INFO").strip() or "INFO"
        ddir = os.getenv("DOWNLOAD_DIR", "downloads").strip() or "downloads"

        try:
            req_mb = int(os.getenv("MAX_DOWNLOAD_SIZE_MB", "500"))
        except ValueError:
            req_mb = HARD_LIMIT_MB
        # Clamp to the hard limit no matter what the env says.
        max_mb = min(max(req_mb, 1), HARD_LIMIT_MB)

        errors = []
        if not token:
            errors.append("TELEGRAM_BOT_TOKEN is missing")
        if not auth:
            errors.append("RUBIKA_AUTH is missing")
        if not chat:
            errors.append("RUBIKA_CHAT_ID is missing")
        if errors:
            raise ValueError("Config errors: " + "; ".join(errors))

        return cls(
            telegram_bot_token=token,
            rubika_auth=auth,
            rubika_chat_id=chat,
            log_level=level,
            max_download_size_bytes=max_mb * 1024 * 1024,
            download_dir=ddir,
        )
