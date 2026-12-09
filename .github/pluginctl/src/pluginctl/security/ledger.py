"""Discover, moderate and evaluate the bot-owned approval ledger."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from urllib.parse import quote

from ..core import actions, gh
from ..core.timeutil import now_iso
from . import records
from .entries import expiry, first_entry
from .inventory import references

PURPOSE = "<!-- security-approval-ledger:v1:"
TITLE = "Info: Security Finding Approvals"
INTRO = """To accept a specific finding, copy its ID from the Validate summary:
~~~markdown
```yaml
finding: REPLACE_WITH_FINDING_ID
expires: YYYY-MM-DD
reason: "Explain why this specific usage is acceptable."
```
~~~
Maintainers only; other comments are removed.
Expires at 00:00 UTC on the given date. Only the first valid YAML block counts.
Rerun Validate to recheck. Hard failures are never waived.
"""


def configured() -> bool:
    return os.environ.get("USE_APP") == "true" and bool(os.environ.get("BOT_LOGIN"))


def authenticated_bot() -> dict | None:
    if not configured():
        return None
    response = gh.loads(gh.graphql("query { viewer { login databaseId } }"))
    viewer = (response or {}).get("data", {}).get("viewer", {})
    user = gh.strict_api("users/" + os.environ["BOT_LOGIN"])
    if (type(viewer.get("databaseId")) is not int or viewer["databaseId"] != user.get("id")
            or user.get("type") != "Bot"
            or viewer.get("login", "").casefold() != user.get("login", "").casefold()):
        raise ValueError("Configured App identity does not match authenticated viewer")
    return {"id": viewer["databaseId"], "login": viewer["login"]}


def marker(value: dict) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    # Do not let a reason terminate the surrounding HTML comment.
    return PURPOSE + payload.replace("<", "\\u003c").replace(">", "\\u003e") + " -->"


def unmark(body: str) -> dict:
    first = body.splitlines()[0] if body else ""
    if not first.startswith(PURPOSE) or not first.endswith(" -->"):
        raise ValueError("Missing security purpose marker")
    value = json.loads(first[len(PURPOSE):-4])
    if not isinstance(value, dict):
        raise ValueError("Invalid ledger metadata")
    return value


def _mutation(query: str, **variables):
    response = gh.loads(gh.graphql(query, f_fields=variables))
    if not isinstance(response, dict) or response.get("errors") or not response.get("data"):
        raise ValueError("Ledger GraphQL mutation failed")
    return response["data"]


def _comment(repo: str, cid: int) -> dict | None:
    proc = gh._run(["api", f"repos/{repo}/issues/comments/{cid}"])
    if proc.returncode:
        if (gh.loads(proc.stdout) or {}).get("message") == "Not Found":
            return None
        raise ValueError("Could not recheck ledger comment membership")
    value = gh.loads(proc.stdout)
    if not isinstance(value, dict):
        raise ValueError("Invalid ledger comment response")
    return value


@dataclass
class Ledger:
    repository: str
    bot: dict
    issue: dict
    metadata: dict
    approvals: list[dict] | None = None

    def refresh(self, approvals: list[dict]):
        body = marker(self.metadata) + "\n" + INTRO
        if len(body.encode()) > 60_000:
            raise ValueError("Ledger metadata exceeds safe issue body size")
        if body != self.issue.get("body") or self.issue.get("state") != "closed":
            self.issue = gh.strict_api(f"repos/{self.repository}/issues/{self.issue['number']}",
                                      method="PATCH", payload={"body": body, "state": "closed"})
        self.approvals = approvals
        for record in approvals:
            if record["state"] != "active":
                self.minimize(record["_comment"]["node_id"])

    def deactivate(self, record: dict, state: str, **evidence):
        self.metadata["inactive"][record["entry_key"]] = {
            "state": state, "at": now_iso(), "comment_id": record["_comment"]["id"],
            "entry": {key: record[key] for key in ("finding", "expires", "reason")},
            "author": record["author"], **evidence,
        }
        record["state"] = "inactive"

    def comments(self) -> list[dict]:
        number = self.issue["number"]
        comments = gh.strict_pages(f"repos/{self.repository}/issues/{number}/comments?per_page=100")
        seen, kept, permissions = {}, [], {}
        expected = f"https://api.github.com/repos/{self.repository}/issues/{number}"
        for comment in comments:
            cid = comment.get("id")
            if type(cid) is not int or comment.get("issue_url") != expected:
                raise ValueError("Invalid ledger comment membership")
            if cid in seen:
                if seen[cid] != comment:
                    raise ValueError("Inconsistent duplicate ledger comment")
                continue
            seen[cid] = comment
            user = comment.get("user", {})
            # Current-bot comments are retained, but cannot authorize approvals.
            if user.get("id") == self.bot["id"]:
                continue
            login = user.get("login", "")
            if login not in permissions:
                permissions[login] = gh.approval_permission(self.repository, login)
            permission = permissions[login]
            if permission is True:
                kept.append(comment)
            elif permission is None:
                actions.warning(f"Unknown ledger author permission for {login}; ignored, not deleted.")
            else:
                current = _comment(self.repository, cid)
                if current is None:
                    continue
                if current.get("issue_url") != expected or current.get("user", {}).get("id") != user.get("id"):
                    raise ValueError("Ledger comment changed membership or author")
                proc = gh._run(["api", f"repos/{self.repository}/issues/comments/{cid}", "--method", "DELETE"])
                if proc.returncode and (gh.loads(proc.stdout) or {}).get("message") != "Not Found":
                    actions.warning(f"Could not delete unauthorized ledger comment {cid}; still ignored.")
        return kept

    def minimize(self, node_id: str):
        _mutation("""mutation($id:ID!) { minimizeComment(input:{
        subjectId:$id,classifier:OUTDATED}) { minimizedComment { isMinimized } } }""", id=node_id)

    def read(self) -> list[dict]:
        approvals = []
        for comment in self.comments():
            fields = first_entry(comment.get("body", ""))
            if fields is None:
                continue
            entry_key = records.digest({"comment": comment["id"], "selected": records.digest(fields)})
            inactive = self.metadata["inactive"].get(entry_key)
            prefix, suffix = fields["finding"].rsplit("/", 1)
            binding = self.metadata.get("bindings", {}).get(entry_key, {})
            if not isinstance(binding, dict):
                raise ValueError("Invalid stored finding binding")
            record = {
                **fields, "finding_digest": binding.get("digest", suffix if len(suffix) == 64 else None),
                "plugin": binding.get("plugin", prefix if len(suffix) == 64 else None),
                "ledger_node": self.issue["node_id"], "bot_id": self.bot["id"],
                "state": "inactive" if inactive else "active",
                "entry_key": entry_key, "_comment": comment,
                "author": {"id": comment["user"]["id"], "login": comment["user"]["login"]},
            }
            if not inactive and expiry(fields["expires"]) <= records.now():
                self.deactivate(record, "expired")
            approvals.append(record)
        self.refresh(approvals)
        return approvals

    def bind(self, findings: list[dict]):
        """Pin a maintainer's short reference to verified full scan evidence."""
        changed = False
        for record in self.approvals or []:
            matches = [f for f in findings if f["eligible"] and record["finding"] in references(f)]
            if not records.active(record) or len(matches) != 1:
                record["finding_digest"] = None
                continue
            finding = matches[0]
            bindings = self.metadata.setdefault("bindings", {})
            if record["entry_key"] not in bindings:
                bindings[record["entry_key"]] = {
                    "digest": finding["digest"], "plugin": finding["identity"]["occurrence"]["plugin"],
                }
                changed = True
            binding = bindings[record["entry_key"]]
            record.update(finding_digest=binding["digest"], plugin=binding["plugin"])
        if changed:
            self.refresh(self.approvals)

    def retire(self, approvals: list[dict], plugin: str, present: set[str], evidence: dict):
        for record in approvals:
            if (records.active(record) and record["plugin"] == plugin
                    and record["finding_digest"] not in present):
                self.deactivate(record, "retired", accepted_evidence=evidence)
        self.refresh(approvals)


def discover(repository: str, *, create: bool = False) -> Ledger | None:
    bot = authenticated_bot()
    if bot is None:
        actions.notice("No configured App bot identity; skipping all ledger operations.")
        return None

    def candidates():
        found = {}
        for issue in gh.strict_pages(
            f"repos/{repository}/issues?state=all&creator={quote(bot['login'], safe='')}&per_page=100"
        ):
            if issue.get("pull_request") or issue.get("user", {}).get("id") != bot["id"]:
                continue
            if not (issue.get("body") or "").startswith(PURPOSE):
                continue
            identity = unmark(issue["body"])
            if (identity.get("schema") != 1 or identity.get("repository") != repository
                    or identity.get("bot_id") != bot["id"] or not isinstance(identity.get("inactive"), dict)
                    or not isinstance(identity.get("bindings", {}), dict)
                    or identity.get("ledger_node") not in ("", issue.get("node_id"))):
                raise ValueError("Invalid current-bot ledger binding")
            # Reject replay of old lifecycle state by a human editor.
            response = gh.loads(gh.graphql("""query($id:ID!) { node(id:$id) {
            ... on Issue { lastEditedAt editor { login ... on User { databaseId }
            ... on Bot { databaseId } } } } }""", f_fields={"id": issue["node_id"]}))
            node = (response or {}).get("data", {}).get("node")
            if (not isinstance(node, dict) or not {"lastEditedAt", "editor"} <= node.keys()
                    or (node.get("lastEditedAt") and
                            (node.get("editor") or {}).get("databaseId") != bot["id"])):
                raise ValueError("Ledger was unexpectedly edited; maintainer repair required")
            if issue["id"] in found and found[issue["id"]][0] != issue:
                raise ValueError("Inconsistent duplicate ledger issue")
            found[issue["id"]] = (issue, identity)
        if len(found) > 1:
            raise ValueError("Multiple active-bot ledgers require maintainer resolution")
        return list(found.values())

    found = candidates()
    if not found and create:
        found = candidates()
        if not found:
            metadata = {"schema": 1, "repository": repository, "bot_id": bot["id"],
                        "ledger_node": "", "inactive": {}}
            issue = gh.strict_api(f"repos/{repository}/issues", method="POST", payload={
                "title": TITLE, "body": marker(metadata) + "\n" + INTRO,
            })
            if issue.get("user", {}).get("id") != bot["id"]:
                raise ValueError("Ledger was not created by the configured App")
            metadata["ledger_node"] = issue["node_id"]
            found = [(issue, metadata)]
    if not found:
        return None
    issue, metadata = found[0]
    metadata["ledger_node"] = issue["node_id"]
    active = Ledger(repository, bot, issue, metadata)
    if not issue.get("locked"):
        gh.strict_api(f"repos/{repository}/issues/{issue['number']}/lock", method="PUT")
        active.issue["locked"] = True
    active.read()
    pin = gh.loads(gh.graphql("""query($id:ID!) { node(id:$id) {
      ... on Issue { isPinned } } }""", f_fields={"id": issue["node_id"]}))
    node = (pin or {}).get("data", {}).get("node")
    if not isinstance(node, dict) or type(node.get("isPinned")) is not bool:
        raise ValueError("Could not verify ledger pin state")
    if not node["isPinned"]:
        _mutation("""mutation($id:ID!) { pinIssue(input:{issueId:$id}) {
        issue { id } } }""", id=issue["node_id"])
    return active
