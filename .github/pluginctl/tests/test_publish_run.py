import pytest

from pluginctl.core import gh
from pluginctl.publish import downloads, run


def test_commit_removes_source_configuration_from_releases_branch(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".github" / "pluginctl").mkdir(parents=True)
    (tmp_path / ".github" / "pluginctl" / "registry-messages.json").write_text(
        "{}", encoding="utf-8"
    )
    calls = []

    class Result:
        returncode = 0
        stdout = ""

    monkeypatch.setattr(run, "_git", lambda *args, **kwargs: calls.append(args) or Result())
    monkeypatch.setattr(run, "_only_timestamps", lambda: False)
    monkeypatch.setattr(run, "_read", lambda path: "")
    monkeypatch.setattr(run, "_emit_published", lambda *args: None)

    assert run._commit_and_push("org/repo", "main", "remote") == 0
    assert ("rm", "-r", "--cached", "--ignore-unmatch", ".github") in calls
    assert not (tmp_path / ".github").exists()


@pytest.mark.parametrize("target", ["", "demo"])
def test_force_rebuild_retains_ledger_and_checks_deletions(tmp_path, monkeypatch, target):
    monkeypatch.chdir(tmp_path)
    metadata = tmp_path / "metadata"
    (metadata / "demo").mkdir(parents=True)
    (metadata / "demo/manifest.json").write_text("{}")
    ledger = {"schema_version": 1, "repository": "org/repo",
              "observed_at": "2025-01-01T00:00:00Z", "plugins": {}}
    downloads.save(ledger)
    (tmp_path / "plugins/demo").mkdir(parents=True)
    (tmp_path / "plugins/demo/plugin.json").write_text('{"version":"1.0.0"}')
    calls = []

    class Result:
        returncode = 0
        stdout = ""

    monkeypatch.setattr(run, "_git", lambda *args, **kwargs: calls.append(args) or Result())
    monkeypatch.setattr(gh, "release_list_tags", lambda repo: ["demo-1.0.0"])
    monkeypatch.setattr(downloads, "delete_releases", lambda *args: calls.append(("delete",)) or 0)
    run._setup_releases_branch("org/repo", "main", "token", "remote", True, target)
    assert downloads.load("org/repo") == ledger
    assert not (metadata / "demo/manifest.json").exists()
    assert ("delete",) in calls
    assert not any("--orphan" in call or "--force" in call for call in calls)


def test_failed_force_deletion_does_not_clear_metadata(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "metadata/demo").mkdir(parents=True)
    manifest = tmp_path / "metadata/demo/manifest.json"
    manifest.write_text("{}")
    (tmp_path / "plugins/demo").mkdir(parents=True)

    class Result:
        returncode = 0
        stdout = ""

    monkeypatch.setattr(run, "_git", lambda *args, **kwargs: Result())
    monkeypatch.setattr(gh, "release_list_tags", lambda repo: ["demo-1.0.0"])
    monkeypatch.setattr(downloads, "delete_releases", lambda *args: 1)
    with pytest.raises(RuntimeError, match="Could not delete"):
        run._setup_releases_branch("org/repo", "main", "token", "remote", True, "")
    assert manifest.exists()


def test_statistics_are_meaningful_not_timestamp_noise(monkeypatch):
    class Result:
        stdout = "metadata/_download_ledger.json\n"
    monkeypatch.setattr(run, "_git", lambda *args, **kwargs: Result())
    assert not run._only_timestamps()
