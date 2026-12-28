"""Fetch fantasy team logos for the score screens."""
import io
import ipaddress
import logging
import os
import socket
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from PIL import Image, UnidentifiedImageError

import logs

MAX_BYTES, SIZE = 4_000_000, 430
UPLOADS = ""  # Dispatcharr's logos folder; server.py sets it from the config
_cache = {}
_failed = set()  # addresses already reported
log = logging.getLogger("ffs.logos")


def _check(url):
    """Logo addresses are typed in by league members, so only fetch from public https hosts."""
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise ValueError("not https")
    for info in socket.getaddrinfo(parts.hostname, parts.port or 443):
        if not ipaddress.ip_address(info[4][0]).is_global:
            raise ValueError("not a public address")


class _Redirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def load(data):
    img = Image.open(io.BytesIO(data))
    if img.width * img.height > 16_000_000:
        raise ValueError("too large")
    img = img.convert("RGBA")
    scale = SIZE / max(img.size)
    img = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.LANCZOS)
    return img


def small(url, size=46, uploads=False):
    """Full-strength logo that fits a size x size box, or None."""
    img = get(url, uploads)
    if img is None:
        return None
    img = img.copy()
    img.thumbnail((size, size), Image.LANCZOS)
    return img


def load_file(name):
    if not UPLOADS:
        raise ValueError("logos folder not known")
    path = os.path.realpath(os.path.join(UPLOADS, name))
    if not path.startswith(os.path.realpath(UPLOADS) + os.sep):
        raise ValueError("outside the logos folder")
    with open(path, "rb") as f:
        return load(f.read(MAX_BYTES))


def _report(url, error):
    if url not in _failed:
        _failed.add(url)
        name = logs.host(url) if "//" in url else os.path.basename(url)
        log.warning("cannot use the logo from %s: %s %s", name, type(error).__name__, logs.scrub(error))


def get(url, uploads=False):
    """Logo, or None if there is none or Pillow cannot read it (SVG, for one).

    uploads: the value is the owner's own setting and may name a file on the Logos page. Team logos come
    from league members through ESPN, so they are web addresses only.
    """
    if not url:
        return None
    if url not in _cache:
        try:
            if uploads and not url.startswith("http"):  # a picture uploaded in Dispatcharr's Logos page
                _cache[url] = load_file(url)
                return _cache[url]
            _check(url)
            req = Request(url, headers={"User-Agent": "Mozilla/5.0 (FantasyScoreboard)"})
            with build_opener(_Redirects).open(req, timeout=10) as r:
                data = r.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise ValueError("too large")
            _cache[url] = load(data)
        except UnidentifiedImageError as e:  # not a picture Pillow reads (SVG, for one): don't fetch it again
            _report(url, e)
            _cache[url] = None
        except OSError as e:
            _report(url, e)
            return None  # network trouble; try again next refresh
        except Exception as e:
            _report(url, e)
            _cache[url] = None
    return _cache[url]
