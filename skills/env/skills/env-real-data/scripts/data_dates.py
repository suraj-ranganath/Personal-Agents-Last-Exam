"""Shared date handling for the local collection and the delivered seed."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def counting_zone(name):
    if name is None:
        return None
    try:
        return ZoneInfo(name)
    except (TypeError, ValueError, ZoneInfoNotFoundError) as exc:
        raise ValueError(f"Invalid IANA timezone: {name!r}") from exc


def when(value, zone=None):
    if not isinstance(value, str):
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    # Date-only records are local calendar dates, not midnights in UTC.
    if stamp.tzinfo is None:
        return stamp.replace(tzinfo=zone or timezone.utc)
    return stamp.astimezone(zone) if zone else stamp


def month(value, zone=None):
    stamp = when(value, zone)
    return stamp.strftime("%Y-%m") if stamp else None
