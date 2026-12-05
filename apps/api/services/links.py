from urllib.parse import quote

from config import get_settings


def share_url(share_token: str, base_url: str | None = None) -> str:
    """Absolute URL of a shared statement PDF, suitable for sending in a chat reply."""
    base = (base_url or get_settings().public_base_url).rstrip("/")
    return f"{base}/api/statements/share/{quote(share_token, safe='')}/pdf"
