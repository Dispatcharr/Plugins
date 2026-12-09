"""Inspect external releases using the same directory choice as Dispatcharr."""

import argparse
import hashlib
import json
import shutil
import stat
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from .core.hashing import file_digests
from .core.jsonio import dumps_formatted


def inspect_archive(archive):
    """Return the manifest entry, parsed manifest and selected directory prefix."""
    files = {}
    manifests = []
    if len(archive.infolist()) > 2000 or sum(e.file_size for e in archive.infolist()) > 32 * 1024 * 1024:
        raise ValueError("Release ZIP exceeds file count or expanded size limit")
    for entry in archive.infolist():
        name = entry.filename
        parts = name.rstrip("/").split("/")
        mode = entry.external_attr >> 16
        if (not name or "\\" in name or any(p in ("", ".", "..") for p in parts)
                or stat.S_ISLNK(mode)):
            raise ValueError("Release ZIP contains an unsafe path")
        if entry.is_dir():
            continue
        if name in files:
            raise ValueError("Release ZIP contains duplicate paths or manifests")
        files[name] = entry
        if parts[-1] == "plugin.json" and len(parts) <= 2:
            manifests.append(entry)
    if len(manifests) != 1:
        raise ValueError("Release ZIP must contain exactly one candidate `plugin.json` at the root or one directory below it")
    # Files cannot also be parent directories after extraction.
    for name in files:
        if any(str(parent) in files for parent in PurePosixPath(name).parents if str(parent) != "."):
            raise ValueError("Release ZIP contains conflicting paths")
    manifest_entry = manifests[0]
    prefix = manifest_entry.filename[:-len("plugin.json")]
    candidates = []
    for name in files:
        path = PurePosixPath(name)
        if path.name in ("plugin.py", "__init__.py"):
            directory = str(path.parent)
            directory = "" if directory == "." else directory + "/"
            depth = 1 if not directory else len(path.parts) - 1
            candidates.append((0 if path.name == "plugin.py" else 1, depth, directory))
    if not candidates or min(candidates)[2] != prefix:
        raise ValueError("Release manifest must be in the plugin directory selected by Dispatcharr (plugin.py or __init__.py)")
    with archive.open(manifest_entry) as source:
        manifest = json.load(source)
    if not isinstance(manifest, dict):
        raise ValueError("Release `plugin.json` must be a JSON object")
    return manifest_entry, manifest, prefix


def stage_release(artifact, plugin_dir, *, provenance_out=None, source_url=""):
    """Replace catalog source with the selected release source for CodeQL."""
    if hasattr(artifact, "read"):
        position = artifact.tell()
        artifact.seek(0, 2)
        compressed_size = artifact.tell()
        artifact.seek(position)
    else:
        compressed_size = Path(artifact).stat().st_size
    if compressed_size > 32 * 1024 * 1024:
        raise ValueError("Release ZIP exceeds compressed size limit")
    plugin_dir = Path(plugin_dir)
    if plugin_dir.is_symlink() or (plugin_dir / "plugin.json").is_symlink():
        raise ValueError("Catalog plugin directory and manifest must not be symlinks")
    catalog = (plugin_dir / "plugin.json").read_bytes()
    with zipfile.ZipFile(artifact) as archive, tempfile.TemporaryDirectory() as tmp:
        manifest_entry, _, prefix = inspect_archive(archive)
        staged = Path(tmp) / "plugin"
        staged.mkdir()
        (staged / "plugin.json").write_bytes(catalog)
        (staged / ".dispatcharr-runtime-manifest.json").write_bytes(archive.read(manifest_entry))
        for entry in archive.infolist():
            if entry.is_dir() or not entry.filename.startswith(prefix):
                continue
            relative = entry.filename[len(prefix):]
            if relative == "plugin.json":
                continue
            if relative == ".dispatcharr-runtime-manifest.json" or relative.startswith(("plugin.json/", ".dispatcharr-runtime-manifest.json/")):
                raise ValueError("Release ZIP conflicts with reserved manifest paths")
            target = staged / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as source, target.open("wb") as dest:
                shutil.copyfileobj(source, dest)
        shutil.rmtree(plugin_dir)
        shutil.copytree(staged, plugin_dir)
    if provenance_out:
        if hasattr(artifact, "read"):
            position = artifact.tell()
            artifact.seek(0)
            archive_bytes = artifact.read(32 * 1024 * 1024 + 1)
            artifact.seek(position)
            archive_digest = hashlib.sha256(archive_bytes).hexdigest()
        else:
            archive_digest = file_digests(artifact, "sha256")[0]
        provenance = {
            "url": source_url, "sha256": archive_digest,
            "files": {p.relative_to(plugin_dir).as_posix(): file_digests(p, "sha256")[0]
                      for p in sorted(plugin_dir.rglob("*")) if p.is_file()},
        }
        destination = Path(provenance_out)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(dumps_formatted(provenance), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Stage an external release for CodeQL")
    parser.add_argument("artifact")
    parser.add_argument("plugin_dir")
    parser.add_argument("--provenance-out")
    parser.add_argument("--source-url", default="")
    args = parser.parse_args()
    stage_release(args.artifact, args.plugin_dir, provenance_out=args.provenance_out, source_url=args.source_url)


if __name__ == "__main__":
    main()
