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

CodeQL runs in one job for all detected languages, with `security-extended`
and the complete trusted custom Python pack. There are no language matrices,
query shards, preparation jobs, or inter-job SARIF aggregation.
Adding informational rules does not save query execution time.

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
