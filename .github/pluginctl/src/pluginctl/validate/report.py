"""``pluginctl report``: port of validate/report.sh.

Combines per-plugin fragments, renders the single ``<!--PLUGIN_VALIDATION_COMMENT-->``
comment (same markers / sections / separators / emoji as the Bash), minimizes
prior validation comments as outdated, posts the new one, and closes the PR for
the unauthorized/blacklisted variants. The comment builder is pure so its exact
text is unit-testable; ``run`` performs the IO around it.
"""

from __future__ import annotations

import glob
import html
import os
from dataclasses import dataclass, field
from typing import Optional

from .. import capabilities
from ..core import actions, gh, git

MARKER = "<!--PLUGIN_VALIDATION_COMMENT-->"
AUTO_MERGE_MARKER = "<!--PLUGIN_AUTO_MERGE_REVIEW-->"
REVIEW_FOOTER_MARKER = "<!--PLUGIN_REVIEW_FOOTER-->"
REVIEW_FOOTER_END = "<!--PLUGIN_REVIEW_FOOTER_END-->"


def append_auto_merge_reason(pr_number: str, repository: str, bot_login: str, reason: str) -> bool:
    """Update the latest bot-authored validation report with a later decision."""
    if not bot_login:
        return False
    comments = gh.issue_comments(repository, pr_number)
    if comments is None:
        return False
    for comment in reversed(comments):
        body = comment.get("body") or ""
        user = comment.get("user") or {}
        if MARKER not in body or user.get("login", "").lower() != bot_login.lower():
            continue
        if REVIEW_FOOTER_MARKER in body and REVIEW_FOOTER_END in body:
            prefix, footer = body.split(REVIEW_FOOTER_MARKER, 1)
            content, suffix = footer.split(REVIEW_FOOTER_END, 1)
            content = content.split(AUTO_MERGE_MARKER, 1)[0].strip()
            # Reports posted before the formatting change used HTML footer text.
            content = content.replace("<sub>", "").replace("</sub>", "")
            content = content.replace("<br>", "").replace("• ", "- ").strip()
        else:
            prefix, content, suffix = body.rstrip() + "\n\n", "", "\n"
        if not content:
            content = "**Manual review required:**\n"
        elif content.startswith("Manual review required:"):
            content = content.replace("Manual review required:\n", "**Manual review required:**\n\n", 1)
        body = (f"{prefix}{REVIEW_FOOTER_MARKER}\n{content}\n"
                f"{AUTO_MERGE_MARKER}- {html.escape(reason)}\n{REVIEW_FOOTER_END}{suffix}")
        return gh.update_issue_comment(repository, str(comment["id"]), body)
    return False

# close_reason values for which the PR itself is closed (vs. merely reported on).
CLOSING_REASONS = ("unauthorized", "author-blacklisted", "plugin-blacklisted")


def closes_pr(close_pr: bool, close_reason: str) -> bool:
    return close_pr and close_reason in CLOSING_REASONS


@dataclass
class ParsedFragments:
    combined_body: str = ""
    plugin_links: str = ""
    any_failed: bool = False
    pr_plugin_names: list[str] = field(default_factory=list)
    prerelease_plugins: list[str] = field(default_factory=list)


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def parse_fragments(fragments_dir: str) -> ParsedFragments:
    result = ParsedFragments()
    for fragment in sorted(glob.glob(os.path.join(fragments_dir, "*.fragment.md"))):
        content = _read(fragment)
        # META_ROW extraction. plugin.py always appends the genuine marker as
        # the fragment's last line, so anchor here rather than taking the
        # first match - a free-text field (e.g. description) earlier in the
        # fragment must never be able to forge this by embedding its own
        # "<!--META_ROW:" line.
        meta_line = None
        for line in reversed(content.splitlines()):
            if line.startswith("<!--META_ROW:"):
                meta_line = line
                break
        if meta_line is not None:
            meta = meta_line[len("<!--META_ROW:"):]
            if meta.endswith("-->"):
                meta = meta[:-3]
            fields = meta.split("\t")
            fields += [""] * (9 - len(fields))
            f_name, f_version, f_desc, f_author, f_maint, f_repo, f_discord, f_status, f_prerelease = fields[:9]
            if f_repo or f_discord:
                result.plugin_links += f"**`{f_name}`:**\n"
                if f_repo:
                    result.plugin_links += f"- [GitHub Repository]({f_repo})\n"
                if f_discord:
                    result.plugin_links += f"- [Discord Thread]({f_discord})\n"
                result.plugin_links += "\n"
        # visible = fragment minus META_ROW lines, trailing whitespace stripped ($() semantics)
        visible_lines = [ln for ln in content.splitlines() if not ln.startswith("<!--META_ROW:")]
        visible = "\n".join(visible_lines).rstrip("\n")
        # New fragments carry validator-owned status in their final metadata row.
        # Older or incomplete fragments fall back to the visible validation table.
        if meta_line is not None and f_status in ("pass", "fail"):
                result.any_failed |= f_status == "fail"
        elif "❌" in visible:
            result.any_failed = True
        result.combined_body += visible + "\n\n"
        base = os.path.basename(fragment)[: -len(".fragment.md")]
        result.pr_plugin_names.append(base)
        if meta_line is not None and f_prerelease == "true":
            result.prerelease_plugins.append(f_name or base)
    return result


def build_comment(*, plugin_count: str, close_pr: bool, close_reason: str,
                  pr_author: str, discord_url: str, combined_body: str,
                  plugin_links: str, outside_files: str, outside_violation: bool,
                  pub_key_changed: bool, codeql_result: str, codeql_errors: str,
                  codeql_mediums: str, codeql_lows: str, codeql_unscanned_langs: str,
                  clamav_result: str, clamav_infected: str, title_valid: str,
                  title_feedback: str, title_suggestion: str, repository: str,
                  fragment_failed: bool, test_result: str = "skipped",
                   codeql_findings: str = "", codeql_medium_findings: str = "",
                   codeql_low_findings: str = "", clamav_findings: str = "",
                    other_plugins_section: str = "", codeql_suppressed: str = "",
                     codeql_suppressed_findings: str = "", codeql_sandbox_bypass: str = "",
                     codeql_sandbox_findings: str = "", codeql_capability_contract: str = "",
                     codeql_capability_contract_findings: str = "",
                      prerelease_plugins: Optional[list[str]] = None,
                      has_new_plugin: bool = False, codeql_sandbox_detected: str = "",
                       codeql_capability_detected: str = "", codeql_capability_info: str = "",
                        codeql_capability_info_findings: str = "",
                        codeql_review_pending: str = "",
                        codeql_review_approved: str = "") -> str:
    if not (codeql_review_approved.isdigit() and int(codeql_review_approved) > 0):
        codeql_review_pending = ""
    review_note = ("Occurrences without a matching active ledger entry require maintainer review."
                   if codeql_review_pending.isdigit() else "Maintainer review required.")
    L: list[str] = []
    overall_failed = fragment_failed
    if title_valid and title_valid != "true":
        overall_failed = True
    if test_result in ("failure", "cancelled"):
        overall_failed = True

    L.append(MARKER)
    L.append("")
    L.append("# Plugin Validation Results")
    L.append("")
    L.append(f"**Modified plugins:** {plugin_count}")
    L.append("")

    if close_reason == "no-valid-plugins":
        L.append("")
        L.append("⚠️ Your PR modifies plugin folder(s) whose names do not meet the naming "
                 "requirements. Plugin folder names must be **lowercase letters, numbers, and "
                 "hyphens only** (e.g. `my-plugin`). Spaces and other special characters are "
                 "not allowed.")
        L.append("")
        L.append("Please rename the folder(s) and update your PR.")
        if discord_url:
            L.append("")
            L.append(f"For help: [Dispatcharr Discord]({discord_url})")
    elif close_reason == "author-blacklisted":
        L.append("")
        L.append("## PR Closed: Account Restricted")
        L.append("")
        L.append(f"Your GitHub account (`{pr_author}`) is not permitted to submit plugins to "
                 "this repository. This PR has been automatically closed.")
        if discord_url:
            L.append("")
            L.append(f"If you believe this is an error, please reach out via the "
                     f"[Dispatcharr Discord]({discord_url}).")
    elif close_reason == "plugin-blacklisted":
        L.append("")
        L.append("## PR Closed: Plugin Restricted")
        L.append("")
        L.append("One or more plugins in this PR are on the restricted list and cannot be "
                 "submitted to this repository. This PR has been automatically closed.")
        if discord_url:
            L.append("")
            L.append(f"If you believe this is an error, please reach out via the "
                     f"[Dispatcharr Discord]({discord_url}).")
    elif close_pr:
        L.append("")
        L.append("## PR Closed: Unauthorized")
        L.append("")
        L.append(f"Your GitHub username (`{pr_author}`) does not appear in `author` or "
                 "`maintainers` for any of the plugin(s) in this PR. This PR has been "
                 "automatically closed.")
        L.append("If you would like to contribute to this plugin, please consider reaching out "
                 "to the maintainers of this plugin on Discord, or the plugin's Github repository.")
        L.append("")
        L.append("If you are submitting a new plugin, add your GitHub username to the `author` "
                 "field in your `plugin.json`.")
        if plugin_links:
            L.append("")
            L.append("### Plugin Contact Links")
            L.append("")
            L.append(plugin_links)
        if discord_url:
            L.append("")
            L.append("For general help or plugin discussion:")
            L.append(f"- [Dispatcharr Discord]({discord_url})")
    else:
        L.append(combined_body)

        review_reasons = []
        if has_new_plugin:
            review_reasons.append("New plugins require maintainer review.")
        if codeql_review_pending.isdigit():
            if int(codeql_review_pending):
                review_reasons.append(f"{codeql_review_pending} security occurrence(s) have no active ledger approval.")
        elif codeql_result != "skipped":
            if codeql_suppressed and codeql_suppressed != "0":
                review_reasons.append("CodeQL reported suppressed findings.")
            if codeql_sandbox_detected and codeql_sandbox_detected != "0":
                review_reasons.append("CodeQL detected sandbox-bypass findings.")
            if codeql_capability_detected and codeql_capability_detected != "0":
                review_reasons.append("CodeQL detected capability-contract findings.")

        if prerelease_plugins:
            L.append("")
            L.append("### Prerelease submission")
            L.append("")
            L.append("The following plugins include a prerelease: "
                     + ", ".join(f"`{name}`" for name in prerelease_plugins) + ".")
            L.append("Prereleases are manually selectable and do not replace the registry's stable latest release. "
                     "Only one prerelease is retained per plugin.")

        if outside_files and outside_violation:
            overall_failed = True
            L.append("")
            L.append("⚠️ This PR modifies files outside of `plugins/`, which requires write "
                     "access to the repository. These changes will block merging.")
            L.append("")
            L.append("External contributions to repository tooling and scripts are not accepted "
                     f"via PR. If you think something needs fixing, please [open an issue]"
                     f"(https://github.com/{repository}/issues/new/choose) instead.")
            L.append("")
            L.append("**Modified files:**")
            L.append("```")
            L.append(outside_files)
            L.append("```")
            L.append("")
            L.append("Remove these changes and resubmit with only modifications inside `plugins/`.")
            if discord_url:
                L.append("")
                L.append(f"For help: [Dispatcharr Discord]({discord_url})")
            L.append("")

        if pub_key_changed:
            L.append("")
            L.append("---")
            L.append("")
            L.append("### ⚠️ Signing Key Change Detected")
            L.append("")
            L.append("This PR modifies `.github/scripts/keys/dispatcharr-plugins.pub`. This is "
                     "the public GPG key used by Dispatcharr to verify manifest signatures.")
            L.append("")
            L.append("**Before merging, confirm:**")
            L.append("- The corresponding private key and passphrase secrets (`GPG_PRIVATE_KEY`, "
                     "`GPG_PASSPHRASE`) have been updated in the repository settings.")
            L.append("- The new public key has been bundled into the Dispatcharr application.")
            L.append("- Existing embedded signatures in `manifest.json` files on the `releases` "
                     "branch will be regenerated on next publish.")
            L.append("")

        if _needs_separator(codeql_result, codeql_mediums, codeql_lows,
                              codeql_unscanned_langs, clamav_result, codeql_suppressed,
                              codeql_sandbox_bypass, codeql_capability_contract,
                              codeql_capability_info):
            L.append("")
            L.append("---")
            L.append("")

        if clamav_result == "failure":
            overall_failed = True
            infected = clamav_infected or "unknown"
            L.append("")
            L.append(f"❌ **ClamAV detected {infected} infected file(s)**.")
            L.append("")
            if clamav_findings:
                L.append(clamav_findings.rstrip("\n"))

        if (codeql_sandbox_bypass and codeql_sandbox_bypass != "0"
                and codeql_result != "skipped"):
            L.append("")
            L.append(f"**CodeQL found {codeql_sandbox_bypass} plugin sandbox-bypass finding(s)**")
            L.append(review_note)
            L.append("")
            if codeql_sandbox_findings:
                L.append(codeql_sandbox_findings.rstrip("\n"))

        if (codeql_capability_contract and codeql_capability_contract != "0"
                and codeql_result != "skipped"):
            L.append("")
            L.append(f"**CodeQL found {codeql_capability_contract} undeclared capability finding(s)**")
            minimum = capabilities.first_enforcing_manifest_version()
            L.append(f"Applies to runtime-enforcing manifests (version {minimum}+). {review_note}")
            L.append("")
            if codeql_capability_contract_findings:
                L.append(codeql_capability_contract_findings.rstrip("\n"))

        if codeql_capability_info and codeql_capability_info != "0" and codeql_result != "skipped":
            L.append("")
            L.append(f"**CodeQL found {codeql_capability_info} potential undeclared capability finding(s) "
                     "in non-enforcing manifests**")
            L.append("Informational only. These findings do not require review or block automatic merging.")
            L.append("")
            if codeql_capability_info_findings:
                L.append(codeql_capability_info_findings.rstrip("\n"))

        if codeql_result and codeql_result not in ("skipped", "success"):
            L.append("")
            overall_failed = True
            if codeql_errors.isdigit() and int(codeql_errors) > 0:
                L.append(f"❌ **CodeQL found {codeql_errors} high or critical issue(s)** - these must be "
                         "fixed before merging.")
            else:
                status = "was cancelled" if codeql_result == "cancelled" else "did not complete successfully"
                L.append(f"❌ **CodeQL analysis {status}.** Check the CodeQL job logs and rerun validation.")
            L.append("")
            if codeql_findings:
                L.append(codeql_findings.rstrip("\n"))

        if codeql_mediums and codeql_mediums != "0" and codeql_result != "skipped":
            L.append("")
            L.append(f"**CodeQL found {codeql_mediums} medium severity issue(s)**")
            L.append("These are not blocking, but are included for visibility.")
            L.append("")
            if codeql_medium_findings:
                L.append(codeql_medium_findings.rstrip("\n"))

        if codeql_lows and codeql_lows != "0" and codeql_result != "skipped":
            L.append("")
            L.append("<details>")
            L.append(f"<summary>CodeQL found {codeql_lows} low severity or informational result(s)</summary>")
            L.append("These are not blocking, but are included for visibility.")
            L.append("")
            if codeql_low_findings:
                L.append(codeql_low_findings.rstrip("\n"))
            L.append("")
            L.append("</details>")

        if codeql_suppressed and codeql_suppressed != "0" and codeql_result != "skipped":
            L.append("")
            L.append(f"**{codeql_suppressed} finding(s) suppressed via inline `codeql[...]` "
                     f"comment**. {review_note}")
            L.append("")
            if codeql_suppressed_findings:
                L.append(codeql_suppressed_findings.rstrip("\n"))

        if codeql_result == "skipped" and codeql_unscanned_langs:
            display = codeql_unscanned_langs.replace(",", " ")
            L.append("")
            L.append("**CodeQL analysis was skipped or incomplete.** "
                     f"Unscanned languages or configuration errors: `{display}`.")
            L.append("")
        elif codeql_unscanned_langs and codeql_result != "skipped" and codeql_result:
            display = codeql_unscanned_langs.replace(",", " ")
            L.append("")
            L.append(f"**Note:** Unscanned languages or CodeQL configuration errors: `{display}`.")
            L.append("")

        if title_valid and title_valid != "true":
            L.append("")
            L.append("---")
            L.append("")
            L.append("### ❌ PR Title Format")
            L.append("")
            L.append(title_feedback)
            if title_suggestion:
                L.append("")
                L.append(f"**Suggested format:** `{title_suggestion}`")
            L.append("")

        if test_result in ("failure", "cancelled"):
            L.append("")
            L.append("---")
            L.append("")
            L.append("### ❌ Tooling test suite")
            L.append("")
            L.append("The automation test suite (`pluginctl`) failed for this change. "
                     "See the **Test Suite** job in this workflow run for details.")
            L.append("")

        L.append("")
        L.append("---")
        L.append("")
        if not overall_failed:
            L.append("## 🎉 All validation checks passed!")
            L.append("")
            L.append(f"This PR modifies **{plugin_count}** plugin(s) and all checks have passed.")
        else:
            L.append("## ❌ Validation failed")
            L.append("")
            L.append("Some checks failed. Please review the errors above and update your PR.")

        L.extend(["", REVIEW_FOOTER_MARKER])
        if review_reasons:
            L.extend(["**Manual review required:**", ""])
            L.extend(f"- {reason}" for reason in review_reasons)
        L.append(REVIEW_FOOTER_END)

        if other_plugins_section:
            L.append("")
            L.append("---")
            L.append("")
            L.append(other_plugins_section)

    return "\n".join(L) + "\n"


def _needs_separator(codeql_result, codeql_mediums, codeql_lows,
                     codeql_unscanned_langs, clamav_result, codeql_suppressed="",
                     codeql_sandbox_bypass="", codeql_capability_contract="",
                     codeql_capability_info="") -> bool:
    if codeql_capability_info and codeql_capability_info != "0" and codeql_result != "skipped":
        return True
    if codeql_result and codeql_result != "skipped" and codeql_result != "success":
        return True
    if codeql_mediums and codeql_mediums != "0" and codeql_result != "skipped":
        return True
    if codeql_lows and codeql_lows != "0" and codeql_result != "skipped":
        return True
    if codeql_suppressed and codeql_suppressed != "0" and codeql_result != "skipped":
        return True
    if codeql_sandbox_bypass and codeql_sandbox_bypass != "0" and codeql_result != "skipped":
        return True
    if codeql_capability_contract and codeql_capability_contract != "0" and codeql_result != "skipped":
        return True
    if codeql_result == "skipped" and codeql_unscanned_langs:
        return True
    if codeql_result != "skipped" and codeql_result and codeql_unscanned_langs:
        return True
    if clamav_result == "failure":
        return True
    return False


def build_other_plugins_section(fragments_dir: str, pr_plugin_names: list[str],
                                pr_author: str, repository: str, base_ref: str) -> str:
    """Scan plugins/ for other plugins owned by the author (best-effort, like the Bash)."""
    import json
    git.sparse_checkout_add("plugins")
    git.checkout()
    entries: list[str] = []
    for pjson in sorted(glob.glob("plugins/*/plugin.json")):
        pname = os.path.basename(os.path.dirname(pjson))
        if pname in pr_plugin_names:
            continue
        try:
            with open(pjson, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            continue
        p_author = data.get("author") or ""
        p_maint = [str(m) for m in (data.get("maintainers") or []) if m is not None]
        if pr_author == p_author or pr_author in p_maint:
            p_display = data.get("name") or pname
            p_version = data.get("version") or ""
            p_repo = data.get("repo_url") or ""
            p_link = p_repo or f"https://github.com/{repository}/tree/{base_ref or 'main'}/plugins/{pname}"
            display_link = f"[**{p_display}**]({p_link})"
            slug_link = f"[`{pname}`](https://github.com/{repository}/tree/{base_ref or 'main'}/plugins/{pname})"
            entries.append(f"| {display_link} | {slug_link} | {p_version} |")
    if not entries:
        return ""
    section = "<details>\n"
    section += f"<summary>Other plugins by <code>{pr_author}</code> in this repository ({len(entries)})</summary>\n\n"
    section += "| Plugin | Slug | Version |\n"
    section += "|--------|------|---------|\n"
    for entry in entries:
        section += entry + "\n"
    section += "\n</details>"
    return section


def minimize_previous_comments(pr_number: str, repository: str) -> None:
    owner, _, repo = repository.partition("/")
    query = ('query($owner: String!, $repo: String!, $number: Int!) {'
             ' repository(owner: $owner, name: $repo) {'
             ' pullRequest(number: $number) {'
             ' comments(first: 100) { nodes { id body } } } } }')
    node_ids = gh.graphql(
        query,
        f_fields={"owner": owner, "repo": repo},
        F_fields={"number": str(pr_number)},
        jq=f'.data.repository.pullRequest.comments.nodes[] | select(.body | contains("{MARKER}")) | .id',
    )
    if not node_ids:
        return
    for node_id in node_ids.splitlines():
        if not node_id:
            continue
        gh.graphql(
            'mutation($id: ID!) { minimizeComment(input: {subjectId: $id, classifier: OUTDATED})'
            ' { minimizedComment { isMinimized } } }',
            f_fields={"id": node_id},
        )


def run(pr_number: str, pr_author: str, plugin_count: str, close_pr: bool,
        fragments_dir: str, repo: str = "") -> int:
    parsed = parse_fragments(fragments_dir)

    close_reason = os.environ.get("CLOSE_REASON", "")
    other_section = ""
    if not (close_pr or close_reason in ("no-valid-plugins", "author-blacklisted", "plugin-blacklisted")):
        other_section = build_other_plugins_section(
            fragments_dir, parsed.pr_plugin_names, pr_author, repo,
            os.environ.get("BASE_REF", ""))

    comment = build_comment(
        plugin_count=str(plugin_count),
        close_pr=close_pr,
        close_reason=close_reason,
        pr_author=pr_author,
        discord_url=os.environ.get("DISCORD_URL", ""),
        combined_body=parsed.combined_body,
        plugin_links=parsed.plugin_links,
        outside_files=os.environ.get("OUTSIDE_FILES", ""),
        outside_violation=os.environ.get("OUTSIDE_VIOLATION", "") == "true",
        pub_key_changed=os.environ.get("PUB_KEY_CHANGED", "") == "true",
        codeql_result=os.environ.get("CODEQL_RESULT", ""),
        codeql_errors=os.environ.get("CODEQL_ERRORS", ""),
        codeql_mediums=os.environ.get("CODEQL_MEDIUMS", ""),
        codeql_lows=os.environ.get("CODEQL_LOWS", ""),
        codeql_unscanned_langs=os.environ.get("CODEQL_UNSCANNED_LANGS", ""),
        codeql_suppressed=os.environ.get("CODEQL_SUPPRESSED", ""),
        codeql_sandbox_bypass=os.environ.get("CODEQL_SANDBOX_BYPASS", ""),
        codeql_capability_contract=os.environ.get("CODEQL_CAPABILITY_CONTRACT", ""),
        clamav_result=os.environ.get("CLAMAV_RESULT", ""),
        clamav_infected=os.environ.get("CLAMAV_INFECTED", ""),
        title_valid=os.environ.get("TITLE_VALID", ""),
        title_feedback=os.environ.get("TITLE_FEEDBACK", ""),
        title_suggestion=os.environ.get("TITLE_SUGGESTION", ""),
        repository=repo,
        fragment_failed=parsed.any_failed,
        test_result=os.environ.get("TEST_RESULT", "skipped"),
        codeql_findings=_read("codeql-findings/codeql-findings.md"),
        codeql_medium_findings=_read("codeql-medium-findings/codeql-medium-findings.md"),
        codeql_low_findings=_read("codeql-low-findings/codeql-low-findings.md"),
        clamav_findings=_read("clamav-findings/clamav-findings.md"),
        other_plugins_section=other_section,
        codeql_suppressed_findings=_read("codeql-suppressed-findings/codeql-suppressed-findings.md"),
        codeql_sandbox_findings=_read("codeql-sandbox-findings/codeql-sandbox-findings.md"),
        codeql_capability_contract_findings=_read(
            "codeql-capability-contract-findings/codeql-capability-contract-findings.md"
        ),
        prerelease_plugins=parsed.prerelease_plugins,
        has_new_plugin=os.environ.get("HAS_NEW_PLUGIN") == "true",
        codeql_sandbox_detected=os.environ.get("CODEQL_SANDBOX_REVIEW", ""),
        codeql_capability_detected=os.environ.get("CODEQL_CAPABILITY_REVIEW", ""),
        codeql_capability_info=os.environ.get("CODEQL_CAPABILITY_INFO", ""),
        codeql_review_pending=os.environ.get("CODEQL_REVIEW_PENDING", ""),
        codeql_review_approved=os.environ.get("CODEQL_REVIEW_APPROVED", ""),
        codeql_capability_info_findings=_read(
            "codeql-capability-info-findings/codeql-capability-info-findings.md"
        ),
    )

    with open("pr_comment.txt", "w", encoding="utf-8") as fh:
        fh.write(comment)

    minimize_previous_comments(pr_number, repo)
    comment_exit = gh.pr_comment(pr_number, comment)

    _emit_webhook(pr_number, pr_author, close_pr, close_reason, parsed)

    if closes_pr(close_pr, close_reason):
        gh.pr_close(pr_number)
        actions.log(f"PR #{pr_number} closed: unauthorized")
    return comment_exit


def _emit_webhook(pr_number, pr_author, close_pr, close_reason, parsed) -> None:
    from ..integrations import webhooks
    if closes_pr(close_pr, close_reason):
        webhooks.emit("pr.closed_unauthorized",
                      webhooks.pr_closed_unauthorized(pr_number, pr_author, close_reason))
        return
    codeql = os.environ.get("CODEQL_RESULT", "")
    clamav = os.environ.get("CLAMAV_RESULT", "")
    title = os.environ.get("TITLE_VALID", "")
    outside = os.environ.get("OUTSIDE_FILES", "") and os.environ.get("OUTSIDE_VIOLATION", "") == "true"
    failed = (parsed.any_failed or (title and title != "true")
              or (codeql and codeql not in ("skipped", "success"))
              or clamav == "failure" or bool(outside))
    webhooks.emit("pr.validated", webhooks.pr_validated(
        pr_number, pr_author, "fail" if failed else "pass",
        parsed.pr_plugin_names, {"codeql": codeql, "clamav": clamav, "title": title}))
