import datetime as dt
import json
import subprocess

import pytest

from pluginctl.core import gh
from pluginctl.publish import downloads as d


@pytest.fixture(autouse=True)
def no_release_history(monkeypatch):
    monkeypatch.setattr(d.download_history, "snapshots", lambda: iter(()))


def observation(count=100, release_id=1, asset_id=10, tag="demo-1.0.0"):
    return {"id": release_id, "tag_name": tag, "assets": [
        {"id": asset_id, "download_count": count},
    ]}


def empty():
    return {"schema_version": 1, "repository": "org/repo",
            "observed_at": "2025-01-01T00:00:00Z", "plugins": {}}


@pytest.mark.parametrize("tag,slug", [
    ("foo-bar-1.0.0", "foo-bar"), ("foo-1.0.0-beta-2.3.4", "foo"),
    ("foo-1-v1.2.3", "foo-1"), ("foo-latest", None),
])
def test_tag_ownership(tag, slug):
    assert d.plugin_for_tag(tag) == slug


def test_pruning_retry_and_recreated_tag_never_lose_or_duplicate_counts():
    first = [observation(60), observation(40, 2, 20, "demo-0.9.0")]
    data = d.merge(empty(), first, "2025-01-01T00:00:00Z", set())
    assert d.total(data["plugins"]["demo"]) == 100
    data = d.merge(data, first, "2025-01-01T01:00:00Z", set())
    data = d.merge(data, [observation(65)], "2025-01-02T00:00:00Z", set())
    assert d.total(data["plugins"]["demo"]) == 105
    data = d.merge(data, [observation(3, 3, 30)], "2025-01-03T00:00:00Z", set())
    data = d.merge(data, [observation(3, 3, 30)], "2025-01-03T01:00:00Z", set())
    assert d.total(data["plugins"]["demo"]) == 108


def test_daily_windows_baseline_and_missing_boundary():
    data = d.merge(empty(), [observation()], "2025-01-01T00:00:00Z", set())
    assert d.statistics(data["plugins"]["demo"]) == dict.fromkeys(d.WINDOWS, 0)
    data = d.merge(data, [observation(110)], "2025-01-01T12:00:00Z", set())
    assert data["plugins"]["demo"]["baseline"]["total"] == 100
    assert len(data["plugins"]["demo"]["daily"]) == 1
    assert d.statistics(data["plugins"]["demo"]) == dict.fromkeys(d.WINDOWS, 10)
    data = d.merge(data, [observation(115)], "2025-01-06T12:00:00Z", set())
    assert d.statistics(data["plugins"]["demo"]) == dict.fromkeys(d.WINDOWS, 15)
    data = d.merge(data, [observation(115)], "2025-01-08T12:00:00Z", set())
    assert d.statistics(data["plugins"]["demo"])["7d"] == 5
    data = d.merge(data, [observation(125)], "2025-01-31T12:00:00Z", set())
    assert d.statistics(data["plugins"]["demo"]) == {
        "7d": 0, "30d": 15, "90d": 25, "1y": 25,
    }
    # Internal missing days do not invalidate a difference with observed endpoints.
    data = d.merge(data, [observation(140)], "2026-01-01T12:00:00Z", set())
    assert d.statistics(data["plugins"]["demo"])["1y"] == 30


def test_missing_boundary_uses_earliest_observation_inside_window():
    data = d.merge(empty(), [observation(100)], "2025-01-01T00:00:00Z", set())
    data = d.merge(data, [observation(110)], "2025-01-06T00:00:00Z", set())
    data = d.merge(data, [observation(125)], "2025-01-10T00:00:00Z", set())
    assert d.statistics(data["plugins"]["demo"])["7d"] == 15


def test_all_window_boundaries():
    end = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
    data = empty()
    for days, count in [(365, 100), (90, 200), (30, 300), (7, 400), (0, 500)]:
        when = (end - dt.timedelta(days=days)).isoformat()
        data = d.merge(data, [observation(count)], when, set())
    assert d.statistics(data["plugins"]["demo"]) == {
        "7d": 100, "30d": 200, "90d": 300, "1y": 400,
    }


def test_regression_removed_plugins_and_ambiguous_slugs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    data = d.merge(empty(), [observation(100, tag="foo-bar-1.0.0")],
                   "2025-01-01T00:00:00Z", {"foo"})
    data = d.merge(data, [observation(2, tag="foo-bar-1.0.0")],
                   "2025-01-02T00:00:00Z", set())
    data = d.merge(data, [], "2025-01-03T00:00:00Z", set())
    assert d.total(data["plugins"]["foo"]) == 0
    assert d.total(data["plugins"]["foo-bar"]) == 100
    d.save(data)
    assert d.load("org/repo") == data
    history = json.loads(d.LEDGER.read_text())["plugins"]["foo-bar"]
    assert d.statistics(history)["30d"] == 0


@pytest.mark.parametrize("mutate", [
    lambda data: data.update(schema_version=2),
    lambda data: data.update(repository="other/repo"),
    lambda data: data["plugins"]["demo"]["releases"]["1"]["assets"].update({"10": -1}),
    lambda data: data["plugins"]["demo"]["daily"].clear(),
    lambda data: data["plugins"]["demo"]["baseline"].update(total=999),
])
def test_rejects_corrupt_or_foreign_ledger(mutate):
    data = d.merge(empty(), [observation()], "2025-01-01T00:00:00Z", set())
    mutate(data)
    with pytest.raises(ValueError):
        d.validate(data, "org/repo")


def test_collection_failure_does_not_overwrite_saved_history(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    d.save(d.merge(empty(), [observation()], "2025-01-01T00:00:00Z", set()))
    before = d.LEDGER.read_bytes()
    def fail(_repo):
        raise ValueError("API unavailable")
    monkeypatch.setattr(gh, "release_download_observations", fail)
    with pytest.raises(ValueError):
        d.collect("org/repo")
    assert d.LEDGER.read_bytes() == before


def test_delete_checkpoints_before_mutating_and_is_retry_safe(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = []
    monkeypatch.setattr(gh, "release_download_observations", lambda repo: [observation()])
    monkeypatch.setattr(d, "checkpoint", lambda: calls.append("checkpoint"))
    monkeypatch.setattr(gh, "release_delete", lambda tag, repo: calls.append("delete") or 1)
    assert d.delete_release("demo-1.0.0", "org/repo") == 1
    assert d.delete_release("demo-1.0.0", "org/repo") == 1
    assert calls == ["checkpoint", "delete", "checkpoint", "delete"]
    assert d.total(d.load("org/repo")["plugins"]["demo"]) == 100


def test_checkpoint_failure_prevents_deletion(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(gh, "release_download_observations", lambda repo: [observation()])
    def fail():
        raise RuntimeError("push rejected")
    monkeypatch.setattr(d, "checkpoint", fail)
    monkeypatch.setattr(gh, "release_delete", lambda *args: pytest.fail("unsafe deletion"))
    with pytest.raises(RuntimeError, match="push rejected"):
        d.delete_release("demo-1.0.0", "org/repo")


def test_deletion_batch_collects_once_and_stops_on_failure(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = []
    def observations(repo):
        calls.append("collect")
        return [observation(), observation(40, 2, 20, "demo-0.9.0")]
    monkeypatch.setattr(gh, "release_download_observations", observations)
    monkeypatch.setattr(d, "checkpoint", lambda: calls.append("checkpoint"))
    monkeypatch.setattr(gh, "release_delete", lambda tag, repo: calls.append(tag) or 1)
    assert d.delete_releases(["demo-1.0.0", "demo-0.9.0"], "org/repo") == 1
    assert calls == ["collect", "checkpoint", "demo-1.0.0"]
    assert d.total(d.load("org/repo")["plugins"]["demo"]) == 140


def test_checkpoint_only_commits_stats_and_pushes_even_without_diff(monkeypatch):
    calls = []
    def git(*args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 1 if args[0] == "diff" else 0)
    monkeypatch.setattr(d.git, "run", git)
    d.checkpoint()
    assert ("commit", "--only", "-m", "chore(stats): checkpoint download observations",
            "--", "metadata/_download_ledger.json") in calls
    assert calls[-1] == ("push", "origin", "HEAD:refs/heads/releases")


def test_strict_api_paginates_assets_separately(monkeypatch):
    calls = []
    def run(args):
        calls.append(args)
        if "/assets?" in args[1]:
            data = [[{"id": 10, "download_count": 3}], [{"id": 11, "download_count": 4}]]
        else:
            data = [[{"id": 1, "tag_name": "demo-1.0.0", "assets": []}], []]
        return subprocess.CompletedProcess(args, 0, json.dumps(data))
    monkeypatch.setattr(gh, "_run", run)
    assert gh.release_download_observations("org/repo")[0]["assets"] == [
        {"id": 10, "download_count": 3}, {"id": 11, "download_count": 4},
    ]
    assert len(calls) == 2


@pytest.mark.parametrize("data,code", [
    ("[]", 1), ("broken", 0), ('[{}]', 0), ('[[{}]]', 0),
    ('[[{"id": 1, "tag_name": "demo-1.0.0"}]]', 0),
])
def test_strict_api_never_treats_failure_as_zero(monkeypatch, data, code):
    monkeypatch.setattr(gh, "_run", lambda args: subprocess.CompletedProcess(args, code, data))
    with pytest.raises(ValueError):
        gh.release_download_observations("org/repo")


def test_strict_empty_repository(monkeypatch):
    monkeypatch.setattr(gh, "_run", lambda args: subprocess.CompletedProcess(args, 0, "[[]]"))
    assert gh.release_download_observations("org/repo") == []
