import json
from pathlib import Path
import shutil
import subprocess

import pytest
from repo_files import read_repo_file

from pluginctl import codeql_cache as cache

GITHUB = Path(__file__).resolve().parents[2]


@pytest.fixture
def build(tmp_path, monkeypatch):
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path / "runner"))
    monkeypatch.setenv("RUNNER_OS", "Linux")
    monkeypatch.setenv("RUNNER_ARCH", "X64")
    monkeypatch.setenv("ImageOS", "ubuntu24")
    (tmp_path / "runner").mkdir()
    trusted = tmp_path / "trusted"
    trusted.mkdir()
    (trusted / "qlpack.yml").write_text("name: example/queries\nversion: 1.0.0\n")
    (trusted / "codeql-pack.lock.yml").write_text("dependencies: {}\n")
    (trusted / "rule.ql").write_text("select 1\n")
    (trusted / "shared.qll").write_text("// shared library\n")
    exposed = tmp_path / "exposed"
    shutil.copytree(trusted, exposed)
    outputs, calls = {}, []
    monkeypatch.setattr(cache.actions, "set_output", lambda k, v: outputs.update({k: v}))

    def run(args, **kwargs):
        calls.append((args, kwargs))
        if args[1:3] == ["query", "compile"]:
            (cache.directory() / "native-plan").write_bytes(b"compiled trusted queries")
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(cache.subprocess, "run", run)
    key = cache.cache_key("2.27.6", cache.source_digest(trusted))
    return trusted, exposed, key, outputs, calls


def prepare(build, *, matched_key="", outcome="success"):
    trusted, exposed, key, _, _ = build
    cache.prepare("codeql", trusted, exposed, key, matched_key, outcome)


def test_identity_is_stable_across_source_locations(build):
    trusted, exposed, key, outputs, calls = build
    assert cache.identify("codeql", "2.27.6", trusted, exposed) == key
    assert outputs["path"] == str(cache.directory())
    assert calls == [(["codeql", "pack", "ci"], {"cwd": exposed, "check": True})]


@pytest.mark.parametrize("filename", ["rule.ql", "shared.qll", "qlpack.yml", "codeql-pack.lock.yml"])
def test_runtime_changes_invalidate_identity(build, filename):
    trusted, _, key, _, _ = build
    with (trusted / filename).open("a") as stream:
        stream.write("\n// changed\n")
    assert cache.cache_key("2.27.6", cache.source_digest(trusted)) != key


def test_cli_platform_and_compiler_flags_invalidate_identity(build, monkeypatch):
    trusted, _, key, _, _ = build
    digest = cache.source_digest(trusted)
    assert cache.cache_key("2.27.7", digest) != key
    monkeypatch.setenv("ImageOS", "ubuntu26")
    assert cache.cache_key("2.27.6", digest) != key
    monkeypatch.setenv("ImageOS", "ubuntu24")
    monkeypatch.setattr(cache, "FLAGS", (*cache.FLAGS, "--no-debug-info"))
    assert cache.cache_key("2.27.6", digest) != key
    monkeypatch.setattr(cache, "PREFIX", "pluginctl-codeql-compile-v2-")
    assert cache.cache_key("2.27.6", digest).startswith("pluginctl-codeql-compile-v2-")


def test_test_and_generated_files_do_not_invalidate_identity(build):
    trusted, _, key, _, _ = build
    for name in ("tests/case.ql", ".cache/generated.json", ".codeql/libraries/metadata.yml"):
        path = trusted / name
        path.parent.mkdir(parents=True)
        path.write_text("changed")
    (trusted / "README.md").write_text("Documentation change")
    (trusted.parent / "informational-rules.json").write_text("[]")
    (trusted.parent / "plugin.py").write_text("PR source")
    assert cache.cache_key("2.27.6", cache.source_digest(trusted)) == key


def test_changed_exposed_inputs_are_rejected(build):
    trusted, exposed, _, _, calls = build
    (exposed / "rule.ql").write_text("untrusted rule")
    with pytest.raises(ValueError, match="differ"):
        cache.identify("codeql", "2.27.6", trusted, exposed)
    assert calls == []


def test_dependency_lock_drift_is_rejected(build, monkeypatch):
    trusted, exposed, _, _, _ = build
    def install(*args, **kwargs):
        (exposed / "codeql-pack.lock.yml").write_text("changed dependencies")
    monkeypatch.setattr(cache.subprocess, "run", install)
    with pytest.raises(ValueError, match="lockfile"):
        cache.identify("codeql", "2.27.6", trusted, exposed)


@pytest.mark.parametrize("unsafe", ["missing-lock", "symlink", "precompiled"])
def test_unsafe_source_pack_is_rejected(build, unsafe):
    trusted = build[0]
    if unsafe == "missing-lock":
        (trusted / "codeql-pack.lock.yml").unlink()
    elif unsafe == "symlink":
        (trusted / "linked.ql").symlink_to(trusted / "rule.ql")
    else:
        (trusted / "rule.qlx").write_bytes(b"stale compiled plan")
    with pytest.raises(ValueError):
        cache.source_digest(trusted)


def test_exact_restore_skips_compilation_but_not_analysis(build):
    _, _, key, outputs, calls = build
    root = cache.reset()
    (root / "native-plan").write_bytes(b"trusted compiled plan")
    prepare(build, matched_key=key)
    assert calls == []
    assert outputs["exact-hit"] == outputs["publishable"] == "true"
    assert int(outputs["size-bytes"]) > 0
    options = json.loads(outputs["analysis-options"])
    assert options == {"database": {"run-queries": [
        f"--compilation-cache={root}", "--compilation-cache-size=256"]}}
    assert "--no-default-compilation-cache" not in outputs["analysis-options"]


@pytest.mark.parametrize("restore", ["miss", "prefix", "failure", "empty", "unsafe", "oversized"])
def test_unusable_restore_builds_locally(build, restore, monkeypatch):
    _, _, key, outputs, calls = build
    root = cache.reset()
    marker = root / "old-plan"
    if restore != "empty":
        marker.write_bytes(b"old native plan")
    matched = key
    outcome = "success"
    if restore == "miss":
        matched = ""
    elif restore == "prefix":
        matched = key + "-different"
    elif restore == "failure":
        outcome = "failure"
    elif restore == "unsafe":
        marker.unlink()
        marker.symlink_to(build[0] / "rule.ql")
    elif restore == "oversized":
        monkeypatch.setattr(cache, "MAX_BYTES", 25)
        marker.write_bytes(b"x" * 26)
    prepare(build, matched_key=matched, outcome=outcome)
    assert outputs["exact-hit"] == "false"
    assert outputs["publishable"] == "true"
    assert not marker.exists()
    assert len(calls) == 1
    args = calls[0][0]
    assert args[:3] == ["codeql", "query", "compile"]
    assert "--no-default-compilation-cache" in args
    assert f"--compilation-cache={root}" in args


def test_reset_does_not_follow_cache_root_symlink(build, tmp_path):
    outside = tmp_path / "unrelated"
    outside.mkdir()
    sentinel = outside / "keep"
    sentinel.write_text("Do not delete")
    cache.directory().symlink_to(outside, target_is_directory=True)
    prepare(build)
    assert sentinel.read_text() == "Do not delete"
    assert not cache.directory().is_symlink()


def test_compile_failure_is_fatal(build, monkeypatch):
    def fail(args, **kwargs):
        raise subprocess.CalledProcessError(1, args)
    monkeypatch.setattr(cache.subprocess, "run", fail)
    with pytest.raises(subprocess.CalledProcessError):
        prepare(build)
    assert "analysis-options" not in build[3]


def test_oversized_build_is_not_publishable(build, monkeypatch):
    monkeypatch.setattr(cache, "MAX_BYTES", 1)
    prepare(build)
    assert build[3]["publishable"] == "false"
    assert "--no-default-compilation-cache" not in build[3]["analysis-options"]


def test_workflows_keep_publication_trusted_and_small():
    publisher = read_repo_file(GITHUB / "workflows/warm-scan-caches.yml")
    consumer = read_repo_file(GITHUB / "workflows/_codeql-scan.yml")
    caller = read_repo_file(GITHUB / "workflows/validate-plugin.yml")
    composite = read_repo_file(GITHUB / "actions/codeql-compilation-cache/action.yml")
    assert "branches: [main]" in publisher
    assert "'!.github/codeql/queries/python/tests/**'" in publisher
    assert "schedule:" in publisher
    assert "workflow_dispatch:" in publisher
    assert "cron: '23 4 * * 1'" in publisher
    for forbidden in ("workflow_call", "pull_request", "workflow_run"):
        assert forbidden not in publisher
    assert "github.ref == 'refs/heads/main'" in publisher
    assert "cancel-in-progress: false" in publisher
    assert "setup-codeql@v4" in publisher and "codeql-action/init@" not in publisher
    assert "actions/cache/save@v5" in publisher and "publishable == 'true'" in publisher
    assert "actions: write" not in publisher
    assert "cache-mode: read" in consumer
    assert "cache-mode: read" in caller.split("\n  codeql-analyze:", 1)[1].split("\n  clamav-scan:", 1)[0]
    assert "actions/cache/save" not in consumer + composite
    assert "actions/cache/restore@v5" in composite and "restore-keys:" not in composite
    assert "cache-matched-key" in composite and "continue-on-error: true" in composite
    assert "codeql_cache prepare" in composite and "setup-codeql@" not in composite
    assert consumer.index("codeql-action/init@") < consumer.index("id: compilation")
    assert consumer.index("id: compilation") < consumer.index("codeql-action/analyze@")
    assert "contains(steps.detect-langs.outputs.languages, 'python')" in consumer
    assert "CODEQL_ACTION_EXTRA_OPTIONS: ${{ steps.compilation.outputs.analysis-options }}" in consumer
    assert "name: Plugin PR Check" in caller
