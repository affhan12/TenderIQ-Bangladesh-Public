"""Date parsing for e-GP listing values (Asia/Dhaka local time)."""

from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

DHAKA = ZoneInfo("Asia/Dhaka")
_FORMATS = ("%d-%b-%Y %H:%M", "%d-%b-%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d")


def parse_egp_datetime(value: str | None) -> datetime | None:
    """Parse '09-Nov-2026 20:00,' (trailing comma as scraped) as Dhaka time and return naive UTC.

    Returns ``None`` when the value cannot be parsed. Naive UTC is what the database stores.
    """
    if value is None:
        return None
    text = str(value).strip().rstrip(",").strip()
    if not text:
        return None
    for fmt in _FORMATS:
        try:
            local = datetime.strptime(text, fmt).replace(tzinfo=DHAKA)
        except ValueError:
            continue
        return local.astimezone(UTC).replace(tzinfo=None)
    return None


def utcnow() -> datetime:
    """Naive UTC 'now' (consistent with stored values)."""
    return datetime.now(UTC).replace(tzinfo=None)


def to_iso_utc(value: datetime | None) -> str | None:
    """Serialize a naive-UTC datetime as ISO 8601 with a 'Z' suffix."""
    if value is None:
        return None
    return value.replace(microsecond=0).isoformat() + "Z"
