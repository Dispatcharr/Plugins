import copy
import json
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from pluginctl.core import actions, gh
from pluginctl.security import entries, inventory, ledger, operations, records

FINDING = "demo/" + "a" * 64


def block(finding=FINDING, expires="2099-01-01", reason='"Reviewed: intended API"'):
    return f"```yaml\nfinding: {finding}\nexpires: {expires}\nreason: {reason}\n```"


def test_first_valid_block_ignores_prose_and_later_blocks():
    text = "prose\n```yaml\nwrong: value\n```\n" + block() + "\n" + block("other/" + "b" * 64)
    selected = entries.first_entry(text)
    assert selected["finding"] == FINDING
    assert selected["reason"] == "Reviewed: intended API"


def test_selected_expired_or_unknown_does_not_fall_through():
    selected = entries.first_entry(block("unknown/" + "c" * 64, "2000-01-01") + "\n" + block())
    assert selected["finding"].startswith("unknown/")
    assert entries.expiry(selected["expires"]) < records.now()


@pytest.mark.parametrize("text", [
    block().replace("reason:", "unexpected:"),
    block().replace('reason: "Reviewed: intended API"', "reason:"),
    block().replace("expires: 2099-01-01", "expires: YYYY-MM-DD"),
    block().replace("expires: 2099-01-01", "expires: 2099-02-30"),
    block().replace('reason: "Reviewed: intended API"', "reason: &anchor value"),
    block().replace("finding: " + FINDING, "finding: REPLACE_WITH_FINDING_ID"),
    block().replace('reason: "Reviewed: intended API"', "reason: 'unterminated"),
    block().replace('reason: "Reviewed: intended API"', "reason: colon: unquoted"),
    block().replace("expires:", "finding: duplicate\nexpires:"),
    block(reason='"Explain why this specific usage is acceptable."'),
    "\n".join("> " + line for line in block().splitlines()),
    "````markdown\n" + block() + "\n````",
    block().replace("```yaml", "```json"),
    "prefix `" + block() + "`",
])
def test_structurally_invalid_or_quoted_blocks_grant_nothing(text):
    assert entries.first_entry(text) is None


def test_yaml_scalar_subset_ignores_surrounding_prose():
    selected = entries.first_entry(block(reason="'it''s intentional: reviewed'"))
    assert selected["reason"] == "it's intentional: reviewed"
    moved = entries.first_entry("unrelated prose\n\n" + block(reason="'it''s intentional: reviewed'"))
    assert selected == moved


def test_expiry_is_midnight_utc_and_parsing_is_bounded():
    assert entries.expiry("2030-01-01") == datetime(2030, 1, 1, tzinfo=timezone.utc)
    assert entries.first_entry("x" * (entries.MAX_COMMENT + 1) + block()) is None


def test_ledger_metadata_cannot_terminate_its_html_comment():
    metadata = {"reason": "reviewed --> <details>not rendered</details>"}
    text = ledger.marker(metadata)
    assert text.count("-->") == 1
    assert "<details>" not in text
    assert ledger.unmark(text) == metadata


def test_no_bot_configuration_skips_all_ledger_api_calls(monkeypatch):
    monkeypatch.delenv("USE_APP", raising=False)
    monkeypatch.setattr(gh, "strict_api", lambda *a, **k: pytest.fail("unexpected API call"))
    monkeypatch.setattr(gh, "strict_pages", lambda *a: pytest.fail("unexpected discovery"))
    monkeypatch.setattr(gh, "graphql", lambda *a, **k: pytest.fail("unexpected GraphQL"))
    assert ledger.discover("owner/repo", create=True) is None
    assert operations.command(SimpleNamespace(pr="1")) == 0


@pytest.fixture
def backend(monkeypatch):
    monkeypatch.setenv("USE_APP", "true")
    monkeypatch.setenv("BOT_LOGIN", "current[bot]")
    state = {"issues": [], "comments": [], "created": 0, "pinned": False,
             "editor": 10, "deleted": [], "minimized": [], "permissions": {}, "locks": 0}

    def api(endpoint, *, method="GET", payload=None):
        if endpoint == "users/current[bot]":
            return {"id": 10, "login": "current[bot]", "type": "Bot"}
        if endpoint == "repos/owner/repo/issues" and method == "POST":
            state["created"] += 1
            issue = {"id": 100, "number": 42, "node_id": "ISSUE", "user": {"id": 10},
                     "body": payload["body"], "state": "open"}
            state["issues"] = [issue]
            return copy.deepcopy(issue)
        if endpoint == "repos/owner/repo/issues/42" and method == "PATCH":
            state["issues"][0].update(payload)
            return copy.deepcopy(state["issues"][0])
        if endpoint == "repos/owner/repo/issues/42/lock" and method == "PUT":
            state["issues"][0]["locked"] = True
            state["locks"] += 1
            return None
        raise AssertionError((endpoint, method, payload))

    def pages(endpoint):
        if endpoint.startswith("repos/owner/repo/issues?"):
            return copy.deepcopy(state["issues"])
        if endpoint == "repos/owner/repo/issues/42/comments?per_page=100":
            return copy.deepcopy(state["comments"])
        raise AssertionError(endpoint)

    def graphql(query, f_fields=None, **kwargs):
        if "viewer" in query:
            return json.dumps({"data": {"viewer": {"databaseId": 10, "login": "current[bot]"}}})
        if "lastEditedAt" in query:
            return json.dumps({"data": {"node": {
                "lastEditedAt": "2026-01-01", "editor": {"databaseId": state["editor"]},
            }}})
        if "pinIssue(" in query:
            state["pinned"] = True
            return '{"data":{"pinIssue":{"issue":{"id":"ISSUE"}}}}'
        if "isPinned" in query:
            return json.dumps({"data": {"node": {"isPinned": state["pinned"]}}})
        if "minimizeComment(" in query:
            state["minimized"].append(f_fields["id"])
            return '{"data":{"minimizeComment":{"minimizedComment":{"isMinimized":true}}}}'
        raise AssertionError(query)

    def run(args, **kwargs):
        if args[-2:] == ["--method", "DELETE"]:
            state["deleted"].append(int(args[1].rsplit("/", 1)[1]))
            return SimpleNamespace(returncode=0, stdout="")
        cid = int(args[1].rsplit("/", 1)[1])
        comment = next((c for c in state["comments"] if c["id"] == cid), None)
        return SimpleNamespace(returncode=0 if comment else 1,
                               stdout=json.dumps(comment or {"message": "Not Found"}))

    monkeypatch.setattr(gh, "strict_api", api)
    monkeypatch.setattr(gh, "strict_pages", pages)
    monkeypatch.setattr(gh, "graphql", graphql)
    monkeypatch.setattr(gh, "_run", run)
    monkeypatch.setattr(gh, "approval_permission", lambda repo, login: state["permissions"].get(login))
    return state


def comment(cid, login="maintainer", uid=20, body=None):
    return {"id": cid, "node_id": f"COMMENT{cid}",
            "user": {"id": uid, "login": login}, "body": body or block(),
            "issue_url": "https://api.github.com/repos/owner/repo/issues/42"}


@pytest.mark.parametrize("status", ["failure", "skipped", ""])
def test_bootstrap_does_not_require_passing_codeql_or_apply_approvals(backend, monkeypatch, status):
    monkeypatch.setenv("GH_REPO", "owner/repo")
    monkeypatch.setenv("CODEQL_STATUS", status)
    monkeypatch.setenv("CODEQL_REVIEW_DETECTED", "3")
    backend["permissions"] = {"maintainer": True}
    backend["comments"] = [comment(1)]
    outputs = {}
    monkeypatch.setattr(actions, "set_outputs", lambda **values: outputs.update(values))
    monkeypatch.setattr(operations, "live_evaluation", lambda *a, **k: pytest.fail("unexpected approval evaluation"))

    assert operations.command(SimpleNamespace(pr="1", run_id="200")) == 0
    assert backend["created"] == 1 and backend["pinned"]
    assert backend["locks"] == 1
    assert backend["issues"][0]["state"] == "closed"
    assert outputs == {"codeql_review_approved": "0", "codeql_review_pending": "3"}


def test_unlocking_ledger_is_repaired_without_creating_another(backend):
    ledger.discover("owner/repo", create=True)
    backend["issues"][0]["locked"] = False
    assert ledger.discover("owner/repo").issue["locked"]
    assert backend["created"] == 1 and backend["locks"] == 2


def test_lock_failure_is_visible_and_partial_creation_is_repaired(backend, monkeypatch):
    api = gh.strict_api

    def fail_lock(endpoint, **kwargs):
        if endpoint.endswith("/lock"):
            raise ValueError("Cannot lock ledger")
        return api(endpoint, **kwargs)

    monkeypatch.setattr(gh, "strict_api", fail_lock)
    with pytest.raises(ValueError, match="Cannot lock"):
        ledger.discover("owner/repo", create=True)
    monkeypatch.setattr(gh, "strict_api", api)
    assert ledger.discover("owner/repo", create=True).issue["locked"]
    assert backend["created"] == 1


def finding(context="reviewed"):
    identity = {
        "repository": "owner/repo", "rule": "plugin/sandbox-bypass/requests-session-api",
        "occurrence": {"plugin": "demo", "context": context},
    }
    result = {"identity": identity, "digest": records.digest(identity), "eligible": True,
              "review_reasons": ["sandbox-bypass"]}
    result["finding_id"] = inventory.references(result)[0]
    return result


def test_short_reference_is_bound_to_full_digest_and_survives_reads(backend):
    target = finding()
    backend["permissions"] = {"maintainer": True}
    backend["comments"] = [comment(1, body=block(target["finding_id"]))]
    active = ledger.discover("owner/repo", create=True)
    assert active.approvals[0]["finding_digest"] is None
    active.bind([target])
    assert active.approvals[0]["finding_digest"] == target["digest"]
    binding = active.metadata["bindings"][active.approvals[0]["entry_key"]]
    assert binding == {"digest": target["digest"], "plugin": "demo"}
    reopened = ledger.discover("owner/repo")
    decision = records.evaluate({"findings": [target], "complete": True}, reopened.approvals,
                                ledger_node="ISSUE", bot_id=10)
    assert decision["approved"] == [target] and not decision["pending"]
    reopened.retire(reopened.approvals, "requests-session-api", set(), {})
    assert records.active(reopened.approvals[0])
    reopened.retire(reopened.approvals, "demo", set(), {})
    assert not records.active(ledger.discover("owner/repo").approvals[0])


def test_short_hash_collision_cannot_transfer_an_existing_binding(backend, monkeypatch):
    original, changed = finding(), finding("changed")
    short = original["finding_id"]
    backend["permissions"] = {"maintainer": True}
    backend["comments"] = [comment(1, body=block(short))]
    active = ledger.discover("owner/repo", create=True)
    active.bind([original])
    # Simulate a later full digest sharing the displayed prefix.
    aliases = lambda f: (short, inventory.references(f)[1])
    monkeypatch.setattr(ledger, "references", aliases)
    monkeypatch.setattr(records, "references", aliases)
    active.bind([changed])
    decision = records.evaluate({"findings": [changed], "complete": True}, active.approvals,
                                ledger_node="ISSUE", bot_id=10)
    assert not decision["approved"] and decision["pending"] == [changed]
    active.bind([original, changed])
    assert active.approvals[0]["finding_digest"] is None


def test_passing_scan_reuses_bootstrapped_ledger(backend, monkeypatch):
    monkeypatch.setenv("GH_REPO", "owner/repo")
    monkeypatch.setenv("CODEQL_STATUS", "success")
    calls = []

    def evaluate(repository, run_id, **kwargs):
        calls.append(kwargs)
        assert kwargs["active"].issue["node_id"] == "ISSUE"
        return {"provenance": {"pr_number": "1"}}, {"detected": [], "approved": [], "pending": []}

    monkeypatch.setattr(operations, "live_evaluation", evaluate)
    assert operations.command(SimpleNamespace(pr="1", run_id="200")) == 0
    assert len(calls) == backend["created"] == 1


def test_discovery_creates_closed_pinned_single_issue_and_repairs_pin(backend):
    first = ledger.discover("owner/repo", create=True)
    assert first.issue["state"] == "closed" and first.issue["locked"] and backend["pinned"]
    assert "Info:" in ledger.TITLE
    assert "sandbox/capability review findings and CodeQL suppressions" in first.issue["body"]
    assert "finding: REPLACE_WITH_FINDING_ID" in first.issue["body"]
    assert len(ledger.INTRO.splitlines()) <= 15
    backend["pinned"] = False
    second = ledger.discover("owner/repo", create=True)
    assert second.issue["node_id"] == first.issue["node_id"]
    assert backend["created"] == 1 and backend["pinned"]


def test_replacement_is_empty_and_old_bot_ledger_is_untouched(backend):
    ledger.discover("owner/repo", create=True)
    old = copy.deepcopy(backend["issues"][0])
    old["user"]["id"] = 999
    backend["issues"] = [old]
    result = ledger.discover("owner/repo", create=True)
    assert result.metadata["inactive"] == {}
    assert old["user"]["id"] == 999
    assert backend["created"] == 2


def test_duplicate_candidates_and_human_metadata_edits_fail_closed(backend):
    ledger.discover("owner/repo", create=True)
    duplicate = copy.deepcopy(backend["issues"][0])
    duplicate.update(id=101, node_id="OTHER", number=43)
    value = ledger.unmark(duplicate["body"])
    value["ledger_node"] = "OTHER"
    duplicate["body"] = ledger.marker(value)
    backend["issues"].append(duplicate)
    with pytest.raises(ValueError, match="Multiple"):
        ledger.discover("owner/repo", create=True)
    backend["issues"].pop()
    backend["editor"] = 20
    with pytest.raises(ValueError, match="unexpectedly edited"):
        ledger.discover("owner/repo", create=True)
    assert backend["created"] == 1


def test_moderation_keeps_maintainers_ignores_unknown_and_deletes_confirmed_outsiders(backend):
    active = ledger.discover("owner/repo", create=True)
    backend["permissions"] = {"maintainer": True, "outsider": False, "unknown": None}
    backend["comments"] = [comment(1), comment(2, "outsider", 30), comment(3, "unknown", 40),
                           comment(4, "current[bot]", 10), comment(1)]
    approvals = active.read()
    assert len(approvals) == 1 and approvals[0]["finding"] == FINDING
    assert backend["deleted"] == [2]
    assert backend["minimized"] == []


def test_wrong_comment_membership_never_deletes(backend):
    active = ledger.discover("owner/repo", create=True)
    wrong = comment(1, "outsider")
    wrong["issue_url"] = "https://api.github.com/repos/owner/repo/issues/673"
    backend["comments"] = [wrong]
    backend["permissions"] = {"outsider": False}
    with pytest.raises(ValueError, match="membership"):
        active.read()
    assert backend["deleted"] == []


def test_expiry_is_enforced_before_cleanup_and_inactivity_survives_unminimizing(backend):
    active = ledger.discover("owner/repo", create=True)
    backend["comments"] = [comment(1, body=block(expires="2000-01-01"))]
    backend["permissions"] = {"maintainer": True}
    record = active.read()[0]
    assert not records.active(record)
    assert backend["minimized"] == ["COMMENT1"]
    assert active.metadata["inactive"][record["entry_key"]]["state"] == "expired"


def test_retirement_persists_beyond_moving_block_but_new_entry_requires_review(backend):
    active = ledger.discover("owner/repo", create=True)
    backend["comments"] = [comment(1)]
    backend["permissions"] = {"maintainer": True}
    approvals = active.read()
    active.retire(approvals, "demo", set(), {"commit": "accepted", "run_id": "100"})
    backend["comments"][0]["body"] = "moved with prose\n" + block()
    reopened = ledger.discover("owner/repo")
    assert not records.active(reopened.read()[0])
    backend["comments"].append(comment(2))
    assert records.active(reopened.read()[1])


def test_permission_lookup_is_tristate(monkeypatch):
    monkeypatch.setattr(gh, "api", lambda *a, **k: None)
    assert gh.approval_permission("owner/repo", "alice") is None
    monkeypatch.setattr(gh, "api", lambda *a, **k: '{"permission":"read"}')
    assert gh.approval_permission("owner/repo", "alice") is False
    monkeypatch.setattr(gh, "api", lambda *a, **k: '{"permission":"maintain"}')
    assert gh.approval_permission("owner/repo", "alice") is True


@pytest.mark.parametrize("pages,valid", [
    ([{"total_count": 2, "jobs": [{"id": 1}]}, {"total_count": 2, "jobs": [{"id": 2}]}], True),
    ([{"total_count": 2, "jobs": [{"id": 1}]}], False),
    ([{"total_count": 2, "jobs": [{"id": 1}, {"id": 1}]}], False),
    ([{"total_count": 1, "jobs": [{"id": 1}]}, {"total_count": 2, "jobs": [{"id": 2}]}], False),
])
def test_github_cli_pagination_checks_complete_object_collections(monkeypatch, pages, valid):
    monkeypatch.setattr(gh, "_run", lambda *a, **k: SimpleNamespace(returncode=0, stdout=json.dumps(pages)))
    if valid:
        assert gh.strict_pages("endpoint", "jobs") == [{"id": 1}, {"id": 2}]
    else:
        with pytest.raises(ValueError):
            gh.strict_pages("endpoint", "jobs")


def test_merge_wrapper_pins_expected_head(monkeypatch):
    calls = []
    monkeypatch.setattr(gh, "_run", lambda args: calls.append(args) or SimpleNamespace(returncode=0))
    assert gh.pr_merge_squash("1", "owner/repo", expected_head_sha="abc") == 0
    assert calls[0][-3:-1] == ["--match-head-commit", "abc"]
