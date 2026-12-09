"""The documented YAML-compatible flat scalar subset for ledger entries."""

import json
import re
from datetime import date, datetime, timezone

MAX_COMMENT = 65_536
MAX_BLOCK = 8192


def expiry(value: str) -> datetime:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Expiry must be YYYY-MM-DD")
    return datetime.combine(date.fromisoformat(value), datetime.min.time(), timezone.utc)


def _scalar(value: str) -> str:
    if value.startswith('"'):
        parsed = json.loads(value)
        if not isinstance(parsed, str):
            raise ValueError("Expected a string")
    elif value.startswith("'"):
        if not re.fullmatch(r"'(?:[^']|'')*'", value):
            raise ValueError("Invalid single-quoted scalar")
        parsed = value[1:-1].replace("''", "'")
    else:
        if (any(c in value for c in "{}[]&*!|>#`\"'")
                or ": " in value or value in ("null", "~", "true", "false")
                or value.startswith(("-", "?", ":", "%", "@"))):
            raise ValueError("Unsupported plain scalar; use quotes")
        parsed = value
    if not parsed.strip() or len(parsed) > 2000 or any(ord(c) < 32 for c in parsed):
        raise ValueError("Empty, multiline or oversized scalar")
    return parsed


def parse_block(text: str) -> dict:
    fields = {}
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.fullmatch(r"(finding|expires|reason):[ \t]+(.+?)\s*", line)
        if not match or match[1] in fields:
            raise ValueError("Expected exactly three unique flat scalar fields")
        fields[match[1]] = _scalar(match[2])
    if set(fields) != {"finding", "expires", "reason"}:
        raise ValueError("Missing request fields")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[a-f0-9]{16,64}", fields["finding"]):
        raise ValueError("Invalid Finding ID or unchanged placeholder")
    expiry(fields["expires"])
    if "Explain why this specific usage is acceptable" in fields["reason"]:
        raise ValueError("Unchanged reason placeholder")
    return fields


def first_entry(comment: str) -> dict | None:
    if not isinstance(comment, str) or len(comment.encode()) > MAX_COMMENT:
        return None
    fence = None
    content = []
    yaml = False
    blocks = 0
    for line in comment.splitlines():
        if fence is None:
            match = re.fullmatch(r"(`{3,}|~{3,})([^`]*)", line)
            if match:
                fence = match[1]
                yaml = match[2].strip() == "yaml"
                content = []
                blocks += 1
                if blocks > 64:
                    return None
        elif re.fullmatch(re.escape(fence[0]) + "{" + str(len(fence)) + r",}\s*", line):
            if yaml:
                block = "\n".join(content)
                if len(block.encode()) <= MAX_BLOCK:
                    try:
                        return parse_block(block)
                    except (ValueError, TypeError):
                        pass
            fence = None
        else:
            content.append(line)
    return None
