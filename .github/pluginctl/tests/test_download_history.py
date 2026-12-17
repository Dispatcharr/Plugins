import json
import subprocess

import pytest

from pluginctl.core import git
from pluginctl.publish import download_history as h, downloads as d, manifest as m


def snapshot(count, tag_version="1.0.0", commit="a", entries=None, **metadata):
    entry = {"version": tag_version, "download_count": count, **metadata}
    return (commit * 40, "2026-10-01T00:00:00+00:00", "demo", {
        "generated_at": "2026-10-01T00:00:00Z",
        "manifest": {"slug": "demo", "versions": entries if entries is not None else [entry]},
    })


def observe(count=10, version="2.0.0", release_id=2):
    return {"id": release_id, "tag_name": f"demo-{version}", "assets": [
        {"id": release_id * 10, "download_count": count},
    ]}


def test_recovers_high_water_once_and_excludes_live_tags(monkeypatch):
    monkeypatch.setattr(h, "snapshots", lambda: iter([
        snapshot(999, "2.0.0"), snapshot(120, commit="b"), snapshot(100), snapshot(100),
    ]))
    recovered = h.recover([observe()])
    assert recovered == {"demo": {"demo-1.0.0": {
        "download_count": 120, "source_commit": "b" * 40, "observed_at": "2026-10-01T00:00:00Z",
    }}}


@pytest.mark.parametrize("snapshots", [
    [snapshot(20), snapshot(100)],
    [snapshot(100, build_timestamp="new"), snapshot(90, build_timestamp="old")],
    [snapshot(100, checksum_sha256="new"), snapshot(90, checksum_sha256="old")],
    [snapshot(100), snapshot(0, entries=[]), snapshot(90)],
])
def test_skips_ambiguous_rebuilt_tags(monkeypatch, snapshots):
    monkeypatch.setattr(h, "snapshots", lambda: iter(snapshots))
    assert h.recover([]) == {}


def test_history_without_counts_does_not_invent_downloads(monkeypatch):
    entries = [
        {"version": "1.0.0"}, {"version": "1.1.0", "download_count": -1},
        {"version": "1.2.0", "download_count": True},
        {"version": "1.3.0", "download_count": "100"},
    ]
    monkeypatch.setattr(h, "snapshots", lambda: iter([snapshot(None, entries=entries)]))
    assert h.recover([]) == {}


def test_uses_url_to_preserve_tag_spelling(monkeypatch):
    record = snapshot(100, url="https://github.com/org/repo/releases/download/demo-v1.0.0/demo-v1.0.0.zip")
    monkeypatch.setattr(h, "snapshots", lambda: iter([record]))
    assert h.recover([observe(version="v1.0.0")]) == {}
    assert h.recover([])["demo"]["demo-v1.0.0"]["download_count"] == 100


def test_canonical_version_without_url_cannot_double_count_live_tag(monkeypatch):
    monkeypatch.setattr(h, "snapshots", lambda: iter([snapshot(100)]))
    assert h.recover([observe(version="1.0.0-123")]) == {}


def test_url_preserves_old_build_suffix_and_rejects_mismatched_versions(monkeypatch):
    monkeypatch.setattr(h, "snapshots", lambda: iter([
        snapshot(100, url="demo-1.0.0-123/demo.zip"),
        snapshot(500, "2.0.0", url="demo-9.0.0/demo-9.0.0.zip"),
    ]))
    assert list(h.recover([])["demo"]) == ["demo-1.0.0-123"]


def test_bootstrap_recovers_regular_manifest_totals_without_trend_spike(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    plugin_dir = tmp_path / "plugins/demo"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "plugin.json").write_text('{"name":"Demo","version":"2.0.0"}')
    monkeypatch.setattr(h, "snapshots", lambda: iter([snapshot(120), snapshot(100)]))
    monkeypatch.setattr(d.gh, "release_download_observations", lambda repo: [observe()])
    monkeypatch.setattr(d.gh, "release_list", lambda repo: [{"tag": "demo-2.0.0", "prerelease": False}])
    assert m.generate("main", "releases", "org/repo", "") == 0
    context = d.collect("org/repo")
    plugin = context["ledger"]["plugins"]["demo"]
    assert d.total(plugin) == plugin["baseline"]["total"] == 130
    assert d.statistics(plugin) == dict.fromkeys(d.WINDOWS, 0)
    root = json.loads((tmp_path / "manifest.json").read_text())["manifest"]["plugins"][0]
    per_plugin = json.loads((tmp_path / "metadata/demo/manifest.json").read_text())["manifest"]
    assert root["download_count"] == per_plugin["download_count"] == 130
    assert root["download_stats"] == per_plugin["download_stats"] == dict.fromkeys(d.WINDOWS, 0)
    assert per_plugin["versions"][0]["download_count"] == 10
    # Existing ledgers skip scanning completely and never re-add imported counts.
    monkeypatch.setattr(h, "snapshots", lambda: pytest.fail("Repeated backfill"))
    assert d.total(d.collect("org/repo")["ledger"]["plugins"]["demo"]) == 130


def test_recreated_imported_tag_adds_only_new_asset_contribution(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(h, "snapshots", lambda: iter([snapshot(120)]))
    monkeypatch.setattr(d.gh, "release_download_observations", lambda repo: [observe()])
    data = d.collect("org/repo")["ledger"]
    data = d.merge(data, [observe(5, "1.0.0", 3)], d.timestamp(), set())
    assert d.total(data["plugins"]["demo"]) == 135
    assert data["plugins"]["demo"]["historical"]["demo-1.0.0"]["download_count"] == 120


def test_history_failure_does_not_save_partial_bootstrap(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(d.gh, "release_download_observations", lambda repo: [observe()])
    def fail():
        yield snapshot(100)
        raise ValueError("Incomplete history")
    monkeypatch.setattr(h, "snapshots", fail)
    with pytest.raises(ValueError, match="Incomplete history"):
        d.collect("org/repo")
    assert not d.LEDGER.exists()


def test_no_history_still_initializes_and_does_not_retry_backfill(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(h, "snapshots", lambda: iter(()))
    monkeypatch.setattr(d.gh, "release_download_observations", lambda repo: [observe()])
    assert d.total(d.collect("org/repo")["ledger"]["plugins"]["demo"]) == 10
    monkeypatch.setattr(h, "snapshots", lambda: pytest.fail("Repeated backfill"))
    assert d.total(d.collect("org/repo")["ledger"]["plugins"]["demo"]) == 10


def test_snapshots_reads_full_history_in_batches(monkeypatch):
    commit, blob = "a" * 40, "b" * 40
    def run(*args):
        output = "false\n" if args[0] == "rev-parse" else (
            f"commit {commit} 2026-10-01T00:00:00+00:00\n"
            f":000000 100644 {'0' * 40} {blob} A\tmetadata/demo/manifest.json\n"
        )
        return subprocess.CompletedProcess(args, 0, output)
    monkeypatch.setattr(git, "run", run)
    monkeypatch.setattr(git, "read_blobs", lambda ids: [json.dumps(snapshot(100)[3]).encode()])
    assert list(h.snapshots())[0] == snapshot(100)


def test_snapshot_deletion_is_a_gap_not_a_missing_blob(monkeypatch):
    commit, old_blob = "a" * 40, "b" * 40
    def run(*args):
        output = "false\n" if args[0] == "rev-parse" else (
            f"commit {commit} 2026-10-01T00:00:00+00:00\n"
            f":100644 000000 {old_blob} {'0' * 40} D\tmetadata/demo/manifest.json\n"
        )
        return subprocess.CompletedProcess(args, 0, output)
    monkeypatch.setattr(git, "run", run)
    assert list(h.snapshots())[0][3] == {"manifest": {"slug": "demo", "versions": []}}


def test_validates_imported_counts_and_provenance(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(h, "snapshots", lambda: iter([snapshot(120)]))
    monkeypatch.setattr(d.gh, "release_download_observations", lambda repo: [observe()])
    data = d.collect("org/repo")["ledger"]
    data["plugins"]["demo"]["historical"]["demo-1.0.0"]["source_commit"] = "invalid"
    with pytest.raises(ValueError, match="provenance"):
        d.validate(data, "org/repo")


def test_rejects_shallow_history(monkeypatch):
    monkeypatch.setattr(git, "run", lambda *args: subprocess.CompletedProcess(args, 0, "true\n"))
    with pytest.raises(ValueError, match="full releases-branch history"):
        list(h.snapshots())


def test_git_blob_batch_uses_byte_lengths(monkeypatch):
    blob = "a" * 40
    body = '{"name":"café"}'.encode()
    output = f"{blob} blob {len(body)}\n".encode() + body + b"\n"
    monkeypatch.setattr(git.subprocess, "run", lambda *args, **kwargs: subprocess.CompletedProcess(args, 0, output))
    assert git.read_blobs([blob]) == [body]


@pytest.mark.parametrize("output", [b"missing\n", b"", b"a blob 50\nshort\n"])
def test_rejects_invalid_blob_batches(monkeypatch, output):
    monkeypatch.setattr(git.subprocess, "run", lambda *args, **kwargs: subprocess.CompletedProcess(args, 0, output))
    with pytest.raises(ValueError):
        git.read_blobs(["a"])
