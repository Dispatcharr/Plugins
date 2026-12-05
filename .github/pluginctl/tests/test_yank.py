import json

import pytest

from pluginctl.core import gh
from pluginctl.publish import yank


def test_needs_rollback_for_latest_existing_release():
    assert yank._needs_rollback(True, True, "2.0.0", "2.0.0")


def test_needs_rollback_skips_non_latest_existing_release():
    assert not yank._needs_rollback(True, False, "2.0.0", "1.0.0")


def test_needs_rollback_resumes_when_source_still_advertises_absent_release():
    assert yank._needs_rollback(False, False, "2.0.0", "2.0.0")


def test_needs_rollback_does_not_repeat_completed_recovery():
    assert not yank._needs_rollback(False, False, "1.0.0", "2.0.0")


def test_absent_release_requires_interrupted_yank_evidence():
    assert not yank._is_recoverable_absent_release(False, False, False)
    assert yank._is_recoverable_absent_release(True, False, False)
    assert yank._is_recoverable_absent_release(False, True, False)
    assert yank._is_recoverable_absent_release(False, False, True)


def test_manifest_has_version(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"manifest": {"versions": [
        {"version": "2.0.0"}, {"version": "1.0.0"},
    ]}}), encoding="utf-8")

    assert yank._manifest_has_version(str(path), "2.0.0")
    assert not yank._manifest_has_version(str(path), "3.0.0")


def test_open_pr_for_branch_returns_matching_pr(monkeypatch):
    monkeypatch.setattr(gh, "api", lambda *args, **kwargs: json.dumps([
        {"html_url": "https://github.com/org/repo/pull/42"},
    ]))

    assert yank._open_pr_for_branch("org/repo", "yank/demo-2.0.0") == "https://github.com/org/repo/pull/42"


@pytest.mark.parametrize("last_version", [True, False])
@pytest.mark.parametrize("delete_result", [0, 1])
def test_yank_checkpoints_and_preserves_history(tmp_path, monkeypatch, last_version, delete_result):
    from pluginctl.publish import downloads
    monkeypatch.setattr(downloads.download_history, "snapshots", lambda: iter(()))

    repo = tmp_path / "work/repo"
    (repo / "metadata/demo").mkdir(parents=True)
    (repo / "metadata/demo/manifest.json").write_text(json.dumps({"manifest": {
        "latest": {"version": "2.0.0"}, "versions": [{"version": "2.0.0"}],
    }}))
    (repo / "plugins/demo").mkdir(parents=True)
    (repo / "plugins/demo/plugin.json").write_text('{"version":"2.0.0"}')
    build = tmp_path / "build"
    build.mkdir()
    directories = iter([str(repo.parent), str(build)])
    monkeypatch.setattr(yank.tempfile, "mkdtemp", lambda: next(directories))
    for key, value in {"GITHUB_REPOSITORY": "org/repo", "GITHUB_TOKEN": "token",
                       "YANK_PLUGIN": "demo", "YANK_VERSION": "2.0.0",
                       "SOURCE_BRANCH": "main", "YANK_ISSUE": "42"}.items():
        monkeypatch.setenv(key, value)

    class Result:
        returncode = 0
        stdout = ""

    monkeypatch.setattr(yank, "_git", lambda *args, **kwargs: Result())
    monkeypatch.setattr(yank, "configure_identity", lambda *args: None)
    monkeypatch.setattr(yank.label_catalog, "ensure", lambda repo: True)
    monkeypatch.setattr(gh, "api", lambda *args, **kwargs: "open")
    monkeypatch.setattr(gh, "release_exists", lambda *args: True)
    tags = ["demo-2.0.0"] + ([] if last_version else ["demo-1.0.0"])
    monkeypatch.setattr(gh, "release_list_tags", lambda repo: tags)
    monkeypatch.setattr(gh, "release_download_observations", lambda repo: [{
        "id": 1, "tag_name": "demo-2.0.0", "assets": [{"id": 10, "download_count": 123}],
    }])
    events = []
    monkeypatch.setattr(downloads, "checkpoint", lambda: events.append("checkpoint"))
    monkeypatch.setattr(gh, "release_delete", lambda *args: events.append("delete") or delete_result)
    monkeypatch.setattr(yank.manifest, "generate", lambda *args: events.append("generate") or 0)
    monkeypatch.setattr(yank.readmes, "generate_plugin_readmes", lambda *args: None)
    monkeypatch.setattr(yank.readmes, "generate_releases_readme", lambda *args: None)
    monkeypatch.setattr(yank, "_commit_releases", lambda *args: "abc123")
    monkeypatch.setattr(yank, "_open_rollback_pr", lambda *args: "https://example.test/pr/1")
    monkeypatch.setattr(yank, "_finalize_issue", lambda *args: events.append("finalize"))
    from pluginctl.integrations import webhooks
    monkeypatch.setattr(webhooks, "emit", lambda *args: None)
    # Keep the disposable checkout for post-run ledger assertions.
    monkeypatch.setattr(yank.subprocess, "run", lambda *args, **kwargs: Result())

    assert yank.run() == (1 if delete_result else 0)
    assert events[:2] == ["checkpoint", "delete"]
    data = json.loads((repo / downloads.LEDGER).read_text())
    assert downloads.total(data["plugins"]["demo"]) == 123
    assert ("generate" in events) == (delete_result == 0)
    assert ("finalize" in events) == (delete_result == 0)
