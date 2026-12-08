"""Exercise the action's shell commands against isolated local Git repositories."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import textwrap

import pytest
from repo_files import read_repo_file

from pluginctl.core import actions, gh, git
from pluginctl.validate import detect, plugin as validate

GITHUB = Path(__file__).resolve().parents[2]
ACTION = read_repo_file(GITHUB / "actions/trusted-checkout/action.yml")
WORKFLOW = read_repo_file(GITHUB / "workflows/validate-plugin.yml")


def action_script(name):
    step = ACTION.split(f"    - name: {name}\n", 1)[1].split("\n    - name:", 1)[0]
    return textwrap.dedent(step.split("      run: |\n", 1)[1])


@pytest.fixture
def git_env():
    return {
        **os.environ,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_AUTHOR_NAME": "Fixture",
        "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
        "GIT_COMMITTER_NAME": "Fixture",
        "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
    }


def command(directory, env, *args, input=None):
    return subprocess.run(args, cwd=directory, env=env, input=input, text=True,
                          capture_output=True, check=True).stdout.strip()


def git_command(directory, env, *args, input=None):
    return command(directory, env, "git", *args, input=input)


def make_commit(repository, env, files, parent=None):
    """Create fixture history with plumbing, without modifying the working repo."""
    tree = {}
    for path, content in files.items():
        node = tree
        parts = path.split("/")
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = git_command(repository, env, "hash-object", "-w", "--stdin", input=content)

    def write_tree(node):
        entries = []
        for name, value in sorted(node.items()):
            if isinstance(value, dict):
                entries.append(f"040000 tree {write_tree(value)}\t{name}\n")
            else:
                entries.append(f"100644 blob {value}\t{name}\n")
        return git_command(repository, env, "mktree", input="".join(entries))

    args = ["commit-tree", write_tree(tree)]
    if parent:
        args += ["-p", parent]
    return git_command(repository, env, *args, input="Fixture history\n")


def metadata(**changes):
    return json.dumps({
        "name": "Demo", "version": "1.0.0", "description": "Original",
        "author": "alice", "license": "MIT", **changes,
    })


@pytest.fixture
def outputs(monkeypatch):
    captured = {}
    monkeypatch.setattr(actions, "set_output", lambda key, value: captured.update({key: value}))
    monkeypatch.setattr(actions, "set_outputs", lambda **values: captured.update(values))
    return captured


@pytest.fixture
def checkout(tmp_path, git_env):
    """Model checkout@v6, then run the action's actual pinned-base fetch script."""
    server = tmp_path / "server"
    base = server / "owner/base.git"
    fork = server / "contributor/fork.git"
    base.parent.mkdir(parents=True)
    fork.parent.mkdir(parents=True)
    git_command(base.parent, git_env, "init", "--bare", str(base))
    git_command(fork.parent, git_env, "init", "--bare", str(fork))
    for repo in (base, fork):
        git_command(repo, git_env, "config", "uploadpack.allowFilter", "true")
        git_command(repo, git_env, "config", "uploadpack.allowAnySHA1InWant", "true")

    package = ".github/pluginctl/src/pluginctl/__init__.py"
    files = {
        "plugins/demo/plugin.json": metadata(),
        "plugins/demo/plugin.py": 'raise RuntimeError("Plugin code must not execute")\n',
        "plugins/companion/plugin.json": metadata(name="Companion"),
        "plugins/companion/plugin.py": "",
        package: 'ORIGIN = "trusted"\n',
    }
    common = make_commit(base, git_env, files)
    pinned_files = {**files, "plugins/base-only/plugin.json": metadata(author="bob")}
    pinned_base = make_commit(base, git_env, pinned_files, common)
    # The target branch moves after the event. Comparisons must still use
    # pinned_base, not this newer manifest or its tooling.
    advanced = make_commit(base, git_env, {
        **pinned_files, "plugins/demo/plugin.json": metadata(version="9.0.0"),
        package: 'ORIGIN = "future-base"\n',
    }, pinned_base)
    git_command(base, git_env, "update-ref", "refs/heads/main", advanced)
    git_command(base, git_env, "symbolic-ref", "HEAD", "refs/heads/main")
    # Fetch only the shared ancestor into the fork, not target-only history.
    git_command(fork, git_env, "fetch", base.as_uri(), common)
    git_command(fork, git_env, "update-ref", "refs/heads/main", common)

    def create(scenario="version", plugin="", fetch_base=True):
        head_files = dict(files)
        if scenario in ("version", "hostile", "takeover"):
            head_files["plugins/demo/plugin.json"] = metadata(
                version="1.1.0", author="mallory" if scenario == "takeover" else "alice")
        elif scenario == "metadata":
            head_files["plugins/demo/plugin.json"] = metadata(description="Updated")
        elif scenario == "source":
            head_files["plugins/demo/plugin.py"] += "# Source-only edit\n"
        elif scenario == "new":
            head_files["plugins/new-plugin/plugin.json"] = metadata(name="New Plugin")
            head_files["plugins/new-plugin/plugin.py"] = ""
        elif scenario == "external":
            head_files["plugins/demo/plugin.json"] = metadata(
                version="1.1.0", manifest_version=2, source_type="external",
                source_url="https://github.com/example/demo/releases/download/{version}/plugin.zip",
                repo_url="https://github.com/example/demo")
            head_files.pop("plugins/demo/plugin.py")
        elif scenario == "deleted":
            head_files.pop("plugins/demo/plugin.json")
            head_files.pop("plugins/demo/plugin.py")
        elif scenario == "multi":
            head_files["plugins/demo/plugin.json"] = metadata(description="Updated")
            head_files["plugins/companion/plugin.json"] = metadata(
                name="Companion", description="Updated")
        else:
            raise AssertionError(f"Unknown fixture scenario: {scenario}")
        if scenario == "hostile":
            head_files[package] = 'raise RuntimeError("Untrusted tooling executed")\n'
            head_files["pluginctl.py"] = head_files[package]
        head = make_commit(fork, git_env, head_files, common)
        git_command(fork, git_env, "update-ref", "refs/heads/feature", head)
        workspace = tmp_path / "workspace"
        workspace.mkdir()
        source = workspace / "_source"
        trusted = workspace / "_trusted"
        source.mkdir()
        trusted.mkdir()

        # The workflow's trusted bootstrap has shallow history and only tooling.
        git_command(trusted, git_env, "init")
        git_command(trusted, git_env, "fetch", "--depth=1", base.as_uri(), pinned_base)
        git_command(trusted, git_env, "sparse-checkout", "set", "--no-cone", "/.github/")
        git_command(trusted, git_env, "checkout", "--detach", pinned_base)

        env = {**git_env, "SERVER_URL": server.as_uri(), "BASE_REPOSITORY": "owner/base",
               "BASE_REF": "main", "BASE_SHA": pinned_base, "HEAD_SHA": head, "PLUGIN": plugin}
        command(workspace, env, "bash", "-eo", "pipefail", "-c",
                action_script("Validate checkout inputs"))

        # Model the source checkout's full commit history and sparse data tree.
        git_command(source, git_env, "init")
        git_command(source, git_env, "remote", "add", "origin", fork.as_uri())
        git_command(source, git_env, "config", "remote.origin.promisor", "true")
        git_command(source, git_env, "config", "remote.origin.partialclonefilter", "blob:none")
        git_command(source, git_env, "fetch", "--filter=blob:none", "origin",
                    "+refs/heads/*:refs/remotes/origin/*")
        pattern = f"/plugins/{plugin}/" if plugin else "/plugins/"
        git_command(source, git_env, "sparse-checkout", "set", "--no-cone", pattern)
        git_command(source, git_env, "checkout", "--detach", head)
        if fetch_base:
            command(source, env, "bash", "-eo", "pipefail", "-c",
                    action_script("Fetch pinned base history for comparisons"))
        return source, trusted, env, common

    return create


@pytest.mark.parametrize("scenario,plugins,metadata_only,validation_result", [
    ("version", ["demo"], False, "pass"),
    ("metadata", ["demo"], True, "pass"),
    ("source", ["demo"], False, "fail"),
    ("new", ["new-plugin"], False, "pass"),
    ("external", ["demo"], False, "pass"),
    ("deleted", ["demo"], False, "fail"),
    ("multi", ["companion", "demo"], True, "pass"),
])
def test_detection_and_validation_with_diverged_fork_history(
        checkout, monkeypatch, outputs, scenario, plugins, metadata_only, validation_result):
    source, trusted, env, common = checkout(scenario)
    monkeypatch.chdir(source)
    assert git.rev_parse("origin/main") == env["BASE_SHA"]
    assert git.merge_base("origin/main", "HEAD") == common
    assert json.loads(git.show("origin/main:plugins/demo/plugin.json"))["version"] == "1.0.0"
    assert not (source / ".git/shallow").exists()
    assert (trusted / ".git/shallow").exists()
    assert not (source / ".github").exists()

    monkeypatch.setattr(gh, "has_write_access", lambda *args: False)
    monkeypatch.setattr(validate, "fetch_spdx", lambda: {
        "licenses": [{"licenseId": "MIT", "name": "MIT", "isOsiApproved": True}]})
    monkeypatch.setattr(validate, "fetch_release", lambda url: (
        "200", {"version": "1.1.0", "manifest_version": 2}, None))
    assert detect.run("alice", "main", repo="owner/base") == 0
    assert json.loads(outputs["matrix"]) == plugins
    assert outputs["metadata_only"] == str(metadata_only).lower()
    assert outputs["has_new_plugin"] == str(scenario == "new").lower()
    assert outputs["close_pr"] == outputs["outside_violation"] == "false"
    for plugin in plugins:
        outputs.clear()
        validate.run(plugin, "alice", "main", f"{plugin}.fragment.md", repo="owner/base")
        assert outputs["result"] == validation_result
        assert (source / f"{plugin}.fragment.md").exists()


def test_worker_materializes_only_its_plugin(checkout, monkeypatch):
    source, _, _, _ = checkout(plugin="demo")
    assert (source / "plugins/demo/plugin.json").exists()
    assert not (source / "plugins/companion").exists()
    monkeypatch.chdir(source)
    # Historical metadata remains readable even outside the sparse working tree.
    assert json.loads(git.show("origin/main:plugins/companion/plugin.json"))["name"] == "Companion"


def test_base_only_metadata_can_be_lazily_read_from_trusted_remote(checkout, monkeypatch):
    source, _, env, _ = checkout(plugin="demo")
    monkeypatch.chdir(source)
    assert not (source / "plugins/base-only").exists()
    assert json.loads(git.show("origin/main:plugins/base-only/plugin.json"))["author"] == "bob"
    assert git.rev_parse("origin/main") == env["BASE_SHA"]


def test_hostile_pr_tooling_cannot_replace_trusted_imports(checkout, git_env):
    source, trusted, _, _ = checkout("hostile")
    assert not (source / ".github").exists()
    assert not (source / "pluginctl.py").exists()
    env = {**git_env, "PYTHONPATH": str(trusted / ".github/pluginctl/src")}
    assert command(source, env, sys.executable, "-c", "import pluginctl; print(pluginctl.ORIGIN)") == "trusted"


def test_pr_cannot_self_grant_plugin_permission(checkout, monkeypatch, outputs):
    source, _, _, _ = checkout("takeover")
    monkeypatch.chdir(source)
    monkeypatch.setattr(gh, "has_write_access", lambda *args: False)
    monkeypatch.setattr(validate, "fetch_spdx", lambda: {
        "licenses": [{"licenseId": "MIT", "name": "MIT", "isOsiApproved": True}]})
    assert detect.run("mallory", "main", repo="owner/base") == 0
    assert outputs["close_pr"] == "true"
    assert validate.run("demo", "mallory", "main", "demo.fragment.md", repo="owner/base") == 1
    assert outputs["has_permission"] == "false"


@pytest.mark.parametrize("mismatch", ["base", "head"])
def test_failed_base_fetch_or_wrong_head_stops_comparison(checkout, mismatch):
    source, _, env, common = checkout(fetch_base=False)
    env["BASE_SHA" if mismatch == "base" else "HEAD_SHA"] = "0" * 40
    with pytest.raises(subprocess.CalledProcessError):
        command(source, env, "bash", "-eo", "pipefail", "-c",
                action_script("Fetch pinned base history for comparisons"))
    assert git_command(source, env, "rev-parse", "origin/main") == common


@pytest.mark.parametrize("override", [
    {"BASE_SHA": "main"}, {"HEAD_SHA": "feature"}, {"BASE_REF": "bad..ref"},
    {"PLUGIN": "../outside"}, {"PLUGIN": "bad\nplugins/other"},
])
def test_unsafe_checkout_inputs_fail_before_fetch(tmp_path, git_env, override):
    env = {**git_env, "BASE_SHA": "a" * 40, "HEAD_SHA": "b" * 40,
           "BASE_REF": "main", "PLUGIN": "", **override}
    with pytest.raises(subprocess.CalledProcessError):
        command(tmp_path, env, "bash", "-eo", "pipefail", "-c",
                action_script("Validate checkout inputs"))


def test_workflow_keeps_trust_boundaries_and_gate_dependencies():
    assert "\n  ensure-labels:" not in WORKFLOW
    for name, end in (("detect-changes", "label-pr"), ("validate-plugin", "report")):
        job = WORKFLOW.split(f"\n  {name}:\n", 1)[1].split(f"\n  {end}:\n", 1)[0]
        assert "ref: ${{ github.event.pull_request.base.sha }}" in job
        assert "path: _trusted" in job and "fetch-depth: 1" in job
        assert "PYTHONPATH: ${{ github.workspace }}/_trusted/.github/pluginctl/src" in job
        assert "uses: ./_trusted/.github/actions/trusted-checkout" in job
        assert "uses: ./_trusted/.github/actions/gh-app-token" in job
        assert "base-sha: ${{ github.event.pull_request.base.sha }}" in job
        assert "working-directory: _source" in job
    detection = WORKFLOW.split("\n  detect-changes:", 1)[1].split("\n  label-pr:", 1)[0]
    assert "if: github.event.pull_request.draft == false" in detection
    assert detection.index("pluginctl ensure-labels") < detection.index("pluginctl detect")
    assert detection.count("id: token") == 1
    assert "continue-on-error:" not in detection
    assert "path: _source/${{ matrix.plugin }}.fragment.md" in WORKFLOW
    assert "plugin: ${{ matrix.plugin }}" in WORKFLOW
    assert "name: Plugin PR Check" in WORKFLOW
    assert WORKFLOW.count("needs: [detect-changes, validate-plugin, validate-title]") == 2
    assert "steps.status.outputs.codeql_status" not in ACTION
    assert ACTION.count("uses: actions/checkout@") == 1
    assert "fetch-depth: 0" in ACTION
    assert "cp -r" not in ACTION and "rm -rf" not in ACTION
    assert re.search(r"git fetch .*trusted-base", ACTION)
