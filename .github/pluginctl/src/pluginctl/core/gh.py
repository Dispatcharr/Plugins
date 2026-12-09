"""Thin wrapper over the ``gh`` CLI and the GitHub REST/GraphQL surface we use.

Every call shells out to ``gh`` (already authenticated on the runner via
``GH_TOKEN``), matching how the V1 scripts invoked it. Helpers return parsed
values and swallow errors the same way the ``|| true`` / ``2>/dev/null`` idioms
did in Bash, so callers keep the same permissive behavior.
"""

from __future__ import annotations

import json
import re
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Optional


def _run(args: list[str], check: bool = False, input_text: Optional[str] = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["gh", *args],
        check=check,
        capture_output=True,
        text=True,
        input=input_text,
    )


def api(endpoint: str, jq: Optional[str] = None, method: Optional[str] = None,
        fields: Optional[dict[str, str]] = None) -> Optional[str]:
    """``gh api <endpoint>`` returning stripped stdout, or None on failure."""
    args = ["api", endpoint]
    if method:
        args += ["-X", method]
    if jq:
        args += ["--jq", jq]
    for k, v in (fields or {}).items():
        args += ["-f", f"{k}={v}"]
    proc = _run(args)
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def collaborator_permission(owner: str, repo: str, user: str) -> str:
    """Return the collaborator permission string, or ``none`` (matches Bash)."""
    perm = api(f"repos/{owner}/{repo}/collaborators/{user}/permission",
               jq=".permission")
    return perm if perm else "none"


def has_write_access(owner: str, repo: str, user: str) -> bool:
    """True when the user has admin/maintain/write, mirroring has_write_access()."""
    return collaborator_permission(owner, repo, user) in ("admin", "maintain", "write")


def approval_permission(repository: str, user: str) -> bool | None:
    """Tri-state access check. Unknown never authorizes destructive moderation."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+(?:\[bot\])?", user):
        return None
    data = loads(api(f"repos/{repository}/collaborators/{user}/permission"))
    if not isinstance(data, dict) or not isinstance(data.get("permission"), str):
        return None
    return data["permission"] in ("admin", "maintain", "write")


def strict_api(endpoint: str, *, method: str = "GET", payload: dict | None = None):
    """JSON API for security decisions. Errors never become empty evidence."""
    args = ["api", endpoint, "--method", method]
    if payload is not None:
        args += ["--input", "-"]
    proc = _run(args, input_text=json.dumps(payload) if payload is not None else None)
    if proc.returncode:
        raise ValueError(f"GitHub {method} failed: {endpoint}")
    try:
        return json.loads(proc.stdout) if proc.stdout.strip() else None
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid GitHub JSON: {endpoint}") from exc


def strict_pages(endpoint: str, field: str | None = None) -> list[dict]:
    proc = _run(["api", endpoint, "--paginate", "--slurp"])
    if proc.returncode:
        raise ValueError(f"GitHub pagination failed: {endpoint}")
    pages = loads(proc.stdout)
    if not isinstance(pages, list) or not pages:
        raise ValueError("Incomplete or malformed paginated GitHub response")
    total = None
    if field:
        if not all(isinstance(page, dict) for page in pages):
            raise ValueError("Malformed GitHub collection")
        total = pages[0].get("total_count")
        if type(total) is not int or any(page.get("total_count") != total for page in pages):
            raise ValueError("GitHub collection changed during pagination; retry")
        pages = [page.get(field) for page in pages]
    if not all(isinstance(page, list) for page in pages):
        raise ValueError("Malformed GitHub pages")
    entries = [entry for page in pages for entry in page]
    if not all(isinstance(entry, dict) for entry in entries):
        raise ValueError("Malformed GitHub entry")
    if field and (len(entries) != total or any(type(entry.get("id")) is not int for entry in entries)
                  or len({entry["id"] for entry in entries}) != total):
        raise ValueError("Incomplete or duplicate GitHub collection")
    return entries


def graphql(query: str, f_fields: Optional[dict[str, str]] = None,
            F_fields: Optional[dict[str, str]] = None, jq: Optional[str] = None) -> Optional[str]:
    args = ["api", "graphql", "-f", f"query={query}"]
    for k, v in (f_fields or {}).items():
        args += ["-f", f"{k}={v}"]
    for k, v in (F_fields or {}).items():
        args += ["-F", f"{k}={v}"]
    if jq:
        args += ["--jq", jq]
    proc = _run(args)
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def pr_comment(pr_number: str, body: str) -> int:
    """``gh pr comment``: returns the exit code (report.sh keys off it)."""
    return _run(["pr", "comment", str(pr_number), "--body", body]).returncode


def pr_close(pr_number: str) -> int:
    return _run(["pr", "close", str(pr_number)]).returncode


def pr_comment_repo(pr_number: str, repo: str, body: str) -> int:
    return _run(["pr", "comment", str(pr_number), "--repo", repo, "--body", body]).returncode


def pr_edit_label(pr_number: str, label: str, add: bool) -> int:
    flag = "--add-label" if add else "--remove-label"
    return _run(["pr", "edit", str(pr_number), flag, label]).returncode


def label_create(name: str, color: str, description: str, repo: str) -> int:
    """Create or reconcile a label without affecting unrelated repository labels."""
    return _run(["label", "create", name, "--color", color,
                 "--description", description, "--force", "--repo", repo]).returncode


def repository_labels(repo: str) -> Optional[list[dict]]:
    """Read the complete label catalog, never confusing an error with no labels."""
    proc = _run(["api", f"repos/{repo}/labels?per_page=100", "--paginate", "--slurp"])
    if proc.returncode != 0:
        return None
    try:
        pages = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None
    if not isinstance(pages, list) or not pages or not all(isinstance(page, list) for page in pages):
        return None
    labels = []
    seen = set()
    for page in pages:
        for label in page:
            if (not isinstance(label, dict)
                    or not {"name", "color", "description"} <= label.keys()
                    or not isinstance(label["name"], str) or not label["name"]
                    or not isinstance(label["color"], str)
                    or not re.fullmatch(r"[0-9a-fA-F]{6}", label["color"])
                    or not (label["description"] is None or isinstance(label["description"], str))):
                return None
            key = label["name"].casefold()
            if key in seen:
                return None
            seen.add(key)
            labels.append(label)
    return labels


def label_edit(name: str, new_name: str, color: str, description: str, repo: str) -> int:
    """Update only a managed label whose name, color, or description differs."""
    return _run(["label", "edit", name, "--name", new_name, "--color", color,
                 "--description", description, "--repo", repo]).returncode


def pr_view_json(pr_number: str, fields: str, jq: Optional[str] = None,
                 repo: Optional[str] = None) -> Optional[str]:
    args = ["pr", "view", str(pr_number), "--json", fields]
    if jq:
        args += ["--jq", jq]
    if repo:
        args += ["--repo", repo]
    proc = _run(args)
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def loads(text: Optional[str]) -> Any:
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


# ---- GitHub Releases helpers (publish / yank / cleanup) ---------------------
def release_exists(tag: str, repo: str) -> bool:
    return _run(["release", "view", tag, "--repo", repo]).returncode == 0


def release_list_tags(repo: str, limit: int = 500) -> list[str]:
    return [release["tag"] for release in release_list(repo, limit)]


def release_list(repo: str, limit: int = 500) -> list[dict[str, object]]:
    """Return release tags with GitHub's authoritative prerelease flag."""
    proc = _run(["release", "list", "--repo", repo, "--json", "tagName,isPrerelease", "--limit", str(limit)])
    if proc.returncode != 0:
        return []
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return []
    return [
        {"tag": entry["tagName"], "prerelease": bool(entry.get("isPrerelease"))}
        for entry in data if isinstance(entry, dict) and entry.get("tagName")
    ]


def _release_pages(endpoint: str) -> list[dict]:
    return strict_pages(endpoint)


def _release_inventory(repo: str) -> list[dict]:
    releases = _release_pages(f"repos/{repo}/releases?per_page=100")
    seen_releases: set[int] = set()
    seen_tags: set[str] = set()
    for release in releases:
        release_id = release.get("id")
        if type(release_id) is not int or release_id <= 0 or release_id in seen_releases:
            raise ValueError("Invalid or duplicate release ID")
        seen_releases.add(release_id)
        if (not isinstance(release.get("tag_name"), str) or not release["tag_name"]
                or release["tag_name"] in seen_tags):
            raise ValueError("Missing release tag")
        seen_tags.add(release["tag_name"])
    return releases


def release_inventory(repo: str) -> list[dict]:
    """Return a complete, validated inventory without fetching assets."""
    releases = _release_inventory(repo)
    if any(type(release.get("prerelease")) is not bool for release in releases):
        raise ValueError("Invalid release prerelease flag")
    return [{"tag": release["tag_name"], "prerelease": release["prerelease"]}
            for release in releases]


def release_download_observations(repo: str) -> list[dict]:
    """Fetch complete accounting data, raising instead of treating failures as zero."""
    from . import actions

    started = time.monotonic()
    releases = _release_inventory(repo)
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(_release_pages,
                   f"repos/{repo}/releases/{release['id']}/assets?per_page=100")
                   for release in releases]
        try:
            assets_by_release = [future.result() for future in futures]
        except BaseException:
            for future in futures:
                future.cancel()
            raise
    seen_assets: set[int] = set()
    for release, assets in zip(releases, assets_by_release):
        # The embedded assets array has no pagination contract. Enumerate it explicitly.
        release["assets"] = assets
        for asset in release["assets"]:
            asset_id, count = asset.get("id"), asset.get("download_count")
            if (type(asset_id) is not int or asset_id <= 0 or asset_id in seen_assets
                    or type(count) is not int or count < 0):
                raise ValueError("Invalid or duplicate download asset")
            seen_assets.add(asset_id)
    actions.log(f"Download collection: 1 release enumeration, {len(releases)} asset enumerations "
                f"in {time.monotonic() - started:.2f}s (each may include multiple pages)")
    return releases


def release_download_counts(repo: str) -> dict[str, int]:
    """Return GitHub Release asset download totals keyed by release tag.

    ``gh api --paginate --slurp`` produces one JSON array containing all REST
    response pages. Failures deliberately produce an empty mapping so manifest
    generation retains the existing permissive GitHub API behavior.
    """
    proc = _run([
        "api", f"repos/{repo}/releases?per_page=100", "--paginate", "--slurp",
    ])
    if proc.returncode != 0:
        return {}
    try:
        pages = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {}
    if not isinstance(pages, list):
        return {}

    counts: dict[str, int] = {}
    for page in pages:
        if not isinstance(page, list):
            continue
        for release in page:
            if not isinstance(release, dict):
                continue
            tag = release.get("tag_name")
            if not isinstance(tag, str) or not tag:
                continue
            total = 0
            assets = release.get("assets")
            if isinstance(assets, list):
                for asset in assets:
                    if not isinstance(asset, dict):
                        continue
                    try:
                        total += max(0, int(asset.get("download_count", 0)))
                    except (TypeError, ValueError):
                        continue
            counts[tag] = total
    return counts


def release_create(tag: str, repo: str, title: str, notes: str, asset: str,
                   prerelease: bool = False) -> int:
    args = ["release", "create", tag, "--repo", repo, "--title", title, "--notes", notes]
    if prerelease:
        args.append("--prerelease")
    args.append(asset)
    return _run(args).returncode


def pages_url(repo: str) -> str:
    """GitHub Pages site URL for the repo, or an empty string when unavailable."""
    return api(f"repos/{repo}/pages", jq=".html_url // empty") or ""


def release_delete(tag: str, repo: str, cleanup_tag: bool = True) -> int:
    args = ["release", "delete", tag, "--repo", repo, "--yes"]
    if cleanup_tag:
        args.append("--cleanup-tag")
    return _run(args).returncode


def pr_list(repo: str, state: str, fields: str, jq: Optional[str] = None,
            search: Optional[str] = None, limit: int = 30) -> Optional[str]:
    args = ["pr", "list", "--repo", repo, "--state", state, "--json", fields]
    if search:
        args += ["--search", search]
    args += ["--limit", str(limit)]
    if jq:
        args += ["--jq", jq]
    proc = _run(args)
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def pr_files(pr_number: str, repo: str) -> Optional[list[str]]:
    """Return changed paths for a PR, or ``None`` when GitHub cannot provide them."""
    data = loads(api(f"repos/{repo}/pulls/{pr_number}/files?per_page=100"))
    if not isinstance(data, list):
        return None
    return [entry["filename"] for entry in data if isinstance(entry, dict) and entry.get("filename")]


def pr_merge_squash(pr: str, repo: str, delete_branch: bool = False, *,
                    expected_head_sha: str) -> int:
    return _run(["pr", "merge", str(pr), "--repo", repo, "--squash",
                 "--match-head-commit", expected_head_sha,
                 f"--delete-branch={str(delete_branch).lower()}"]).returncode


def issue_comments(repo: str, number: str) -> Optional[list[dict]]:
    proc = _run(["api", "--paginate", "--slurp", f"repos/{repo}/issues/{number}/comments?per_page=100"])
    if proc.returncode != 0:
        return None
    pages = loads(proc.stdout)
    if not isinstance(pages, list) or not all(isinstance(page, list) for page in pages):
        return None
    return [comment for page in pages for comment in page if isinstance(comment, dict)]


def update_issue_comment(repo: str, comment_id: str, body: str) -> bool:
    return _run(["api", "--method", "PATCH", f"repos/{repo}/issues/comments/{comment_id}",
                 "-f", f"body={body}"]).returncode == 0


def issue_comment(issue: str, repo: str, body: str) -> int:
    return _run(["issue", "comment", str(issue), "--repo", repo, "--body", body]).returncode


def issue_close(issue: str, repo: str, reason: str = "completed") -> int:
    return _run(["issue", "close", str(issue), "--repo", repo, "--reason", reason]).returncode


def pr_create(repo: str, base: str, head: str, title: str, body: str,
              labels: Optional[list[str]] = None) -> Optional[str]:
    args = ["pr", "create", "--repo", repo, "--base", base, "--head", head,
            "--title", title, "--body", body]
    for label in (labels or []):
        args += ["--label", label]
    proc = _run(args)
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def commit_pull_number(repo: str, sha: str) -> tuple[Optional[str], Optional[str]]:
    """The first PR associated with a commit, as (number, html_url) or (None, None)."""
    out = api(f"repos/{repo}/commits/{sha}/pulls",
              jq='.[0] | {number: .number, url: .html_url}')
    data = loads(out) or {}
    number = data.get("number")
    return (str(number) if number else None, data.get("url"))
