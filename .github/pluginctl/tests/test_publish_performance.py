import json
import subprocess
import threading
from pathlib import Path

import pytest

from pluginctl.core import gh
from pluginctl.publish import downloads, run


def response(data, code=0):
    return subprocess.CompletedProcess([], code, json.dumps(data), "")


def test_asset_requests_are_bounded_and_results_keep_inventory_order(monkeypatch):
    barrier = threading.Barrier(4)
    lock = threading.Lock()
    active = 0
    peak = 0
    releases = [{"id": i, "tag_name": f"demo-{i}"} for i in range(1, 9)]

    def request(args):
        nonlocal active, peak
        endpoint = args[1]
        if endpoint.endswith("releases?per_page=100"):
            return response([releases[:4], releases[4:]])
        release_id = int(endpoint.split("/")[-2])
        with lock:
            active += 1
            peak = max(peak, active)
        if release_id <= 4:
            barrier.wait(timeout=5)
        with lock:
            active -= 1
        return response([[{"id": release_id, "download_count": release_id}], []])

    monkeypatch.setattr(gh, "_run", request)
    result = gh.release_download_observations("org/repo")
    assert peak == 4
    assert [item["id"] for item in result] == list(range(1, 9))
    assert [item["assets"][0]["id"] for item in result] == list(range(1, 9))


def test_invalid_release_metadata_fails_before_asset_requests(monkeypatch):
    calls = []
    monkeypatch.setattr(gh, "_run", lambda args: calls.append(args) or response(
        [[{"id": 1, "tag_name": "valid"}, {"id": 0, "tag_name": "invalid"}]]))
    with pytest.raises(ValueError):
        gh.release_download_observations("org/repo")
    assert len(calls) == 1


@pytest.mark.parametrize("failure", ["duplicate", "request"])
def test_asset_failures_never_return_partial_results(monkeypatch, failure):
    def request(args):
        if "/assets?" not in args[1]:
            return response([[{"id": 1, "tag_name": "a"}, {"id": 2, "tag_name": "b"}]])
        if failure == "request" and "/2/" in args[1]:
            return response([], 1)
        return response([[{"id": 10, "download_count": 3}]])

    monkeypatch.setattr(gh, "_run", request)
    with pytest.raises(ValueError):
        gh.release_download_observations("org/repo")


def test_inventory_paginates_and_validates_flags(monkeypatch):
    releases = [{"id": i, "tag_name": f"tag-{i}", "prerelease": False}
                for i in range(1, 602)]
    monkeypatch.setattr(gh, "_run", lambda args: response(
        [releases[i:i + 100] for i in range(0, len(releases), 100)]))
    assert gh.release_inventory("org/repo")[-1]["tag"] == "tag-601"
    releases[-1]["prerelease"] = None
    with pytest.raises(ValueError):
        gh.release_inventory("org/repo")
    monkeypatch.setattr(gh, "_run", lambda args: response([]))
    with pytest.raises(ValueError):
        gh.release_inventory("org/repo")
    monkeypatch.setattr(gh, "_run", lambda args: response([[]]))
    assert gh.release_download_observations("org/repo") == []


def test_deletion_context_is_updated_only_after_checkpoint(monkeypatch):
    context = {"counts": {"demo-1.0.0": 1}, "ledger": {}}
    newer = {"counts": {"demo-1.0.0": 5}, "ledger": {"new": True}}
    monkeypatch.setattr(downloads, "collect", lambda repo: newer)
    monkeypatch.setattr(downloads, "checkpoint", lambda: (_ for _ in ()).throw(RuntimeError()))
    monkeypatch.setattr(gh, "release_delete", lambda *args: pytest.fail("deleted before checkpoint"))
    with pytest.raises(RuntimeError):
        downloads.delete_releases(["demo-1.0.0"], "org/repo", context)
    assert context["counts"]["demo-1.0.0"] == 1
    monkeypatch.setattr(downloads, "checkpoint", lambda: None)
    monkeypatch.setattr(gh, "release_delete", lambda *args: 0)
    assert downloads.delete_releases(["demo-1.0.0"], "org/repo", context) == 0
    assert context == newer


def test_timing_reports_results_and_exceptions(monkeypatch):
    times = iter([1, 3, 4, 7, 8, 12])
    messages = []
    monkeypatch.setattr(run.time, "monotonic", lambda: next(times))
    monkeypatch.setattr(run.actions, "log", messages.append)
    assert run._timed_result("ok", lambda: 0) == 0
    assert run._timed_result("bad", lambda: 2) == 2
    with pytest.raises(RuntimeError):
        run._timed_result("error", lambda: (_ for _ in ()).throw(RuntimeError()))
    assert messages == ["ok finished in 2.00s", "bad returned 2",
                        "bad finished in 3.00s", "error failed after 4.00s"]


@pytest.mark.parametrize("prune", [False, True])
def test_publisher_reuses_latest_cleanup_context(tmp_path, monkeypatch, prune):
    monkeypatch.setenv("GITHUB_REPOSITORY", "org/repo")
    monkeypatch.setenv("GITHUB_TOKEN", "token")
    monkeypatch.setenv("FORCE_REBUILD", "true")
    workdir = tmp_path / "work"
    (workdir / "repo").mkdir(parents=True)
    meta = tmp_path / "build"
    meta.mkdir()
    dirs = iter([str(workdir), str(meta)])
    monkeypatch.setattr(run.tempfile, "mkdtemp", lambda: next(dirs))
    monkeypatch.setattr(run, "_git", lambda *args, **kwargs: None)
    monkeypatch.setattr(run, "configure_identity", lambda *args: None)
    monkeypatch.setattr(run, "_setup_releases_branch", lambda *args: None)
    monkeypatch.setattr(run.zips, "run", lambda *args: 0)
    calls = []
    monkeypatch.setattr(downloads, "collect", lambda repo: calls.append("collect") or
                        {"ledger": {}, "counts": {"demo-1.0.0": 1}})
    monkeypatch.setattr(downloads, "load", lambda repo: {"durable": True})

    def clean(repo, maximum, context):
        if prune:
            context["counts"] = {"demo-1.0.0": 5}
        return 0

    monkeypatch.setattr(run.cleanup, "run", clean)
    monkeypatch.setattr(run.manifest, "generate", lambda *args, **kwargs:
                        calls.append(kwargs["download_context"].copy()) or 0)
    monkeypatch.setattr(run.readmes, "generate_plugin_readmes", lambda *args: None)
    monkeypatch.setattr(run.readmes, "generate_releases_readme", lambda *args: None)
    monkeypatch.setattr(run, "_commit_and_push", lambda *args: 0)
    assert run.run("main") == 0
    assert calls == ["collect", {"ledger": {"durable": True},
                                 "counts": {"demo-1.0.0": 5 if prune else 1}}]


def test_release_writers_share_workflow_lock():
    workflows = Path(__file__).resolve().parents[2] / "workflows"
    for name in ("publish-plugins.yml", "yank-plugin-version.yml", "run-migrations.yml"):
        text = (workflows / name).read_text()
        assert "\nconcurrency:\n  group: publish-plugins\n  cancel-in-progress: false\n  queue: max\n" in text
        assert text.count("concurrency:") == 1
    assert "schedule:" in (workflows / "publish-plugins.yml").read_text()
