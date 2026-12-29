import json
import os
import pytest

from pluginctl.validate import sarif

FIX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fixtures")


@pytest.mark.parametrize("manifest", [
    {"manifest_version": 0}, {"manifest_version": 1}, {"manifest_version": 2},
    {}, {"manifest_version": "invalid"}, None,
])
@pytest.mark.parametrize("suppressed", [False, True])
def test_route_policy_always_blocks(tmp_path, monkeypatch, manifest, suppressed):
    monkeypatch.setattr(sarif.feature_flags, "DJANGO_ROUTE_BLOCKING", True)
    if manifest is not None:
        _write_runtime_manifest(tmp_path, manifest)
    monkeypatch.chdir(tmp_path)
    rid = "plugin/unsupported-api/django-route-registration"
    result = {
        "ruleId": rid,
        "locations": [{"physicalLocation": {
            "artifactLocation": {"uri": "plugins/demo/plugin.py"},
            "region": {"startLine": 1},
        }}],
        "message": {"text": "Unsupported route modification"},
    }
    if suppressed:
        result["suppressions"] = [{"kind": "inSource"}]
    objs = [{"runs": [{"tool": {"driver": {}}, "results": [result]}]}]
    policy = {rid: "Attempted downgrade"}
    counts = sarif.classify(objs, policy)
    assert (counts.blocking, counts.low, counts.informational, counts.suppressed) == (1, 0, 0, 0)
    assert sarif.compute_status(counts.blocking, False, True, False) == "failure"
    assert rid in sarif.findings_table(objs, sarif.is_blocking, "org/repo", "sha", [], policy=policy)
    assert rid not in sarif.findings_table(objs, sarif.is_low, "org/repo", "sha", [], policy=policy)
    assert rid not in sarif.suppressed_findings_table(objs, "org/repo", "sha", [])


@pytest.mark.parametrize("suppressed", [False, True])
def test_route_policy_grace_period_is_informational(monkeypatch, suppressed):
    monkeypatch.setattr(sarif.feature_flags, "DJANGO_ROUTE_BLOCKING", False)
    rid = sarif.DJANGO_ROUTE_RULE
    result = {"ruleId": rid, "message": {"text": "Route modification"}}
    if suppressed:
        result["suppressions"] = [{"kind": "inSource"}]
    objs = [{"runs": [{"tool": {"driver": {}}, "results": [result]}]}]
    counts = sarif.classify(objs)
    assert (counts.blocking, counts.informational, counts.suppressed) == (0, 1, 0)
    assert rid in sarif.findings_table(objs, lambda sev: True, "org/repo", "sha", [],
                                       informational=True)


def _load():
    import json
    with open(os.path.join(FIX, "sample.sarif"), encoding="utf-8") as fh:
        return [json.load(fh)]


def _write_runtime_manifest(tmp_path, manifest):
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "plugin.json").write_text(json.dumps(manifest), encoding="utf-8")


@pytest.mark.parametrize("version,declared,expected_review,expected_info", [
    (0, False, 0, 0),
    (1, False, 0, 1),
    (2, False, 1, 0),
    (2, True, 0, 0),
])
def test_watched_path_uses_filesystem_contract(tmp_path, monkeypatch, version, declared,
                                               expected_review, expected_info):
    _write_runtime_manifest(tmp_path, {
        "manifest_version": version,
        "capabilities": ["filesystem_write"] if declared else [],
    })
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sarif.feature_flags, "CAPABILITY_CONTRACT_DETECTION", True)
    result = {
        "ruleId": "plugin/capability-contract/watched-directory-write",
        "locations": [{"physicalLocation": {
            "artifactLocation": {"uri": "plugins/demo/plugin.py"},
            "region": {"startLine": 7},
        }}],
    }
    objs = [{"runs": [{"tool": {"driver": {}}, "results": [result]}]}]
    counts = sarif.classify(objs)
    assert counts.capability_contract_review == expected_review
    assert counts.capability_contract_info == expected_info
    assert counts.blocking == 0


@pytest.mark.parametrize("declared", [False, True])
@pytest.mark.parametrize("suppressed", [False, True])
def test_direct_task_uses_sandbox_bypass(tmp_path, monkeypatch, declared, suppressed):
    _write_runtime_manifest(tmp_path, {
        "manifest_version": 2, "capabilities": ["celery_dispatch"] if declared else [],
    })
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sarif.feature_flags, "SANDBOX_BYPASS_DETECTION", True)
    result = {
        "ruleId": "plugin/sandbox-bypass/direct-internal-task",
        "locations": [{"physicalLocation": {
            "artifactLocation": {"uri": "plugins/demo/plugin.py"},
            "region": {"startLine": 7},
        }}],
    }
    if suppressed:
        result["suppressions"] = [{"kind": "inSource"}]
    objs = [{"runs": [{"tool": {"driver": {}}, "results": [result]}]}]
    counts = sarif.classify(objs)
    assert counts.sandbox_bypass_review == 1
    assert counts.sandbox_bypass == int(not suppressed)
    assert counts.suppressed == int(suppressed)
    assert counts.blocking == 0


@pytest.mark.parametrize("version,expected", [(0, 0), (1, 0), (2, 1), ("invalid", 1)])
def test_direct_task_manifest_scope(tmp_path, monkeypatch, version, expected):
    _write_runtime_manifest(tmp_path, {"manifest_version": version})
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sarif.feature_flags, "SANDBOX_BYPASS_DETECTION", True)
    result = {
        "ruleId": "plugin/sandbox-bypass/direct-internal-task",
        "locations": [{"physicalLocation": {
            "artifactLocation": {"uri": "plugins/demo/plugin.py"},
            "region": {"startLine": 7},
        }}],
    }
    objs = [{"runs": [{"tool": {"driver": {}}, "results": [result]}]}]
    assert sarif.classify(objs).sandbox_bypass_review == expected


def test_extension_rules_override_driver():
    objs = _load()
    secmap = sarif.build_secmap(objs[0]["runs"][0])
    # driver had 6.5, extension 6.9 -> extension wins
    assert secmap["py/weak-hash"] == 6.9


def test_detection_feature_flags_are_booleans():
    """Rollout switches may be enabled without invalidating the test suite."""
    assert isinstance(sarif.feature_flags.CAPABILITY_CONTRACT_DETECTION, bool)
    assert isinstance(sarif.feature_flags.SANDBOX_BYPASS_DETECTION, bool)


def test_classify_buckets_with_detection_features_disabled(monkeypatch):
    monkeypatch.setattr(sarif.feature_flags, "CAPABILITY_CONTRACT_DETECTION", False)
    monkeypatch.setattr(sarif.feature_flags, "SANDBOX_BYPASS_DETECTION", False)
    counts = sarif.classify(_load())
    assert counts.blocking == 1
    assert counts.medium == 1
    assert counts.low == 2
    assert counts.suppressed == 1
    assert counts.total == 4
    assert counts.warnings == 3


def test_sandbox_bypass_is_ignored_when_disabled(monkeypatch):
    monkeypatch.setattr(sarif.feature_flags, "SANDBOX_BYPASS_DETECTION", False)
    counts = sarif.classify(_load())
    assert counts.sandbox_bypass == 0
    assert counts.sandbox_bypass_detected == 0
    assert counts.total == 4


def test_sandbox_bypass_is_informational_when_enabled(tmp_path, monkeypatch):
    _write_runtime_manifest(tmp_path, {"manifest_version": 2})
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sarif.feature_flags, "SANDBOX_BYPASS_DETECTION", True)
    counts = sarif.classify(_load())
    assert counts.blocking == 1
    assert counts.medium == 1
    assert counts.low == 2
    assert counts.suppressed == 2
    assert counts.sandbox_bypass == 1
    assert counts.sandbox_bypass_detected == 2
    assert counts.total == 4


def test_missing_severity_defaults_to_low():
    counts = sarif.classify(_load())
    # py/unused-import has no security-severity -> 0 -> low bucket
    assert counts.low == 2


def test_process_message_strips_markdown_link_and_brackets():
    out = sarif.process_message("This depends on a [user-provided value](123).")
    assert "user-provided value" in out
    assert "[" not in out and "]" not in out  # escaped to entities or removed


def test_process_message_zero_width_spaces():
    out = sarif.process_message("see https://x/#4 and www.y")
    assert "​://" in out
    assert "www​" in out
    assert "#​4" in out


def test_process_message_not_truncated():
    out = sarif.process_message("a" * 200)
    assert out == "a" * 200


def test_process_message_dedupes_repeated_sentences():
    out = sarif.process_message("This value flows here. This value flows here. Then here.")
    assert out == "This value flows here. Then here."


def test_process_message_no_repeats_untouched():
    out = sarif.process_message("First sentence. Second sentence.")
    assert out == "First sentence. Second sentence."


def test_findings_table_blocking_links_internal():
    table = sarif.findings_table(_load(), sarif.is_blocking, "org/repo", "abc123", [])
    assert "| Rule | Location | Description |" in table
    assert "`py/sql-injection`" in table
    assert "https://github.com/org/repo/blob/abc123/plugins/demo/main.py#L42" in table


def test_findings_table_external_prefix_plain_location():
    table = sarif.findings_table(_load(), sarif.is_blocking, "org/repo", "abc123",
                                 ["plugins/demo/"])
    assert "https://github.com/org/repo/blob" not in table
    assert "plugins/demo/main.py:42" in table


def test_findings_table_excludes_suppressed_results():
    table = sarif.findings_table(_load(), lambda sev: True, "org/repo", "abc123", [])
    assert "Suppressed via inline codeql" not in table


def test_suppressed_findings_table_includes_only_suppressed():
    table = sarif.suppressed_findings_table(_load(), "org/repo", "abc123", [])
    assert "Suppressed via inline codeql" in table
    assert "plugins/demo/other.py:9" in table
    # only the suppressed py/sql-injection result appears, not the blocking one
    assert table.count("`py/sql-injection`") == 1


def test_sandbox_findings_table_when_enabled(tmp_path, monkeypatch):
    _write_runtime_manifest(tmp_path, {"manifest_version": 2})
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sarif.feature_flags, "SANDBOX_BYPASS_DETECTION", True)
    table = sarif.sandbox_findings_table(_load(), "org/repo", "abc123", [])
    assert "`plugin/sandbox-bypass/ctypes-usage`" in table
    assert "Suppressed sandbox finding" not in table


def test_generic_low_table_excludes_enabled_sandbox_findings(monkeypatch):
    monkeypatch.setattr(sarif.feature_flags, "SANDBOX_BYPASS_DETECTION", True)
    table = sarif.findings_table(_load(), sarif.is_low, "org/repo", "abc123", [],
                                 exclude_sandbox_bypass=True)
    assert "plugin/sandbox-bypass" not in table


def test_capability_contract_requires_an_enforcing_manifest(tmp_path, monkeypatch):
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "plugin.json").write_text(json.dumps({
        "manifest_version": 2,
        "capabilities": [],
    }), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    result = {
        "ruleId": "plugin/capability-contract/subprocess",
        "locations": [{"physicalLocation": {"artifactLocation": {"uri": "plugins/demo/plugin.py"},
                                               "region": {"startLine": 1}}}],
    }
    assert sarif.contract_result_requires_review(result)
    monkeypatch.setattr(sarif.feature_flags, "CAPABILITY_CONTRACT_DETECTION", True)
    assert sarif.classify([{"runs": [{"results": [result]}]}]).capability_contract == 1


def test_v1_capability_findings_are_visible_without_review(tmp_path, monkeypatch):
    _write_runtime_manifest(tmp_path, {"manifest_version": 1, "capabilities": []})
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sarif.feature_flags, "CAPABILITY_CONTRACT_DETECTION", True)
    result = {
        "ruleId": "plugin/capability-contract/subprocess",
        "message": {"text": "Declare subprocess."},
        "locations": [{"physicalLocation": {"artifactLocation": {
            "uri": "plugins/demo/plugin.py"}, "region": {"startLine": 1}}}],
    }
    objs = [{"runs": [{"results": [result, {**result, "suppressions": [{"kind": "inSource"}]}]}]}]
    counts = sarif.classify(objs)
    assert counts.capability_contract_info == 2
    assert counts.capability_contract_detected == counts.capability_contract == counts.suppressed == 0
    table = sarif.capability_contract_findings_table(objs, "org/repo", "abc", [], informational=True)
    assert table.count("Declare subprocess.") == 2
    assert "(suppressed)" in table
    assert "Declare subprocess." not in sarif.capability_contract_findings_table(objs, "org/repo", "abc", [])

    (tmp_path / "plugins/demo/plugin.json").write_text(json.dumps({
        "manifest_version": 1, "capabilities": ["subprocess"],
    }), encoding="utf-8")
    assert sarif.classify(objs).capability_contract_info == 0


def test_v1_async_action_capability_is_inferred(tmp_path, monkeypatch):
    _write_runtime_manifest(tmp_path, {"manifest_version": 1, "actions": [{"async": True}]})
    monkeypatch.chdir(tmp_path)
    result = {"ruleId": "plugin/capability-contract/background-tasks", "locations": [
        {"physicalLocation": {"artifactLocation": {"uri": "plugins/demo/plugin.py"}}}
    ]}
    assert not sarif.contract_result_is_finding(result)


def test_proxy_internals_disclosure_respects_manifest_version_and_declaration(tmp_path, monkeypatch):
    _write_runtime_manifest(tmp_path, {"manifest_version": 1})
    monkeypatch.chdir(tmp_path)
    result = {"ruleId": "plugin/capability-contract/proxy-internals", "locations": [
        {"physicalLocation": {"artifactLocation": {"uri": "plugins/demo/plugin.py"}}}
    ]}
    assert sarif.contract_result_is_finding(result)
    assert not sarif.contract_result_requires_review(result)
    manifest = tmp_path / "plugins/demo/plugin.json"
    manifest.write_text(json.dumps({"manifest_version": 2}), encoding="utf-8")
    assert sarif.contract_result_requires_review(result)
    manifest.write_text(json.dumps({
        "manifest_version": 2, "capabilities": ["proxy_internals"],
    }), encoding="utf-8")
    assert not sarif.contract_result_is_finding(result)


def test_sandbox_bypass_requires_an_enforcing_manifest(tmp_path, monkeypatch):
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    result = {
        "ruleId": "plugin/sandbox-bypass/filesystem-api",
        "locations": [{"physicalLocation": {"artifactLocation": {
            "uri": "plugins/demo/plugin.py"}, "region": {"startLine": 1}}}],
    }

    for manifest in ({}, {"manifest_version": 0}, {"manifest_version": 1}):
        (plugin_dir / "plugin.json").write_text(json.dumps(manifest), encoding="utf-8")
        assert not sarif.sandbox_result_requires_review(result)

    monkeypatch.setattr(sarif.feature_flags, "SANDBOX_BYPASS_DETECTION", True)
    (plugin_dir / "plugin.json").write_text(json.dumps({"manifest_version": 0}), encoding="utf-8")
    sarif_objects = [{"runs": [{"results": [result]}]}]
    assert sarif.classify(sarif_objects).sandbox_bypass == 0
    assert "filesystem-api" not in sarif.sandbox_findings_table(
        sarif_objects, "org/repo", "abc123", []
    )

    (plugin_dir / "plugin.json").write_text(
        json.dumps({"manifest_version": 2}), encoding="utf-8"
    )
    assert sarif.sandbox_result_requires_review(result)


def test_sandbox_bypass_rules_respect_schema_ranges(tmp_path, monkeypatch):
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    v3_rule = "plugin/sandbox-bypass/v3-only"
    retired_rule = "plugin/sandbox-bypass/retired-in-v3"
    monkeypatch.setitem(sarif.capabilities.SANDBOX_BYPASS_RULES, v3_rule, {
        "min_manifest_version": 3,
        "max_manifest_version": None,
    })
    monkeypatch.setitem(sarif.capabilities.SANDBOX_BYPASS_RULES, retired_rule, {
        "min_manifest_version": 2,
        "max_manifest_version": 2,
    })
    result = lambda rule: {
        "ruleId": rule,
        "locations": [{"physicalLocation": {"artifactLocation": {
            "uri": "plugins/demo/plugin.py"}, "region": {"startLine": 1}}}],
    }

    for manifest_version in (0, 1, 2):
        (plugin_dir / "plugin.json").write_text(
            json.dumps({"manifest_version": manifest_version}), encoding="utf-8"
        )
        assert not sarif.sandbox_result_requires_review(result(v3_rule))

    (plugin_dir / "plugin.json").write_text(
        json.dumps({"manifest_version": 3}), encoding="utf-8"
    )
    assert sarif.sandbox_result_requires_review(result(v3_rule))
    assert not sarif.sandbox_result_requires_review(result(retired_rule))


def test_filesystem_write_contract_respects_manifest_and_capability(tmp_path, monkeypatch):
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    result = {
        "ruleId": "plugin/capability-contract/filesystem-write",
        "locations": [{"physicalLocation": {"artifactLocation": {"uri": "plugins/demo/plugin.py"},
                                               "region": {"startLine": 1}}}],
    }
    for version, declared, requires_review in (
        (0, [], False), (1, [], False), (2, [], True),
        (2, ["filesystem_write"], False),
    ):
        (plugin_dir / "plugin.json").write_text(json.dumps({
            "manifest_version": version, "capabilities": declared,
        }), encoding="utf-8")
        assert sarif.contract_result_requires_review(result) == requires_review


def test_capability_contract_accepts_declared_or_legacy_manifests(tmp_path, monkeypatch):
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    result = {
        "ruleId": "plugin/capability-contract/subprocess",
        "locations": [{"physicalLocation": {"artifactLocation": {"uri": "plugins/demo/plugin.py"},
                                               "region": {"startLine": 1}}}],
    }
    monkeypatch.chdir(tmp_path)
    (plugin_dir / "plugin.json").write_text(json.dumps({
        "manifest_version": 2,
        "capabilities": ["subprocess"],
    }), encoding="utf-8")
    assert not sarif.contract_result_requires_review(result)
    (plugin_dir / "plugin.json").write_text(json.dumps({"manifest_version": 1}), encoding="utf-8")
    assert not sarif.contract_result_requires_review(result)


def test_capability_contract_rules_respect_schema_ranges(tmp_path, monkeypatch):
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    v3_rule = "plugin/capability-contract/v3-only"
    retired_rule = "plugin/capability-contract/retired-in-v3"
    monkeypatch.setitem(sarif.capabilities.KNOWN_CAPABILITIES, "v3_only", {
        "min_manifest_version": 3,
        "max_manifest_version": None,
        "codeql_rules": [v3_rule],
    })
    monkeypatch.setitem(sarif.capabilities.KNOWN_CAPABILITIES, "retired_in_v3", {
        "min_manifest_version": 1,
        "max_manifest_version": 2,
        "codeql_rules": [retired_rule],
    })

    for manifest_version in (0, 1, 2):
        (plugin_dir / "plugin.json").write_text(
            json.dumps({"manifest_version": manifest_version, "capabilities": []}),
            encoding="utf-8",
        )
        assert not sarif.contract_result_requires_review({
            "ruleId": v3_rule,
            "locations": [{"physicalLocation": {"artifactLocation": {
                "uri": "plugins/demo/plugin.py"}, "region": {"startLine": 1}}}],
        })

    (plugin_dir / "plugin.json").write_text(
        json.dumps({"manifest_version": 3, "capabilities": []}), encoding="utf-8"
    )
    assert sarif.contract_result_requires_review({
        "ruleId": v3_rule,
        "locations": [{"physicalLocation": {"artifactLocation": {
            "uri": "plugins/demo/plugin.py"}, "region": {"startLine": 1}}}],
    })
    assert not sarif.contract_result_requires_review({
        "ruleId": retired_rule,
        "locations": [{"physicalLocation": {"artifactLocation": {
            "uri": "plugins/demo/plugin.py"}, "region": {"startLine": 1}}}],
    })


def test_local_plugin_cannot_override_its_manifest_with_an_external_sidecar(tmp_path, monkeypatch):
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    result = {
        "ruleId": "plugin/capability-contract/subprocess",
        "locations": [{"physicalLocation": {"artifactLocation": {"uri": "plugins/demo/plugin.py"},
                                               "region": {"startLine": 1}}}],
    }
    (plugin_dir / "plugin.json").write_text(json.dumps({
        "manifest_version": 2,
        "capabilities": [],
    }), encoding="utf-8")
    (plugin_dir / ".dispatcharr-runtime-manifest.json").write_text(
        json.dumps({"manifest_version": 1}), encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)
    assert sarif.contract_result_requires_review(result)


def test_external_plugin_uses_the_release_manifest_sidecar(tmp_path, monkeypatch):
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    result = {
        "ruleId": "plugin/capability-contract/subprocess",
        "locations": [{"physicalLocation": {"artifactLocation": {"uri": "plugins/demo/plugin.py"},
                                               "region": {"startLine": 1}}}],
    }
    (plugin_dir / "plugin.json").write_text(json.dumps({"source_type": "external"}), encoding="utf-8")
    (plugin_dir / ".dispatcharr-runtime-manifest.json").write_text(json.dumps({
        "manifest_version": 2,
        "capabilities": [],
    }), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert sarif.contract_result_requires_review(result)


def test_external_legacy_sidecar_does_not_inherit_catalog_schema(tmp_path, monkeypatch):
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "plugin.json").write_text(json.dumps({
        "source_type": "external", "manifest_version": 2, "capabilities": [],
    }), encoding="utf-8")
    (plugin_dir / ".dispatcharr-runtime-manifest.json").write_text("{}", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    result = {
        "ruleId": "plugin/capability-contract/subprocess",
        "locations": [{"physicalLocation": {"artifactLocation": {"uri": "plugins/demo/plugin.py"},
                                             "region": {"startLine": 1}}}],
    }
    assert not sarif.contract_result_requires_review(result)
    result["ruleId"] = "plugin/sandbox-bypass/filesystem-api"
    assert not sarif.sandbox_result_requires_review(result)


def test_capability_contract_accepts_background_tasks_implied_by_async_action(tmp_path, monkeypatch):
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "plugin.json").write_text(json.dumps({
        "manifest_version": 2,
        "actions": [{"id": "refresh", "async": True}],
    }), encoding="utf-8")
    result = {
        "ruleId": "plugin/capability-contract/background-tasks",
        "locations": [{"physicalLocation": {"artifactLocation": {"uri": "plugins/demo/plugin.py"},
                                               "region": {"startLine": 1}}}],
    }
    monkeypatch.chdir(tmp_path)
    assert not sarif.contract_result_requires_review(result)


def test_capability_contract_reviews_explicit_malformed_versions(tmp_path, monkeypatch):
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "plugin.json").write_text(json.dumps({"manifest_version": "two"}), encoding="utf-8")
    result = {
        "ruleId": "plugin/capability-contract/subprocess",
        "locations": [{"physicalLocation": {"artifactLocation": {"uri": "plugins/demo/plugin.py"},
                                               "region": {"startLine": 1}}}],
    }
    monkeypatch.chdir(tmp_path)
    assert sarif.contract_result_requires_review(result)


def test_compute_status():
    assert sarif.compute_status(1, False, True, False) == "failure"
    assert sarif.compute_status(0, True, True, False) == "failure"
    assert sarif.compute_status(0, False, False, False) == "skipped"
    assert sarif.compute_status(0, False, True, True) == "skipped"
    assert sarif.compute_status(0, False, True, False) == "success"


@pytest.mark.parametrize("content", [
    "{}", "null", '[{"rule_id":"py/test"}]',
    '[{"rule_id":"py/*","reason":"broad"}]',
    '[{"rule_id":"py/test","reason":""}]',
    '[{"rule_id":"py/test","rule_id":"py/other","reason":"duplicate key"}]',
    '[{"rule_id":"py/test","reason":"a"},{"rule_id":"py/test","reason":"b"}]',
    "not json",
])
def test_informational_policy_rejects_invalid_entries(tmp_path, content):
    path = tmp_path / "policy.json"
    path.write_text(content)
    with pytest.raises(ValueError):
        sarif.load_informational_rules(str(path))


def test_informational_policy_is_mandatory_and_exact(tmp_path):
    with pytest.raises(FileNotFoundError):
        sarif.load_informational_rules(str(tmp_path / "missing.json"))
    path = tmp_path / "policy.json"
    path.write_text('[{"rule_id":"py/overly-permissive-file","reason":"Registry policy"}]')
    policy = sarif.load_informational_rules(str(path))
    assert sarif.is_informational({"ruleId": "py/overly-permissive-file"}, policy)
    assert not sarif.is_informational({"ruleId": "py/overly-permissive-file-extra"}, policy)
    assert not sarif.is_informational({"ruleId": "PY/overly-permissive-file"}, policy)


def test_repository_policy_downgrades_overly_permissive_file():
    from pathlib import Path
    policy_path = Path(__file__).resolve().parents[2] / "codeql/informational-rules.json"
    policy = sarif.load_informational_rules(str(policy_path))
    assert sarif.is_informational({"ruleId": "py/overly-permissive-file"}, policy)


@pytest.mark.parametrize("severity", [9.8, 6.5, 2.0])
def test_policy_changes_counts_and_tables_consistently(severity):
    rule = "py/overly-permissive-file"
    objs = [{"runs": [{"tool": {"driver": {"rules": [
        {"id": rule, "properties": {"security-severity": severity}},
        {"id": "py/unlisted", "properties": {"security-severity": 9.0}},
    ]}}, "results": [
        {"ruleId": rule, "message": {"text": "File permissions"}},
        {"ruleId": "py/unlisted"},
        {"ruleId": rule, "suppressions": [{"kind": "inSource"}]},
    ]}]}]
    policy = {rule: "Accepted for registry"}
    counts = sarif.classify(objs, policy)
    assert counts.informational == counts.blocking == counts.suppressed == 1
    assert counts.medium == counts.low == counts.warnings == 0
    blocking = sarif.findings_table(objs, sarif.is_blocking, "org/repo", "sha", [], policy=policy)
    info = sarif.findings_table(objs, lambda sev: True, "org/repo", "sha", [],
                                policy=policy, informational=True)
    assert rule not in blocking and "py/unlisted" in blocking
    assert rule in info and "Accepted for registry" in info and "py/unlisted" not in info
    assert sarif.suppressed_findings_table(objs, "", "", []).count(f"`{rule}`") == 1


def test_policy_custom_detection_is_retained_without_review(tmp_path, monkeypatch):
    _write_runtime_manifest(tmp_path, {"manifest_version": 2, "capabilities": []})
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sarif.feature_flags, "SANDBOX_BYPASS_DETECTION", True)
    monkeypatch.setattr(sarif.feature_flags, "CAPABILITY_CONTRACT_DETECTION", True)
    objs = _load()
    rules = {result["ruleId"]: "Informational" for result in objs[0]["runs"][0]["results"]
             if result["ruleId"].startswith("plugin/")}
    counts = sarif.classify(objs, rules)
    assert counts.sandbox_bypass_detected == 2
    assert counts.sandbox_bypass_review == 1  # inline suppression still requires review
    assert counts.sandbox_bypass == 0
    assert counts.informational >= 1
    assert "ctypes-usage" not in sarif.sandbox_findings_table(objs, "", "", [], rules)


@pytest.mark.parametrize("version", [1, 2])
def test_policy_capability_findings_are_not_reviewed_or_double_reported(tmp_path, monkeypatch, version):
    _write_runtime_manifest(tmp_path, {"manifest_version": version, "capabilities": []})
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sarif.feature_flags, "CAPABILITY_CONTRACT_DETECTION", True)
    rule = "plugin/capability-contract/subprocess"
    result = {"ruleId": rule, "locations": [{"physicalLocation": {
        "artifactLocation": {"uri": "plugins/demo/plugin.py"}, "region": {"startLine": 1}}}]}
    objs = [{"runs": [{"results": [result]}]}]
    policy = {rule: "Registry exception"}
    counts = sarif.classify(objs, policy)
    assert counts.informational == counts.capability_contract_detected == 1
    assert counts.capability_contract_review == counts.capability_contract == counts.capability_contract_info == 0
    assert rule not in sarif.capability_contract_findings_table(objs, "", "", [], policy=policy)
    assert rule not in sarif.capability_contract_findings_table(
        objs, "", "", [], policy=policy, informational=True)
    assert rule in sarif.findings_table(
        objs, lambda sev: True, "", "", [], policy=policy, informational=True)


def test_policy_results_join_existing_low_output_and_artifact(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    policy = tmp_path / "policy.json"
    policy.write_text('[{"rule_id":"py/sql-injection","reason":"Accepted example"}]')
    outputs = {}
    from pluginctl.core import actions
    monkeypatch.setattr(actions, "set_output", lambda key, value: outputs.update({key: value}))
    results = tmp_path / "sarif-results"
    results.mkdir()
    (results / "python.sarif").write_text(json.dumps(_load()[0]))
    sarif.run(str(results), "org/repo", "sha", [], "success", True, "python", "", "",
              policy_path=str(policy), init_outcome="success")
    counts = sarif.classify(_load(), {"py/sql-injection": "Accepted example"})
    assert outputs["codeql_lows"] == str(counts.low + counts.informational)
    assert outputs["codeql_errors"] == "0"
    assert outputs["codeql_status"] == "success"
    assert "codeql_informational" not in outputs
    low = (tmp_path / "codeql-low-findings.md").read_text()
    assert "py/sql-injection" in low and "Accepted example" in low
    assert low.count("| Rule |") == 1
    assert not (tmp_path / "codeql-informational-findings.md").exists()
