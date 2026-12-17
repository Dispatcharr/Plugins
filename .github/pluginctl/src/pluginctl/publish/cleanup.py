"""Remove releases for deleted plugins and prune old versions (port of cleanup.sh).

Runs from the releases-branch checkout directory.
"""

from __future__ import annotations

import glob
import json
import os
import shutil

from ..core import actions, gh
from ..core.version import versioned_tags
from . import downloads


def run(repository: str, max_versioned_zips: int = 10, download_context: dict | None = None) -> int:
    releases = gh.release_list(repository)
    all_tags = [str(release["tag"]) for release in releases]
    deletions = []
    removed_metadata = []

    # Remove releases for deleted plugins (guarded on zips/ existing, as in Bash).
    if os.path.isdir("zips"):
        for release_dir in sorted(glob.glob("metadata/*/")):
            plugin_name = os.path.basename(release_dir.rstrip("/"))
            if not os.path.isdir(f"plugins/{plugin_name}"):
                actions.log(f"  Removing deleted plugin releases: {plugin_name}")
                for tag in [t for t in all_tags if downloads.plugin_for_tag(t) == plugin_name]:
                    actions.log(f"    Deleting release {tag}")
                    deletions.append(tag)
                removed_metadata.append(release_dir)

    # Prune old versioned releases per plugin (keep the newest max_versioned_zips).
    for plugin_dir in sorted(glob.glob("plugins/*/")):
        plugin_name = os.path.basename(plugin_dir.rstrip("/"))
        with open(os.path.join(plugin_dir, "plugin.json"), encoding="utf-8") as fh:
            source = json.load(fh)
        candidate_tag = f"{plugin_name}-{source.get('version')}"
        protect_releases = candidate_tag not in all_tags
        if protect_releases:
            actions.warning(
                f"Preserving existing releases for {plugin_name}: "
                f"{candidate_tag} was not published")
        stable_tags = []
        for release in releases:
            tag = str(release["tag"])
            if downloads.plugin_for_tag(tag) != plugin_name:
                continue
            if release.get("prerelease"):
                if not protect_releases and tag != candidate_tag:
                    actions.log(f"  Removing stale prerelease {tag}")
                    deletions.append(tag)
            else:
                stable_tags.append(tag)
        tags = versioned_tags(stable_tags, plugin_name)
        if protect_releases or len(tags) <= max_versioned_zips:
            continue
        for old_tag in tags[max_versioned_zips:]:
            actions.log(f"  Pruning release {old_tag} (over limit of {max_versioned_zips})")
            deletions.append(old_tag)
    tags = list(dict.fromkeys(deletions))
    if (downloads.delete_releases(tags, repository, download_context) if download_context is not None
            else downloads.delete_releases(tags, repository)) != 0:
        return 1
    for release_dir in removed_metadata:
        shutil.rmtree(release_dir, ignore_errors=True)
    return 0
