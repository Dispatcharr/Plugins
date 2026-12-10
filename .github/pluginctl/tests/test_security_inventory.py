import copy
import json
from types import SimpleNamespace

import pytest

from pluginctl.security import fingerprints, inventory


def evidence(tmp_path, text, *, line=None, region=None, path="main.py"):
    directory = tmp_path / "plugins" / "demo"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / path).write_text(text)
    if region is None:
        line = line or next(i for i, s in enumerate(text.splitlines(), 1) if "danger(" in s)
        region = {"startLine": line}
    result = fingerprints.python_evidence(tmp_path, {
        "artifactLocation": {"uri": f"plugins/demo/{path}"}, "region": region,
    })
    result.pop("source_sha256")
    return result


BASE = "import os\n\ndef run():\n    danger(os.name)\n"


@pytest.mark.parametrize("dirty,untracked,mode", [(False, "", "100644"), (True, "", "100644"),
                                               (False, "extra.py", "100644"), (False, "", "120000")])
def test_source_snapshot_uses_git_and_rejects_unreviewed_files(tmp_path, monkeypatch, dirty, untracked, mode):
    calls = []
    def git(*args, **kwargs):
        calls.append(args)
        if "diff" in args:
            return SimpleNamespace(returncode=int(dirty), stdout="")
        if "ls-files" in args:
            return SimpleNamespace(returncode=0, stdout=untracked)
        return SimpleNamespace(returncode=0, stdout=f"{mode} blob oid\tplugins/demo/plugin.json\0")
    monkeypatch.setattr(inventory, "git", git)
    expected = {"plugin.json": "oid"} if not dirty and not untracked and mode == "100644" else None
    assert inventory.source_tree(tmp_path, "demo") == expected
    assert "--no-ext-diff" in calls[0] and "--no-textconv" in calls[0]


@pytest.mark.parametrize("text", [
    "\n\n" + BASE,
    "# comment\n" + BASE.replace("    danger(os.name)", "    danger( os.name ) # ordinary"),
    BASE.replace("def run():", "def unrelated():\n    return 42\n\ndef run():"),
    BASE + "\ndef unrelated():\n    return 'different'\n",
])
def test_stable_syntax(tmp_path, text):
    assert evidence(tmp_path, BASE) == evidence(tmp_path, text)


@pytest.mark.parametrize("text", [
    BASE.replace("os.name", "os.getcwd()"),
    BASE.replace("import os", "import sys as os"),
    BASE.replace("def run()", "def copied()"),
    BASE.replace("def run()", "@decorator\ndef run()"),
    BASE.replace("def run()", "def run(value=1)"),
    BASE.replace("danger(os.name)", "danger(os.name) # codeql[py/test] justified"),
])
def test_reviewed_context_changes(tmp_path, text):
    assert evidence(tmp_path, BASE) != evidence(tmp_path, text)


def test_suppression_comment_formatting_preserves_directives(tmp_path):
    first = BASE.replace("danger(os.name)", "danger(os.name) #codeql[py/test]  intended usage")
    second = first.replace("#codeql", "# codeql").replace("  intended", " intended")
    assert evidence(tmp_path, first) == evidence(tmp_path, second)


def test_copy_path_changes_identity(tmp_path):
    assert evidence(tmp_path, BASE) != evidence(tmp_path, BASE, path="copied.py")


def test_referenced_function_changes_context(tmp_path):
    first = BASE.replace("os.name", "helper()") + "\ndef helper():\n    return 1\n"
    assert evidence(tmp_path, first) != evidence(tmp_path, first.replace("return 1", "return 2"))


def test_nested_context_changes(tmp_path):
    source = "def outer():\n    x = 1\n    def inner():\n        danger(x)\n"
    assert evidence(tmp_path, source) != evidence(tmp_path, source.replace("x = 1", "x = 2"))


def test_relevant_class_member_changes_but_unrelated_method_does_not(tmp_path):
    source = ("class Client:\n    def run(self):\n        danger(self.helper())\n"
              "    def helper(self):\n        return 1\n"
              "    def unrelated(self):\n        return 2\n")
    first = evidence(tmp_path, source)
    assert first != evidence(tmp_path, source.replace("return 1", "return 3"))
    assert first == evidence(tmp_path, source.replace("return 2", "return 4"))


def test_conditional_same_named_scope_cannot_transfer(tmp_path):
    source = "if True:\n    def run():\n        danger(1)\n"
    with pytest.raises(fingerprints.Ineligible, match="conditional"):
        evidence(tmp_path, source)


def test_module_alias_binds_referenced_function(tmp_path):
    source = ("executor = helper\n\ndef run():\n    danger(executor())\n"
              "\ndef helper():\n    return 1\n")
    assert evidence(tmp_path, source) != evidence(tmp_path, source.replace("return 1", "return 2"))


@pytest.mark.parametrize("source,region", [
    ("def run():\n    danger(1)\n    danger(1)\n", {"startLine": 2}),
    ("def run():\n    danger(1); danger(2)\n", {"startLine": 2}),
    ("def run():\n    danger(1)\ndef run():\n    danger(2)\n", {"startLine": 2}),
    (BASE, {"startLine": 100}),
    (BASE, {"startLine": 4, "startColumn": 500}),
    (BASE, {"startLine": 4, "endColumn": 10}),
])
def test_ambiguous_or_missing_regions_are_ineligible(tmp_path, source, region):
    with pytest.raises(fingerprints.Ineligible):
        evidence(tmp_path, source, region=region)


def test_columns_distinguish_different_calls_on_one_line(tmp_path):
    source = "def run():\n    danger(1); danger(2)\n"
    a = evidence(tmp_path, source, region={"startLine": 2, "startColumn": 5, "endColumn": 14})
    b = evidence(tmp_path, source, region={"startLine": 2, "startColumn": 16, "endColumn": 25})
    assert a != b


def test_identical_expressions_with_columns_are_rejected(tmp_path):
    source = "def run():\n    pair(danger(1), danger(1))\n"
    with pytest.raises(fingerprints.Ineligible, match="duplicate"):
        evidence(tmp_path, source, region={"startLine": 2, "startColumn": 10, "endColumn": 19})


@pytest.mark.parametrize("uri", [
    "../plugins/demo/a.py", "plugins/demo/../a.py", "plugins/demo/%2e%2e/a.py",
    "/plugins/demo/a.py", "file:///plugins/demo/a.py", "plugins/demo\\a.py",
])
def test_unsafe_paths(tmp_path, uri):
    with pytest.raises(fingerprints.Ineligible):
        fingerprints.read_source(tmp_path, uri)


def test_symlink_source_rejected(tmp_path):
    (tmp_path / "plugins").mkdir()
    (tmp_path / "plugins" / "demo").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(fingerprints.Ineligible, match="symlink"):
        fingerprints.read_source(tmp_path, "plugins/demo/main.py")


def test_source_limit(tmp_path):
    with pytest.raises(fingerprints.Ineligible, match="size limit"):
        evidence(tmp_path, "#" * (fingerprints.MAX_SOURCE_BYTES + 1), line=1)


def document():
    return [{"runs": [{
        "tool": {"driver": {"rules": []}},
        "results": [{
            "ruleId": "py/test", "suppressions": [{"kind": "inSource", "justification": "accepted"}],
            "locations": [{"physicalLocation": {
                "artifactLocation": {"uri": "plugins/demo/main.py"}, "region": {"startLine": 4},
            }}],
        }],
    }]}]


def build(tmp_path, objs=None, **kwargs):
    evidence(tmp_path, BASE)
    (tmp_path / "plugins/demo/plugin.json").write_text(json.dumps({
        "manifest_version": 2, "version": "1.0", "capabilities": [],
    }))
    return inventory.build(
        objs or document(), repository="org/repo", policy={}, root=tmp_path,
        provenance=kwargs.get("provenance", {"matcher_policy_digest": "policy"}), complete=True,
    )


def test_inventory_provenance_does_not_change_identity(tmp_path):
    first = build(tmp_path)
    second = build(tmp_path, provenance={"matcher_policy_digest": "policy", "run_id": "new"})
    assert first["findings"][0]["finding_id"] == second["findings"][0]["finding_id"]
    assert first["findings"][0]["review_reasons"] == ["suppression"]
    assert first["mode"] == "occurrence-inventory"
    assert first["findings"][0]["status"] == "Pending"


def test_policy_change_invalidates_identity(tmp_path):
    first = build(tmp_path)
    second = build(tmp_path, provenance={"matcher_policy_digest": "changed"})
    assert first["findings"][0]["digest"] != second["findings"][0]["digest"]


def test_query_version_change_invalidates_identity(tmp_path):
    first = build(tmp_path)
    doc = document()
    doc[0]["runs"][0]["tool"]["driver"]["semanticVersion"] = "2.99.0"
    second = build(tmp_path, doc)
    assert first["findings"][0]["digest"] != second["findings"][0]["digest"]


def test_module_anchor_ignores_unrelated_function_order(tmp_path):
    first = "import os\ndanger(os.name)\n"
    assert evidence(tmp_path, first) == evidence(tmp_path, "def unrelated():\n    pass\n\n" + first)


@pytest.mark.parametrize("column_kind,start,end", [
    ("unicodeCodePoints", 10, 19), ("utf16CodeUnits", 11, 20),
])
def test_unicode_columns(tmp_path, column_kind, start, end):
    directory = tmp_path / "plugins/demo"
    directory.mkdir(parents=True)
    (directory / "main.py").write_text("def run():\n    '😀'; danger(1)\n")
    result = fingerprints.python_evidence(tmp_path, {
        "artifactLocation": {"uri": "plugins/demo/main.py"},
        "region": {"startLine": 2, "startColumn": start, "endColumn": end},
    }, column_kind=column_kind)
    assert result["syntax"].startswith("Call(")


def test_manifest_policy_change_invalidates_identity(tmp_path):
    first = build(tmp_path)
    path = tmp_path / "plugins/demo/plugin.json"
    path.write_text('{"manifest_version":2,"capabilities":["subprocess"]}')
    second = inventory.build(document(), repository="org/repo", policy={}, root=tmp_path,
                             provenance={"matcher_policy_digest": "policy"}, complete=True)
    assert first["findings"][0]["digest"] != second["findings"][0]["digest"]


@pytest.mark.parametrize("extra", [{"codeFlows": [{}]}, {"relatedLocations": [{}]}])
def test_unresolved_flow_context_ineligible(tmp_path, extra):
    doc = document()
    doc[0]["runs"][0]["results"][0].update(extra)
    finding = build(tmp_path, doc)["findings"][0]
    assert not finding["eligible"]
    assert finding["finding_id"] is None


def test_complete_flow_context_and_topology_are_bound_to_identity(tmp_path):
    doc = document()
    primary = doc[0]["runs"][0]["results"][0]
    primary["codeFlows"] = [{"threadFlows": [{"locations": [{
        "location": copy.deepcopy(primary["locations"][0]), "kinds": ["sink"],
    }]}]}]
    first = build(tmp_path, doc)["findings"][0]
    assert first["eligible"]
    primary["codeFlows"][0]["threadFlows"][0]["locations"][0]["kinds"] = ["source"]
    second = build(tmp_path, doc)["findings"][0]
    assert first["digest"] != second["digest"]


def test_external_source_requires_real_archive_file_bytes(tmp_path):
    first = build(tmp_path)["findings"][0]
    doc = document()
    external = {"matcher_policy_digest": "policy", "external_prefixes": ["plugins/demo/"],
                "archives": {"demo": {"files": {"main.py": first["source_sha256"]}}}}
    valid = build(tmp_path, doc, provenance=external)["findings"][0]
    assert valid["eligible"]
    external["archives"]["demo"]["files"]["main.py"] = "mutated"
    assert not build(tmp_path, doc, provenance=external)["findings"][0]["eligible"]


def test_missing_policy_ineligible(tmp_path):
    assert not build(tmp_path, provenance={})["findings"][0]["eligible"]


def test_repeated_full_identity_ineligible(tmp_path):
    doc = document()
    doc[0]["runs"][0]["results"] *= 2
    findings = build(tmp_path, doc)["findings"]
    assert all(not f["eligible"] and f["finding_id"] is None for f in findings)


def test_ids_use_rule_name_and_short_digest(tmp_path):
    finding = build(tmp_path)["findings"][0]
    assert finding["finding_id"] == f"test/{finding['digest'][:32]}"


def test_short_collision_rejects_ambiguous_ids(tmp_path):
    finding = build(tmp_path)["findings"][0]
    entries = [copy.deepcopy(finding), copy.deepcopy(finding)]
    for i, entry in enumerate(entries):
        entry["digest"] = "a" * 32 + str(i) * 32
        entry["finding_id"] = None
    inventory.assign_ids(entries)
    assert all(entry["finding_id"] is None and not entry["eligible"] for entry in entries)
    assert all("ambiguous short finding ID" in entry["limitations"] for entry in entries)


def test_summary_escapes_untrusted_markdown(tmp_path):
    obj = build(tmp_path)
    obj["findings"][0]["rule"] = "evil|<details>\n[link](url) ` @someone"
    output = inventory.summary(obj)
    assert "<details>" not in output and "@someone" not in output and "[link]" not in output
    assert "&#124;" in output and "&#10;" in output
    assert obj["findings"][0]["identity"]["occurrence"]["syntax"] not in output


def test_summary_only_lists_waivable_occurrences(tmp_path):
    obj = build(tmp_path)
    waivable = obj["findings"][0]
    for rule, severity in (
        ("py/code-injection", 9.3), ("py/sql-injection", 8.8),
        ("py/http-response-splitting", 6.1), ("py/overly-permissive-file", 7.8),
    ):
        detection = copy.deepcopy(waivable)
        detection.update(rule=rule, severity=severity, review_reasons=[],
                         finding_id=rule + "/not-waivable")
        obj["findings"].append(detection)
    unresolved = copy.deepcopy(waivable)
    unresolved.update(rule="plugin/sandbox-bypass/unresolved", eligible=False, finding_id=None)
    obj["findings"].append(unresolved)
    before = copy.deepcopy(obj)
    output = inventory.summary(obj)
    assert waivable["finding_id"] in output
    assert all(f["rule"] not in output for f in obj["findings"][1:])
    assert "Unavailable" not in output and "Status" not in output
    assert obj == before


def test_summary_does_not_offer_ids_when_no_occurrences_are_waivable(tmp_path):
    obj = build(tmp_path)
    obj["findings"][0]["review_reasons"] = []
    assert obj["findings"][0]["finding_id"] not in inventory.summary(obj)
    assert "No findings eligible for ledger approval." in inventory.summary(obj)


def test_incomplete_summary_cannot_authorize(tmp_path):
    obj = build(tmp_path)
    obj["complete"] = False
    output = inventory.summary(obj)
    assert "cannot authorize" in output
    assert obj["findings"][0]["finding_id"] not in output
