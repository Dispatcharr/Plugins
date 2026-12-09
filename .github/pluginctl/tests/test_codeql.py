"""Single-job workflow contracts and end-to-end SARIF status/report checks."""

import gzip
import json
from pathlib import Path
import re

import pytest
from repo_files import read_repo_file

from pluginctl.cli import main
from pluginctl.core import actions
from pluginctl.validate import sarif

GITHUB = Path(__file__).resolve().parents[2]


def document(results=None):
    return {"version": "2.1.0", "runs": [{"tool": {"driver": {"name": "CodeQL"}},
                                       "results": results or []}]}


@pytest.fixture
def scan(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    policy = tmp_path / "informational-rules.json"
    policy.write_text(json.dumps([{
        "rule_id": "py/overly-permissive-file", "reason": "Accepted example",
    }]))
    results = tmp_path / "results"
    results.mkdir()
    outputs = {}
    monkeypatch.setattr(actions, "set_output", lambda k, v: outputs.update({k: v}))
    monkeypatch.delenv("CODEQL_ACTION_JOB_STATUS", raising=False)

    def run(*, init="success", analyze="success", found=True, languages="python",
            unscanned="", job_status=""):
        monkeypatch.setenv("CODEQL_ACTION_JOB_STATUS", job_status)
        outputs.clear()
        assert main([
            "sarif", "--results-dir", str(results), "--repo", "org/repo", "--sha", "sha",
            "--init-outcome", init, "--analyze-outcome", analyze,
            "--found", str(found).lower(), "--languages", languages,
            "--unscanned-langs", unscanned, "--informational-rules", str(policy),
        ]) == 0  # workflow enforces failure after uploading findings
        return outputs

    return results, run


def test_workflow_is_one_job_with_trusted_queries_and_policy():
    workflow = read_repo_file(GITHUB / "workflows/_codeql-scan.yml")
    jobs = workflow.split("\njobs:", 1)[1]
    assert re.findall(r"^  ([a-z-]+):", jobs, re.MULTILINE) == ["analyze"]
    assert "strategy:" not in jobs
    assert "setup-codeql@" not in workflow
    assert "download-artifact@" not in workflow
    assert "validate.codeql" not in workflow
    assert "languages: ${{ steps.detect-langs.outputs.languages }}" in workflow
    assert "config-file: _trusted/.github/codeql/codeql-config.yml" in workflow
    assert "--informational-rules _trusted/.github/codeql/informational-rules.json" in workflow
    assert '--init-outcome "$INIT_OUTCOME"' in workflow
    assert "upload: false" in workflow
    assert "if: always() && steps.detect-langs.outcome == 'success'" in workflow
    assert "steps.status.outputs.codeql_status != 'success'" in workflow
    assert "steps.status.outputs.codeql_status != 'skipped'" in workflow
    for artifact in ("codeql-findings", "codeql-medium-findings", "codeql-low-findings",
                     "codeql-suppressed-findings", "codeql-sandbox-findings",
                      "codeql-capability-contract-findings", "codeql-capability-info-findings",
                      "codeql-inventory"):
        assert f"name: {artifact}\n" in workflow
    assert workflow.index("pluginctl sarif") < workflow.index("actions/upload-artifact@")
    assert 'git -C _trusted rev-parse HEAD' in workflow
    assert 'git rev-parse HEAD^2' in workflow
    for output in ("codeql_review_detected", "codeql_review_approved", "codeql_review_pending"):
        assert f"value: ${{{{ jobs.analyze.outputs.{output} }}}}" in workflow
        assert f"{output}: ${{{{ steps.status.outputs.{output} }}}}" in workflow


def test_discovery_inventory_summary_and_raw_detection_outputs(scan, monkeypatch, tmp_path):
    results, run = scan
    source = tmp_path / "plugins/demo"
    source.mkdir(parents=True)
    (source / "main.py").write_text("def run():\n    danger()\n")
    (source / "plugin.json").write_text('{"manifest_version":2}')
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    monkeypatch.setenv("GITHUB_RUN_ID", "123")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    monkeypatch.setenv("INVENTORY_HEAD_SHA", "head")
    monkeypatch.setenv("INVENTORY_POLICY_SHA", "trusted")
    finding = {
        "ruleId": "py/test", "suppressions": [{"kind": "inSource"}],
        "locations": [{"physicalLocation": {
            "artifactLocation": {"uri": "plugins/demo/main.py"}, "region": {"startLine": 2},
        }}],
    }
    (results / "python.sarif").write_text(json.dumps(document([finding])))
    outputs = run()
    obj = json.loads((tmp_path / "codeql-inventory.json").read_text())
    assert obj["complete"] and obj["mode"] == "occurrence-inventory"
    assert obj["provenance"]["head_sha"] == "head"
    assert obj["provenance"]["policy_sha"] == "trusted"
    assert obj["provenance"]["run_attempt"] == "2"
    assert outputs["codeql_review_detected"] == outputs["codeql_review_pending"] == "1"
    assert outputs["codeql_review_approved"] == "0"
    assert outputs["codeql_suppressed"] == "1"
    reference = obj["findings"][0]["finding_id"]
    assert reference and reference in summary.read_text()
    assert reference not in (tmp_path / "codeql-suppressed-findings.md").read_text()


@pytest.mark.parametrize("kwargs", [
    {"analyze": "failure"},
    {"unscanned": "shell"},
    {"found": False, "languages": "", "init": "skipped", "analyze": "skipped"},
    {"languages": "python,javascript"},
])
def test_incomplete_discovery_inventory(scan, tmp_path, kwargs):
    results, run = scan
    (results / "python.sarif").write_text(json.dumps(document()))
    run(**kwargs)
    assert not json.loads((tmp_path / "codeql-inventory.json").read_text())["complete"]


def test_direct_config_preserves_full_suite_custom_pack_and_suppressions():
    config = json.loads((GITHUB / "codeql/codeql-config.yml").read_text())
    assert config["disable-default-queries"]
    assert config["queries"] == [
        {"uses": "security-extended"}, {"uses": "./.github/codeql/queries/python"}]
    for language in ("python", "javascript", "go", "ruby", "java", "cpp"):
        assert config["packs"][language] == [f"codeql/{language}-queries:AlertSuppression.ql"]
    assert config["paths-ignore"] == [".github/codeql/**", "_trusted/**"]


def test_ledger_bootstrap_step_is_not_gated_on_codeql_success():
    workflow = read_repo_file(GITHUB / "workflows/validate-plugin.yml")
    step = workflow.split("- name: Ensure ledger and evaluate occurrence approvals", 1)[1].split(
        "\n      - name:", 1,
    )[0]
    assert "\n        if:" not in step
    assert "CODEQL_STATUS: ${{ needs.codeql-analyze.outputs.codeql_status }}" in step


def test_multi_language_scan(scan):
    results, run = scan
    (results / "python.sarif").write_text(json.dumps(document()))
    (results / "javascript.sarif").write_text(json.dumps(document()))
    assert run(languages="python,javascript")["codeql_status"] == "success"


def test_compressed_sarif_preserves_suppression_counts(scan):
    results, run = scan
    with gzip.open(results / "python.sarif.gz", "wt", encoding="utf-8") as fh:
        json.dump(document([{"ruleId": "py/test", "suppressions": [{"kind": "inSource"}]}]), fh)
    outputs = run()
    assert outputs["codeql_status"] == "success"
    assert outputs["codeql_suppressed"] == "1"


@pytest.mark.parametrize("language,filename", [("java-kotlin", "java"), ("c-cpp", "cpp")])
def test_language_aliases_match_codeql_output(scan, language, filename):
    results, run = scan
    (results / f"{filename}.sarif").write_text(json.dumps(document()))
    assert run(languages=language)["codeql_status"] == "success"


@pytest.mark.parametrize("outcome", ["failure", "cancelled", "skipped", ""])
def test_init_failure_never_becomes_configuration_skip(scan, outcome):
    _, run = scan
    assert run(init=outcome, analyze="skipped",
               job_status="JOB_STATUS_CONFIGURATION_ERROR")["codeql_status"] == "failure"


@pytest.mark.parametrize("outcome", ["failure", "cancelled", "skipped", ""])
def test_analysis_failure_never_passes(scan, outcome):
    _, run = scan
    assert run(analyze=outcome)["codeql_status"] == "failure"


def test_success_without_sarif_fails(scan):
    _, run = scan
    assert run()["codeql_status"] == "failure"


def test_missing_language_output_fails(scan):
    results, run = scan
    (results / "python.sarif").write_text(json.dumps(document()))
    assert run(languages="python,javascript")["codeql_status"] == "failure"


@pytest.mark.parametrize("obj", [
    {}, {"version": "2.1.0", "runs": []},
    {"version": "2.1.0", "runs": [{}]},
    {"version": "2.1.0", "runs": [{"tool": {"driver": {}},
                                   "invocations": [{"executionSuccessful": False}]}]},
])
def test_malformed_or_unsuccessful_sarif_fails(scan, obj):
    results, run = scan
    (results / "python.sarif").write_text(json.dumps(obj))
    with pytest.raises(ValueError, match="invalid or unsuccessful SARIF"):
        run()


def test_missing_or_invalid_policy_fails(scan):
    _, run = scan
    policy = Path("informational-rules.json")
    policy.write_text("{}")
    with pytest.raises(ValueError):
        run(found=False, init="skipped", analyze="skipped", languages="")
    policy.unlink()
    with pytest.raises(FileNotFoundError):
        run(found=False, init="skipped", analyze="skipped", languages="")


def test_informational_only_scan_passes_without_review(scan):
    results, run = scan
    rule = "py/overly-permissive-file"
    doc = document([{"ruleId": rule}])
    doc["runs"][0]["tool"]["driver"]["rules"] = [
        {"id": rule, "properties": {"security-severity": 7.8}}]
    (results / "python.sarif").write_text(json.dumps(doc))
    outputs = run()
    assert outputs["codeql_status"] == "success"
    assert outputs["codeql_lows"] == "1"
    for key in ("codeql_errors", "codeql_warnings", "codeql_mediums", "codeql_suppressed",
                "codeql_sandbox_bypass_review", "codeql_capability_contract_review"):
        assert outputs[key] == "0"
    assert "Accepted example" in Path("codeql-low-findings.md").read_text()


def test_no_supported_language_is_skipped(scan):
    _, run = scan
    outputs = run(found=False, languages="", init="skipped", analyze="skipped", unscanned="shell")
    assert outputs["codeql_status"] == "skipped"
    assert outputs["codeql_unscanned_langs"] == "shell"


def test_recognized_analysis_configuration_error_is_skipped(scan):
    _, run = scan
    outputs = run(analyze="failure", job_status="JOB_STATUS_CONFIGURATION_ERROR", unscanned="shell")
    assert outputs["codeql_status"] == "skipped"
    assert outputs["codeql_unscanned_langs"] == "shell,codeql-config-error(python)"


@pytest.mark.parametrize("analyze,job_status", [
    ("success", ""), ("failure", "JOB_STATUS_CONFIGURATION_ERROR"),
])
def test_blocking_and_informational_findings_are_reported_even_on_failure(scan, analyze, job_status):
    results, run = scan
    rule = "py/overly-permissive-file"
    doc = document([{"ruleId": rule}, {"ruleId": "py/unlisted"}])
    doc["runs"][0]["tool"]["driver"]["rules"] = [
        {"id": rid, "properties": {"security-severity": 9.8}}
        for rid in (rule, "py/unlisted")]
    (results / "python.sarif").write_text(json.dumps(doc))
    outputs = run(analyze=analyze, job_status=job_status)
    assert outputs["codeql_status"] == "failure"
    assert outputs["codeql_errors"] == outputs["codeql_lows"] == "1"
    assert "py/unlisted" in Path("codeql-findings.md").read_text()
    assert rule not in Path("codeql-findings.md").read_text()
    assert "Accepted example" in Path("codeql-low-findings.md").read_text()
