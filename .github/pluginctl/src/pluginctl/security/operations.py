"""Integration with the existing Validate and auto-merge workflows."""

import os
from urllib.parse import quote

from ..core import actions, gh
from . import ledger, records, trust


def live_evaluation(repository: str, run_id: str, *, allow_pending: bool = False,
                    create: bool = False, active: ledger.Ledger | None = None) -> tuple[dict, dict]:
    document = trust.load_scan(repository, run_id, allow_pending=allow_pending)
    trust.current_pr(repository, document)
    trust.check_external(document)
    active = active or ledger.discover(repository, create=create)
    if active:
        active.bind(document["findings"])
    approvals = (active.approvals or []) if active else []
    decision = records.evaluate(
        document, approvals, ledger_node=active.issue["node_id"] if active else "",
        bot_id=active.bot["id"] if active else 0,
    )
    matched = {finding["digest"] for finding in decision["approved"]}
    deadlines = [record["expires"] for record in approvals
                 if record["finding_digest"] in matched and records.active(record)]
    document["_approval_deadline"] = min(deadlines) if deadlines else None
    return document, decision


def retire_accepted(repository: str, document: dict, accepted_sha: str):
    plugins = trust.accepted_plugins(repository, document, accepted_sha)
    if not plugins:
        return
    active = ledger.discover(repository)
    if active is None:
        return
    approvals = active.approvals or []
    repo = trust.repository_info(repository)
    for plugin in plugins:
        branch = gh.strict_api(f"repos/{repository}/branches/{quote(repo['default_branch'], safe='')}")
        if branch["commit"]["sha"] != document["_accepted_tree_sha"]:
            raise ValueError("Accepted source changed during retirement; cleanup will need fresh evidence")
        present = {f["digest"] for f in document["findings"]
                   if f["identity"] and f["identity"]["occurrence"]["plugin"] == plugin}
        active.retire(approvals, plugin, present, {
            "commit": accepted_sha, "run_id": document["provenance"]["run_id"],
            "run_attempt": document["provenance"]["run_attempt"],
        })


def command(args) -> int:
    repository = os.environ.get("GH_REPO") or os.environ.get("GITHUB_REPOSITORY", "")
    configured = ledger.configured()
    active = ledger.discover(repository, create=True) if configured else None
    if not configured or os.environ.get("CODEQL_STATUS") != "success":
        if not configured:
            actions.notice("No configured App bot identity; skipping all ledger operations.")
        pending = int(os.environ.get("CODEQL_REVIEW_DETECTED") or "0")
        actions.set_outputs(codeql_review_approved="0", codeql_review_pending=str(pending))
        return 0
    document, decision = live_evaluation(repository, args.run_id, allow_pending=True, active=active)
    if str(document["provenance"]["pr_number"]) != trust.number(args.pr):
        raise ValueError("Inventory belongs to a different PR")
    actions.set_outputs(
        codeql_review_detected=str(len(decision["detected"])),
        codeql_review_approved=str(len(decision["approved"])),
        codeql_review_pending=str(len(decision["pending"])),
    )
    if decision["approved"]:
        actions.step_summary(
            f"Security ledger: {len(decision['approved'])} approved, "
            f"{len(decision['pending'])} pending occurrence(s).\n"
        )
    return 0
