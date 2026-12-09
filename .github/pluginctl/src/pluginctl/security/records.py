"""Ledger lifecycle and pure occurrence-level approval evaluation."""

from datetime import datetime, timezone

from .fingerprints import digest
from .entries import expiry
from .inventory import references


def now() -> datetime:
    return datetime.now(timezone.utc)


def active(record: dict, at: datetime | None = None) -> bool:
    try:
        return record["state"] == "active" and expiry(record["expires"]) > (at or now())
    except (KeyError, TypeError, ValueError):
        return False


def evaluate(inventory: dict, records: list[dict], *, ledger_node: str, bot_id: int,
             at: datetime | None = None) -> dict:
    """Pure occurrence-level accounting. Raw severity and reasons are unchanged."""
    approved_references = {
        record["finding"]: record["finding_digest"] for record in records
        if active(record, at) and record.get("ledger_node") == ledger_node
        and record.get("bot_id") == bot_id
    }
    detected, approved, pending = [], [], []
    for finding in inventory["findings"]:
        if not finding["review_reasons"]:
            continue
        detected.append(finding)
        if (finding["eligible"] and inventory["complete"]
                and any(approved_references.get(alias) == finding["digest"] for alias in references(finding))
                and finding["digest"] == digest(finding["identity"])):
            approved.append(finding)
        else:
            pending.append(finding)
    return {"detected": detected, "approved": approved, "pending": pending}
