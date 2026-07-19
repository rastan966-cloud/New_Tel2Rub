"""Helper utilities: logging, file naming, size formatting, headers."""
import logging
import os
import time
import uuid


def setup_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, str(level).upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


def unique_name(prefix: str, ext: str) -> str:
    """Build a collision-safe temp file name."""
    ext = ext if ext.startswith(".") else "." + ext
    return f"{prefix}_{int(time.time())}_{uuid.uuid4().hex[:8]}{ext}"


def human_size(num_bytes) -> str:
    if num_bytes is None:
        return "unknown"
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(num_bytes)
    i = 0
    while value >= 1024 and i < len(units) - 1:
        value /= 1024.0
        i += 1
    return f"{value:.2f} {units[i]}"


def safe_filename(name: str) -> str:
    """Strip path separators and dangerous chars from a file name."""
    if not name:
        return ""
    name = os.path.basename(name)
    keep = "-_.() []"
    cleaned = "".join(c for c in name if c.isalnum() or c in keep)
    return cleaned.strip() or ""


def build_header(message) -> str:
    """Compose sender/reply/forward metadata as plain text."""
    parts = []
    user = getattr(message, "from_user", None)
    if user:
        line = "From: " + (user.full_name or "")
        if getattr(user, "username", None):
            line += f" (@{user.username})"
        parts.append(line.strip())

    # Forward info (aiogram >=3.7 uses forward_origin, older uses forward_from*)
    fo = getattr(message, "forward_origin", None)
    if fo is not None:
        title = (
            getattr(getattr(fo, "sender_user", None), "full_name", None)
            or getattr(getattr(fo, "chat", None), "title", None)
            or getattr(fo, "sender_user_name", None)
            or "unknown"
        )
        parts.append(f"Forwarded from: {title}")
    else:
        if getattr(message, "forward_from", None):
            parts.append("Forwarded from: " + (message.forward_from.full_name or ""))
        elif getattr(message, "forward_sender_name", None):
            parts.append("Forwarded from: " + message.forward_sender_name)
        elif getattr(message, "forward_from_chat", None):
            parts.append("Forwarded from chat: " + (message.forward_from_chat.title or ""))

    reply = getattr(message, "reply_to_message", None)
    if reply is not None:
        snippet = (reply.text or reply.caption or "media")[:50]
        parts.append("Reply to: " + snippet)

    return "\n".join(p for p in parts if p)


def combine_text(header: str, caption: str) -> str:
    header = header or ""
    caption = caption or ""
    if header and caption:
        return header + "\n\n" + caption
    return header or caption
