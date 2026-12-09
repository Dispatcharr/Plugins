"""Persistent asset accounting and daily observed download trends."""

from __future__ import annotations

import copy
import datetime as dt
import json
import os
from pathlib import Path
import re

from ..core import actions, gh, git
from . import download_history

LEDGER = Path("metadata/_download_ledger.json")
WINDOWS = {"7d": 7, "30d": 30, "90d": 90, "1y": 365}
_TAG = re.compile(
    r"^([a-z0-9]+(?:-[a-z0-9]+)*)-"
    r"(v?\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?)$")
_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def plugin_for_tag(tag: str) -> str | None:
    match = _TAG.fullmatch(tag)
    return match[1] if match else None


def timestamp() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="microseconds")


def _time(value: str) -> dt.datetime:
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() != dt.timedelta(0):
        raise ValueError("Download timestamps must use UTC")
    return parsed


def _count(value) -> int:
    if type(value) is not int or value < 0:
        raise ValueError("Download counts must be nonnegative integers")
    return value


def validate(data: dict, repository: str) -> None:
    """Fail closed on corrupt or foreign ledgers rather than discarding history."""
    try:
        if data["schema_version"] != 1 or data["repository"] != repository:
            raise ValueError("Unsupported or foreign download ledger")
        _time(data["observed_at"])
        asset_ids = set()
        for slug, plugin in data["plugins"].items():
            if not _SLUG.fullmatch(slug):
                raise ValueError("Invalid statistics slug")
            _time(plugin["baseline"]["observed_at"])
            _count(plugin["baseline"]["total"])
            for tag, record in plugin.get("historical", {}).items():
                if plugin_for_tag(tag) != slug or not re.fullmatch(r"[0-9a-f]{40,64}", record["source_commit"]):
                    raise ValueError("Invalid recovered download provenance")
                _count(record["download_count"])
                _time(record["observed_at"])
            for day, point in plugin["daily"].items():
                if _time(point["observed_at"]).date().isoformat() != day:
                    raise ValueError("Invalid daily observation date")
                _count(point["total"])
            for release_id, release in plugin["releases"].items():
                if not release_id.isdigit() or int(release_id) <= 0 or not release["tag"]:
                    raise ValueError("Invalid stored release")
                for asset_id, count in release["assets"].items():
                    if not asset_id.isdigit() or int(asset_id) <= 0 or asset_id in asset_ids:
                        raise ValueError("Invalid stored asset")
                    asset_ids.add(asset_id)
                    _count(count)
            points = [plugin["baseline"], *[plugin["daily"][d] for d in sorted(plugin["daily"])]]
            if any(_time(a["observed_at"]) > _time(b["observed_at"])
                   or a["total"] > b["total"] for a, b in zip(points, points[1:])):
                raise ValueError("Download history must be monotonic")
            if not plugin["daily"] or points[-1]["total"] != total(plugin):
                raise ValueError("Download history disagrees with ledger")
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("Invalid download ledger") from exc


def load(repository: str) -> dict:
    if not LEDGER.exists():
        return {"schema_version": 1, "repository": repository,
                "observed_at": timestamp(), "plugins": {}}
    data = json.loads(LEDGER.read_text(encoding="utf-8"))
    validate(data, repository)
    return data


def total(plugin: dict) -> int:
    return (sum(sum(release["assets"].values()) for release in plugin["releases"].values())
            + sum(record["download_count"] for record in plugin.get("historical", {}).values()))


def statistics(plugin: dict) -> dict:
    """Show observed growth within each window, including partial history."""
    end = max(plugin["daily"].values(), key=lambda point: _time(point["observed_at"]))
    end_date = _time(end["observed_at"]).date()
    result = {}
    for key, days in WINDOWS.items():
        boundary = (end_date - dt.timedelta(days=days)).isoformat()
        points = [point for day, point in plugin["daily"].items() if day >= boundary]
        if _time(plugin["baseline"]["observed_at"]).date().isoformat() > boundary:
            points.append(plugin["baseline"])
        start = min(points, key=lambda point: _time(point["observed_at"]))
        result[key] = end["total"] - start["total"]
    return result


def merge(data: dict, observations: list[dict], observed_at: str, slugs: set[str]) -> dict:
    data = copy.deepcopy(data)
    if _time(observed_at) < _time(data["observed_at"]):
        raise ValueError("Download observation precedes stored history")
    slugs = slugs | set(data["plugins"])
    for release in observations:
        tag = release["tag_name"]
        slug = plugin_for_tag(tag)
        if slug is None:
            continue
        if not _SLUG.fullmatch(slug):
            raise ValueError("Invalid plugin release slug")
        # Parse the version suffix rather than matching potentially ambiguous prefixes.
        slugs.add(slug)
        plugin = data["plugins"].setdefault(slug, {"releases": {}, "daily": {}})
        stored = plugin["releases"].setdefault(str(release["id"]), {"tag": tag, "assets": {}})
        for asset in release["assets"]:
            asset_id, count = str(asset["id"]), _count(asset["download_count"])
            previous = stored["assets"].get(asset_id, 0)
            if count < previous:
                actions.warning(f"Download counter regressed for asset {asset_id}; retaining {previous}")
            stored["assets"][asset_id] = max(previous, count)
    for slug in sorted(slugs):
        plugin = data["plugins"].setdefault(slug, {"releases": {}, "daily": {}})
        point = {"observed_at": observed_at, "total": total(plugin)}
        plugin.setdefault("baseline", point.copy())
        plugin["daily"][_time(observed_at).date().isoformat()] = point
    data["observed_at"] = observed_at
    validate(data, data["repository"])
    return data


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def save(data: dict) -> None:
    _write(LEDGER, data)


def collect(repository: str) -> dict:
    bootstrap = not LEDGER.exists()
    data = load(repository)
    observations = gh.release_download_observations(repository)
    if bootstrap:
        recovered = download_history.recover(observations)
        for slug, records in recovered.items():
            data["plugins"][slug] = {"releases": {}, "daily": {}, "historical": records}
        recovered_count = sum(record["download_count"]
                              for records in recovered.values() for record in records.values())
        actions.log(f"Download bootstrap recovered {recovered_count} downloads from pruned tags "
                    f"across {len(recovered)} plugins")
    slugs = {path.name for root in ("plugins", "metadata")
             for path in Path(root).glob("*") if path.is_dir() and _SLUG.fullmatch(path.name)}
    data = merge(data, observations, timestamp(), slugs)
    save(data)
    return {"ledger": data, "counts": {release["tag_name"]: sum(
        asset["download_count"] for asset in release["assets"]) for release in observations}}


def checkpoint() -> None:
    """Automation-only checkpoint. A rejected push must prevent release deletion."""
    path = str(LEDGER)
    git.run("add", "--", path)
    if git.run("diff", "--cached", "--quiet", "--", path, check=False).returncode:
        git.run("commit", "--only", "-m", "chore(stats): checkpoint download observations", "--", path)
    # Push even on a retry with no local diff: the preceding push might have failed.
    git.run("push", "origin", "HEAD:refs/heads/releases")


def delete_release(tag: str, repository: str) -> int:
    return delete_releases([tag], repository)


def delete_releases(tags: list[str], repository: str, download_context: dict | None = None) -> int:
    """Checkpoint once for a deletion batch, avoiding a full scan per version."""
    if not tags:
        return 0
    context = collect(repository)
    for tag in tags:
        if tag not in context["counts"]:
            raise ValueError(f"Cannot checkpoint missing release {tag}")
        if not _TAG.fullmatch(tag):
            raise ValueError(f"Cannot account for non-versioned release {tag}")
    checkpoint()
    if download_context is not None:
        download_context.update(context)
    for tag in tags:
        if gh.release_delete(tag, repository) != 0:
            actions.error(f"Could not delete release {tag}")
            return 1
    return 0
