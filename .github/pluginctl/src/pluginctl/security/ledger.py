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

PURPOSE = "<!-- security-approval-ledger:v1:"
TITLE = "Info: Security Finding Approvals"
INTRO = """This pinned, closed issue records specific usages maintainers have reviewed
and accepted. It does not waive hard validation failures or approve entire plugins.
Plugin authors should discuss findings in their submission PR.

Copy the Finding ID from the Validate summary into a maintainer comment:
```yaml
finding: REPLACE_WITH_FINDING_ID
expires: YYYY-MM-DD
reason: "Explain why this specific usage is acceptable."
```

The entry applies at the next validation/auto-merge check, with no separate request
or approval action. Comments do not trigger workflows; rerun Validate if needed.
Only the first valid YAML approval block is considered; all other text is ignored.
Use exactly three single-line scalar fields, quoting reasons containing `: `.

Entries expire at **00:00:00 UTC on the specified date**. To revoke one, set a past
expiry or remove its block. Expired/obsolete entries are preserved and minimized
as OUTDATED; moving or unminimizing them does not reactivate them.

Only current repository maintainers (write, maintain or admin) may comment here.
Confirmed outsiders' comments are ignored and removed. Unknown permissions grant
nothing and never authorize deletion. Existing manual-review holds remain intact.

Matching is conservative, not a guarantee of safety. Changed or unresolved source
still needs review.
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
            # Full digest IDs avoid durable reliance on a truncated reference or
            # a temporary artifact when directly evaluating maintainer entries.
            if len(fields["finding"].rsplit("/", 1)[1]) != 64:
                continue
            entry_key = records.digest({"comment": comment["id"], "selected": records.digest(fields)})
            inactive = self.metadata["inactive"].get(entry_key)
            record = {
                **fields, "finding_digest": fields["finding"].rsplit("/", 1)[1],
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

    def retire(self, approvals: list[dict], plugin: str, present: set[str], evidence: dict):
        for record in approvals:
            if (records.active(record) and record["finding"].split("/")[0] == plugin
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
