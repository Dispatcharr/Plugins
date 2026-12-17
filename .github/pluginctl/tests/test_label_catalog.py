import json
from types import SimpleNamespace

import pytest

from pluginctl import label_catalog
from pluginctl.core import gh


def records():
    return [{"name": label.name, "color": label.color.lower(), "description": label.description}
            for label in label_catalog.LABELS]


@pytest.fixture
def writes(monkeypatch):
    calls = []
    monkeypatch.setattr(gh, "label_create", lambda *args: calls.append(("create", args)) or 0)
    monkeypatch.setattr(gh, "label_edit", lambda *args: calls.append(("edit", args)) or 0)
    return calls


def test_current_labels_require_no_writes(monkeypatch, writes):
    monkeypatch.setattr(gh, "repository_labels", lambda repo: records())
    assert label_catalog.ensure("owner/repo")
    assert writes == []


def test_only_missing_and_changed_labels_are_written(monkeypatch, writes):
    existing = records()[1:]
    existing[0]["name"] = existing[0]["name"].lower()
    existing[1]["color"] = "ffffff"
    existing[2]["description"] = None
    existing.append({"name": "Unmanaged", "color": "123456", "description": "Leave me alone"})
    monkeypatch.setattr(gh, "repository_labels", lambda repo: existing)
    assert label_catalog.ensure("owner/repo")
    first, second, third, fourth = label_catalog.LABELS[:4]
    assert writes == [
        ("create", (first.name, first.color, first.description, "owner/repo")),
        ("edit", (second.name.lower(), second.name, second.color, second.description, "owner/repo")),
        ("edit", (third.name, third.name, third.color, third.description, "owner/repo")),
        ("edit", (fourth.name, fourth.name, fourth.color, fourth.description, "owner/repo")),
    ]


def test_listing_failure_causes_no_writes(monkeypatch, writes):
    monkeypatch.setattr(gh, "repository_labels", lambda repo: None)
    assert not label_catalog.ensure("owner/repo")
    assert writes == []


@pytest.mark.parametrize("operation", ["create", "edit"])
def test_write_failure_is_reported(monkeypatch, operation):
    existing = records()
    if operation == "create":
        existing.pop(0)
    else:
        existing[0]["description"] = "Stale description"
    monkeypatch.setattr(gh, "repository_labels", lambda repo: existing)
    monkeypatch.setattr(gh, f"label_{operation}", lambda *args: 1)
    assert not label_catalog.ensure("owner/repo")


def test_repository_falls_back_to_environment(monkeypatch, writes):
    repositories = []
    monkeypatch.setenv("GH_REPO", "owner/environment")
    monkeypatch.setattr(gh, "repository_labels", lambda repo: repositories.append(repo) or records())
    assert label_catalog.ensure()
    assert repositories == ["owner/environment"]
    assert writes == []


def test_label_listing_combines_all_pages(monkeypatch):
    calls = []
    pages = [
        [{"name": f"Label {i}", "color": "aAbBcC", "description": None} for i in range(100)],
        records(),
    ]
    monkeypatch.setattr(gh, "_run", lambda args: (
        calls.append(args) or SimpleNamespace(returncode=0, stdout=json.dumps(pages))))
    assert gh.repository_labels("owner/repo") == pages[0] + pages[1]
    assert calls == [["api", "repos/owner/repo/labels?per_page=100", "--paginate", "--slurp"]]


@pytest.mark.parametrize("response", [
    "", "not json", "null", "{}", "[]", "[{}]", '[[{"name":"Audit"}]]',
    '[[{"name":"","color":"abcdef","description":null}]]',
    '[[{"name":"Audit","color":"wrong","description":null}]]',
    '[[{"name":"Audit","color":"abcdef","description":false}]]',
    '[[{"name":"Audit","color":"abcdef","description":null}],'
    '[{"name":"audit","color":"abcdef","description":null}]]',
])
def test_invalid_or_incomplete_label_listing_fails(monkeypatch, response):
    monkeypatch.setattr(gh, "_run", lambda args: SimpleNamespace(returncode=0, stdout=response))
    assert gh.repository_labels("owner/repo") is None


def test_empty_repository_label_listing_is_valid(monkeypatch):
    monkeypatch.setattr(gh, "_run", lambda args: SimpleNamespace(returncode=0, stdout="[[]]"))
    assert gh.repository_labels("owner/repo") == []


def test_partial_listing_with_cli_error_fails(monkeypatch):
    monkeypatch.setattr(gh, "_run", lambda args: SimpleNamespace(
        returncode=1, stdout=json.dumps([records()])))
    assert gh.repository_labels("owner/repo") is None


def test_edit_uses_canonical_name_and_preserves_cli_failure(monkeypatch):
    calls = []
    monkeypatch.setattr(gh, "_run", lambda args: (
        calls.append(args) or SimpleNamespace(returncode=1)))
    assert gh.label_edit("audit", "Audit", "FB8C00", "Description", "owner/repo") == 1
    assert calls == [["label", "edit", "audit", "--name", "Audit", "--color", "FB8C00",
                     "--description", "Description", "--repo", "owner/repo"]]
