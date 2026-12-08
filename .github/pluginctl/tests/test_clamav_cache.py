import os
from pathlib import Path
import subprocess
import textwrap

import pytest
from repo_files import read_repo_file


GITHUB = Path(__file__).resolve().parents[2]
ACTION = GITHUB / "actions/clamav-cache/action.yml"
WARMER = GITHUB / "workflows/warm-scan-caches.yml"


def script(path, name):
    step = read_repo_file(path).split(f"- name: {name}\n", 1)[1]
    lines = step.split("run: |\n", 1)[1].splitlines()
    indent = len(lines[0]) - len(lines[0].lstrip())
    body = []
    for line in lines:
        if line.strip() and len(line) - len(line.lstrip()) < indent:
            break
        body.append(line)
    return textwrap.dedent("\n".join(body))


def run_script(tmp_path, source, **environment):
    output = tmp_path / "output"
    output.write_text("")
    env = dict(os.environ, GITHUB_OUTPUT=str(output), **environment)
    result = subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", source],
        env=env, text=True, capture_output=True,
    )
    return result, dict(line.split("=", 1) for line in output.read_text().splitlines())


def test_consumers_cannot_publish():
    action = read_repo_file(ACTION)
    scan = read_repo_file(GITHUB / "workflows/_clamav-scan.yml")
    caller = read_repo_file(GITHUB / "workflows/validate-plugin.yml").split("\n  clamav-scan:", 1)[1]
    assert action.count("uses: actions/cache/restore@v5") == 2
    assert action.count("continue-on-error: true") == 2
    assert "actions/cache@" not in action + scan
    assert "actions/cache/save" not in action + scan
    assert "cache-mode: read" in scan and "cache-mode: read" in caller
    assert "uses: ./_trusted/.github/actions/clamav-cache" in scan
    assert ".github/actions/clamav-cache" in scan.split("sparse-checkout: |", 1)[1]
    assert 'clamscan --database="$CLAMAV_DATABASE"' in scan
    assert "steps.prepare.outputs.definitions-path" in scan
    assert "clamav-report" in scan and 'run: exit 1' in scan


@pytest.mark.parametrize("exit_code", [0, 1])
def test_freshclam_always_runs_and_failures_stop_preparation(tmp_path, exit_code):
    source = script(ACTION, "Check and update virus definitions")
    # Record privileged operations without accessing system paths.
    source = f"""
    sudo() {{
      printf '%s\\n' "$*" >> "$DEFINITIONS/commands"
      if [[ "$1" == freshclam ]]; then
        return {exit_code}
      fi
      return 0
    }}
    """ + source
    result, _ = run_script(
        tmp_path, source, DEFINITIONS=str(tmp_path), RUNNER_TEMP=str(tmp_path),
    )
    commands = (tmp_path / "commands").read_text().splitlines()
    assert f"rsync -a --delete {tmp_path}/ /var/lib/clamav/" in commands
    assert "chown -R clamav:clamav /var/lib/clamav" in commands
    assert "freshclam" in commands
    assert commands.index("chown -R clamav:clamav /var/lib/clamav") < commands.index("freshclam")
    copy_back = f"rsync -a --delete /var/lib/clamav/ {tmp_path}/"
    assert (copy_back in commands) == (exit_code == 0)
    if exit_code == 0:
        assert commands.index("freshclam") < commands.index(copy_back)
    assert "--datadir" not in source and "--log=" not in source
    assert result.returncode == exit_code
    assert "cache-hit" not in source


@pytest.mark.parametrize("payload", ["empty", "valid", "oversized"])
def test_payload_bounds(tmp_path, payload):
    packages, definitions = tmp_path / "apt", tmp_path / "db"
    packages.mkdir()
    definitions.mkdir()
    if payload != "empty":
        (packages / "clamav.deb").write_bytes(b"package")
        (definitions / "daily.cld").write_bytes(b"definitions")
    source = script(ACTION, "Bound cache payloads")
    if payload == "oversized":
        source = "du() { printf '9999999999\\t%s\\n' \"$2\"; }\n" + source
    result, outputs = run_script(
        tmp_path, source, PACKAGE_CACHE=str(packages), DEFINITIONS=str(definitions),
    )
    assert result.returncode == 0, result.stderr
    expected = str(payload == "valid").lower()
    assert outputs["packages-publishable"] == expected
    assert outputs["definitions-publishable"] == expected


@pytest.mark.parametrize(("event", "schedule", "changed", "expected"), [
    ("workflow_dispatch", "", "", ("true", "true")),
    ("schedule", "23 4 * * 1", "", ("true", "true")),
    ("schedule", "23 4 * * 0,2-6", "", ("false", "true")),
    ("push", "", ".github/codeql/queries/python/rule.ql", ("true", "false")),
    ("push", "", ".github/codeql/queries/python/tests/test.ql", ("false", "false")),
    ("push", "", ".github/actions/clamav-cache/action.yml", ("false", "true")),
    ("push", "", ".github/codeql/queries/python/qlpack.yml\n.github/actions/clamav-cache/action.yml",
     ("true", "true")),
])
def test_warmer_selects_only_requested_caches(tmp_path, event, schedule, changed, expected):
    source = """
    git() {
      if [[ "$1" == diff ]]; then printf '%s\\n' "$CHANGED"; fi
    }
    """ + script(WARMER, "Select scheduled or changed cache inputs")
    result, outputs = run_script(
        tmp_path, source, EVENT_NAME=event, SCHEDULE=schedule, CHANGED=changed,
        BEFORE="a" * 40, GITHUB_SHA="b" * 40,
    )
    assert result.returncode == 0, result.stderr
    assert (outputs["codeql"], outputs["clamav"]) == expected


def test_only_main_warmer_saves():
    warmer = read_repo_file(WARMER)
    assert "if: github.ref == 'refs/heads/main'" in warmer
    assert "branches: [main]" in warmer
    assert "workflow_dispatch:" in warmer
    assert "needs: select" in warmer
    assert warmer.count("cache-mode: write") == 2
    assert warmer.count("actions/cache/save@v5") == 3
    for payload in ("packages", "definitions"):
        assert f"{payload}-hit != 'true'" in warmer
        assert f"{payload}-publishable == 'true'" in warmer
