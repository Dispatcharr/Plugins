"""Publish orchestrator (port of run.sh).

Clones the repo, sets up the releases branch, runs the build/cleanup/manifest/readme
phases, then commits and pushes, skipping commits whose only diff is timestamp
noise. Validated end to end in a fork per the rollout plan; the phase logic it
calls is unit-tested individually.
"""

from __future__ import annotations

import os
import json
import subprocess
import tempfile
import time
from contextlib import contextmanager

from ..core import actions
from ..core.git import configure_identity, run as _git
from . import cleanup, downloads, manifest, readmes, zips

RELEASES_BRANCH = "releases"
MAX_VERSIONED_ZIPS = 10
RELEASES_BRANCH_VERSION = "3"


@contextmanager
def _phase(name: str):
    started = time.monotonic()
    try:
        yield
    except BaseException:
        actions.log(f"{name} failed after {time.monotonic() - started:.2f}s")
        raise
    else:
        actions.log(f"{name} finished in {time.monotonic() - started:.2f}s")


def _timed_result(name, function, *args, **kwargs):
    with _phase(name):
        result = function(*args, **kwargs)
        if isinstance(result, int) and result != 0:
            actions.log(f"{name} returned {result}")
        return result


def run(source_branch: str) -> int:
    repository = os.environ["GITHUB_REPOSITORY"]
    token = os.environ["GITHUB_TOKEN"]
    app_slug = os.environ.get("APP_SLUG", "")
    force_rebuild = os.environ.get("FORCE_REBUILD", "false") == "true"
    force_plugin = os.environ.get("FORCE_REBUILD_PLUGIN", "")
    remote = f"https://x-access-token:{token}@github.com/{repository}.git"

    actions.log(f"Publishing plugins from {source_branch} to {RELEASES_BRANCH}")

    workdir = tempfile.mkdtemp()
    build_meta_dir = tempfile.mkdtemp()
    start_cwd = os.getcwd()
    try:
        with _phase("Checkout and setup"):
            _git("clone", "--no-checkout", remote, f"{workdir}/repo")
            os.chdir(f"{workdir}/repo")
            configure_identity(app_slug)
            _setup_releases_branch(repository, source_branch, token, remote,
                                   force_rebuild, force_plugin)

            # Clean regenerated top-level artifacts and fetch source plugins.
            for f in ("manifest.json", "README.md"):
                if os.path.exists(f):
                    os.remove(f)
            _git("fetch", "origin", source_branch)
            _git("checkout", f"origin/{source_branch}", "--", "plugins",
                 ".github/pluginctl/registry-messages.json")
            os.makedirs("zips", exist_ok=True)

            if not force_rebuild:
                current = _read("REPO_VER")
                if current != RELEASES_BRANCH_VERSION:
                    actions.error("Releases branch version mismatch.")
                    actions.error(f"  Expected : {RELEASES_BRANCH_VERSION}")
                    actions.error(f"  Found    : {current or '(none - migration not run)'}")
                    actions.error("Run the 'Migrate Releases to GitHub Releases' workflow first, then re-run.")
                    return 1

        actions.log("\n=== Building ZIPs ===")
        rc = _timed_result("ZIP building", zips.run, source_branch, repository, build_meta_dir)
        if rc != 0:
            return rc
        # Save observations even when there are no releases to prune.
        context = _timed_result("Statistics collection", downloads.collect, repository)
        actions.log("\n=== Cleaning up old releases ===")
        rc = _timed_result("Cleanup", cleanup.run, repository, MAX_VERSIONED_ZIPS, context)
        if rc != 0:
            return rc
        context["ledger"] = downloads.load(repository)
        actions.log("\n=== Generating manifests ===")
        rc = _timed_result("Manifest generation and signing", manifest.generate,
                           source_branch, RELEASES_BRANCH, repository, build_meta_dir,
                           download_context=context)
        if rc != 0:
            return rc
        actions.log("\n=== Generating per-plugin READMEs ===")
        _timed_result("Plugin READMEs", readmes.generate_plugin_readmes, source_branch, repository)
        actions.log("\n=== Generating releases README ===")
        _timed_result("Releases README", readmes.generate_releases_readme,
                      source_branch, RELEASES_BRANCH, repository)

        return _timed_result("Commit, push and notifications",
                             _commit_and_push, repository, source_branch, remote)
    finally:
        os.chdir(start_cwd)
        subprocess.run(["rm", "-rf", workdir, build_meta_dir], check=False)


def _setup_releases_branch(repository, source_branch, token, remote,
                           force_rebuild, force_plugin) -> None:
    from ..core import gh
    branch_exists = _git("ls-remote", "--exit-code", "--heads", "origin",
                         RELEASES_BRANCH, check=False).returncode == 0
    if branch_exists:
        _checkout_existing()
    else:
        _orphan_init()
    downloads.load(repository)

    if force_rebuild and force_plugin:
        actions.log(f"Targeted force rebuild: deleting GitHub Releases for {force_plugin}")
        tags = [tag for tag in gh.release_list_tags(repository)
                if downloads.plugin_for_tag(tag) == force_plugin]
        if downloads.delete_releases(tags, repository) != 0:
            raise RuntimeError(f"Could not delete releases for {force_plugin}")
        mf = f"metadata/{force_plugin}/manifest.json"
        if os.path.exists(mf):
            os.remove(mf)
    elif force_rebuild:
        actions.log(f"Force rebuild requested: rebuilding releases while retaining download history.")
        _git("fetch", "origin", source_branch, check=False)
        _git("checkout", f"origin/{source_branch}", "--", "plugins", check=False)
        if os.path.isdir("plugins"):
            import glob
            names = {os.path.basename(path.rstrip("/")) for path in glob.glob("plugins/*/")}
            tags = [tag for tag in gh.release_list_tags(repository)
                    if downloads.plugin_for_tag(tag) in names]
            if downloads.delete_releases(tags, repository) != 0:
                raise RuntimeError("Could not delete releases for rebuild")
            subprocess.run(["rm", "-rf", "plugins"], check=False)
        # Rebuild generated metadata in place. Never orphan away statistics/history.
        if os.path.isdir("metadata"):
            import shutil
            for entry in os.scandir("metadata"):
                if entry.path == str(downloads.LEDGER):
                    continue
                if entry.is_dir(follow_symlinks=False):
                    shutil.rmtree(entry.path)
                else:
                    os.remove(entry.path)


def _orphan_init(message: str = f"Initialize {RELEASES_BRANCH} branch") -> None:
    _git("checkout", "--orphan", RELEASES_BRANCH)
    _git("rm", "-rf", ".", check=False)
    _git("commit", "--allow-empty", "-m", message)


def _checkout_existing() -> None:
    _git("checkout", RELEASES_BRANCH)
    _git("pull", "--ff-only", "origin", RELEASES_BRANCH)


def _commit_and_push(repository, source_branch, remote) -> int:
    actions.log("\n=== Committing ===")
    subprocess.run(["rm", "-rf", "plugins"], check=False)
    _git("rm", "-rf", "--cached", "plugins", check=False)
    # The source-branch message feed is checked out only to build manifest.json.
    # It must never become a release-branch artifact, including when a prior
    # publisher accidentally staged or committed it.
    _git("rm", "-r", "--cached", "--ignore-unmatch", ".github", check=False)
    subprocess.run(["rm", "-rf", ".github"], check=False)
    with open("REPO_VER", "w", encoding="utf-8") as fh:
        fh.write(RELEASES_BRANCH_VERSION + "\n")
    _git("add", "metadata", "manifest.json", "README.md", "REPO_VER")

    if _git("diff", "--cached", "--quiet", check=False).returncode == 0:
        actions.log("No changes to commit.")
        return 0

    if _only_timestamps():
        actions.log("No meaningful changes (only timestamps updated) - skipping commit.")
        return 0

    source_commit = _git("rev-parse", "--short", f"origin/{source_branch}").stdout.strip()
    plugin_list = ""
    changed = _read("changed_plugins.txt")
    if changed.strip():
        plugin_list = "\n\n" + "\n".join(f"- {line}" for line in changed.splitlines() if line)
    _git("commit", "-m", f"Publish plugin updates from {source_branch}\n\n"
         f"Source commit: {source_commit}{plugin_list}")
    _git("push", remote, RELEASES_BRANCH)
    actions.log(f"Successfully published to {RELEASES_BRANCH}")
    _emit_published(repository, changed, source_branch)
    return 0


def _emit_published(repository: str, changed: str, source_branch: str) -> None:
    """Emit one plugin.published event per changed plugin (best-effort, concurrent).

    Deliveries are independent and already non-fatal, so they run in parallel
    rather than serializing one 15s timeout per plugin on the publish path.
    """
    from concurrent.futures import ThreadPoolExecutor

    from ..integrations import webhooks
    actor = os.environ.get("GITHUB_ACTOR", "")
    source_sha = _git("rev-parse", f"origin/{source_branch}", check=False).stdout.strip()
    from ..core import gh, release_links
    payloads = []
    for line in changed.splitlines():
        if "@" not in line:
            continue
        plugin_key, _, version = line.partition("@")
        plugin = plugin_key.replace("_", "-")
        commit_sha = ""
        release_versions = []
        try:
            with open(f"metadata/{plugin}/manifest.json", encoding="utf-8") as fh:
                release_versions = (json.load(fh).get("manifest") or {}).get("versions") or []
            commit_sha = next((str(entry.get("commit_sha") or "") for entry in release_versions
                               if str(entry.get("version")) == version), "")
        except (OSError, ValueError):
            pass
        pr_number, pr_url = gh.commit_pull_number(repository, commit_sha) if commit_sha else (None, None)
        payload = webhooks.plugin_published(plugin, version, pr_number, actor)
        tag = f"{plugin}-{version}"
        payload["release_url"] = f"https://github.com/{repository}/releases/tag/{tag}"
        asset_url = f"https://github.com/{repository}/releases/download/{tag}/{tag}.zip"
        plugin_manifest = release_links.plugin_at(commit_sha, plugin) or {}
        payload["description"] = str(plugin_manifest.get("description") or "")
        payload["author"] = str(plugin_manifest.get("author") or "unknown")
        links = []
        resolved_links = release_links.source_links(repository, plugin, commit_sha)
        if resolved_links.current_url:
            links.append(f"[{resolved_links.current_label}]({resolved_links.current_url})")
        if resolved_links.compare_url:
            links.append(f"[{resolved_links.compare_label}]({resolved_links.compare_url})")
        if pr_number and pr_url:
            links.append(f"[#{pr_number}]({pr_url})")
        payload["metadata"] = "-# " + " · ".join(links)
        attachment = f"{plugin}-{version}.zip"
        attachment_path = f"/tmp/{attachment}"
        if os.path.isfile(attachment_path):
            payload["attachment_filename"] = attachment
            payload["attachment_path"] = attachment_path
        for ext in ("png", "svg", "jpg", "webp"):
            path = f"plugins/{plugin}/logo.{ext}"
            if source_sha and _git("cat-file", "-e", f"origin/{source_branch}:{path}", check=False).returncode == 0:
                payload["logo_url"] = f"https://raw.githubusercontent.com/{repository}/{source_sha}/{path}"
                break
        payloads.append(payload)
    if not payloads:
        return
    with ThreadPoolExecutor(max_workers=min(8, len(payloads))) as pool:
        for payload in payloads:
            pool.submit(webhooks.emit, "plugin.published", payload)
    webhooks.emit_discord("plugin.published", {"releases": payloads}, repository=repository)
    for payload in payloads:
        path = payload.get("attachment_path")
        if path:
            try:
                os.remove(path)
            except OSError:
                pass


def _only_timestamps() -> bool:
    """True when the staged diff is only README timestamp / manifest generated_at noise."""
    names = _git("diff", "--cached", "--name-only").stdout.splitlines()
    for changed_file in names:
        if changed_file == "README.md":
            if _strip_lines(":README.md", "*Last updated:") != \
               _strip_lines("HEAD:README.md", "*Last updated:"):
                return False
        elif changed_file == "manifest.json":
            if _strip_lines(":manifest.json", '"generated_at"') != \
               _strip_lines("HEAD:manifest.json", '"generated_at"'):
                return False
        else:
            return False
    return True


def _strip_lines(ref: str, needle: str) -> str:
    out = _git("show", ref, check=False).stdout
    return "\n".join(ln for ln in out.splitlines() if needle not in ln)


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return ""
