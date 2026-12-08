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

Python standard queries are resolved from the installed `security-extended`
suite and split deterministically into two disjoint shards. Custom Python
queries run separately. Preparation resolves and validates portable suites using
pack-relative query paths, then includes them in the analysis manifest.
Workers configure those suites without installing CodeQL first. `init` installs
the preparation job's exact CLI release; workers then revalidate the full
partition, prepared selections, and bundle/query fingerprint before analysis.
`setup-codeql` runs only in preparation, never in a job that also runs `init`.
No static query allowlist is maintained. Adding informational rules does not
save query execution time.

`codeql-config.yml` is the trusted common configuration template. Its contents
use JSON syntax (valid YAML), so pluginctl can load it with the Python standard
library. Workers add exactly one query selection and select the language's
suppression pack before passing the generated configuration to CodeQL `init`.
The suppression query is necessary for inline `codeql[rule-id]` comments to
populate SARIF suppressions, including for custom queries.

The aggregator requires every expected worker record and successful worker's
SARIF. Blocking findings and infrastructure failures take precedence over skips.
A recognized CodeQL configuration error marks the affected language unscanned.
If other workers finish successfully, their results remain visible and the scan
can succeed; if all workers are configuration skips, the scan is skipped.
Cancelled analyses and missing or invalid policy files fail validation.

After changes to CodeQL tooling, validate Python-only, mixed-language, and
unsupported-language PRs in staging. Include an inline suppression, custom
finding, informational rule, blocking rule, and failed or missing worker.
Check report counts, review decisions, and gate outcomes, then compare elapsed
time and total runner minutes with the previous workflow.
