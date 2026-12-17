"""One-time, conservative recovery of pruned download counts from manifests."""

from __future__ import annotations

import datetime as dt
import json
import re
from urllib.parse import unquote, urlparse

from ..core import actions, git

_MANIFEST = re.compile(r"^metadata/([a-z0-9]+(?:-[a-z0-9]+)*)/manifest\.json$")
_COMMIT = re.compile(r"^[0-9a-f]{40,64}$")


def snapshots(ref: str = "HEAD"):
    """Yield changed manifests newest-first from the checked-out releases history."""
    if git.run("rev-parse", "--is-shallow-repository").stdout.strip() == "true":
        raise ValueError("Download backfill requires full releases-branch history")
    history = git.run(
        "log", "--first-parent", "--root", "--raw", "--no-abbrev", "--no-renames",
        "--diff-filter=AMD", "--format=commit %H %cI", ref, "--", "metadata/*/manifest.json",
    ).stdout
    records = []
    seen = set()
    commit = committed_at = None
    for line in history.splitlines():
        if line.startswith("commit "):
            _, commit, committed_at = line.split()
            if not _COMMIT.fullmatch(commit):
                raise ValueError("Invalid historical commit ID")
        elif line.startswith(":"):
            fields, path = line.split("\t", 1)
            match = _MANIFEST.fullmatch(path)
            if match is None:
                continue
            raw = fields.split()
            blob = raw[3]
            if commit is None or not _COMMIT.fullmatch(blob):
                raise ValueError("Invalid historical manifest reference")
            # Keep occurrences for gap detection, but load each blob only once per batch.
            records.append((None if raw[4] == "D" else blob, commit, committed_at, match[1]))
    for offset in range(0, len(records), 128):
        batch = records[offset:offset + 128]
        ids = list(dict.fromkeys(record[0] for record in batch if record[0] is not None))
        blobs = dict(zip(ids, git.read_blobs(ids)))
        for blob, commit, committed_at, slug in batch:
            if blob is None:
                yield commit, committed_at, slug, {"manifest": {"slug": slug, "versions": []}}
                continue
            try:
                manifest = json.loads(blobs[blob])
            except (ValueError, UnicodeDecodeError):
                if blob not in seen:
                    actions.warning(f"Skipping malformed download history at {commit}:metadata/{slug}/manifest.json")
                    seen.add(blob)
                continue
            yield commit, committed_at, slug, manifest


def _observed_at(manifest: dict, fallback: str) -> str:
    value = manifest.get("generated_at")
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.utcoffset() == dt.timedelta(0):
            return value
    except (AttributeError, TypeError, ValueError):
        pass
    return dt.datetime.fromisoformat(fallback).astimezone(dt.timezone.utc).isoformat()


def recover(observations: list[dict]) -> dict:
    from .downloads import plugin_for_tag

    live_tags = {release["tag_name"] for release in observations}
    live_versions = {
        (slug, re.sub(r"-[0-9]+$", "", tag[len(slug) + 1:]).removeprefix("v"))
        for tag in live_tags if (slug := plugin_for_tag(tag)) is not None
    }
    recovered = {}
    previous_counts = {}
    fingerprints = {}
    seen = {}
    missing = {}
    ambiguous = set()
    for commit, committed_at, slug, document in snapshots():
        if not isinstance(document, dict):
            continue
        manifest = document.get("manifest")
        if not isinstance(manifest, dict) or manifest.get("slug", slug) != slug:
            continue
        versions = manifest.get("versions")
        if not isinstance(versions, list):
            continue
        present = set()
        for entry in versions:
            if not isinstance(entry, dict):
                continue
            version = entry.get("version")
            if not isinstance(version, str):
                continue
            tag = f"{slug}-{version}"
            # URLs retain the actual tag when manifest versions were canonicalized.
            url = entry.get("url")
            exact_tag = None
            if isinstance(url, str):
                parts = unquote(urlparse(url).path).rstrip("/").split("/")
                candidates = [parts[-1].removesuffix(".zip")]
                if len(parts) > 1:
                    candidates.append(parts[-2])
                exact_tag = next((value for value in candidates if plugin_for_tag(value) == slug), None)
                if exact_tag is not None:
                    tag = exact_tag
            if plugin_for_tag(tag) != slug:
                continue
            tag_version = tag[len(slug) + 1:]
            canonical = re.sub(r"-[0-9]+$", "", tag_version)
            if version.removeprefix("v") not in {tag_version.removeprefix("v"), canonical.removeprefix("v")}:
                continue
            present.add(tag)
            if tag in live_tags or (exact_tag is None and (slug, version.removeprefix("v")) in live_versions):
                continue
            if tag in missing.get(slug, set()):
                ambiguous.add(tag)
            count = entry.get("download_count")
            if type(count) is not int or count < 0:
                continue
            # Walking newest-first, an older larger counter suggests a reset/rebuild.
            if tag in previous_counts and count > previous_counts[tag]:
                ambiguous.add(tag)
            previous_counts[tag] = count
            for key in ("build_timestamp", "checksum_sha256", "commit_sha"):
                value = entry.get(key)
                if isinstance(value, str) and value:
                    identity = (tag, key)
                    if identity in fingerprints and fingerprints[identity] != value:
                        ambiguous.add(tag)
                    fingerprints[identity] = value
            records = recovered.setdefault(slug, {})
            if tag not in records or count > records[tag]["download_count"]:
                records[tag] = {"download_count": count, "source_commit": commit,
                                "observed_at": _observed_at(document, committed_at)}
        missing.setdefault(slug, set()).update(seen.get(slug, set()) - present)
        seen.setdefault(slug, set()).update(present)
    for slug, records in recovered.items():
        for tag in list(records):
            if tag in ambiguous or records[tag]["download_count"] == 0:
                if tag in ambiguous:
                    actions.warning(f"Skipping ambiguous rebuilt tag in download backfill: {tag}")
                del records[tag]
    return {slug: records for slug, records in recovered.items() if records}
