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
does not issue a declaration finding for `open` because it cannot determine that
path boundary reliably from source alone. Direct `io.open` and potentially
writing `os.open` calls are instead reported as potential wrapper-bypass
attempts for maintainer review. Explicitly read-only `os.open` calls with only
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

The broad frame, introspection, and dynamic-evaluation heuristics from the
earlier query pack were removed because they do not model Dispatcharr's current
`ContextVar` and plugin-local builtins design.

The filesystem query does not report ordinary file-management APIs such as
`shutil.copy2` or `Path.unlink`. These operations can bypass the wrapper too,
but are common in legitimate plugins, and the wrapper is not a security boundary.
The absence of a finding does not establish that filesystem access is confined.

Both query families are informational to required validation. An enforcing-manifest
contract finding, bypass finding, or applicable CodeQL suppression blocks automatic
merging unless its exact occurrence has an active maintainer entry in the security
ledger. This does not add or clear labels. An existing `Manual Review Required`
label remains a human hold even when all security occurrences are accepted.

## Suppressions

Use an inline `codeql[rule-id]` suppression only for a justified exception. A
suppressed result still requires review unless the exact occurrence has an active
ledger entry. Version 1 capability-contract findings remain informational even
when suppressed.

## Finding references and persistent approvals

Validate publishes summary IDs only for occurrences eligible for ledger approval.
The `codeql-inventory` artifact retains all raw findings.
IDs use a rule-name prefix and 32 hex digits; full hashes are retained internally.
An ID covers one occurrence, including its Python scope, syntax, relevant bindings,
suppression state, manifest policy and reported flow context. Formatting, line
shifts and unrelated function changes preserve it; reviewed code or policy changes
do not. Ambiguous or unsupported occurrences remain pending.

Maintainers can accept an occurrence in the bot-owned **Info: Security Finding
Approvals** issue. Entries apply automatically on the next validation/auto-merge
check. Without a configured App bot, ledger operations are skipped. See
[ledger instructions](maintainer-operations.md#security-finding-ledger).

Approvals never waive hard failures, including unsuppressed high/critical findings.
Malware, missing scan evidence and human holds also remain blocking.
Raw findings remain visible; PR report wording changes only when an approval applies.
Auto-merge checks current permissions, expiry, source/head and trusted scan evidence.
External archives must match the actual scanned bytes, not just a release URL.
Python is parsed, never executed; bounded syntax cannot prove unchanged behavior
through arbitrary callers or dependencies.

Expired entries are minimized on read. Missing occurrences are retired only after
a complete scan's reviewed bytes match accepted source, never from candidate PR
absence. Inactive entries cannot be reactivated by unminimizing them.
