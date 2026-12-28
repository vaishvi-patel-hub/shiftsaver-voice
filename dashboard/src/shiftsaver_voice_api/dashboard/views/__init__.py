from datetime import datetime
from zoneinfo import ZoneInfo


def format_timestamp(value: datetime, timezone_name: str) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("A timezone-aware timestamp is required.")
    return value.astimezone(ZoneInfo(timezone_name)).strftime(
        "%Y-%m-%d %H:%M:%S %Z"
    )
