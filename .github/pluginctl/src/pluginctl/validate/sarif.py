"""CodeQL SARIF parsing: severity bucketing + findings tables.

Replaces the three near-identical ~130-line inline jq programs in
``validate-plugin.yml`` (blocking / medium / low) with one implementation.

Severity model (unchanged): a result's severity is the ``security-severity``
property of its rule (looked up by ``ruleId``), defaulting to 0. Buckets:
  blocking : sev >= 7.0   (HIGH/CRITICAL, fails the PR)
  medium   : 6.0 <= sev < 7.0
  low      : sev < 6.0
"""

from __future__ import annotations

import glob
import gzip
import json
import os
import re
from dataclasses import dataclass

from .. import capabilities, feature_flags
from .. import runtime_manifest

ZWSP = "​"
CAPABILITY_CONTRACT_PREFIX = "plugin/capability-contract/"
SANDBOX_BYPASS_PREFIX = "plugin/sandbox-bypass/"


def load_informational_rules(path: str) -> dict[str, str]:
    """Read a mandatory trusted policy, rejecting ambiguous or broad entries."""
    def unique_object(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError(f"Duplicate policy key: {key}")
            obj[key] = value
        return obj

    with open(path, encoding="utf-8") as fh:
        entries = json.load(fh, object_pairs_hook=unique_object)
    if not isinstance(entries, list):
        raise ValueError("Informational policy must be a list")
    policy = {}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"rule_id", "reason"}:
            raise ValueError("Policy entries require rule_id and reason")
        rule, reason = entry["rule_id"], entry["reason"]
        if (not isinstance(rule, str) or not re.fullmatch(r"[A-Za-z0-9_./-]+", rule)
                or "/" not in rule or not isinstance(reason, str) or not reason.strip()):
            raise ValueError("Policy requires an exact rule ID and nonempty reason")
        if rule in policy:
            raise ValueError(f"Duplicate informational rule: {rule}")
        policy[rule] = reason
    return policy


def is_informational(result: dict, policy: dict[str, str] | None) -> bool:
    return bool(policy and _rule_id(result) in policy and not is_suppressed(result))


def applicable(result: dict) -> bool:
    rid = _rule_id(result)
    if is_sandbox_bypass_rule(rid):
        return feature_flags.SANDBOX_BYPASS_DETECTION and sandbox_result_requires_review(result)
    if is_capability_contract_rule(rid):
        return feature_flags.CAPABILITY_CONTRACT_DETECTION and contract_result_is_finding(result)
    return True


# jq: \[(?<c>[^\]]+)\][(][0-9]+[)]  ->  .c   (strip markdown [text](123) links)
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([0-9]+\)")
_HASH_DIGIT_RE = re.compile(r"#(?=[0-9])")
_WWW_RE = re.compile(r"www\.")
# jq: splits("(?<=[.!?]) ")  ->  split into sentences, dedup, rejoin
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?]) ")


def load_sarif_dir(path: str) -> list[dict]:
    """Load every ``*.sarif`` / ``*.sarif.gz`` under ``path`` (sorted, like the shell glob)."""
    objs: list[dict] = []
    total_bytes = 0
    total_results = 0
    if not os.path.isdir(path):
        return objs
    for pattern in ("*.sarif", "*.sarif.gz"):
        for fn in sorted(glob.glob(os.path.join(path, pattern))):
            if len(objs) >= 64:
                raise ValueError("SARIF file count limit exceeded")
            if fn.endswith(".gz"):
                opener = gzip.open
            else:
                opener = open
            with opener(fn, "rb") as fh:
                data = fh.read(32 * 1024 * 1024 + 1)
            if len(data) > 32 * 1024 * 1024:
                raise ValueError("SARIF decompressed size limit exceeded")
            total_bytes += len(data)
            if total_bytes > 64 * 1024 * 1024:
                raise ValueError("SARIF aggregate size limit exceeded")
            obj = json.loads(data)
            if isinstance(obj, dict) and isinstance(obj.get("runs"), list):
                total_results += sum(
                    len(run.get("results", [])) for run in obj["runs"]
                    if isinstance(run, dict) and isinstance(run.get("results", []), list)
                )
            if total_results > 10_000:
                raise ValueError("SARIF result count limit exceeded")
            objs.append(obj)
    return objs


def valid_sarif(obj: dict) -> bool:
    """Reject malformed or unsuccessful output from a supposedly clean scan."""
    if not isinstance(obj, dict) or obj.get("version") != "2.1.0":
        return False
    runs = obj.get("runs")
    return isinstance(runs, list) and bool(runs) and all(
        isinstance(run, dict)
        and isinstance(run.get("tool"), dict)
        and isinstance(run["tool"].get("driver"), dict)
        and isinstance(run.get("results", []), list)
        and all(isinstance(result, dict) and _rule_id(result)
                for result in run.get("results", []))
        and all(invocation.get("executionSuccessful", True)
                for invocation in run.get("invocations", []))
        for run in runs
    )


def has_language_results(path: str, languages: str) -> bool:
    """CodeQL analyze writes one named SARIF file per initialized language."""
    aliases = {"java-kotlin": "java", "c-cpp": "cpp"}
    expected = [aliases.get(language, language) for language in languages.split(",") if language]
    return bool(expected) and all(
        any(os.path.isfile(os.path.join(path, language + suffix))
            for suffix in (".sarif", ".sarif.gz"))
        for language in expected
    )


def build_secmap(run: dict) -> dict[str, float]:
    """Map ``ruleId -> security-severity`` from driver rules then extension rules.

    jq's ``from_entries`` keeps the last value for a duplicate key, so extension
    rules override driver rules, reproduced here by inserting driver rules first.
    """
    secmap: dict[str, float] = {}
    driver_rules = (run.get("tool", {}).get("driver", {}) or {}).get("rules") or []
    for rule in driver_rules:
        rid = rule.get("id") or ""
        sev = (rule.get("properties", {}) or {}).get("security-severity", "0")
        secmap[rid] = _to_float(sev)
    for ext in (run.get("tool", {}).get("extensions") or []):
        for rule in (ext.get("rules") or []):
            rid = rule.get("id") or ""
            sev = (rule.get("properties", {}) or {}).get("security-severity", "0")
            secmap[rid] = _to_float(sev)
    return secmap


def _to_float(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _rule_id(result: dict) -> str:
    rid = result.get("ruleId")
    if rid is None:
        rid = (result.get("rule") or {}).get("id")
    return "" if rid is None else str(rid)


def severity_of(result: dict, secmap: dict[str, float]) -> float:
    return secmap.get(_rule_id(result), 0.0)


def is_suppressed(result: dict) -> bool:
    """True when CodeQL's own engine recognized and applied a suppression

    (e.g. a correctly-placed inline ``codeql[...]`` comment) - trust that
    signal and never let the result count as blocking/medium/low.
    """
    return len(result.get("suppressions") or []) > 0


def is_sandbox_bypass_rule(rule_id: str) -> bool:
    """True for rules detecting attempts to evade current sandbox wrappers."""
    return rule_id.startswith(SANDBOX_BYPASS_PREFIX)


def is_capability_contract_rule(rule_id: str) -> bool:
    return rule_id.startswith(CAPABILITY_CONTRACT_PREFIX)


def capability_for_rule(rule_id: str) -> str:
    for capability_id, policy in capabilities.KNOWN_CAPABILITIES.items():
        if rule_id in policy.get("codeql_rules", []):
            return capability_id
    return ""


def _uri_plugin_name(result: dict) -> str:
    uri, _ = _location(result)
    parts = uri.replace("\\", "/").split("/")
    return parts[1] if len(parts) > 2 and parts[0] == "plugins" else ""


def _runtime_manifest(plugin_name: str) -> dict | None:
    """Read a runtime manifest from analyzed source, never catalog metadata."""
    if not plugin_name:
        return None
    catalog_path = os.path.join("plugins", plugin_name, "plugin.json")
    try:
        with open(catalog_path, encoding="utf-8") as fh:
            catalog = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(catalog, dict):
        return None
    return runtime_manifest.load(os.path.dirname(catalog_path), catalog)


def contract_result_is_finding(result: dict) -> bool:
    """Find undeclared capabilities in manifests that support declarations."""
    capability_id = capability_for_rule(_rule_id(result))
    manifest = _runtime_manifest(_uri_plugin_name(result))
    if not capability_id or manifest is None:
        return False
    if not capabilities.manifest_version_is_valid(manifest):
        return True
    version = capabilities.parse_manifest_version(manifest)
    return (
        capabilities.capability_contract_rule_applies(_rule_id(result), version)
        and capability_id not in capabilities.effective_capabilities(manifest)
    )


def contract_result_requires_review(result: dict) -> bool:
    if not contract_result_is_finding(result):
        return False
    manifest = _runtime_manifest(_uri_plugin_name(result))
    return (not capabilities.manifest_version_is_valid(manifest)
            or capabilities.manifest_version_enforces_sandbox(
                capabilities.parse_manifest_version(manifest)))


def sandbox_result_requires_review(result: dict) -> bool:
    """Only sandbox-bypass findings in enforcing runtime manifests are findings."""
    manifest = _runtime_manifest(_uri_plugin_name(result))
    if manifest is None:
        return False
    if not capabilities.manifest_version_is_valid(manifest):
        return True
    version = capabilities.parse_manifest_version(manifest)
    return capabilities.sandbox_bypass_rule_applies(_rule_id(result), version)


@dataclass
class Counts:
    blocking: int = 0
    medium: int = 0
    low: int = 0
    suppressed: int = 0
    sandbox_bypass: int = 0
    sandbox_bypass_detected: int = 0
    capability_contract: int = 0
    capability_contract_detected: int = 0
    capability_contract_info: int = 0
    total: int = 0
    informational: int = 0
    sandbox_bypass_review: int = 0
    capability_contract_review: int = 0

    @property
    def warnings(self) -> int:
        return self.total - self.blocking if self.total > self.blocking else 0


def classify(sarif_objs: list[dict], policy: dict[str, str] | None = None) -> Counts:
    counts = Counts()
    for obj in sarif_objs:
        for run in obj.get("runs", []):
            secmap = build_secmap(run)
            for result in (run.get("results") or []):
                if not applicable(result):
                    continue
                is_sandbox = is_sandbox_bypass_rule(_rule_id(result))
                is_contract = is_capability_contract_rule(_rule_id(result))
                informational = is_informational(result, policy)
                if is_contract and not contract_result_requires_review(result) and not informational:
                    counts.capability_contract_info += 1
                    continue
                if is_sandbox:
                    counts.sandbox_bypass_detected += 1
                if is_contract:
                    counts.capability_contract_detected += 1
                if informational:
                    counts.informational += 1
                    continue
                if is_sandbox:
                    counts.sandbox_bypass_review += 1
                if is_contract:
                    counts.capability_contract_review += 1
                if is_suppressed(result):
                    counts.suppressed += 1
                    continue
                if is_sandbox:
                    counts.sandbox_bypass += 1
                    continue
                if is_contract:
                    counts.capability_contract += 1
                    continue
                counts.total += 1
                sev = severity_of(result, secmap)
                if is_blocking(sev):
                    counts.blocking += 1
                elif is_medium(sev):
                    counts.medium += 1
                else:
                    counts.low += 1
    return counts


def process_message(text) -> str:
    """Reproduce the jq message-sanitizing gsub chain, in the same order."""
    msg = "no description" if text is None else str(text)
    msg = msg.replace("\n", " ")
    msg = msg.replace("://", f"{ZWSP}://")
    msg = _WWW_RE.sub(f"www{ZWSP}", msg)
    msg = _HASH_DIGIT_RE.sub(f"#{ZWSP}", msg)
    msg = _MD_LINK_RE.sub(r"\1", msg)
    msg = msg.replace("[", "&#91;").replace("]", "&#93;")
    # Data-flow queries can repeat the same sentence once per source/flow reaching
    # the same sink - collapse repeats while preserving first-seen order.
    sentences = _SENTENCE_SPLIT_RE.split(msg)
    seen: list[str] = []
    for sentence in sentences:
        if sentence not in seen:
            seen.append(sentence)
    return " ".join(seen)


def _location(result: dict) -> tuple[str, str]:
    locs = result.get("locations") or []
    if not locs:
        return "?", "?"
    phys = (locs[0] or {}).get("physicalLocation", {}) or {}
    uri = (phys.get("artifactLocation", {}) or {}).get("uri") or "?"
    start = (phys.get("region", {}) or {}).get("startLine")
    line = "?" if start is None else str(start)
    return uri, line


def findings_table(sarif_objs: list[dict], predicate, repo: str, sha: str,
                   external_prefixes: list[str], *, exclude_sandbox_bypass: bool = False,
                   policy: dict[str, str] | None = None, informational: bool = False) -> str:
    """Render the ``| Rule | Location | Description |`` markdown table.

    ``predicate(sev)`` selects the severity bucket. Locations for files sourced
    from an external ZIP (any of ``external_prefixes``) are rendered as plain
    text since they don't exist in the repo tree.
    """
    lines = ["| Rule | Location | Description |", "|------|----------|-------------|"]
    for obj in sarif_objs:
        for run in obj.get("runs", []):
            secmap = build_secmap(run)
            for result in (run.get("results") or []):
                if is_suppressed(result):
                    continue
                if not applicable(result) or is_informational(result, policy) != informational:
                    continue
                rid = _rule_id(result)
                if not informational and exclude_sandbox_bypass and is_capability_contract_rule(rid):
                    continue
                if not informational and is_sandbox_bypass_rule(rid):
                    if (
                        not feature_flags.SANDBOX_BYPASS_DETECTION
                        or exclude_sandbox_bypass
                        or not sandbox_result_requires_review(result)
                    ):
                        continue
                if not informational and is_capability_contract_rule(rid) and (
                    not feature_flags.CAPABILITY_CONTRACT_DETECTION
                    or not contract_result_requires_review(result)
                ):
                    continue
                sev = severity_of(result, secmap)
                if not predicate(sev):
                    continue
                uri, line = _location(result)
                msg = process_message((result.get("message") or {}).get("text"))
                if informational:
                    msg += " (Informational policy: " + process_message(policy[rid]) + ")"
                    msg = msg.replace("|", "&#124;")
                is_external = any(uri.startswith(p) for p in external_prefixes)
                if uri != "?" and line != "?" and not is_external:
                    loc = f"[{uri}:{line}](https://github.com/{repo}/blob/{sha}/{uri}#L{line})"
                else:
                    loc = f"{uri}:{line}"
                lines.append(f"| `{rid}` | {loc} | {msg} |")
    return "\n".join(lines) + "\n"


def sandbox_findings_table(sarif_objs: list[dict], repo: str, sha: str,
                           external_prefixes: list[str], policy: dict[str, str] | None = None) -> str:
    """Render unsuppressed custom sandbox-bypass findings only."""
    lines = ["| Rule | Location | Description |", "|------|----------|-------------|"]
    if not feature_flags.SANDBOX_BYPASS_DETECTION:
        return "\n".join(lines) + "\n"
    for obj in sarif_objs:
        for run in obj.get("runs", []):
            for result in (run.get("results") or []):
                if is_suppressed(result) or is_informational(result, policy):
                    continue
                rid = _rule_id(result)
                if (
                    not is_sandbox_bypass_rule(rid)
                    or not sandbox_result_requires_review(result)
                ):
                    continue
                uri, line = _location(result)
                msg = process_message((result.get("message") or {}).get("text"))
                is_external = any(uri.startswith(p) for p in external_prefixes)
                if uri != "?" and line != "?" and not is_external:
                    loc = f"[{uri}:{line}](https://github.com/{repo}/blob/{sha}/{uri}#L{line})"
                else:
                    loc = f"{uri}:{line}"
                lines.append(f"| `{rid}` | {loc} | {msg} |")
    return "\n".join(lines) + "\n"


def capability_contract_findings_table(sarif_objs: list[dict], repo: str, sha: str,
                                       external_prefixes: list[str], *, informational: bool = False,
                                       policy: dict[str, str] | None = None) -> str:
    """Render unsuppressed undeclared-capability findings only."""
    lines = ["| Rule | Location | Description |", "|------|----------|-------------|"]
    if not feature_flags.CAPABILITY_CONTRACT_DETECTION:
        return "\n".join(lines) + "\n"
    for obj in sarif_objs:
        for run in obj.get("runs", []):
            for result in (run.get("results") or []):
                if is_informational(result, policy):
                    continue
                if not is_capability_contract_rule(_rule_id(result)):
                    continue
                if not contract_result_is_finding(result):
                    continue
                if informational == contract_result_requires_review(result):
                    continue
                if is_suppressed(result) and not informational:
                    continue
                uri, line = _location(result)
                msg = process_message((result.get("message") or {}).get("text"))
                if is_suppressed(result):
                    msg += " (suppressed)"
                is_external = any(uri.startswith(p) for p in external_prefixes)
                if uri != "?" and line != "?" and not is_external:
                    loc = f"[{uri}:{line}](https://github.com/{repo}/blob/{sha}/{uri}#L{line})"
                else:
                    loc = f"{uri}:{line}"
                lines.append(f"| `{_rule_id(result)}` | {loc} | {msg} |")
    return "\n".join(lines) + "\n"


def suppressed_findings_table(sarif_objs: list[dict], repo: str, sha: str,
                              external_prefixes: list[str]) -> str:
    """Same shape as :func:`findings_table`, but for suppressed results.

    Selection is by ``.suppressions`` rather than a severity bucket.
    """
    lines = ["| Rule | Location | Description |", "|------|----------|-------------|"]
    for obj in sarif_objs:
        for run in obj.get("runs", []):
            for result in (run.get("results") or []):
                if not is_suppressed(result):
                    continue
                rid = _rule_id(result)
                if is_sandbox_bypass_rule(rid) and (
                    not feature_flags.SANDBOX_BYPASS_DETECTION
                    or not sandbox_result_requires_review(result)
                ):
                    continue
                if is_capability_contract_rule(rid) and (
                    not feature_flags.CAPABILITY_CONTRACT_DETECTION
                    or not contract_result_requires_review(result)
                ):
                    continue
                uri, line = _location(result)
                msg = process_message((result.get("message") or {}).get("text"))
                is_external = any(uri.startswith(p) for p in external_prefixes)
                if uri != "?" and line != "?" and not is_external:
                    loc = f"[{uri}:{line}](https://github.com/{repo}/blob/{sha}/{uri}#L{line})"
                else:
                    loc = f"{uri}:{line}"
                lines.append(f"| `{rid}` | {loc} | {msg} |")
    return "\n".join(lines) + "\n"


# Bucket predicates matching JQ_BLOCKING / JQ_MEDIUM / JQ_LOW.
def is_blocking(sev: float) -> bool:
    return sev >= 7.0


def is_medium(sev: float) -> bool:
    return 6.0 <= sev < 7.0


def is_low(sev: float) -> bool:
    return sev < 6.0


def external_prefixes_for(matrix: list[str]) -> list[str]:
    """``plugins/<slug>/`` for every changed plugin whose source_type is external."""
    prefixes: list[str] = []
    for plugin in matrix:
        pjson = os.path.join("plugins", plugin, "plugin.json")
        if not os.path.isfile(pjson):
            continue
        try:
            with open(pjson, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, json.JSONDecodeError):
            continue
        if (data.get("source_type") or "local") == "external":
            prefixes.append(f"plugins/{plugin}/")
    return prefixes


def compute_status(blocking: int, analyze_failed: bool, languages_found: bool,
                   config_error: bool) -> str:
    """codeql_status ladder: failure > skipped > success (matches the Bash)."""
    if blocking > 0 or analyze_failed:
        return "failure"
    if not languages_found or config_error:
        return "skipped"
    return "success"


def run(results_dir: str, repo: str, sha: str, matrix: list[str],
        analyze_outcome: str, languages_found: bool, languages: str,
        unscanned_langs: str, job_status: str, *, policy_path: str,
        init_outcome: str) -> int:
    """Full ``pluginctl sarif`` handler: counts, findings files, status outputs."""
    from ..core import actions

    policy = load_informational_rules(policy_path)
    objs = load_sarif_dir(results_dir)
    if analyze_outcome == "success" and any(not valid_sarif(obj) for obj in objs):
        raise ValueError("CodeQL reported success but produced invalid or unsuccessful SARIF")
    counts = classify(objs, policy)
    external_prefixes = external_prefixes_for(matrix)

    actions.log(
        f"Found {counts.blocking} high/critical, {counts.medium} medium, "
        f"{counts.low} low, {counts.suppressed} suppressed, "
        f"{counts.informational} informational policy, "
        f"{counts.sandbox_bypass} sandbox-bypass, {counts.capability_contract} capability-contract, and "
        f"{counts.warnings} other CodeQL result(s)"
    )
    actions.set_output("codeql_errors", str(counts.blocking))
    actions.set_output("codeql_warnings", str(counts.warnings))
    actions.set_output("codeql_mediums", str(counts.medium))
    actions.set_output("codeql_lows", str(counts.low + counts.informational))
    actions.set_output("codeql_suppressed", str(counts.suppressed))
    actions.set_output("codeql_sandbox_bypass", str(counts.sandbox_bypass))
    actions.set_output("codeql_sandbox_bypass_detected", str(counts.sandbox_bypass_detected))
    actions.set_output("codeql_capability_contract", str(counts.capability_contract))
    actions.set_output("codeql_capability_contract_detected", str(counts.capability_contract_detected))
    actions.set_output("codeql_capability_contract_info", str(counts.capability_contract_info))
    actions.set_output("codeql_sandbox_bypass_review", str(counts.sandbox_bypass_review))
    actions.set_output("codeql_capability_contract_review", str(counts.capability_contract_review))

    if counts.blocking > 0:
        _write("codeql-findings.md",
               findings_table(objs, is_blocking, repo, sha, external_prefixes,
                               exclude_sandbox_bypass=True, policy=policy))
    if counts.medium > 0:
        _write("codeql-medium-findings.md",
               findings_table(objs, is_medium, repo, sha, external_prefixes,
                               exclude_sandbox_bypass=True, policy=policy))
    if counts.low + counts.informational > 0:
        table = findings_table(objs, is_low, repo, sha, external_prefixes,
                               exclude_sandbox_bypass=True, policy=policy)
        informational = findings_table(objs, lambda sev: True, repo, sha, external_prefixes,
                                       policy=policy, informational=True)
        _write("codeql-low-findings.md",
               table + "\n".join(informational.splitlines()[2:]) + ("\n" if counts.informational else ""))
    if counts.sandbox_bypass > 0:
        _write("codeql-sandbox-findings.md",
               sandbox_findings_table(objs, repo, sha, external_prefixes, policy))
    if counts.capability_contract > 0:
        _write("codeql-capability-contract-findings.md",
               capability_contract_findings_table(objs, repo, sha, external_prefixes, policy=policy))
    if counts.capability_contract_info > 0:
        _write("codeql-capability-info-findings.md",
               capability_contract_findings_table(objs, repo, sha, external_prefixes,
                                                  informational=True, policy=policy))
    if counts.suppressed > 0:
        _write("codeql-suppressed-findings.md",
               suppressed_findings_table(objs, repo, sha, external_prefixes))

    analyze_failed = languages_found and (init_outcome != "success" or analyze_outcome != "success")
    config_error_langs = ""
    if (init_outcome == "success" and analyze_outcome == "failure"
            and job_status == "JOB_STATUS_CONFIGURATION_ERROR"):
        actions.warning(
            "CodeQL reported a configuration error (no indexable source found) for "
            f"language(s): {languages}. Treating as skipped instead of failing the PR."
        )
        config_error_langs = f"codeql-config-error({languages.replace(',', '+')})"
        unscanned_langs = f"{unscanned_langs},{config_error_langs}" if unscanned_langs else config_error_langs
        analyze_failed = False

    if (languages_found and not analyze_failed and not config_error_langs
            and (not objs or not has_language_results(results_dir, languages))):
        actions.error(f"CodeQL reported success but SARIF is missing for expected language(s): {languages}")
        analyze_failed = True
    status = compute_status(counts.blocking, analyze_failed, languages_found, bool(config_error_langs))
    actions.set_output("codeql_status", status)
    actions.set_output("codeql_unscanned_langs", unscanned_langs)
    from ..security import inventory

    provenance = inventory.environment_provenance(
        sha=sha, languages=languages, unscanned=unscanned_langs,
        external_prefixes=external_prefixes,
    )
    provenance["matcher_policy_digest"] = inventory.policy_digest(policy_path)
    provenance["init_outcome"] = init_outcome
    provenance["analyze_outcome"] = analyze_outcome
    provenance["plugins"] = matrix
    from pathlib import Path
    provenance["source_trees"] = {
        plugin: inventory.source_tree(Path.cwd(), plugin, external=f"plugins/{plugin}/" in external_prefixes)
        for plugin in matrix
    }
    provenance["archives"] = {}
    archive_dir = os.environ.get("INVENTORY_ARCHIVE_DIR")
    if archive_dir:
        from pathlib import Path
        for plugin in matrix:
            if not re.fullmatch(r"[A-Za-z0-9_-]+", plugin):
                raise ValueError("Unsafe inventory plugin slug")
            path = Path(archive_dir) / (plugin + ".json")
            if path.is_file() and path.stat().st_size <= 1024 * 1024:
                provenance["archives"][plugin] = json.loads(path.read_bytes())
    complete = bool(
        languages_found and init_outcome == "success" and analyze_outcome == "success"
        and not analyze_failed and not config_error_langs and not unscanned_langs
        and objs and has_language_results(results_dir, languages)
    )
    evidence = inventory.build(
        objs, repository=repo, policy=policy, provenance=provenance, complete=complete,
    )
    from ..core.jsonio import dumps_formatted
    _write("codeql-inventory.json", dumps_formatted(evidence))
    actions.step_summary(inventory.summary(evidence))
    actions.set_output("codeql_review_detected", str(sum(
        bool(entry["review_reasons"]) for entry in evidence["findings"]
    )))
    actions.set_output("codeql_review_approved", "0")
    actions.set_output("codeql_review_pending", str(sum(
        bool(entry["review_reasons"]) for entry in evidence["findings"]
    )))
    # Always exit 0: the workflow fails the job from a separate step keyed on
    # codeql_status, so the findings-artifact uploads always run first (as in V1).
    return 0


def _write(path: str, content: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
