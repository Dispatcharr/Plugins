"""Trust Actions artifacts through GitHub provenance, never through supplied IDs."""

from __future__ import annotations

import hashlib
import io
import json
import re
import subprocess
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import quote

from ..core import gh
from . import inventory
from .fingerprints import digest

MAX_INVENTORY = 16 * 1024 * 1024
WORKFLOW = ".github/workflows/validate-plugin.yml"


def number(value) -> str:
    value = str(value)
    if not re.fullmatch(r"[1-9][0-9]*", value):
        raise ValueError("Expected a positive numeric GitHub identifier")
    return value


def repository_info(repository: str) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("Invalid repository")
    return gh.strict_api(f"repos/{repository}")


def validate_document(data: dict):
    if (not isinstance(data, dict) or data.get("schema_version") != 1
            or not isinstance(data.get("findings"), list)
            or len(data["findings"]) > inventory.MAX_FINDINGS
            or type(data.get("complete")) is not bool
            or type(data.get("hard_failures")) is not int or data["hard_failures"] < 0
            or not isinstance(data.get("provenance"), dict)):
        raise ValueError("Unsupported inventory schema")
    ids = []
    for finding in data["findings"]:
        if (not isinstance(finding, dict) or type(finding.get("eligible")) is not bool
                or not isinstance(finding.get("review_reasons"), list)
                or not isinstance(finding.get("location"), dict)):
            raise ValueError("Invalid finding schema")
        if finding["eligible"]:
            identity = finding.get("identity", {})
            full = digest(identity)
            expected_id = f"{identity.get('occurrence', {}).get('plugin')}/{full}"
            if (finding.get("digest") != full or identity.get("repository") != data.get("repository")
                    or finding.get("finding_id") != expected_id):
                raise ValueError("Finding identity mismatch")
            ids.append(expected_id)
    if len(set(ids)) != len(ids):
        raise ValueError("Ambiguous inventory references")


def load_scan(repository: str, run_id: str, *, allow_pending: bool = False) -> dict:
    run_id = number(run_id)
    run = gh.strict_api(f"repos/{repository}/actions/runs/{run_id}")
    repo = repository_info(repository)
    if (run.get("repository", {}).get("id") != repo["id"] or run.get("path") != WORKFLOW
            or run.get("event") != "pull_request_target"):
        raise ValueError("Inventory is not from the trusted Validate workflow")
    if run.get("status") != "completed" or run.get("conclusion") != "success":
        if not allow_pending or run.get("status") != "in_progress":
            raise ValueError("Validation workflow has not succeeded")
    artifacts = gh.strict_pages(f"repos/{repository}/actions/runs/{run_id}/artifacts?per_page=100", "artifacts")
    matches = [a for a in artifacts if a.get("name") == "codeql-inventory" and not a.get("expired")]
    if len(matches) != 1:
        raise ValueError("Missing, expired or ambiguous inventory artifact; run validation again")
    artifact = matches[0]
    if not 0 < artifact.get("size_in_bytes", 0) <= MAX_INVENTORY:
        raise ValueError("Inventory artifact size limit")
    proc = subprocess.run(
        ["gh", "api", f"repos/{repository}/actions/artifacts/{artifact['id']}/zip"],
        capture_output=True, timeout=120,
    )
    if proc.returncode or len(proc.stdout) > MAX_INVENTORY:
        raise ValueError("Could not download bounded inventory artifact")
    with zipfile.ZipFile(io.BytesIO(proc.stdout)) as archive:
        entries = archive.infolist()
        if (len(entries) != 1 or entries[0].filename != "codeql-inventory.json"
                or entries[0].file_size > MAX_INVENTORY):
            raise ValueError("Unexpected inventory archive contents")
        document = json.loads(archive.read(entries[0]))
    validate_document(document)
    provenance = document["provenance"]
    policy_sha = provenance.get("policy_sha", "")
    trusted_path = f"{repository}/.github/workflows/_codeql-scan.yml@{policy_sha}"
    references = run.get("referenced_workflows", [])
    if (not re.fullmatch(r"[a-f0-9]{40}", policy_sha)
            or not any(r.get("path") == trusted_path and r.get("sha") == policy_sha
                       and r.get("ref") == f"refs/heads/{repo['default_branch']}" for r in references)
            or document["repository"] != repository or str(provenance.get("run_id")) != run_id
            or str(provenance.get("run_attempt")) != str(run.get("run_attempt"))
            or provenance.get("head_sha") != run.get("head_sha")
            or provenance.get("init_outcome") != "success"
            or provenance.get("analyze_outcome") != "success"
            or not document["complete"] or document["hard_failures"] != 0 or not provenance.get("languages")
            or provenance.get("unscanned_languages")):
        raise ValueError("Incomplete or mismatched scan provenance")
    comparison = gh.strict_api(
        f"repos/{repository}/compare/{policy_sha}...{quote(repo['default_branch'], safe='')}",
    )
    if comparison.get("status") not in ("ahead", "identical"):
        raise ValueError("Scan policy is not accepted default-branch history")
    policy_path = Path(__file__).resolve().parents[4] / "codeql/informational-rules.json"
    if provenance.get("matcher_policy_digest") != inventory.policy_digest(str(policy_path)):
        raise ValueError("Scan policy is stale; run validation again")
    # The inventory says which languages it covered; the trusted scan job itself
    # must have completed successfully, even during the later gate job.
    jobs = gh.strict_pages(
        f"repos/{repository}/actions/runs/{run_id}/attempts/{run['run_attempt']}/jobs?per_page=100", "jobs",
    )
    scans = [j for j in jobs if j.get("name") == "CodeQL / scan"]
    if len(scans) != 1 or scans[0].get("conclusion") != "success":
        raise ValueError("Trusted CodeQL analysis job did not succeed")
    return document


def current_pr(repository: str, document: dict) -> dict:
    provenance = document["provenance"]
    pr = gh.strict_api(f"repos/{repository}/pulls/{number(provenance['pr_number'])}")
    repo = repository_info(repository)
    if (pr.get("state") != "open" or pr.get("draft")
            or pr.get("head", {}).get("sha") != provenance.get("head_sha")
            or pr.get("merge_commit_sha") != provenance.get("merge_sha")
            or pr.get("base", {}).get("sha") != provenance.get("base_sha")
            or pr.get("base", {}).get("ref") != repo["default_branch"]
            or pr.get("base", {}).get("repo", {}).get("id") != repo["id"]):
        raise ValueError("PR head/base/merge changed or is not an active default-branch submission")
    return pr


def check_external(document: dict):
    """URLs can be mutable. Verify actual current archive bytes without executing."""
    archives = document["provenance"].get("archives", {})
    for prefix in document["provenance"].get("external_prefixes", []):
        plugin = prefix.split("/")[1]
        archive = archives.get(plugin)
        if not isinstance(archive, dict) or not re.fullmatch(r"[a-f0-9]{64}", archive.get("sha256", "")):
            raise ValueError("External archive byte provenance missing")
        url = archive.get("url", "")
        if not isinstance(url, str) or not url.startswith("https://"):
            raise ValueError("External source must use HTTPS")
        with urllib.request.urlopen(url, timeout=60) as response:
            if not response.geturl().startswith("https://"):
                raise ValueError("External archive redirected outside HTTPS")
            data = response.read(32 * 1024 * 1024 + 1)
        if len(data) > 32 * 1024 * 1024 or hashlib.sha256(data).hexdigest() != archive["sha256"]:
            raise ValueError("External archive bytes changed; rescan before proceeding")


def accepted_plugins(repository: str, document: dict, accepted_sha: str) -> list[str]:
    """Only exact reviewed bytes now in accepted default-branch source can retire."""
    if not document["complete"] or not re.fullmatch(r"[a-f0-9]{40}", accepted_sha):
        raise ValueError("Complete accepted-source evidence is required")
    repo = repository_info(repository)
    comparison = gh.strict_api(
        f"repos/{repository}/compare/{accepted_sha}...{quote(repo['default_branch'], safe='')}",
    )
    if comparison.get("status") not in ("ahead", "identical"):
        raise ValueError("Commit is not accepted default-branch history")
    # Inspect the current accepted tree, not an old accepted commit if the plugin
    # changed again. Git blob IDs prove exact bytes (including external catalog).
    branch = gh.strict_api(f"repos/{repository}/branches/{quote(repo['default_branch'], safe='')}")
    tree = gh.strict_api(f"repos/{repository}/git/trees/{branch['commit']['sha']}?recursive=1")
    if tree.get("truncated") is not False or not isinstance(tree.get("tree"), list):
        raise ValueError("Accepted-source tree is incomplete")
    document["_accepted_tree_sha"] = branch["commit"]["sha"]
    check_external(document)
    verified = []
    for plugin in document["provenance"]["plugins"]:
        if any(not f["eligible"] and f["location"]["uri"].startswith(f"plugins/{plugin}/")
               for f in document["findings"]):
            continue
        expected = document["provenance"].get("source_trees", {}).get(plugin)
        if not expected:
            continue
        prefix = f"plugins/{plugin}/"
        if any(entry["path"].startswith(prefix) and (
            entry.get("type") not in ("blob", "tree")
            or (entry.get("type") == "blob" and entry.get("mode") not in ("100644", "100755"))
        ) for entry in tree["tree"]):
            continue
        actual = {entry["path"][len(prefix):]: entry["sha"] for entry in tree["tree"]
                  if entry["path"].startswith(prefix) and entry.get("type") == "blob"}
        external = prefix in document["provenance"].get("external_prefixes", [])
        if external:
            actual = {"plugin.json": actual.get("plugin.json")}
            expected = {"plugin.json": expected.get("plugin.json")}
        if actual == expected:
            verified.append(plugin)
    return verified
