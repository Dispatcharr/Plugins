"""Versioned discovery inventory. No inventory entry grants an exemption."""

from __future__ import annotations

import os
import re
from collections import Counter
from pathlib import Path

from ..core.git import run as git
from ..core.hashing import file_digests
from .fingerprints import Ineligible, VERSION, digest, python_evidence, read_source

SCHEMA_VERSION = 1
MAX_FINDINGS = 10_000


def source_tree(root: Path, plugin: str, *, external: bool = False) -> dict[str, str] | None:
    """Use Git's tree and dirty checks instead of rehashing the checkout."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", plugin):
        return None
    prefix = f"plugins/{plugin}/"
    path = prefix + "plugin.json" if external else prefix

    def run(*args):
        return git("-C", str(root), *args, "--", path, check=False)

    if run("diff", "--quiet", "--no-ext-diff", "--no-textconv", "HEAD").returncode:
        return None
    untracked = run("ls-files", "--others")
    if untracked.returncode or untracked.stdout:
        return None
    tree = run("ls-tree", "-rz", "HEAD")
    if tree.returncode:
        return None
    files = {}
    for entry in tree.stdout.split("\0"):
        if not entry:
            continue
        metadata, name = entry.split("\t", 1)
        mode, kind, oid = metadata.split()
        if mode not in ("100644", "100755") or kind != "blob" or len(files) >= 2000:
            return None
        files[name.removeprefix(prefix)] = oid
    return files if "plugin.json" in files else None


def policy_digest(policy_path: str) -> str:
    """Hash trusted query and matcher bytes, not the unrelated repository SHA."""
    policy_file = Path(policy_path)
    files = {}
    paths = sorted(policy_file.parent.rglob("*"))
    if len(paths) > 2000:
        raise ValueError("Trusted policy file count limit")
    for path in paths:
        if path.is_file() and path.suffix in (".ql", ".qll", ".json", ".yml", ".yaml"):
            if path.is_symlink() or path.stat().st_size > 2 * 1024 * 1024:
                raise ValueError("Unsafe or oversized trusted policy")
            files["queries/" + path.relative_to(policy_file.parent).as_posix()] = file_digests(path, "sha256")[0]
    package = Path(__file__).resolve().parents[1]
    for relative in (
        "security/fingerprints.py", "security/inventory.py", "validate/sarif.py",
        "capabilities.py", "feature_flags.py", "runtime_manifest.py",
    ):
        files[relative] = file_digests(package / relative, "sha256")[0]
    return digest(files)


def _manifest(root: Path, plugin: str) -> dict:
    import json

    data, _, _ = read_source(root, f"plugins/{plugin}/plugin.json")
    catalog = json.loads(data)
    if not isinstance(catalog, dict):
        raise Ineligible("invalid catalog manifest")
    if catalog.get("source_type") == "external":
        data, _, _ = read_source(root, f"plugins/{plugin}/.dispatcharr-runtime-manifest.json")
        manifest = json.loads(data)
    else:
        manifest = catalog if "manifest_version" in catalog else None
    if manifest is not None and not isinstance(manifest, dict):
        raise Ineligible("invalid runtime manifest")
    # Release versions and descriptive metadata are not runtime policy.
    keys = ("manifest_version", "capabilities", "min_dispatcharr_version")
    return {key: manifest.get(key) for key in keys} if manifest is not None else {}


def build(objs: list[dict], *, repository: str, policy: dict[str, str],
          provenance: dict, complete: bool, root: Path | None = None) -> dict:
    from ..validate import sarif

    root = root or Path.cwd()
    entries = []
    syntax_budget = 256

    def fingerprint(physical, column_kind):
        nonlocal syntax_budget
        syntax_budget -= 1
        if syntax_budget < 0:
            raise Ineligible("scan syntax evidence work limit")
        return python_evidence(root, physical, column_kind=column_kind)

    for obj in objs:
        for run in obj.get("runs", []):
            secmap = sarif.build_secmap(run)
            tool = run.get("tool", {})
            components = [tool.get("driver", {})] + tool.get("extensions", [])
            query_tools = [{k: component.get(k) for k in (
                "name", "version", "semanticVersion", "guid",
            )} for component in components]
            descriptors = {rule["id"]: rule for component in components
                           for rule in component.get("rules", []) if rule.get("id")}
            for result in run.get("results", []):
                if len(entries) >= MAX_FINDINGS:
                    raise ValueError("Finding inventory size limit exceeded")
                if not sarif.applicable(result):
                    continue
                rule = sarif._rule_id(result)
                uri, line = sarif._location(result)
                suppressed = sarif.is_suppressed(result)
                informational = sarif.is_informational(result, policy)
                reasons = []
                if not informational:
                    if suppressed and (not sarif.is_capability_contract_rule(rule)
                                       or sarif.contract_result_requires_review(result)):
                        reasons.append("suppression")
                    if sarif.is_sandbox_bypass_rule(rule):
                        reasons.append("sandbox-bypass")
                    if sarif.is_capability_contract_rule(rule) and sarif.contract_result_requires_review(result):
                        reasons.append("capability-contract")
                entry = {
                    "finding_id": None, "digest": None, "identity": None,
                    "rule": rule, "location": {"uri": uri, "line": line},
                    "severity": sarif.severity_of(result, secmap),
                    "review_reasons": reasons, "eligible": False, "limitations": [],
                    "status": "Pending" if reasons else "Detected",
                }
                try:
                    if len(result.get("locations", [])) != 1:
                        raise Ineligible("requires one primary source location")
                    descriptor = descriptors.get(rule, {})
                    evidence = fingerprint(
                        result["locations"][0].get("physicalLocation", {}),
                        run.get("columnKind", "utf16CodeUnits"),
                    )
                    entry["source_sha256"] = evidence.pop("source_sha256")
                    manifest = _manifest(root, evidence["plugin"])
                    flow = []
                    topology = []
                    if result.get("stacks"):
                        raise Ineligible("required stack context unsupported")
                    if descriptor.get("properties", {}).get("kind") == "path-problem" and not result.get("codeFlows"):
                        raise Ineligible("required data-flow evidence missing")
                    locations = list(result.get("relatedLocations", []))
                    topology.extend({"related_id": loc.get("id")} for loc in locations)
                    for flow_index, code_flow in enumerate(result.get("codeFlows", [])):
                        threads = code_flow.get("threadFlows", [])
                        if not threads:
                            raise Ineligible("required flow threads missing")
                        for thread_index, thread in enumerate(threads):
                            steps = thread.get("locations", [])
                            if not steps:
                                raise Ineligible("required flow locations missing")
                            locations.extend(step.get("location", {}) for step in steps)
                            topology.extend({
                                "flow": flow_index, "thread": thread_index,
                                "step": {key: step.get(key) for key in (
                                    "kinds", "state", "nestingLevel", "executionOrder", "importance",
                                )},
                                "initial_state": thread.get("initialState"),
                            } for step in steps)
                    if len(locations) > 64:
                        raise Ineligible("flow context size limit")
                    for location in locations:
                        context = fingerprint(
                            location.get("physicalLocation", {}),
                            run.get("columnKind", "utf16CodeUnits"),
                        )
                        if context["plugin"] != evidence["plugin"]:
                            raise Ineligible("cross-plugin data-flow context unsupported")
                        context.pop("source_sha256")
                        flow.append(context)
                    if uri.startswith(tuple(provenance.get("external_prefixes", []))):
                        archive = provenance.get("archives", {}).get(evidence["plugin"], {})
                        if archive.get("files", {}).get(evidence["path"]) != entry["source_sha256"]:
                            raise Ineligible("external source byte provenance missing")
                    identity = {
                        "version": VERSION, "repository": repository, "rule": rule,
                        "occurrence": evidence, "manifest_policy": manifest,
                        "suppressed": suppressed,
                        "suppressions": [{
                            "kind": s.get("kind"), "status": s.get("status"),
                            "justification": (" ".join(s["justification"].split())
                                              if isinstance(s.get("justification"), str)
                                              else s.get("justification")),
                        } for s in result.get("suppressions", [])],
                        "policy": provenance.get("matcher_policy_digest", ""),
                        "query_tools": query_tools, "rule_descriptor": descriptor,
                        "flow_contexts": flow,
                        "flow_topology": topology,
                    }
                    entry["identity"] = identity
                    entry["digest"] = digest(identity)
                    if not provenance.get("matcher_policy_digest"):
                        raise Ineligible("trusted matcher/query policy unavailable")
                    entry["eligible"] = True
                except (Ineligible, KeyError, TypeError, ValueError, RecursionError) as exc:
                    entry["limitations"].append(str(exc))
                entries.append(entry)
    # Display references are short; matching retains the full identity digest.
    assign_ids(entries)
    return {
        "schema_version": SCHEMA_VERSION, "mode": "occurrence-inventory",
        "repository": repository, "provenance": provenance, "complete": complete,
        "hard_failures": sarif.classify(objs, policy).blocking,
        "findings": entries,
    }


def references(finding: dict) -> tuple[str, str]:
    identity, full = finding["identity"], finding["digest"]
    return (
        f"{identity['rule'].rsplit('/', 1)[-1]}/{full[:32]}",
        f"{identity['occurrence']['plugin']}/{full}",
    )


def assign_ids(entries: list[dict]) -> None:
    identified = [e for e in entries if e["digest"] and e["eligible"]]
    counts = Counter(entry["digest"] for entry in identified)
    short_counts = Counter(references(entry)[0] for entry in identified)
    for entry in identified:
        full = entry["digest"]
        if counts[full] > 1:
            entry["eligible"] = False
            entry["limitations"].append("duplicate full occurrence identity")
        elif short_counts[references(entry)[0]] > 1:
            entry["eligible"] = False
            entry["limitations"].append("ambiguous short finding ID")
        else:
            entry["finding_id"] = references(entry)[0]


def summary(inventory: dict) -> str:
    def escape(value):
        # Numeric entities also prevent Markdown links, mentions and fences.
        return "".join(c if c.isalnum() or c in " /._:-" else f"&#{ord(c)};"
                       for c in str(value)[:512])

    lines = [
        "## Finding references", "",
        "| Finding ID | Rule | Location | Status |",
        "|---|---|---|---|",
    ]
    # Prioritize every generated ID (syntax work is separately capped at 256)
    # while bounding summaries of noisy, ineligible detections.
    ordered = sorted(inventory["findings"], key=lambda f: not bool(f["finding_id"]))
    for entry in ordered[:512]:
        reference = entry["finding_id"] or "Unavailable"
        location = entry["location"]
        lines.append("| " + " | ".join(escape(v) for v in (
            reference, entry["rule"], f'{location["uri"]}:{location["line"]}', entry["status"],
        )) + " |")
    if len(ordered) > 512:
        lines.extend(["", f"{len(ordered) - 512} additional detections are in the JSON inventory."])
    if not inventory["complete"]:
        lines.extend(["", "**Incomplete scan; cannot authorize approval.**"])
    return "\n".join(lines) + "\n"


def environment_provenance(*, sha: str, languages: str, unscanned: str,
                           external_prefixes: list[str]) -> dict:
    return {
        "merge_sha": sha, "head_sha": os.environ.get("INVENTORY_HEAD_SHA", ""),
        "base_sha": os.environ.get("INVENTORY_BASE_SHA", ""),
        "pr_number": os.environ.get("INVENTORY_PR_NUMBER", ""),
        "run_id": os.environ.get("GITHUB_RUN_ID", ""),
        "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT", ""),
        "workflow_ref": os.environ.get("GITHUB_WORKFLOW_REF", ""),
        "policy_sha": os.environ.get("INVENTORY_POLICY_SHA", ""),
        "languages": languages.split(",") if languages else [],
        "unscanned_languages": unscanned.split(",") if unscanned else [],
        "external_prefixes": external_prefixes,
    }
