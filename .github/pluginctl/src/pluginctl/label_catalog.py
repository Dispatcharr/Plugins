"""Repository labels required by pluginctl and its workflows."""

from __future__ import annotations

import os
from dataclasses import dataclass

from .core import actions, gh


@dataclass(frozen=True)
class Label:
    name: str
    color: str
    description: str


# Baseline labels mirror Dispatcharr/Plugins. The remaining entries are labels
# created by this repository's automation.
LABELS = (
    Label("Audit", "FB8C00", "Findings from repository or plugin audits that need review."),
    Label("CodeQL Suppression Used", "FBCA04", "PR relies on an inline CodeQL suppression comment and requires maintainer review"),
    Label("Invalid", "333333", "The PR is invalid or created in error."),
    Label("New Plugin", "19D64D", "A new plugin being contributed to the repository."),
    Label("Plugin Update", "130518", "A plugin already in the repository is being updated."),
    Label("Repo Update", "86ADC3", "Scripts or other repository infrastructure."),
    Label("Testing", "F1E909", "This PR was created for testing and should not be merged."),
    Label("Manual Review Required", "CFD3D7", "Security findings, suppressions, or new plugins require maintainer review"),
    Label("QUARANTINE", "FFFF00", "ClamAV detected a potential threat in this PR"),
    Label("Rollback", "E11D48", "Version rollback opened by the yank workflow"),
    Label("Unlisting", "E11D48", "Maintainer request to remove a plugin from registry discovery"),
    Label("Auto Merged", "333333", "PR was merged automatically after validation"),
)


def ensure(repo: str = "") -> bool:
    """Reconcile only changed managed labels, leaving unrelated labels alone."""
    repository = repo or os.environ.get("GH_REPO") or os.environ.get("GITHUB_REPOSITORY", "")
    if not repository:
        actions.error("No repository provided while ensuring labels.")
        return False
    existing = gh.repository_labels(repository)
    if existing is None:
        actions.error("Could not read a complete, valid repository label list.")
        return False
    by_name = {label["name"].casefold(): label for label in existing}
    failed = []
    changed = 0
    for label in LABELS:
        current = by_name.get(label.name.casefold())
        if current is None:
            result = gh.label_create(label.name, label.color, label.description, repository)
        elif (current["name"] != label.name or current["color"].lower() != label.color.lower()
              or (current["description"] or "") != label.description):
            result = gh.label_edit(
                current["name"], label.name, label.color, label.description, repository)
        else:
            continue
        changed += 1
        if result != 0:
            failed.append(label.name)
    if failed:
        actions.error(f"Could not ensure labels: {', '.join(failed)}")
        return False
    actions.log(f"Reconciled {len(LABELS)} managed labels; {changed} required updates.")
    return True
