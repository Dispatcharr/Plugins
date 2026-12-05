import json

import pytest

from pluginctl.core import jsonio
from pluginctl.core import gh
from pluginctl import capabilities, feature_flags
from pluginctl.publish import manifest as m


@pytest.fixture(autouse=True)
def mock_download_observations(monkeypatch):
    from pluginctl.publish import download_history
    monkeypatch.setattr(download_history, "snapshots", lambda: iter(()))
    monkeypatch.setattr(gh, "release_download_observations", lambda repo: [])


META = {
    "version": "1.2.0",
    "commit_sha": "abcdef0",
    "commit_sha_short": "abcdef0",
    "build_timestamp": "2024-01-01T00:00:00Z",
    "last_updated": "2024-01-01T00:00:00Z",
    "checksum_md5": "deadbeef",
    "checksum_sha256": "cafef00d",
    "source_url": "https://s/1.2.0/x.zip",
    "size_kb": 10,
}

PLUGIN_RAW = {
    "name": "Demo",
    "version": "1.2.0",
    "description": "a plugin",
    "author": "alice",
    "maintainers": ["bob"],
    "license": "MIT",
    "source_type": "external",
    "source_url": "https://s/{version}/x.zip",
    "repo_url": "https://r",
}


def test_version_entry_key_order_and_null_drop():
    entry = m.build_version_entry(META, "demo-1.2.0/demo-1.2.0.zip", 10, "1.2.0")
    # min/max absent in META -> dropped; key order matches the jq object literal
    assert list(entry.keys()) == [
        "version", "commit_sha", "commit_sha_short", "build_timestamp",
        "last_updated", "checksum_md5", "checksum_sha256", "source_url", "url", "size",
    ]


def test_version_entry_empty_metadata():
    entry = m.build_version_entry({}, "u", 5, "1.2.0")
    assert entry == {"version": "1.2.0", "url": "u", "size": 5}


def test_release_download_counts_sums_assets_across_pages(monkeypatch):
    class Result:
        returncode = 0
        stdout = json.dumps([
            [{"tag_name": "demo-1.2.0", "assets": [
                {"download_count": 5}, {"download_count": "3"}, {"download_count": -1},
            ]}],
            [{"tag_name": "demo-1.1.0", "assets": []}],
        ])

    monkeypatch.setattr(gh, "_run", lambda args: Result())

    assert gh.release_download_counts("org/repo") == {
        "demo-1.2.0": 8,
        "demo-1.1.0": 0,
    }


def test_release_download_counts_ignores_api_and_json_failures(monkeypatch):
    class Failed:
        returncode = 1
        stdout = ""

    monkeypatch.setattr(gh, "_run", lambda args: Failed())
    assert gh.release_download_counts("org/repo") == {}

    class Invalid:
        returncode = 0
        stdout = "not json"

    monkeypatch.setattr(gh, "_run", lambda args: Invalid())
    assert gh.release_download_counts("org/repo") == {}


def test_override_current_min_max():
    zips = [{"version": "1.2.0", "url": "u", "size": 5}]
    out = m.override_current_min_max(zips, "1.2.0", "v0.9.0", "")
    assert out[0]["min_dispatcharr_version"] == "v0.9.0"
    assert "max_dispatcharr_version" not in out[0]  # "" -> None -> dropped


def test_effective_minimum_uses_the_higher_catalog_or_manifest_floor(tmp_path):
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)

    assert m.effective_min_dispatcharr_version(str(plugin_dir), {
        "manifest_version": 1,
    }) == "v0.34.0"
    assert m.effective_min_dispatcharr_version(str(plugin_dir), {
        "manifest_version": 2,
        "min_dispatcharr_version": "0.35.0",
    }) == "0.35.0"
    assert m.effective_min_dispatcharr_version(str(plugin_dir), {
        "manifest_version": 0,
        "min_dispatcharr_version": "v0.20.0",
    }) == "v0.20.0"


def test_effective_minimum_uses_an_external_runtime_manifest_sidecar(tmp_path):
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / ".dispatcharr-runtime-manifest.json").write_text(
        json.dumps({"manifest_version": 2}), encoding="utf-8"
    )

    assert m.effective_min_dispatcharr_version(str(plugin_dir), {
        "source_type": "external",
        "min_dispatcharr_version": "v0.20.0",
    }) == "v0.34.0"


@pytest.mark.parametrize("schema", [0, 1, 2])
@pytest.mark.parametrize("declared,expected", [
    ("", "v0.35.0"), ("0.35.0", "0.35.0"), ("v0.36.0", "v0.36.0"),
])
def test_frontend_capability_minimum(tmp_path, monkeypatch, schema, declared, expected):
    monkeypatch.setitem(capabilities.CAPABILITY_MIN_APP_VERSIONS, "plugin_frontend", "v0.35.0")
    assert m.effective_min_dispatcharr_version(str(tmp_path), {
        "manifest_version": schema,
        "capabilities": [None, "plugin_frontend"],
        "min_dispatcharr_version": declared,
    }) == expected


def test_frontend_capability_floor_is_not_enabled(tmp_path):
    assert m.effective_min_dispatcharr_version(str(tmp_path), {
        "manifest_version": 2, "capabilities": ["plugin_frontend"],
    }) == "v0.34.0"


@pytest.mark.parametrize("declared", [None, "plugin_frontend", [None, "other"]])
def test_frontend_minimum_ignores_invalid_or_absent_declarations(tmp_path, declared):
    assert m.effective_min_dispatcharr_version(str(tmp_path), {
        "manifest_version": 2, "capabilities": declared,
    }) == "v0.34.0"


def test_frontend_minimum_uses_external_release_not_catalog(tmp_path, monkeypatch):
    monkeypatch.setitem(capabilities.CAPABILITY_MIN_APP_VERSIONS, "plugin_frontend", "v0.35.0")
    sidecar = tmp_path / ".dispatcharr-runtime-manifest.json"
    catalog = {"source_type": "external", "manifest_version": 2,
               "capabilities": ["plugin_frontend"]}
    sidecar.write_text(json.dumps({"manifest_version": 2}), encoding="utf-8")
    assert m.effective_min_dispatcharr_version(str(tmp_path), catalog) == "v0.34.0"
    sidecar.write_text(json.dumps({"manifest_version": 2, "capabilities": ["plugin_frontend"]}), encoding="utf-8")
    assert m.effective_min_dispatcharr_version(str(tmp_path), catalog) == "v0.35.0"
    sidecar.write_text(json.dumps({"manifest_version": "2", "capabilities": ["plugin_frontend"]}), encoding="utf-8")
    assert m.effective_min_dispatcharr_version(str(tmp_path), catalog) == ""


def test_frontend_minimum_uses_implicit_legacy_local_manifest(tmp_path, monkeypatch):
    monkeypatch.setitem(capabilities.CAPABILITY_MIN_APP_VERSIONS, "plugin_frontend", "v0.35.0")
    assert m.effective_min_dispatcharr_version(str(tmp_path), {
        "capabilities": ["plugin_frontend"],
    }) == "v0.35.0"


def test_external_legacy_sidecar_does_not_inherit_catalog_schema(tmp_path):
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / ".dispatcharr-runtime-manifest.json").write_text("{}", encoding="utf-8")
    assert m.effective_min_dispatcharr_version(str(plugin_dir), {
        "source_type": "external", "manifest_version": 2,
    }) == ""


def test_plugin_entry_key_order():
    zips = [m.build_version_entry(META, "demo-1.2.0/demo-1.2.0.zip", 10, "1.2.0")]
    entry = m.build_plugin_entry(
        PLUGIN_RAW, "demo", "demo-1.2.0/demo-1.2.0.zip",
        "https://github.com/org/repo", "org/repo", zips, META, 10)
    assert list(entry.keys()) == [
        "slug", "name", "description", "author", "maintainers", "license",
        "source_type", "source_url", "repo_url", "registry_url", "registry_name",
        "last_updated", "latest", "versions",
    ]
    # discord_thread + deprecated absent -> dropped
    assert "discord_thread" not in entry
    assert "deprecated" not in entry
    # latest sub-object key order
    assert list(entry["latest"].keys()) == [
        "version", "commit_sha", "commit_sha_short", "build_timestamp",
        "last_updated", "checksum_md5", "checksum_sha256", "source_url",
        "latest_url", "url", "size",
    ]


def test_ai_assisted_is_emitted_only_for_positive_disclosure():
    zips = [m.build_version_entry(META, "u", 10, "1.2.0")]
    plugin = m.build_plugin_entry(PLUGIN_RAW, "demo", "u", "registry", "registry", zips, META, 10, True)
    root = m.build_root_entry(PLUGIN_RAW, "demo", META, 10, "", "", "u", "manifest", True)

    assert plugin["ai_assisted"] is True
    assert root["ai_assisted"] is True
    assert list(plugin).index("ai_assisted") == list(plugin).index("license") + 1
    assert list(root).index("ai_assisted") == list(root).index("license") + 1


def test_root_entry_key_order():
    entry = m.build_root_entry(
        PLUGIN_RAW, "demo", META, 10, "v0.9.0", "",
        "demo-1.2.0/demo-1.2.0.zip", "https://raw/metadata/demo/manifest.json")
    assert list(entry.keys()) == [
        "slug", "name", "description", "manifest_url", "author", "license",
        "last_updated", "latest_version", "latest_md5", "latest_sha256",
        "latest_url", "latest_size", "min_dispatcharr_version",
    ]  # max_dispatcharr_version "" -> dropped


def test_manifest_emits_changelog_numbers_when_available():
    metadata = {**META, "changelog": "42"}
    version = m.build_version_entry(metadata, "u", 10, "1.2.0")
    plugin = m.build_plugin_entry(
        PLUGIN_RAW, "demo", "u", "registry", "registry", [version], metadata, 10)
    root = m.build_root_entry(PLUGIN_RAW, "demo", metadata, 10, "", "", "u", "manifest")

    assert version["changelog"] == "42"
    assert plugin["latest"]["changelog"] == "42"
    assert root["latest_changelog"] == "42"


def test_generate_keeps_prerelease_out_of_stable_latest(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "plugin.json").write_text(json.dumps({
        "name": "Demo", "version": "1.0.0-beta.1",
        "description": "d",
    }), encoding="utf-8")
    build_meta = tmp_path / "build-meta" / "demo"
    build_meta.mkdir(parents=True)
    (build_meta / "demo-1.0.0.json").write_text(json.dumps({**META, "version": "1.0.0"}), encoding="utf-8")
    (build_meta / "demo-1.0.0-beta.1.json").write_text(json.dumps({
        **META, "version": "1.0.0-beta.1", "prerelease": True,
    }), encoding="utf-8")
    monkeypatch.setattr(gh, "release_list", lambda repo: [
        {"tag": "demo-1.0.0", "prerelease": False},
        {"tag": "demo-1.0.0-beta.1", "prerelease": True},
    ])

    assert m.generate("main", "releases", "org/repo", str(tmp_path / "build-meta")) == 0
    plugin = json.loads((tmp_path / "metadata/demo/manifest.json").read_text(encoding="utf-8"))["manifest"]
    root = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))["manifest"]

    assert plugin["latest"]["version"] == "1.0.0"
    assert [entry["version"] for entry in plugin["versions"]] == ["1.0.0", "1.0.0-beta.1"]
    assert plugin["versions"][1]["prerelease"] is True
    assert root["plugins"][0]["latest_version"] == "1.0.0"


def test_manifest_download_counts_are_emitted_at_release_and_plugin_levels():
    zips = [
        m.build_version_entry(META, "demo-1.2.0/demo-1.2.0.zip", 10, "1.2.0", 8),
        m.build_version_entry({"version": "1.1.0"}, "demo-1.1.0/demo-1.1.0.zip", 9, "1.1.0", 3),
    ]
    plugin = m.build_plugin_entry(
        PLUGIN_RAW, "demo", "demo-1.2.0/demo-1.2.0.zip", "registry", "registry",
        zips, META, 10, download_count=11, latest_download_count=8)
    root = m.build_root_entry(
        PLUGIN_RAW, "demo", META, 10, "", "", "u", "manifest", download_count=11)

    assert [entry["download_count"] for entry in plugin["versions"]] == [8, 3]
    assert plugin["latest"]["download_count"] == 8
    assert plugin["download_count"] == 11
    assert root["download_count"] == 11
    assert list(plugin).index("download_count") == list(plugin).index("last_updated") + 1
    assert list(root).index("download_count") == list(root).index("last_updated") + 1


def test_trim_description():
    assert m.trim_description("x" * 200) == "x" * 200
    long = m.trim_description("x" * 250)
    assert len(long) == 200 and long.endswith("...")


def test_root_manifest_compact_matches_jq(tmp_path):
    import shutil
    import subprocess
    entry = m.build_root_entry(PLUGIN_RAW, "demo", META, 10, "", "",
                               "u", "https://raw/m.json")
    root = m.build_root_manifest("https://github.com/org/repo", "org/repo",
                                 "https://dl", [entry])
    compact = jsonio.dumps(root)
    if shutil.which("jq"):
        jq_out = subprocess.run(["jq", "-c", "."], input=compact,
                                capture_output=True, text=True, check=True).stdout.strip()
        assert compact == jq_out  # stable round-trip through real jq
    assert json.loads(compact)["plugins"][0]["slug"] == "demo"


def test_root_manifest_split_base_urls_key_order():
    entry = m.build_root_entry(PLUGIN_RAW, "demo", META, 10, "", "",
                               "u", "metadata/demo/manifest.json")
    root = m.build_root_manifest(
        "https://github.com/org/repo", "org/repo",
        "https://github.com/org/repo/releases/download", [entry],
        "https://org.github.io/repo")
    assert list(root) == [
        "registry_url", "registry_name", "download_base_url",
        "metadata_base_url", "messages", "plugins",
    ]
    assert "root_url" not in root
    assert root["plugins"][0]["manifest_url"] == "metadata/demo/manifest.json"


def test_root_manifest_includes_registry_messages_only_at_root():
    root = m.build_root_manifest(
        "https://github.com/org/repo", "org/repo", "https://dl", [],
        registry_messages=[{
            "id": "123e4567-e89b-42d3-a456-426614174000",
            "severity": "info", "body": "Hello",
        }],
    )

    assert root["messages"] == [{
        "id": "123e4567-e89b-42d3-a456-426614174000",
        "severity": "info", "body": "Hello",
    }]


def test_write_manifest_uses_formatted_json_and_ignores_existing_whitespace(tmp_path):
    dest = tmp_path / "manifest.json"
    payload = {"registry_name": "demo", "plugins": []}

    assert m.write_manifest_if_changed(str(dest), payload, "2026-01-01T00:00:00Z")
    rendered = dest.read_text(encoding="utf-8")
    assert rendered.startswith("{\n  \"generated_at\":")
    assert rendered.endswith("\n")
    assert json.loads(rendered)["manifest"] == payload

    dest.write_text(json.dumps({"manifest": payload}), encoding="utf-8")
    assert not m.write_manifest_if_changed(str(dest), payload, "2026-01-02T00:00:00Z")
    assert dest.read_text(encoding="utf-8") == json.dumps({"manifest": payload})


def test_sign_manifest_uses_dispatcharr_verification_payload(tmp_path, monkeypatch):
    path = tmp_path / "manifest.json"
    manifest = {"registry_name": "démo", "plugins": []}
    path.write_text(json.dumps({"manifest": manifest}), encoding="utf-8")
    captured = {}

    class Result:
        returncode = 0
        stdout = "signature\n"

    def run(args, **kwargs):
        captured["args"] = args
        captured["input"] = kwargs["input"]
        return Result()

    monkeypatch.setattr(m.subprocess, "run", run)

    assert m.sign_manifest(str(path), "0123456789ABCDEF", None)
    assert captured["input"] == json.dumps(manifest, separators=(",", ":"), ensure_ascii=True) + "\n"
    assert json.loads(path.read_text(encoding="utf-8"))["signature"] == "signature"


def test_sig_is_current_rejects_signature_for_an_old_payload_format(tmp_path, monkeypatch):
    path = tmp_path / "manifest.json"
    manifest = {"registry_name": "démo", "plugins": []}
    path.write_text(json.dumps({"manifest": manifest, "signature": "signature"}), encoding="utf-8")
    captured = {}

    class Result:
        def __init__(self, returncode=0, stdout=""):
            self.returncode = returncode
            self.stdout = stdout

    def run(args, **kwargs):
        if "--list-packets" in args:
            return Result(stdout="issuer key ID 0123456789ABCDEF")
        captured["input"] = kwargs["input"]
        return Result(returncode=1)

    monkeypatch.setattr(m.subprocess, "run", run)

    assert not m.sig_is_current(str(path), "0123456789ABCDEF")
    assert captured["input"] == json.dumps(manifest, separators=(",", ":"), ensure_ascii=True) + "\n"


def test_pages_url_returns_empty_string_when_pages_is_unavailable(monkeypatch):
    monkeypatch.setattr(gh, "api", lambda *args, **kwargs: None)
    assert gh.pages_url("org/repo") == ""


def test_sync_icon_prefers_png(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "logo.png").write_bytes(b"png")
    (plugin_dir / "logo.svg").write_bytes(b"svg")
    (tmp_path / "metadata" / "demo").mkdir(parents=True)

    m._sync_icon(str(plugin_dir), "demo")

    assert (tmp_path / "metadata" / "demo" / "logo.png").read_bytes() == b"png"
    assert not (tmp_path / "metadata" / "demo" / "logo.svg").exists()


def test_generate_uses_legacy_manifest_by_default(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "plugin.json").write_text(
        json.dumps({"name": "Demo", "version": "1.0.0", "description": "d"}),
        encoding="utf-8")
    monkeypatch.setattr(feature_flags, "SPLIT_MANIFEST_BASE_URLS", False)
    monkeypatch.setattr(gh, "release_list_tags", lambda repo: [])
    monkeypatch.setattr(gh, "pages_url", lambda repo: (_ for _ in ()).throw(AssertionError()))

    assert m.generate("main", "releases", "org/repo", "") == 0

    root = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))["manifest"]
    assert root["root_url"] == "https://github.com/org/repo/releases/download"
    assert root["messages"] == []
    assert root["plugins"][0]["manifest_url"].startswith("https://raw.githubusercontent.com/")


@pytest.mark.parametrize("source,frontend,expected", [
    ("local", False, "v0.34.0"), ("local", True, "v0.35.0"),
    ("external", True, "v0.35.0"),
])
def test_generate_writes_the_effective_minimum_to_all_manifest_entries(tmp_path, monkeypatch, source, frontend, expected):
    monkeypatch.setitem(capabilities.CAPABILITY_MIN_APP_VERSIONS, "plugin_frontend", "v0.35.0")
    monkeypatch.chdir(tmp_path)
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    runtime = {"manifest_version": 2, "capabilities": ["plugin_frontend"] if frontend else []}
    (plugin_dir / "plugin.json").write_text(json.dumps({
        "name": "Demo", "version": "1.0.0", "description": "d",
        **runtime, "source_type": source, "min_dispatcharr_version": "v0.20.0",
    }), encoding="utf-8")
    if source == "external":
        (plugin_dir / ".dispatcharr-runtime-manifest.json").write_text(json.dumps(runtime), encoding="utf-8")
    build_meta = tmp_path / "build-meta" / "demo"
    build_meta.mkdir(parents=True)
    (build_meta / "demo-1.0.0.json").write_text(json.dumps({
        **META, "version": "1.0.0",
    }), encoding="utf-8")
    monkeypatch.setattr(gh, "release_list", lambda repo: [
        {"tag": "demo-1.0.0", "prerelease": False},
    ])

    assert m.generate("main", "releases", "org/repo", str(tmp_path / "build-meta")) == 0

    plugin_manifest = json.loads(
        (tmp_path / "metadata" / "demo" / "manifest.json").read_text(encoding="utf-8")
    )["manifest"]
    root_manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))["manifest"]
    assert plugin_manifest["latest"]["min_dispatcharr_version"] == expected
    assert plugin_manifest["versions"][0]["min_dispatcharr_version"] == expected
    assert root_manifest["plugins"][0]["min_dispatcharr_version"] == expected


def test_generate_uses_split_manifest_and_copies_icon_when_enabled(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "plugin.json").write_text(
        json.dumps({"name": "Demo", "version": "1.0.0", "description": "d"}),
        encoding="utf-8")
    (plugin_dir / "logo.png").write_bytes(b"png")
    monkeypatch.setattr(feature_flags, "SPLIT_MANIFEST_BASE_URLS", True)
    monkeypatch.setattr(gh, "release_list_tags", lambda repo: [])
    monkeypatch.setattr(gh, "pages_url", lambda repo: "https://org.github.io/repo/")

    assert m.generate("main", "releases", "org/repo", "") == 0

    root = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))["manifest"]
    assert root["download_base_url"] == "https://github.com/org/repo/releases/download"
    assert root["metadata_base_url"] == "https://org.github.io/repo"
    assert "root_url" not in root
    assert root["plugins"][0]["manifest_url"] == "metadata/demo/manifest.json"
    assert (tmp_path / "metadata" / "demo" / "logo.png").read_bytes() == b"png"


def test_generate_emits_and_strips_ai_assisted_with_feature_flag(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "plugin.json").write_text(json.dumps({
        "name": "Demo", "version": "1.0.0", "description": "d", "ai_assisted": True,
    }), encoding="utf-8")
    monkeypatch.setattr(gh, "release_list_tags", lambda repo: [])
    monkeypatch.setattr(feature_flags, "AI_ASSISTED_MANIFEST_DISCLOSURE", True)

    assert m.generate("main", "releases", "org/repo", "") == 0
    plugin_manifest = tmp_path / "metadata" / "demo" / "manifest.json"
    assert json.loads(plugin_manifest.read_text(encoding="utf-8"))["manifest"]["ai_assisted"] is True
    assert json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))["manifest"]["plugins"][0]["ai_assisted"] is True

    monkeypatch.setattr(feature_flags, "AI_ASSISTED_MANIFEST_DISCLOSURE", False)
    assert m.generate("main", "releases", "org/repo", "") == 0
    assert "ai_assisted" not in json.loads(plugin_manifest.read_text(encoding="utf-8"))["manifest"]
    assert "ai_assisted" not in json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))["manifest"]["plugins"][0]


def test_generate_emits_and_removes_download_totals_with_feature_flag(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "plugin.json").write_text(
        json.dumps({"name": "Demo", "version": "1.2.0", "description": "d"}),
        encoding="utf-8")
    build_meta_dir = tmp_path / "build-meta"
    metadata_dir = build_meta_dir / "demo"
    metadata_dir.mkdir(parents=True)
    (metadata_dir / "demo-1.2.0.json").write_text(json.dumps(META), encoding="utf-8")
    (metadata_dir / "demo-1.1.0.json").write_text(
        json.dumps({**META, "version": "1.1.0"}), encoding="utf-8")
    monkeypatch.setattr(gh, "release_list", lambda repo: [
        {"tag": "demo-1.2.0", "prerelease": False},
        {"tag": "demo-1.1.0", "prerelease": False},
    ])
    monkeypatch.setattr(gh, "release_download_observations", lambda repo: [
        {"id": 1, "tag_name": "demo-1.2.0", "assets": [{"id": 10, "download_count": 8}]},
        {"id": 2, "tag_name": "demo-1.1.0", "assets": [{"id": 20, "download_count": 3}]},
    ])
    monkeypatch.setattr(gh, "commit_pull_number", lambda repo, sha: ("42", "https://example.test/pr/42"))
    monkeypatch.setattr(feature_flags, "MANIFEST_DOWNLOAD_TOTALS", True)

    assert m.generate("main", "releases", "org/repo", str(build_meta_dir)) == 0
    plugin = json.loads((tmp_path / "metadata/demo/manifest.json").read_text(encoding="utf-8"))["manifest"]
    root = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))["manifest"]
    assert plugin["download_count"] == 11
    assert plugin["latest"]["download_count"] == 8
    assert [entry["download_count"] for entry in plugin["versions"]] == [8, 3]
    assert root["plugins"][0]["download_count"] == 11
    assert plugin["download_stats"] == {"7d": None, "30d": None, "90d": None, "1y": None}
    assert root["plugins"][0]["download_stats"] == plugin["download_stats"]
    assert "download_stats" not in plugin["latest"]
    assert all("download_stats" not in entry for entry in plugin["versions"])
    assert [entry["changelog"] for entry in plugin["versions"]] == ["42", "42"]
    assert plugin["latest"]["changelog"] == "42"
    assert root["plugins"][0]["latest_changelog"] == "42"

    monkeypatch.setattr(feature_flags, "MANIFEST_DOWNLOAD_TOTALS", False)
    assert m.generate("main", "releases", "org/repo", str(build_meta_dir)) == 0
    plugin = json.loads((tmp_path / "metadata/demo/manifest.json").read_text(encoding="utf-8"))["manifest"]
    root = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))["manifest"]
    assert "download_count" not in plugin
    assert "download_stats" not in plugin
    assert "download_count" not in plugin["latest"]
    assert all("download_count" not in entry for entry in plugin["versions"])
    assert "download_count" not in root["plugins"][0]
    assert "download_stats" not in root["plugins"][0]
    assert root["plugins"][0]["latest_changelog"] == "42"


def test_generate_lifetime_and_windows_survive_pruning(tmp_path, monkeypatch):
    from pluginctl.publish import downloads as d

    monkeypatch.chdir(tmp_path)
    plugin_dir = tmp_path / "plugins/demo"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "plugin.json").write_text(json.dumps(PLUGIN_RAW))
    old = [
        {"id": 1, "tag_name": "demo-1.2.0", "assets": [{"id": 10, "download_count": 8}]},
        {"id": 2, "tag_name": "demo-1.1.0", "assets": [{"id": 20, "download_count": 3}]},
    ]
    initial = {"schema_version": 1, "repository": "org/repo",
               "observed_at": "2025-01-01T00:00:00Z", "plugins": {}}
    d.save(d.merge(initial, old, "2025-01-01T00:00:00Z", {"demo"}))
    monkeypatch.setattr(d, "timestamp", lambda: "2025-01-31T00:00:00Z")
    monkeypatch.setattr(gh, "release_download_observations", lambda repo: [
        {"id": 1, "tag_name": "demo-1.2.0", "assets": [{"id": 10, "download_count": 13}]},
    ])
    monkeypatch.setattr(gh, "release_list", lambda repo: [{"tag": "demo-1.2.0", "prerelease": False}])
    monkeypatch.setattr(gh, "commit_pull_number", lambda *args: (None, None))
    assert m.generate("main", "releases", "org/repo", "") == 0
    plugin = json.loads((tmp_path / "metadata/demo/manifest.json").read_text())["manifest"]
    root = json.loads((tmp_path / "manifest.json").read_text())["manifest"]["plugins"][0]
    assert plugin["download_count"] == root["download_count"] == 16
    assert plugin["download_stats"] == root["download_stats"] == {
        "7d": None, "30d": 5, "90d": None, "1y": None,
    }
    assert len(plugin["versions"]) == 1
    assert plugin["versions"][0]["download_count"] == 13

def test_generate_emits_ai_assisted_for_history_evidence(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    plugin_dir = tmp_path / "plugins" / "demo"
    plugin_dir.mkdir(parents=True)
    (plugin_dir / "plugin.json").write_text(
        json.dumps({"name": "Demo", "version": "1.0.0", "description": "d"}), encoding="utf-8")
    monkeypatch.setattr(gh, "release_list_tags", lambda repo: [])
    monkeypatch.setattr(feature_flags, "AI_ASSISTED_MANIFEST_DISCLOSURE", True)
    monkeypatch.setattr(m.ai_assisted, "has_attribution", lambda branch, plugin: True)

    assert m.generate("main", "releases", "org/repo", "") == 0
    root = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))["manifest"]
    assert root["plugins"][0]["ai_assisted"] is True
