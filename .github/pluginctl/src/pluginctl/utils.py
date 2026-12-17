"""Shared pluginctl utilities."""

from datetime import date, datetime, timezone


def feature_enabled(flag: bool | str, *, today: date | None = None) -> bool:
    """Resolve a boolean flag or enable it on an ISO UTC calendar date."""
    if isinstance(flag, bool):
        return flag
    if not isinstance(flag, str):
        raise TypeError("Feature flag must be a boolean or ISO date string")
    activation = date.fromisoformat(flag)
    if activation.isoformat() != flag:
        raise ValueError("Feature flag date must use YYYY-MM-DD")
    return (today if today is not None else datetime.now(timezone.utc).date()) >= activation
