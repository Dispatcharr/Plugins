import copy
import gzip
import json
from pathlib import Path

import pytest

from pluginctl.validate import codeql, langs, sarif


def document(results=None):
    return {"version": "2.1.0", "runs": [{"tool": {"driver": {"name": "CodeQL"}},
                                       "results": results or []}]}


def worker(tmp_path, entry, *, setup="success", init="success", analyze="success",
           job_status="", sarif_doc=None):
    path = tmp_path / f"codeql-worker-{entry['id']}"
    path.mkdir()
    (path / "status.json").write_text(json.dumps({
        "entry": entry, "setup": setup, "init": init, "analyze": analyze,
        "job_status": job_status,
    }))
    if sarif_doc is not None:
        (path / "sarif-results").mkdir()
        (path / "sarif-results" / "python.sarif").write_text(json.dumps(sarif_doc))
    return path


def test_matrix_is_stable_and_distinct_from_plugin_matrix():
    entries = langs.analysis_matrix("python,javascript,java-kotlin")
    assert [entry["id"] for entry in entries] == [
        "python-standard-0", "python-standard-1", "python-custom", "javascript", "java-kotlin"]
    assert langs.analysis_matrix("") == []
    assert len({entry["id"] for entry in entries}) == len(entries)


def test_shards_cover_upstream_additions_without_duplicates():
    queries = [f"query-{i}.ql" for i in range(13)]
    shards = codeql.partition(queries)
    assert codeql.partition(list(reversed(queries))) == shards
    assert set(shards[0]).isdisjoint(shards[1])
    assert set().union(*map(set, shards)) == set(queries)
    assert abs(len(shards[0]) - len(shards[1])) <= 1
    with pytest.raises(ValueError):
        codeql.partition(queries + queries[:1])
    with pytest.raises(ValueError):
        codeql.partition([])


def test_portable_suites_are_revalidated_and_fingerprinted(tmp_path, monkeypatch):
    (tmp_path / "qlpack.yml").write_text("name: codeql/python-queries")
    queries = []
    for name in ("a", "b", "c"):
        path = tmp_path / f"{name}.ql"
        path.write_text(name)
        queries.append(str(path))

    def resolve(_, selection):
        if selection == codeql.PYTHON_SUITE:
            return queries
        instructions = json.loads(Path(selection).read_text())
        assert instructions[0] == {
            "import": "codeql-suites/python-security-extended.qls", "from": "codeql/python-queries"}
        assert instructions[1] == {"exclude": {}}
        return [str(tmp_path / path) for path in instructions[2]["include"]["query path"]]

    monkeypatch.setattr(codeql, "resolve", resolve)
    monkeypatch.setattr(codeql.subprocess, "check_output", lambda *a, **k: '{"version":"2.99.0"}')
    suites, original = codeql.python_suites("codeql", tmp_path / "generated")
    assert len(suites) == 2
    assert str(tmp_path) not in suites[0].read_text()
    manifest = {"entries": langs.analysis_matrix("python"), "fingerprint": original,
                "python_suites": [json.loads(path.read_text()) for path in suites]}
    output = tmp_path / "manifest.json"
    codeql.prepare("python", "codeql", output)
    assert json.loads(output.read_text()) == manifest
    generated = tmp_path / ".github/codeql/generated"
    generated.mkdir(parents=True)
    for index, suite in enumerate(suites):
        (generated / f"python-standard-{index}.qls").write_text(suite.read_text())
    codeql.verify("codeql", manifest["entries"][0], manifest, tmp_path)
    (generated / "python-standard-0.qls").write_text("[]")
    with pytest.raises(ValueError, match="selections differ"):
        codeql.verify("codeql", manifest["entries"][0], manifest, tmp_path)
    _, unchanged = codeql.python_suites("codeql", tmp_path / "elsewhere")
    assert unchanged == original
    monkeypatch.setattr(codeql.subprocess, "check_output",
                        lambda *a, **k: '{"version":"2.99.0","unpackedLocation":"/other/runner"}')
    assert codeql.python_suites("codeql", tmp_path / "elsewhere")[1] == original
    (tmp_path / "a.ql").write_text("changed")
    assert codeql.python_suites("codeql", tmp_path / "generated")[1] != original
    monkeypatch.setattr(codeql, "resolve", lambda *a: queries)
    with pytest.raises(ValueError, match="coverage"):
        codeql.python_suites("codeql", tmp_path / "generated")


def test_config_disables_default_queries_and_preserves_suppression(tmp_path, monkeypatch):
    entries = langs.analysis_matrix("python,javascript")
    manifest = {"entries": entries, "fingerprint": "expected",
                "python_suites": [[{"description": "first"}], [{"description": "second"}]]}
    config_dir = tmp_path / ".github/codeql"
    config_dir.mkdir(parents=True)
    (config_dir / "codeql-config.yml").write_text(json.dumps({
        "packs": {language: [f"codeql/{language}-queries:AlertSuppression.ql"]
                  for language in ("python", "javascript")},
        "paths-ignore": [".github/codeql/**", "_trusted/**"],
    }))
    def unexpected_resolution(*args):
        pytest.fail("Configuring a worker must not require CodeQL before init")

    monkeypatch.setattr(codeql, "python_suites", unexpected_resolution)
    for entry in entries:
        path = codeql.configure(entry, manifest, tmp_path)
        config = json.loads(path.read_text())
        assert config["disable-default-queries"]
        assert "AlertSuppression.ql" in config["packs"][0]
        if entry["shard"] == "custom":
            assert config["queries"] == [{"uses": "./.github/codeql/queries/python"}]
        elif entry["language"] == "python":
            assert config["queries"][0]["uses"].endswith(".qls")
        else:
            assert config["queries"] == [{"uses": "security-extended"}]
    manifest["fingerprint"] = "changed"
    monkeypatch.setattr(codeql, "python_suites", lambda *a: ([], "expected"))
    with pytest.raises(ValueError, match="changed"):
        codeql.verify("codeql", entries[0], manifest, tmp_path)


def test_workflow_separates_setup_from_init_and_checks_initialized_queries():
    workflow = (Path(__file__).resolve().parents[2] / "workflows/_codeql-scan.yml").read_text()
    prepare, workers = workflow.split("\n  analyze:", 1)
    analyze, aggregate = workers.split("\n  aggregate:", 1)
    assert "github/codeql-action/setup-codeql@v4" in prepare
    assert "github/codeql-action/init@v4" not in prepare
    assert "github/codeql-action/setup-codeql@" not in analyze
    assert "codeql-bundle-v${{ needs.prepare.outputs.codeql_version }}" in analyze
    assert "name: ${{ matrix.label }}" in analyze
    assert analyze.index("codeql configure") < analyze.index("github/codeql-action/init@v4")
    assert analyze.index("github/codeql-action/init@v4") < analyze.index("codeql verify")
    assert analyze.index("codeql verify") < analyze.index("github/codeql-action/analyze@v4")
    assert "SETUP_OUTCOME: ${{ steps.verify.outcome }}" in analyze
    assert "if: always()" in aggregate


def test_aggregation_keeps_same_named_files_in_separate_worker_dirs(tmp_path):
    entries = langs.analysis_matrix("javascript,ruby")
    for entry in entries:
        worker(tmp_path, entry, sarif_doc=document([{"ruleId": entry["language"] + "/test"}]))
    objs, failed, skipped = codeql.worker_results(tmp_path, {"entries": entries}, "success")
    assert not failed and not skipped
    assert len(objs) == 2
    assert sum(len(obj["runs"][0]["results"]) for obj in objs) == 2


def test_compressed_results_preserve_suppression_counts(tmp_path):
    entry = langs.analysis_matrix("python")[0]
    path = worker(tmp_path, entry)
    (path / "sarif-results").mkdir()
    doc = document([{"ruleId": "py/test", "suppressions": [{"kind": "inSource"}]}])
    with gzip.open(path / "sarif-results/python.sarif.gz", "wt", encoding="utf-8") as fh:
        json.dump(doc, fh)
    objs, failed, _ = codeql.worker_results(tmp_path, {"entries": [entry]}, "success")
    assert not failed
    assert sarif.classify(objs).suppressed == 1


@pytest.mark.parametrize("defect", ["missing-worker", "missing-sarif", "init", "setup",
                                   "analyze", "wrong-entry", "malformed-sarif", "missing-status",
                                   "cancelled", "artifact-failure", "skipped-matrix"])
def test_infrastructure_failures_never_pass(tmp_path, defect):
    entry = langs.analysis_matrix("javascript")[0]
    if defect != "missing-worker":
        path = worker(tmp_path, entry, **{
            **({defect: "failure"} if defect in {"init", "setup", "analyze"} else {}),
            "sarif_doc": None if defect == "missing-sarif" else document(),
        })
        if defect == "wrong-entry":
            (path / "status.json").write_text('{"entry":{}}')
        if defect == "missing-status":
            (path / "status.json").unlink()
        if defect == "malformed-sarif":
            (path / "sarif-results/python.sarif").write_text('{"runs":[]}')
    outcome = {"cancelled": "cancelled", "artifact-failure": "failure",
               "skipped-matrix": "skipped"}.get(defect, "success")
    assert codeql.worker_results(tmp_path, {"entries": [entry]}, outcome)[1]


def test_no_supported_languages_is_skipped_not_failed(tmp_path):
    assert codeql.worker_results(tmp_path, {"entries": []}, "skipped") == ([], False, [])


def test_configuration_skip_and_success_preserve_partial_results(tmp_path):
    entries = langs.analysis_matrix("javascript,ruby")
    worker(tmp_path, entries[0], analyze="failure", job_status="JOB_STATUS_CONFIGURATION_ERROR")
    worker(tmp_path, entries[1], sarif_doc=document())
    objs, failed, skipped = codeql.worker_results(tmp_path, {"entries": entries}, "success")
    assert not failed and skipped == ["javascript"] and objs
    # A successful worker wins over configuration-only skips, but blocking and
    # infrastructure failures always win over both.
    config_skipped = bool(skipped) and not objs
    assert sarif.compute_status(0, failed, True, config_skipped) == "success"
    assert sarif.compute_status(1, failed, True, config_skipped) == "failure"
    assert sarif.compute_status(0, True, True, config_skipped) == "failure"


def test_configuration_only_skips(tmp_path):
    entry = langs.analysis_matrix("ruby")[0]
    worker(tmp_path, entry, analyze="failure", job_status="JOB_STATUS_CONFIGURATION_ERROR")
    objs, failed, skipped = codeql.worker_results(tmp_path, {"entries": [entry]}, "success")
    assert not objs and not failed and skipped == ["ruby"]
    assert sarif.compute_status(0, failed, True, bool(skipped) and not objs) == "skipped"


def test_configuration_skip_does_not_mask_other_worker_failure(tmp_path):
    entries = langs.analysis_matrix("javascript,ruby")
    worker(tmp_path, entries[0], analyze="failure", job_status="JOB_STATUS_CONFIGURATION_ERROR")
    worker(tmp_path, entries[1], analyze="failure")
    objs, failed, skipped = codeql.worker_results(tmp_path, {"entries": entries}, "success")
    assert failed and skipped == ["javascript"]
    assert sarif.compute_status(0, failed, True, bool(skipped) and not objs) == "failure"


def test_dedup_preserves_runs_indices_and_suppression_state():
    first = document([{"ruleId": "py/test", "ruleIndex": 0, "message": {"text": "test"}}])
    second = copy.deepcopy(first)
    second["runs"][0]["results"][0]["ruleIndex"] = 5
    suppressed = copy.deepcopy(second)
    suppressed["runs"][0]["results"][0]["suppressions"] = [{"kind": "inSource"}]
    objs = codeql.deduplicate([first, second, suppressed])
    assert [len(obj["runs"][0]["results"]) for obj in objs] == [1, 0, 1]
    assert len(second["runs"][0]["results"]) == 1


def test_aggregate_cli_emits_blocking_and_combined_low_artifacts(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    entries = langs.analysis_matrix("javascript")
    rule = "py/overly-permissive-file"
    doc = document([{"ruleId": rule}, {"ruleId": "py/unlisted"}])
    doc["runs"][0]["tool"]["driver"]["rules"] = [
        {"id": rid, "properties": {"security-severity": 9.8}}
        for rid in (rule, "py/unlisted")]
    directory = tmp_path / "workers"
    directory.mkdir()
    worker(directory, entries[0], sarif_doc=doc)
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"entries": entries, "fingerprint": ""}))
    policy = tmp_path / "policy.json"
    policy.write_text(json.dumps([{"rule_id": rule, "reason": "Accepted example"}]))
    for key, value in {
        "MATRIX_RESULT": "success", "GITHUB_REPOSITORY": "org/repo",
        "SOURCE_SHA": "sha", "PLUGIN_MATRIX": "[]",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr("sys.argv", ["codeql", "aggregate", "--manifest", str(manifest),
                                   "--directory", str(directory), "--policy", str(policy)])
    outputs = {}
    monkeypatch.setattr(codeql.actions, "set_output", lambda k, v: outputs.update({k: v}))
    assert codeql.main() == 0  # final workflow step enforces the status after uploads
    assert outputs["codeql_status"] == "failure"
    assert outputs["codeql_errors"] == outputs["codeql_lows"] == "1"
    assert "py/unlisted" in (tmp_path / "codeql-findings.md").read_text()
    assert rule not in (tmp_path / "codeql-findings.md").read_text()
    assert "Accepted example" in (tmp_path / "codeql-low-findings.md").read_text()
