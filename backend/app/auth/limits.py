"""When too many wrong passwords means wait (docs/security.md, R4). Pure functions, no
database or request."""

from datetime import datetime, timedelta


def seconds_until_allowed(
    failures: list[datetime], *, limit: int, window: timedelta, now: datetime
) -> int | None:
    """None when another attempt may be made now; else the seconds to wait.

    `failures` is when each earlier wrong password was tried under one key. With `limit`
    of them inside the window the key is closed until the oldest of those leaves it, so
    the wait ends by itself and refused attempts, which are not recorded, do not extend it."""
    recent = sorted(t for t in failures if now - t < window)
    if len(recent) < limit:
        return None
    counted = recent[-limit]
    return max(1, int((counted + window - now).total_seconds()) + 1)


def wait_text(seconds: int) -> str:
    """ "12 minutes", "1 minute" or "40 seconds", for the Student."""
    if seconds < 60:
        return f"{seconds} second{'s' if seconds != 1 else ''}"
    minutes = -(-seconds // 60)
    return f"{minutes} minute{'s' if minutes != 1 else ''}"
