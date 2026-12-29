# CodeQL analysis policy

`informational-rules.json` is a list of exact, case-sensitive SARIF rule IDs and
reasons. `py/overly-permissive-file` is downgraded to informational. To downgrade
another rule across all plugins, add an entry:

```json
[
  {
    "rule_id": "py/overly-permissive-file",
    "reason": "Explain why this rule should be informational for this registry."
  }
]
```

Merge policy changes into the trusted base branch before they take effect.
Remove an entry to restore normal severity and review handling. Wildcards and
per-location exceptions are not supported. Missing or invalid policy fails
validation.

Listed queries still execute. Their unsuppressed, applicable results remain in
raw SARIF and appear in the existing low severity or informational report block,
included in `codeql_lows` and `codeql-low-findings`, without blocking or
requiring review. Inline suppressions retain their existing review behavior.
Detected custom-query telemetry is retained separately from review counts.

`plugin/unsupported-api/django-route-registration` is informational through
January 31, 2027 and blocks from February 1 at 00:00 UTC, for all manifest
versions. The date is controlled by the `DJANGO_ROUTE_BLOCKING` feature flag,
which also accepts a boolean for an explicit override. Informational policy
entries and SARIF inline suppressions cannot change its classification. This is
a registry policy classification, not a security-severity score.

CodeQL runs in one job for all detected languages, with `security-extended`
and the complete trusted custom Python pack. There are no language matrices,
query shards, preparation jobs, or inter-job SARIF aggregation.
Adding informational rules does not save query execution time.

The ctypes, requests-session, and direct-filesystem bypass queries infer
child-only Python modules from `python -m module` launches and static imports.
The interpreter may be a literal, `sys.executable`, or a recognized resolver
method. Resolver matching is heuristic and does not guarantee the executable
returned at runtime. Modules also imported by the plugin entry point remain
findings. Recognized dynamic host imports, shell launches, and unresolved
interpreter helpers retain findings. The inference is not a process isolation
boundary and does not prove that a subprocess is restricted by capability
wrappers.

Direct first-party task dispatch is reported as a sandbox-bypass finding even
when `celery_dispatch` is declared. Selected writes to default watched paths
are reported through the existing `filesystem_write` capability contract
when that capability is undeclared. See `docs/plugin-security.md` for exact
scope, manifest behavior, and detection limits.

`codeql-config.yml` is passed directly to CodeQL `init` from the trusted base
checkout. It uses JSON syntax (valid YAML) and includes language-specific
suppression packs. Those suppression queries are necessary for inline
`codeql[rule-id]` comments to populate SARIF suppressions, including for custom
queries. `_trusted` and query sources remain excluded from analyzed source.

SARIF is classified once in the same job. Initialization failures, unexpected
analysis failures, cancellations, missing per-language output, and invalid
successful-scan SARIF fail validation. No supported language or a recognized
analysis configuration error is reported as skipped; configuration errors
cannot excuse a failed initialization or a blocking finding. Missing or
invalid informational policy files also fail validation.

After changes to CodeQL tooling, validate Python-only, mixed-language, and
unsupported-language PRs in staging. Include an inline suppression, custom
finding, informational rule, blocking rule, and simulated analysis failure.
Check report counts, review decisions, and gate outcomes. The performance goal
is under four minutes from workflow start to finish, with under three ideal.
No formal before/after benchmark or billed-time optimization is required.

## Custom query compilation cache

The scan restores native compiled query plans after `init`, or compiles the
trusted custom Python pack locally on a miss. Analysis still extracts the PR
source, runs every selected query, and produces fresh SARIF. Bundled standard
query caches remain enabled.

`.github/actions/codeql-compilation-cache` shares this restore/build logic with
`warm-scan-caches.yml`. Only that publisher saves caches: Mondays at 04:23 UTC,
on main pushes changing the runtime custom query pack, or by manual dispatch
on main. Test-only changes are excluded from push triggers. PR workflows
explicitly use read-only cache access.

Keys include the installed CLI version, runner platform, trusted runtime query
sources, pack metadata, dependency locks, and compiler flags. They do not vary
per PR or plugin. There are no prefix fallback keys; partial matches rebuild
locally. Native compiler invalidation remains active, and no source-adjacent
`.qlx` files are added to the custom pack. Dependencies are installed with
`codeql pack ci`, so lockfile drift cannot silently reuse a stale identity.

Each saved entry is limited to **256 MiB**. Empty or oversized build output is
not saved. GitHub's normal inactive-cache expiry and storage-limit eviction
handle old revisions; there are no billing API checks, custom cleanup jobs,
paid storage changes, or configuration flags to enable. Only compiled plans
are cached, not CLI bundles, dependencies, databases, findings, or source.
Keys contain no date or daily expiration. By default, GitHub expires entries
after seven days without access; successful restores keep active entries warm.
Storage pressure may evict them earlier, so a full week is not guaranteed.

Cache restore or save outages do not bypass analysis. A restore failure builds
locally, while a failed compilation or analysis still fails validation. Cold
runs may take the previous full compilation time. The first warm-up after
deployment can be started manually from Actions, using the main branch, or occurs
on the next schedule or qualifying custom-query push.

In staging, check one publisher run for a nonempty payload within the size
limit, then a PR run for an exact hit and reused query plans. Also check a cold
miss and confirm full analysis and unchanged findings/gate behavior. Actual
CodeQL cache reuse and timing require runners and are not established by unit
tests alone.
