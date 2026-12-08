from pathlib import Path
import subprocess

import pytest

import repo_files


def test_prefers_working_copy(tmp_path, monkeypatch):
    path = tmp_path / "action.yml"
    path.write_text("local edits")

    def unexpected(*args, **kwargs):
        pytest.fail("Git should not be needed for a present fixture")

    monkeypatch.setattr(repo_files.subprocess, "run", unexpected)
    assert repo_files.read_repo_file(path) == "local edits"


def test_missing_fixture_reads_tested_head(tmp_path, monkeypatch):
    monkeypatch.setattr(repo_files, "ROOT", tmp_path)
    path = tmp_path / ".github/actions/example/action.yml"
    calls = []

    def show(args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, 0, stdout="tested revision")

    monkeypatch.setattr(repo_files.subprocess, "run", show)
    assert repo_files.read_repo_file(path) == "tested revision"
    assert calls == [(
        ["git", "show", "HEAD:.github/actions/example/action.yml"],
        {"cwd": tmp_path, "check": True, "capture_output": True, "text": True},
    )]


def test_fixture_missing_from_head_still_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(repo_files, "ROOT", tmp_path)

    def fail(args, **kwargs):
        raise subprocess.CalledProcessError(128, args)

    monkeypatch.setattr(repo_files.subprocess, "run", fail)
    with pytest.raises(subprocess.CalledProcessError):
        repo_files.read_repo_file(tmp_path / "missing.yml")


def test_permission_errors_do_not_fall_back(tmp_path, monkeypatch):
    def denied(*args, **kwargs):
        raise PermissionError("not readable")

    monkeypatch.setattr(Path, "read_text", denied)
    with pytest.raises(PermissionError):
        repo_files.read_repo_file(tmp_path / "action.yml")
