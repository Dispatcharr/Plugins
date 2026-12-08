"""Trusted CodeQL query partitioning and fail-closed worker aggregation.

Invoked as ``python -m pluginctl.validate.codeql`` by the reusable workflow.
Configuration files are JSON (valid YAML), requiring no runtime dependencies.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess

from ..core import actions
from . import langs, sarif

PYTHON_SUITE = "codeql/python-queries:codeql-suites/python-security-extended.qls"
PACK_LANGUAGES = {"java-kotlin": "java", "c-cpp": "cpp"}


def resolve(codeql: str, selection: str) -> list[str]:
    result = subprocess.run(
        [codeql, "resolve", "queries", "--format=json", selection],
        check=True, text=True, capture_output=True,
    )
    paths = json.loads(result.stdout)
    if not isinstance(paths, list) or not paths or not all(isinstance(p, str) for p in paths):
        raise ValueError(f"No queries resolved for {selection}")
    return [str(Path(p).resolve()) for p in paths]


def partition(queries: list[str], count: int = 2) -> list[list[str]]:
    if count < 1 or len(queries) != len(set(queries)) or len(queries) < count:
        raise ValueError("Invalid or duplicate query set")
    shards = [sorted(queries)[i::count] for i in range(count)]
    if set().union(*map(set, shards)) != set(queries) or sum(map(len, shards)) != len(queries):
        raise ValueError("Query shards must be disjoint and cover the original suite")
    return shards


def pack_root(query: str) -> Path:
    root = next((p for p in Path(query).parents if (p / "qlpack.yml").is_file()), None)
    if root is None:
        raise ValueError(f"Query has no pack root: {query}")
    return root


def python_suites(codeql: str, directory: Path) -> tuple[list[Path], str]:
    """Resolve, partition, and re-resolve suites before init consumes them."""
    queries = resolve(codeql, PYTHON_SUITE)
    shards = partition(queries)
    directory.mkdir(parents=True, exist_ok=True)
    suites = []
    for index, selected in enumerate(shards):
        suite = directory / f"python-standard-{index}.qls"
        # Import the resolved upstream suite, then select exact pack-relative
        # paths. Unlike absolute query paths, these survive transfer to workers.
        instructions = [
            {"import": "codeql-suites/python-security-extended.qls",
             "from": "codeql/python-queries"},
            {"exclude": {}},
            {"include": {"query path": [
                Path(query).relative_to(pack_root(query)).as_posix() for query in selected
            ]}},
        ]
        suite.write_text(json.dumps(instructions), encoding="utf-8")
        if set(resolve(codeql, str(suite))) != set(selected):
            raise ValueError(f"Generated suite changed query coverage: {suite}")
        suites.append(suite)
    # Absolute bundle locations differ across runners. Hash pack-relative paths,
    # contents, and CLI version instead, to detect changed bundles or query packs.
    version = json.loads(subprocess.check_output([codeql, "version", "--format=json"], text=True))
    digest = hashlib.sha256()
    # version JSON also contains unpackedLocation, which is runner-specific.
    digest.update(json.dumps({"version": version["version"], "sha": version.get("sha")},
                             sort_keys=True).encode())
    for query in sorted(queries):
        path = Path(query)
        root = pack_root(query)
        digest.update((root / "qlpack.yml").read_bytes())
        digest.update(str(path.relative_to(root)).encode())
        digest.update(path.read_bytes())
    return suites, digest.hexdigest()


def prepare(languages: str, codeql: str, output: Path) -> None:
    fingerprint = ""
    suites = []
    if "python" in languages.split(","):
        paths, fingerprint = python_suites(codeql, output.parent / "suites")
        suites = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
    manifest = {"entries": langs.analysis_matrix(languages), "fingerprint": fingerprint,
                "python_suites": suites}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest), encoding="utf-8")


def configure(entry: dict, manifest: dict, trusted: Path) -> Path:
    if entry not in manifest["entries"]:
        raise ValueError("Unexpected analysis matrix entry")
    language = entry["language"]
    pack_language = PACK_LANGUAGES.get(language, language)
    query = "security-extended"
    generated = trusted / ".github/codeql/generated"
    generated.mkdir(parents=True, exist_ok=True)
    if language == "python":
        suites = []
        for index, instructions in enumerate(manifest["python_suites"]):
            suite = generated / f"python-standard-{index}.qls"
            suite.write_text(json.dumps(instructions), encoding="utf-8")
            suites.append(suite)
        if len(suites) != 2:
            raise ValueError("Missing prepared Python query suites")
        query = ("./.github/codeql/queries/python" if entry["shard"] == "custom"
                 else "./" + str(suites[int(entry["shard"])]))
    config = json.loads((trusted / ".github/codeql/codeql-config.yml").read_text(encoding="utf-8"))
    config["disable-default-queries"] = True
    config["queries"] = [{"uses": query}]
    config["packs"] = config["packs"][pack_language]
    path = generated / "config.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    return path


def verify(codeql: str, entry: dict, manifest: dict, trusted: Path) -> None:
    """Verify init's installed bundle before any analysis executes."""
    if entry not in manifest["entries"]:
        raise ValueError("Unexpected analysis matrix entry")
    if entry["language"] != "python":
        return
    generated = trusted / ".github/codeql/generated"
    _, fingerprint = python_suites(codeql, generated / "verification")
    if fingerprint != manifest["fingerprint"]:
        raise ValueError("CodeQL bundle or resolved query set changed since preparation")
    for index, expected in enumerate(manifest["python_suites"]):
        regenerated = json.loads((generated / f"verification/python-standard-{index}.qls").read_text())
        configured = json.loads((generated / f"python-standard-{index}.qls").read_text())
        if regenerated != expected or configured != expected:
            raise ValueError("Prepared and initialized query shard selections differ")


def worker_results(directory: Path, manifest: dict, matrix_result: str) -> tuple[list[dict], bool, list[str]]:
    """Require each expected successful worker's SARIF, even for zero findings."""
    objs = []
    failed = matrix_result != ("success" if manifest["entries"] else "skipped")
    skipped = []
    expected = {entry["id"] for entry in manifest["entries"]}
    if {p.name.removeprefix("codeql-worker-") for p in directory.glob("codeql-worker-*")} != expected:
        failed = True
    for entry in manifest["entries"]:
        worker = directory / f"codeql-worker-{entry['id']}"
        try:
            record = json.loads((worker / "status.json").read_text(encoding="utf-8"))
            if record["entry"] != entry:
                raise ValueError("Worker identity mismatch")
            if record["setup"] != "success" or record["init"] != "success":
                failed = True
                continue
            if record["analyze"] != "success":
                if record["job_status"] == "JOB_STATUS_CONFIGURATION_ERROR":
                    skipped.append(entry["language"])
                else:
                    failed = True
                continue
            results = sarif.load_sarif_dir(str(worker / "sarif-results"))
            if not results or any(not valid_sarif(obj) for obj in results):
                raise ValueError("Missing SARIF runs")
            objs.extend(results)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            actions.error(f"Invalid CodeQL worker {entry['id']}: {exc}")
            failed = True
    return deduplicate(objs), failed, sorted(set(skipped))


def valid_sarif(obj: dict) -> bool:
    if not isinstance(obj, dict) or obj.get("version") != "2.1.0":
        return False
    runs = obj.get("runs")
    return isinstance(runs, list) and bool(runs) and all(
        isinstance(run, dict)
        and isinstance(run.get("tool"), dict)
        and isinstance(run["tool"].get("driver"), dict)
        and isinstance(run.get("results", []), list)
        and all(isinstance(result, dict) and sarif._rule_id(result)
                for result in run.get("results", []))
        and all(invocation.get("executionSuccessful", True)
                for invocation in run.get("invocations", []))
        for run in runs
    )


def deduplicate(objs: list[dict]) -> list[dict]:
    """Keep SARIF runs and their index references intact; remove exact repeats."""
    objs = copy.deepcopy(objs)
    seen = set()
    for obj in objs:
        for run in obj.get("runs", []):
            secmap = sarif.build_secmap(run)
            results = []
            for result in run.get("results") or []:
                canonical = copy.deepcopy(result)
                canonical.pop("ruleIndex", None)
                if "rule" in canonical:
                    canonical["rule"].pop("index", None)
                key = json.dumps([sarif._rule_id(result), sarif.severity_of(result, secmap),
                                  canonical], sort_keys=True)
                if key not in seen:
                    seen.add(key)
                    results.append(result)
            run["results"] = results
    return objs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--languages", default="")
    p.add_argument("--codeql", default="")
    p.add_argument("--output", default="codeql-plan/manifest.json")
    for command in ("configure", "verify"):
        p = sub.add_parser(command)
        if command == "verify":
            p.add_argument("--codeql", required=True)
        p.add_argument("--entry", required=True)
        p.add_argument("--manifest", default="codeql-plan/manifest.json")
        p.add_argument("--trusted", default="_trusted")
    p = sub.add_parser("record")
    p.add_argument("--output", default="worker/status.json")
    p = sub.add_parser("aggregate")
    p.add_argument("--manifest", default="codeql-plan/manifest.json")
    p.add_argument("--directory", default="codeql-workers")
    p.add_argument("--policy", required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.languages, args.codeql, Path(args.output))
    elif args.command == "configure":
        path = configure(json.loads(args.entry),
                         json.loads(Path(args.manifest).read_text()), Path(args.trusted))
        actions.set_output("config", str(path))
    elif args.command == "verify":
        verify(args.codeql, json.loads(args.entry),
               json.loads(Path(args.manifest).read_text()), Path(args.trusted))
    elif args.command == "record":
        record = {"entry": json.loads(os.environ["ENTRY"]),
                  "setup": os.environ["SETUP_OUTCOME"], "init": os.environ["INIT_OUTCOME"],
                  "analyze": os.environ["ANALYZE_OUTCOME"],
                  "job_status": os.environ.get("CODEQL_ACTION_JOB_STATUS", "")}
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(record), encoding="utf-8")
    else:
        manifest = json.loads(Path(args.manifest).read_text())
        objs, failed, skipped = worker_results(
            Path(args.directory), manifest, os.environ["MATRIX_RESULT"])
        unscanned = list(filter(None, os.environ.get("UNSCANNED_LANGS", "").split(",")))
        unscanned.extend(f"codeql-config-error({language})" for language in skipped)
        return sarif.run(
            results_dir="", repo=os.environ["GITHUB_REPOSITORY"], sha=os.environ["SOURCE_SHA"],
            matrix=json.loads(os.environ["PLUGIN_MATRIX"]),
            analyze_outcome="failure" if failed else "success",
            languages_found=bool(manifest["entries"]), languages="",
            unscanned_langs=",".join(unscanned), job_status="", policy_path=args.policy,
            sarif_objs=objs, config_skipped=bool(skipped) and not objs,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
