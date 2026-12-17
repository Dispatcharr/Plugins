# pluginctl

The automation CLI behind the plugin-registry workflows. Every piece of logic
that used to live in inline YAML or `.github/scripts/*.sh` now lives here as a
tested Python package, so the workflows are thin wiring and the behavior is
unit-testable.

Standard library only. `git`, `gh`, `gpg`, and `clamscan` come from the CI
runner; there is no build step.

## Layout

```
src/pluginctl/
   cli.py            argparse dispatch (one subcommand per verb)
   feature_flags.py  hardcoded, reviewed rollout switches
  core/             shared infra: actions, git, gh, jsonio, hashing, timeutil, version
  validate/         PR-time pipeline: detect, title, labels, gate, sarif,
                    langs, clamav, plugin (per-plugin checks), report
  publish/          releases pipeline: manifest, zips, cleanup, readmes, run, yank
  integrations/     webhooks, external_readme, automerge
tests/              pytest suite (pure logic + golden outputs)
fixtures/           sample SARIF and other test inputs
```

## Download accounting

Publishing runs at 00:00 and 12:00 UTC and on relevant pushes. Lifetime asset counts
and daily history live in `metadata/_download_ledger.json` on the releases branch.
Release/asset IDs prevent double-counting retries or rebuilt tags. Pruning,
yanking, and force rebuilds preserve this ledger; do not delete it as a cache.

Both the root manifest's plugin entries and each per-plugin manifest expose:

```json
{
  "download_count": 12500,
  "download_stats": {"7d": 210, "30d": 840, "90d": 1200, "1y": 1200}
}
```

`download_count` is the lifetime total; latest/version counts describe only the
current release. Window gains use daily observations (`1y` = 365 days). During
initial accumulation, they show downloads observed since collection began. If a
window's boundary observation is missing, they use the earliest available
observation within that window. Downloads from before collection began are not
included in window gains. Same-day runs update that day's point.
`MANIFEST_DOWNLOAD_TOTALS` controls both manifest fields, not collection.

If the ledger is missing, the first collection scans releases-branch manifests
for pruned versions' recorded counts. Unambiguous absent tags contribute their
highest recorded count, with source commits retained; live tags are not added
twice. Rebuilt/reset tags are skipped conservatively. Recovered counts increase
both manifests' lifetime totals, but become part of the initial trend baseline.
Existing ledgers are never automatically backfilled again.

Deletion requires a successful remote ledger checkpoint. API/checkpoint failures
stop deletion. Counts never recorded in history, or downloads between the final
observation and deletion, cannot be recovered exactly. Manual deletions
preserve only previously observed counts.

## Develop

```bash
cd .github/pluginctl
python -m pytest            # run the suite
```

Run a command locally against a real checkout (cwd must be the repo root so
`plugins/` resolves):

```bash
PYTHONPATH=.github/pluginctl/src python -m pluginctl \
  validate --plugin <slug> --author <you> --base-ref main --out /tmp/frag.md
```

## Command map (old to new)

| Old | New |
|---|---|
| `validate/detect-changes.sh` + inline blacklist | `pluginctl detect` |
| inline `validate-title` job | `pluginctl check-title` |
| inline `label-pr` job | `pluginctl label` |
| inline CodeQL SARIF jq (x3) | `pluginctl sarif` |
| inline CodeQL language detection | `pluginctl detect-langs` |
| inline ClamAV status/table | `pluginctl clamav-report` |
| `validate/validate.sh` | `pluginctl validate` |
| `validate/report.sh` | `pluginctl report` |
| inline gate ladder | `pluginctl gate` |
| `publish/run.sh` (+ chained scripts) | `pluginctl publish` |
| `publish/yank-version.sh` | `pluginctl yank` |
| inline `auto-merge-updates` | `pluginctl automerge` |
| inline `update-external-readme` | `pluginctl external-readme` |
| (new) signed events | `pluginctl webhook` |

## How the workflows wire in

- `.github/actions/gh-app-token` and `.github/actions/trusted-checkout` are
  composite actions (reusable *steps*).
- `.github/workflows/_codeql-scan.yml` and `_clamav-scan.yml` are reusable
  *workflows* (whole jobs), called by `validate-plugin.yml`. They must live in
  `.github/workflows/` per GitHub; the `_` prefix marks them as internal.
- Root-level trusted jobs use `PYTHONPATH=.github/pluginctl/src`. Detection,
  per-plugin validation, and CodeQL/ClamAV use an absolute path into `_trusted/`,
  so PR-provided tooling is never imported.
- Detection and per-plugin validation shallow-check out trusted tooling at the
  event's base SHA into `_trusted/`. The trusted-checkout action puts PR plugin
  data in `_source/`; validation workers materialize only their selected plugin.
  Run detection/validation from `_source` and upload fragments from that directory.
- Source history is retained for merge-base and version checks. The action fetches
  the exact event base SHA once through a filtered `trusted-base` remote and
  exposes it as `origin/<base-ref>` in `_source`. This alias is the pinned base
  repository commit, not the fork's potentially different branch of the same name.
  The separate promisor remote permits lazy reads of base-only metadata.

## Labels and auto-merge controls

Run `python -m pluginctl ensure-labels --repo <owner/repo>` to reconcile the labels
used by pluginctl. It reads all label pages, creates missing labels, and edits
only changed managed names, colors, or descriptions. Color case alone does not
cause a write. Failed or invalid listings fail without blind updates.
The catalog mirrors the baseline labels from `Dispatcharr/Plugins` and adds
workflow labels such as `Auto Merged`; unrelated labels are left untouched.
Validation performs reconciliation inside detection, reusing its trusted
checkout and GitHub App token rather than starting a separate preparation job.

`AUTO_MERGE_UPDATES=true` enables automatic merging of eligible plugin updates.
`AUTO_MERGE_BLACKLIST` is an optional, case-insensitive comma-separated list of
GitHub logins that are excluded from automatic merging only. It does not reject
their PRs. `AUTHOR_BLACKLIST` and `PLUGIN_BLACKLIST` remain validation controls;
all three variables are optional and safely default to an empty list.

Automatic merges are recorded with the `Auto Merged` label. By default, no
author or plugin may receive more than four automatic merges in a rolling 24
hours. Set `AUTO_MERGE_AUTHOR_LIMIT`, `AUTO_MERGE_PLUGIN_LIMIT`, or
`AUTO_MERGE_RATE_WINDOW_HOURS` to override this. A limit of zero or less
disables that limit; invalid numeric values skip automatic merging safely.

## Parity notes for maintainers

- User-facing output (PR comments, manifests, READMEs) must stay byte-identical
  to the old shell. `core/jsonio.py` reproduces `jq -c` exactly, and the
  markdown renderers are ported line for line, guarded by golden tests. PR-comment
  strings are copied verbatim from the old scripts, so match them exactly rather
  than reformatting.
- `publish/readmes.py` intentionally corrects one old bug: deprecated plugins'
  version count now comes from the manifest's `versions[]` instead of the
  removed `zips/` path (which always rendered 0).
- Publishing defaults to the legacy `root_url` manifest format while the shell
  publisher remains in service. `SPLIT_MANIFEST_BASE_URLS` is a reviewed,
  hardcoded rollout flag for `download_base_url` and `metadata_base_url`.
