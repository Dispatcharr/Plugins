# Plugin Security Checks

Plugin source is checked before merge in two layers. This repository runs static
analysis while Dispatcharr applies capability checks at runtime for
`manifest_version` 2 and later. Neither layer is a security boundary: plugins
share Dispatcharr's Python interpreter, and the runtime wrappers are defense in
depth.

## Capability Contract Queries

The Python CodeQL pack reports direct use of selected guarded APIs when the
scanned runtime manifest supports capabilities and omits the matching capability:

| Rule | Detection |
|---|---|
| `subprocess` | `subprocess` process-launch APIs without `subprocess` |
| `network-listener` | Socket bind/listen calls without `network_listener` |
| `outbound-network` | Selected HTTP or socket connection calls without `outbound_network` |
| `background-tasks` | `context["dispatch_task"]` without `background_tasks` |
| `celery-dispatch` | `context["dispatch_internal_task"]` without `celery_dispatch` |
| `persistent-service` | `on_leader_acquired` without `persistent_service` |
| `filesystem-write` | Direct watched-directory creation helper without `filesystem_write` |
| `watched-directory-write` | Selected writes to default watched paths without `filesystem_write` |
| `proxy-internals` | Known live proxy `ChannelService` internals without `proxy_internals` |

`pluginctl.capabilities` mirrors Dispatcharr's capability and manifest-version
policy. Version 0 does not produce contract findings. Version 1 findings are
informational and do not require review or block automatic merging; version 2
and later findings require review. Each capability
contract rule declares the manifest versions where it applies, so new checks do
not affect older schemas and retired checks do not affect newer schemas. Unknown
future capabilities remain valid declarations. For external plugins, the scan
saves the release manifest separately from catalog metadata. A catalog
`plugin.json` without a `manifest_version` is not treated as a runtime manifest.
An explicitly malformed version is retained for manual review rather than being
treated as a legacy manifest by the scanner.

The runtime's `filesystem_write` decision also depends on whether the resolved
path is inside the plugin's code or version-stable data directory. The scanner
only recognizes selected writes to literal default watched paths, not arbitrary
`open` calls, because it cannot determine the path boundary reliably in general.
Direct `io.open` and potentially writing `os.open` calls are instead reported
as potential wrapper-bypass attempts for maintainer review. Read-only
`os.open` calls with only
recognized non-writing flags are excluded; unknown flags remain findings.

## Sandbox Bypass Queries

The pack separately detects concrete attempts to undermine the current
plugin-local builtins and import wrappers. These checks apply only to enforcing
runtime manifests (v2 and later), and each rule declares its supported manifest
version range:

| Rule | Detection |
|---|---|
| `sys-modules-tamper` | Replacement of sensitive `sys.modules` entries |
| `ctypes-usage` | Native-code access through `ctypes` |
| `builtins-mutation` | Mutation of `__builtins__` |
| `direct-builtins-access` | Calling the original `builtins.open` or `builtins.__import__` |
| `importlib-wrapped-module` | Loading a wrapped module through `importlib.import_module` |
| `socket-convenience-api` | `socket.create_connection` outside the guarded constructor proxy |
| `requests-session-api` | `requests.Session` or `requests.session` outside guarded module helpers |
| `os-process-api` | Direct `os` process-launch APIs outside guarded `subprocess` |
| `asyncio-process-api` | Asyncio subprocess APIs outside guarded `subprocess` |
| `filesystem-api` | Direct `io.open`, potentially writing `os.open`, and `pathlib.Path` open or content-write APIs outside guarded `open` |
| `direct-internal-task` | Direct Dispatcharr Celery task dispatch outside the allowlisted plugin dispatcher |

The broad frame, introspection, and dynamic-evaluation heuristics from the
earlier query pack were removed because they do not model Dispatcharr's current
`ContextVar` and plugin-local builtins design.

The sandbox-bypass filesystem query does not report ordinary file-management
APIs such as `shutil.copy2` or `Path.unlink`. These operations can bypass the
wrapper too, and the wrapper is not a security boundary. The absence of a
finding does not establish that filesystem access is confined.

## Direct Tasks and Watched-Directory Writes

Two additional queries identify direct task dispatch and writes to default
watched paths:

- `plugin/sandbox-bypass/direct-internal-task` detects `.delay()` and `.apply_async()`
  on imports from known first-party `apps.*.tasks` modules, including simple
  local aliases. For allowlisted tasks use `context["dispatch_internal_task"]`
  with `celery_dispatch`; other direct dispatches need maintainer review.
  Dynamic imports and cross-function aliases are not comprehensively modeled.
- `plugin/capability-contract/watched-directory-write` detects selected `open`, `pathlib`,
  directory-creation, and `shutil` writes to literal default `/data/logos`,
  `/data/m3us`, and `/data/epgs` paths, including straightforward aliases and
  literal `os.path.join` components. Reads, copy sources, and private plugin
  data paths do not qualify. Custom directories, unknown join components, and
  many dynamic paths are not covered. A `pathlib` write can also trigger the
  separate sandbox-bypass rule because the rules describe different concerns.

Use `context["dispatcharr"]["directories"]` and `ensure_directory` for shared
exports, with `filesystem_write` where required. The default paths above are
not a complete description of every installation.

The task finding requires review for version 2 and later even when
`celery_dispatch` is declared. The watched-path finding uses the existing
`filesystem_write` capability contract: declaring the capability clears it,
version 1 findings are informational, and undeclared version 2 findings require
review. Existing manifest and suppression rules apply to both.

Both query families are informational to required validation. An enforcing-manifest
contract finding, bypass finding, or applicable CodeQL suppression applies `Manual Review Required`, which
blocks automatic merging until a maintainer reviews the PR. Removing the detected
code clears the label on the next validation run.

## Suppressions

Use an inline `codeql[rule-id]` suppression only for a justified exception. A
suppressed result still applies `Manual Review Required` and blocks automatic
merge, except for version 1 capability-contract findings, which remain informational
even when suppressed. The `plugin/unsupported-api/django-route-registration`
policy rule reports findings as informational through January 31, 2027 and
blocks them from February 1 at 00:00 UTC, regardless of manifest version,
inline suppression, or informational policy. See the
[Code of Conduct](../CODE_OF_CONDUCT.md#plugin-audits-and-prohibited-practices)
for the route policy and rollout.
