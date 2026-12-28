"""One place for logging, so that nothing written ever carries a cookie or a password."""
import logging
import re
import sys
from urllib.parse import urlsplit

_secrets = set()


def hide(*values):
    """Register values (cookies) that must never appear in a log or an error message."""
    for value in values:
        value = str(value or "").strip().strip('"').strip("{}")
        if len(value) >= 8:
            _secrets.add(value)


def host(url):
    """Just the host of an address: paths and queries can carry tokens."""
    try:
        return urlsplit(url).hostname or "?"
    except ValueError:
        return "?"


def scrub(text):
    text = str(text)
    for value in _secrets:
        text = text.replace(value, "***")
    text = re.sub(r"(?i)\b(espn_s2|swid)=[^;\s'\"]+", r"\1=***", text)
    text = re.sub(r"\{?[0-9A-Fa-f]{8}-(?:[0-9A-Fa-f]{4}-){3}[0-9A-Fa-f]{12}\}?|%7B[0-9A-Fa-f-]{36}%7D", "***", text)
    # addresses keep their host and lose the rest
    return re.sub(r"(https?://)(?:[^/\s'\"@]*@)?([^/\s'\"?]+)[^\s'\"]*", r"\1\2/...", text)


class _Scrubbed(logging.Formatter):
    def format(self, record):
        return scrub(super().format(record))  # tracebacks included


def setup(debug=False):
    """Timestamped lines on stderr, which the plugin collects in server.log."""
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(_Scrubbed("%(asctime)s %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S"))
    log = logging.getLogger("ffs")
    log.handlers[:] = [handler]
    log.setLevel(logging.DEBUG if debug else logging.INFO)
    log.propagate = False
    return log
