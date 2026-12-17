"""Restore or locally build a small native CodeQL compilation cache."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from .core import actions

PREFIX = "pluginctl-codeql-compile-v1-"
MAX_BYTES = 256 * 1024 * 1024
FLAGS = ("--threads=0", "--compilation-cache-size=256", "--no-default-compilation-cache")
IGNORED = {"tests", ".cache", ".codeql", "__pycache__"}


def directory() -> Path:
    return Path(os.environ["RUNNER_TEMP"]).resolve() / "pluginctl-codeql-compile"


def reset() -> Path:
    """Discard only our dedicated runner-temporary directory, never its target."""
    path = directory()
    if path.is_symlink() or (path.exists() and not path.is_dir()):
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)
    path.mkdir()
    return path


def source_digest(pack: Path) -> str:
    if pack.is_symlink() or not pack.is_dir():
        raise ValueError("Expected a trusted query pack directory")
    for required in ("qlpack.yml", "codeql-pack.lock.yml"):
        if not (pack / required).is_file():
            raise ValueError(f"Query pack is missing {required}")
    digest = hashlib.sha256()
    queries = 0
    for path in sorted(pack.rglob("*")):
        relative = path.relative_to(pack)
        if set(relative.parts) & IGNORED:
            continue
        if path.is_symlink():
            raise ValueError("Runtime query inputs must not be symlinks")
        if path.is_dir():
            continue
        if path.suffix == ".qlx":
            raise ValueError("Source-adjacent precompiled queries are not allowed")
        if path.suffix not in {".ql", ".qll", ".qls", ".yml", ".yaml", ".json"}:
            continue
        content = path.read_bytes()
        digest.update(relative.as_posix().encode() + b"\0")
        digest.update(len(content).to_bytes(8, "big") + content)
        queries += path.suffix == ".ql"
    if not queries:
        raise ValueError("Trusted query pack contains no queries")
    return digest.hexdigest()


def cache_key(version: str, digest: str) -> str:
    platform = [os.environ["RUNNER_OS"], os.environ["RUNNER_ARCH"],
                os.environ.get("ImageOS", os.environ["RUNNER_OS"]), version]
    if not all(re.fullmatch(r"[A-Za-z0-9_.-]+", value) for value in platform):
        raise ValueError("Invalid CodeQL version or runner identity")
    identity = json.dumps([digest, FLAGS], separators=(",", ":")).encode()
    return PREFIX + "-".join(platform) + "-" + hashlib.sha256(identity).hexdigest()


def identify(codeql: str, version: str, trusted: Path, pack: Path) -> str:
    expected = source_digest(trusted)
    if source_digest(pack) != expected:
        raise ValueError("Exposed queries differ from trusted sources")
    subprocess.run([codeql, "pack", "ci"], cwd=pack, check=True)
    if source_digest(pack) != expected:
        raise ValueError("Installing dependencies changed the trusted query inputs or lockfile")
    key = cache_key(version, expected)
    actions.set_output("key", key)
    actions.set_output("path", str(directory()))
    return key


def payload_size() -> int:
    root = directory()
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Unsafe or absent compilation cache directory")
    size = 0
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError("Compilation cache contains a symlink")
        if path.is_dir():
            continue
        if not path.is_file() or path.suffix in {".bqrs", ".sarif", ".ql", ".qll"}:
            raise ValueError("Unexpected source, scan results, or special file in compilation cache")
        size += path.stat().st_size
        if size > MAX_BYTES:
            raise ValueError("Compilation cache exceeds 256 MiB")
    if not size:
        raise ValueError("Compilation cache is empty")
    return size


def prepare(codeql: str, trusted: Path, pack: Path, key: str,
            matched_key: str, restore_outcome: str) -> None:
    if source_digest(pack) != source_digest(trusted):
        raise ValueError("Exposed queries differ from trusted sources")
    hit = restore_outcome == "success" and matched_key == key
    try:
        payload_size()
    except (OSError, ValueError):
        hit = False
    if hit:
        actions.log("Restored exact trusted compilation cache.")
    else:
        actions.log("No valid exact cache hit; building trusted queries locally.")
        root = reset()
        subprocess.run([
            codeql, "query", "compile", *FLAGS, f"--compilation-cache={root}", str(pack.resolve()),
        ], check=True)
    try:
        size = payload_size()
        publishable = True
        actions.log(f"Native compilation cache size: {size} bytes.")
    except (OSError, ValueError) as exc:
        size, publishable = 0, False
        actions.warning(f"Compiled queries will not be cached: {exc}")
    # Default bundled query caches remain enabled during database analysis.
    options = {"database": {"run-queries": [
        f"--compilation-cache={directory()}", "--compilation-cache-size=256",
    ]}}
    actions.set_output("exact-hit", str(hit).lower())
    actions.set_output("publishable", str(publishable).lower())
    actions.set_output("size-bytes", str(size))
    actions.set_output("analysis-options", json.dumps(options))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    identify_parser = commands.add_parser("identify")
    prepare_parser = commands.add_parser("prepare")
    for child in (identify_parser, prepare_parser):
        child.add_argument("--codeql", required=True)
        child.add_argument("--trusted-pack", required=True, type=Path)
        child.add_argument("--pack", default=".github/codeql/queries/python", type=Path)
    identify_parser.add_argument("--version", required=True)
    prepare_parser.add_argument("--key", required=True)
    prepare_parser.add_argument("--matched-key", default="")
    prepare_parser.add_argument("--restore-outcome", required=True)
    args = parser.parse_args()
    if args.command == "identify":
        identify(args.codeql, args.version, args.trusted_pack, args.pack)
    else:
        prepare(args.codeql, args.trusted_pack, args.pack, args.key, args.matched_key, args.restore_outcome)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
