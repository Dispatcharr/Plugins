import copy
import io
import json
import zipfile
from types import SimpleNamespace

import pytest

from pluginctl.core import gh
from pluginctl.security import inventory, ledger, operations, records, trust
from pluginctl.security.fingerprints import digest
from pluginctl.integrations import automerge

HEAD, POLICY, MERGE = "1" * 40, "2" * 40, "3" * 40


def document():
    identity = {"repository": "owner/repo", "occurrence": {"plugin": "demo"}, "rule": "py/test"}
    full = digest(identity)
    return {
        "schema_version": 1, "repository": "owner/repo", "complete": True, "hard_failures": 0,
        "provenance": {
            "run_id": "200", "run_attempt": "2", "policy_sha": POLICY, "head_sha": HEAD,
            "base_sha": POLICY, "merge_sha": MERGE, "pr_number": "1", "plugins": ["demo"],
            "init_outcome": "success", "analyze_outcome": "success", "languages": ["python"],
            "unscanned_languages": [], "matcher_policy_digest": "matcher", "external_prefixes": [],
            "source_trees": {"demo": {"main.py": "blob", "plugin.json": "manifest"}},
        },
        "findings": [{
            "identity": identity, "digest": full, "finding_id": f"demo/{full}", "eligible": True,
            "review_reasons": ["suppression", "sandbox-bypass"],
            "location": {"uri": "plugins/demo/main.py", "line": "2"}, "severity": 9,
        }],
    }


def approval(doc=None, **kwargs):
    doc = doc or document()
    finding = doc["findings"][0]
    return {
        "finding": finding["finding_id"], "finding_digest": finding["digest"],
        "expires": "2099-01-01", "state": "active", "ledger_node": "LEDGER",
        "bot_id": 10, **kwargs,
    }


@pytest.fixture
def scan(monkeypatch):
    doc = document()
    state = {
        "document": doc,
        "run": {"repository": {"id": 9}, "path": trust.WORKFLOW, "event": "pull_request_target",
                "status": "completed", "conclusion": "success", "head_sha": HEAD, "run_attempt": 2,
                "referenced_workflows": [{
                    "path": f"owner/repo/.github/workflows/_codeql-scan.yml@{POLICY}",
                    "sha": POLICY, "ref": "refs/heads/main",
                }]},
        "artifacts": [{"id": 99, "name": "codeql-inventory", "expired": False, "size_in_bytes": 1000}],
        "jobs": [{"id": 1, "name": "CodeQL / scan", "conclusion": "success"}],
        "pr": {"state": "open", "draft": False, "head": {"sha": HEAD}, "merge_commit_sha": MERGE,
               "base": {"ref": "main", "sha": POLICY, "repo": {"id": 9}}},
        "tree": {"truncated": False, "tree": [
            {"path": "plugins/demo/main.py", "sha": "blob", "type": "blob", "mode": "100644"},
            {"path": "plugins/demo/plugin.json", "sha": "manifest", "type": "blob", "mode": "100644"},
        ]},
    }

    def api(endpoint, **kwargs):
        if endpoint == "repos/owner/repo":
            return {"id": 9, "default_branch": "main"}
        if endpoint == "repos/owner/repo/actions/runs/200":
            return copy.deepcopy(state["run"])
        if endpoint.startswith("repos/owner/repo/compare/"):
            return {"status": "ahead"}
        if endpoint == "repos/owner/repo/pulls/1":
            return copy.deepcopy(state["pr"])
        if endpoint == "repos/owner/repo/branches/main":
            return {"commit": {"sha": MERGE}}
        if endpoint == f"repos/owner/repo/git/trees/{MERGE}?recursive=1":
            return copy.deepcopy(state["tree"])
        raise AssertionError(endpoint)

    def collection(endpoint, field):
        return copy.deepcopy(state[field])

    def download(*args, **kwargs):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as archive:
            archive.writestr("codeql-inventory.json", json.dumps(state["document"]))
        return SimpleNamespace(returncode=0, stdout=out.getvalue())

    monkeypatch.setattr(gh, "strict_api", api)
    monkeypatch.setattr(gh, "strict_pages", collection)
    monkeypatch.setattr(trust.subprocess, "run", download)
    monkeypatch.setattr(inventory, "policy_digest", lambda _: "matcher")
    return state


def test_ingestion_authenticates_trusted_reusable_revision_not_pr_head_policy(scan):
    loaded = trust.load_scan("owner/repo", "200")
    assert loaded["provenance"]["policy_sha"] != loaded["provenance"]["head_sha"]
    assert trust.current_pr("owner/repo", loaded)["head"]["sha"] == HEAD


def test_ingestion_accepts_rule_prefixed_short_id(scan):
    finding = scan["document"]["findings"][0]
    finding["finding_id"] = inventory.references(finding)[0]
    assert trust.load_scan("owner/repo", "200")["findings"][0]["finding_id"].startswith("test/")


@pytest.mark.parametrize("field,value", [
    ("event", "pull_request"), ("path", ".github/workflows/untrusted.yml"),
    ("conclusion", "failure"), ("run_attempt", 3), ("head_sha", "f" * 40),
    ("referenced_workflows", []), ("repository", {"id": 100}),
])
def test_wrong_run_provenance_fails_closed(scan, field, value):
    scan["run"][field] = value
    with pytest.raises(ValueError):
        trust.load_scan("owner/repo", "200")


@pytest.mark.parametrize("change", [
    lambda doc: doc.update(complete=False),
    lambda doc: doc.update(schema_version=2),
    lambda doc: doc.update(hard_failures=1),
    lambda doc: doc["provenance"].update(matcher_policy_digest="stale"),
    lambda doc: doc["provenance"].update(languages=[]),
    lambda doc: doc["provenance"].update(unscanned_languages=["shell"]),
    lambda doc: doc["findings"][0]["identity"].update(rule="changed"),
])
def test_invalid_stale_or_incomplete_inventory_fails_closed(scan, change):
    change(scan["document"])
    with pytest.raises(ValueError):
        trust.load_scan("owner/repo", "200")


def test_expired_and_duplicate_artifacts_are_not_clean_scans(scan):
    scan["artifacts"][0]["expired"] = True
    with pytest.raises(ValueError):
        trust.load_scan("owner/repo", "200")
    scan["artifacts"][0]["expired"] = False
    scan["artifacts"] *= 2
    with pytest.raises(ValueError):
        trust.load_scan("owner/repo", "200")


def test_failed_analysis_job_cannot_become_approved(scan):
    scan["jobs"][0]["conclusion"] = "failure"
    with pytest.raises(ValueError):
        trust.load_scan("owner/repo", "200")


@pytest.mark.parametrize("change", [
    lambda pr: pr["head"].update(sha="new"),
    lambda pr: pr.update(merge_commit_sha="new"),
    lambda pr: pr.update(draft=True),
    lambda pr: pr["base"].update(sha="new"),
    lambda pr: pr["base"].update(ref="untrusted"),
])
def test_new_push_base_changes_and_drafts_reject_old_evidence(scan, change):
    change(scan["pr"])
    with pytest.raises(ValueError):
        trust.current_pr("owner/repo", scan["document"])


def test_one_approval_covers_all_derived_review_reasons_without_changing_detections():
    doc = document()
    before = copy.deepcopy(doc)
    decision = records.evaluate(doc, [approval(doc)], ledger_node="LEDGER", bot_id=10)
    assert len(decision["detected"]) == len(decision["approved"]) == 1
    assert not decision["pending"]
    assert doc == before


@pytest.mark.parametrize("change", [
    {"expires": "2000-01-01"}, {"state": "retired"}, {"ledger_node": "OLD"},
    {"bot_id": 999}, {"finding_digest": "b" * 64}, {"finding": "wrong/" + "a" * 64},
])
def test_expired_revoked_old_ledger_or_different_occurrence_never_approves(change):
    decision = records.evaluate(document(), [approval(**change)], ledger_node="LEDGER", bot_id=10)
    assert len(decision["pending"]) == 1 and not decision["approved"]


def test_accepted_source_requires_exact_current_reviewed_bytes(scan):
    assert trust.accepted_plugins("owner/repo", scan["document"], MERGE) == ["demo"]
    scan["tree"]["tree"][0]["sha"] = "different"
    assert trust.accepted_plugins("owner/repo", scan["document"], MERGE) == []


def test_unresolved_occurrences_and_truncated_tree_never_retire(scan):
    scan["document"]["findings"][0]["eligible"] = False
    assert trust.accepted_plugins("owner/repo", scan["document"], MERGE) == []
    scan["tree"]["truncated"] = True
    with pytest.raises(ValueError):
        trust.accepted_plugins("owner/repo", scan["document"], MERGE)


def test_external_mutation_never_approves(scan, monkeypatch):
    doc = scan["document"]
    doc["provenance"].update(external_prefixes=["plugins/demo/"], archives={
        "demo": {"url": "https://example.com/release.zip", "sha256": "a" * 64},
    })
    response = SimpleNamespace(
        __enter__=lambda self: self, __exit__=lambda *args: None,
        geturl=lambda: "https://example.com/release.zip", read=lambda _: b"mutated archive",
    )
    class Response:
        def __enter__(self):
            return response
        def __exit__(self, *args):
            return False
    monkeypatch.setattr(trust.urllib.request, "urlopen", lambda *a, **k: Response())
    with pytest.raises(ValueError, match="bytes changed"):
        trust.check_external(doc)


def test_live_ledger_failure_is_not_an_exemption(scan, monkeypatch):
    def fail(*args, **kwargs):
        raise ValueError("API unavailable")
    monkeypatch.setattr(ledger, "discover", fail)
    with pytest.raises(ValueError, match="API unavailable"):
        operations.live_evaluation("owner/repo", "200")


@pytest.fixture
def merge_candidate(scan, monkeypatch):
    scan["pr"].update(user={"login": "alice"}, labels=[{"name": "Plugin Update"}],
                      mergeable=True, mergeable_state="clean")
    state = {"decision": {"pending": [], "approved": scan["document"]["findings"]}}
    monkeypatch.setattr(ledger, "configured", lambda: True)
    monkeypatch.setattr(operations, "live_evaluation",
                        lambda *a, **k: (scan["document"], state["decision"]))
    monkeypatch.setattr(gh, "approval_permission", lambda *a: False)
    monkeypatch.setattr(automerge, "_git", lambda *a, **k: SimpleNamespace(
        returncode=0, stdout='{"author":"alice"}'))
    monkeypatch.setenv("AUTHOR_BLACKLIST", "")
    monkeypatch.setenv("PLUGIN_BLACKLIST", "")
    return scan, state


def test_merge_accepts_only_the_same_reviewed_head_and_preserves_raw_findings(merge_candidate):
    scan, _ = merge_candidate
    doc = automerge.verify_security("owner/repo", "1", HEAD, "alice", ["demo"])
    assert len(doc["findings"]) == 1
    with pytest.raises(ValueError, match="this PR head"):
        automerge.verify_security("owner/repo", "1", "new head", "alice", ["demo"])


@pytest.mark.parametrize("label", ["Manual Review Required", "QUARANTINE", "Invalid", "New Plugin"])
def test_approval_does_not_waive_human_holds_or_other_blocking_labels(merge_candidate, label):
    scan, _ = merge_candidate
    scan["pr"]["labels"].append({"name": label})
    with pytest.raises(ValueError):
        automerge.verify_security("owner/repo", "1", HEAD, "alice", ["demo"])


def test_pending_occurrence_hard_failures_and_required_checks_still_block(merge_candidate):
    scan, state = merge_candidate
    state["decision"]["pending"] = scan["document"]["findings"]
    with pytest.raises(ValueError, match="unapproved"):
        automerge.verify_security("owner/repo", "1", HEAD, "alice", ["demo"])
    state["decision"]["pending"] = []
    scan["document"]["hard_failures"] = 1
    with pytest.raises(ValueError, match="high/critical"):
        automerge.verify_security("owner/repo", "1", HEAD, "alice", ["demo"])
    scan["document"]["hard_failures"] = 0
    scan["pr"]["mergeable_state"] = "blocked"
    with pytest.raises(ValueError, match="Required checks"):
        automerge.verify_security("owner/repo", "1", HEAD, "alice", ["demo"])


def test_expiry_authorization_and_blacklists_are_rechecked_at_merge(merge_candidate, monkeypatch):
    scan, _ = merge_candidate
    scan["document"]["_approval_deadline"] = "2000-01-01"
    with pytest.raises(ValueError, match="expired during"):
        automerge.verify_security("owner/repo", "1", HEAD, "alice", ["demo"])
    scan["document"]["_approval_deadline"] = None
    monkeypatch.setenv("AUTHOR_BLACKLIST", "alice")
    with pytest.raises(ValueError, match="blacklist"):
        automerge.verify_security("owner/repo", "1", HEAD, "alice", ["demo"])
    monkeypatch.setenv("AUTHOR_BLACKLIST", "")
    monkeypatch.setattr(gh, "approval_permission", lambda *a: None)
    with pytest.raises(ValueError, match="permission"):
        automerge.verify_security("owner/repo", "1", HEAD, "alice", ["demo"])
