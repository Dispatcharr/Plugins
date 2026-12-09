from pluginctl.validate import report


def _base_kwargs(**over):
    kw = dict(
        plugin_count="1", close_pr=False, close_reason="", pr_author="alice",
        discord_url="", combined_body="### Plugin: `demo`\n\n(table)\n\n",
        plugin_links="", outside_files="", outside_violation=False,
        pub_key_changed=False, codeql_result="", codeql_errors="", codeql_mediums="",
        codeql_lows="", codeql_unscanned_langs="", clamav_result="", clamav_infected="",
        title_valid="true", title_feedback="", title_suggestion="",
        repository="org/repo", fragment_failed=False,
    )
    kw.update(over)
    return kw


def test_pass_comment_has_marker_and_success():
    c = report.build_comment(**_base_kwargs())
    assert c.startswith("<!--PLUGIN_VALIDATION_COMMENT-->\n")
    assert "# Plugin Validation Results" in c
    assert "## 🎉 All validation checks passed!" in c
    assert "This PR modifies **1** plugin(s) and all checks have passed." in c


def test_policy_results_use_low_block_without_manual_review():
    c = report.build_comment(**_base_kwargs(
        codeql_result="success", codeql_lows="1",
        codeql_low_findings="| `py/overly-permissive-file` | file.py:1 | Informational policy: accepted |"))
    assert "1 low severity or informational result(s)" in c
    assert "Informational policy: accepted" in c
    assert "All validation checks passed" in c
    assert "**Manual review required:**" not in c


def test_policy_results_remain_visible_when_other_findings_fail():
    c = report.build_comment(**_base_kwargs(
        codeql_result="failure", codeql_errors="1", codeql_lows="1",
        codeql_low_findings="Informational policy: accepted"))
    assert "Validation failed" in c
    assert "Informational policy: accepted" in c


def test_manual_review_summary_includes_validation_reasons():
    c = report.build_comment(**_base_kwargs(
        has_new_plugin=True, codeql_result="success", codeql_suppressed="1",
        codeql_sandbox_detected="2", codeql_capability_detected="1"))
    assert "**Manual review required:**" in c
    assert c.index("All validation checks passed") < c.index("**Manual review required:**")
    assert "<sub>" not in c
    assert "New plugins require maintainer review." in c
    assert "suppressed findings" in c
    assert "sandbox-bypass findings" in c
    assert "capability-contract findings" in c
    assert "All validation checks passed" in c


def test_manual_review_summary_omits_skipped_codeql():
    c = report.build_comment(**_base_kwargs(
        codeql_result="skipped", codeql_sandbox_detected="1"))
    assert "**Manual review required:**" not in c


def test_approved_occurrences_remain_visible_without_manual_review_footer():
    c = report.build_comment(**_base_kwargs(
        codeql_result="success", codeql_suppressed="1", codeql_sandbox_bypass="1",
        codeql_sandbox_detected="1", codeql_review_pending="0", codeql_review_approved="1",
        codeql_suppressed_findings="raw suppression details",
        codeql_sandbox_findings="raw sandbox details"))
    assert "raw suppression details" in c and "raw sandbox details" in c
    assert "**Manual review required:**" not in c
    assert "Occurrences without a matching active ledger entry" in c


def test_approved_security_occurrences_never_clear_new_plugin_review():
    c = report.build_comment(**_base_kwargs(
        codeql_result="success", codeql_suppressed="1", codeql_review_pending="0",
        codeql_review_approved="1", has_new_plugin=True))
    assert "**Manual review required:**" in c
    assert "New plugins require maintainer review." in c


def test_no_approval_preserves_report_output_exactly():
    kwargs = _base_kwargs(
        codeql_result="success", codeql_suppressed="2", codeql_sandbox_bypass="1",
        codeql_sandbox_detected="1", codeql_capability_detected="1",
        codeql_suppressed_findings="original suppression table",
        codeql_sandbox_findings="original sandbox table")
    original = report.build_comment(**kwargs)
    assert report.build_comment(**kwargs, codeql_review_approved="0", codeql_review_pending="2") == original
    assert report.build_comment(**kwargs, codeql_review_pending="2") == original


def test_auto_merge_review_updates_latest_bot_report(monkeypatch):
    comments = [
        {"id": 1, "body": report.MARKER + "\nold", "user": {"login": "bot[bot]"}},
        {"id": 2, "body": report.MARKER + "\nforged", "user": {"login": "attacker"}},
        {"id": 3, "body": (report.MARKER + "\nreport\n" + report.REVIEW_FOOTER_MARKER
                            + "\n<sub>Manual review required:<br>\n• New plugin<br>\n"
                            + report.AUTO_MERGE_MARKER + "• stale</sub>\n" + report.REVIEW_FOOTER_END),
         "user": {"login": "bot[bot]"}},
    ]
    monkeypatch.setattr(report.gh, "issue_comments", lambda *a: comments)
    updates = []
    monkeypatch.setattr(report.gh, "update_issue_comment", lambda *a: updates.append(a) or True)
    assert report.append_auto_merge_reason("573", "org/repo", "bot[bot]", "Author reached the limit")
    assert updates[0][1] == "3"
    assert "Author reached the limit" in updates[0][2]
    assert "- New plugin" in updates[0][2]
    assert "- Author reached the limit" in updates[0][2]
    assert "<sub>" not in updates[0][2]
    assert "stale" not in updates[0][2]
    assert not report.append_auto_merge_reason("573", "org/repo", "", "reason")


def test_auto_merge_reason_stays_under_validation_before_other_plugins(monkeypatch):
    body = report.build_comment(**_base_kwargs(other_plugins_section="Other plugins"))
    comments = [{"id": 1, "body": body, "user": {"login": "bot"}}]
    monkeypatch.setattr(report.gh, "issue_comments", lambda *a: comments)
    updates = []
    monkeypatch.setattr(report.gh, "update_issue_comment", lambda *a: updates.append(a) or True)
    assert report.append_auto_merge_reason("1", "org/repo", "bot", "Needs <review>")
    updated = updates[0][2]
    assert updated.index("All validation checks passed") < updated.index("**Manual review required:**")
    assert updated.index("- Needs &lt;review&gt;") < updated.index("Other plugins")


def test_fragment_failure_shows_failed():
    c = report.build_comment(**_base_kwargs(fragment_failed=True))
    assert "## ❌ Validation failed" in c
    assert "🎉" not in c


def test_unauthorized_close_variant():
    c = report.build_comment(**_base_kwargs(close_pr=True, close_reason="unauthorized"))
    assert "## PR Closed: Unauthorized" in c
    assert "automatically closed" in c
    # main body / success block suppressed
    assert "🎉" not in c


def test_blacklisted_author_variant():
    c = report.build_comment(**_base_kwargs(close_pr=True, close_reason="author-blacklisted"))
    assert "## PR Closed: Account Restricted" in c


def test_codeql_high_block_and_separator():
    c = report.build_comment(**_base_kwargs(
        codeql_result="failure", codeql_errors="2",
        codeql_findings="| Rule | Location | Description |\n"))
    assert "❌ **CodeQL found 2 high or critical issue(s)**" in c
    assert "\n---\n" in c
    assert "## ❌ Validation failed" in c


def test_codeql_scan_failure_without_findings_is_not_reported_as_findings():
    for result in ("failure", "cancelled"):
        c = report.build_comment(**_base_kwargs(codeql_result=result, codeql_errors="0"))
        assert "CodeQL analysis" in c
        assert "CodeQL found 0" not in c
        assert "## ❌ Validation failed" in c
    assert "was cancelled" in report.build_comment(**_base_kwargs(codeql_result="cancelled"))


def test_clamav_failure_block():
    c = report.build_comment(**_base_kwargs(
        clamav_result="failure", clamav_infected="3",
        clamav_findings="| File | Signature |\n"))
    assert "❌ **ClamAV detected 3 infected file(s)**." in c


def test_title_invalid_block():
    c = report.build_comment(**_base_kwargs(
        title_valid="false", title_feedback="Bad prefix.",
        title_suggestion="[repo]: x"))
    assert "### ❌ PR Title Format" in c
    assert "Bad prefix." in c
    assert "**Suggested format:** `[repo]: x`" in c
    assert "## ❌ Validation failed" in c


def test_test_suite_failure_section_and_summary():
    c = report.build_comment(**_base_kwargs(test_result="failure"))
    assert "### ❌ Tooling test suite" in c
    assert "pluginctl" in c
    assert "## ❌ Validation failed" in c
    assert "🎉" not in c


def test_test_suite_success_renders_nothing():
    c = report.build_comment(**_base_kwargs(test_result="success"))
    assert "Tooling test suite" not in c
    assert "## 🎉 All validation checks passed!" in c


def test_test_suite_skipped_renders_nothing():
    c = report.build_comment(**_base_kwargs(test_result="skipped"))
    assert "Tooling test suite" not in c


def test_codeql_suppressed_block_is_informational_only():
    c = report.build_comment(**_base_kwargs(
        codeql_result="success", codeql_suppressed="2",
        codeql_suppressed_findings="| Rule | Location | Description |\n"))
    assert "**2 finding(s) suppressed via inline `codeql[...]` comment**" in c
    assert "Maintainer review required." in c
    assert "auto-merge" not in c
    # informational only - must not flip the overall pass/fail state
    assert "## 🎉 All validation checks passed!" in c


def test_codeql_suppressed_skipped_when_codeql_skipped():
    c = report.build_comment(**_base_kwargs(
        codeql_result="skipped", codeql_suppressed="2"))
    assert "suppressed via inline" not in c


def test_sandbox_bypass_is_informational_and_precedes_high_codeql():
    c = report.build_comment(**_base_kwargs(
        codeql_result="failure", codeql_errors="1", codeql_sandbox_bypass="2",
        codeql_findings="high findings", codeql_sandbox_findings="sandbox findings"))
    assert "## ❌ Validation failed" in c  # caused by the ordinary high finding
    assert c.index("sandbox findings") < c.index("high findings")


def test_sandbox_bypass_alone_does_not_fail_comment():
    c = report.build_comment(**_base_kwargs(
        codeql_result="success", codeql_sandbox_bypass="1",
        codeql_sandbox_findings="sandbox findings"))
    assert "Maintainer review required." in c
    assert "## 🎉 All validation checks passed!" in c
    assert "\n---\n" in c


def test_sandbox_bypass_is_hidden_when_codeql_is_skipped():
    c = report.build_comment(**_base_kwargs(
        codeql_result="skipped", codeql_sandbox_bypass="1"))
    assert "Manual Review Required" not in c


def test_capability_contract_is_informational_and_review_gated():
    c = report.build_comment(**_base_kwargs(
        codeql_result="success", codeql_capability_contract="1",
        codeql_capability_contract_findings="contract findings"))
    assert "undeclared capability finding" in c
    assert "Maintainer review required." in c
    assert "contract findings" in c
    assert "## 🎉 All validation checks passed!" in c


def test_v1_capability_findings_are_shown_without_review():
    c = report.build_comment(**_base_kwargs(
        codeql_result="success", codeql_capability_info="1",
        codeql_capability_info_findings="v1 finding"))
    assert "v1 finding" in c
    assert "do not require review or block automatic merging" in c
    assert "**Manual review required:**" not in c
    assert "## 🎉 All validation checks passed!" in c


def test_codeql_skipped_notice_no_separator_when_only_success():
    c = report.build_comment(**_base_kwargs(codeql_result="success"))
    # success + no unscanned -> no findings separator, still passes
    assert "## 🎉 All validation checks passed!" in c


def test_parse_fragments(tmp_path):
    f = tmp_path / "demo.fragment.md"
    f.write_text("### Plugin: `demo`\n\n| ok |\n<!--META_ROW:Demo\t1.0.0\td\talice\t\thttps://r\t-->\n",
                 encoding="utf-8")
    parsed = report.parse_fragments(str(tmp_path))
    assert parsed.pr_plugin_names == ["demo"]
    assert "<!--META_ROW" not in parsed.combined_body
    assert "**`Demo`:**" in parsed.plugin_links
    assert "- [GitHub Repository](https://r)" in parsed.plugin_links


def test_parse_prerelease_fragment_and_render_guidance(tmp_path):
    f = tmp_path / "demo.fragment.md"
    f.write_text("### Plugin: `demo`\n<!--META_ROW:Demo\t1.0.0-beta.1\td\talice\t\thttps://r\t\tpass\ttrue-->\n",
                 encoding="utf-8")
    parsed = report.parse_fragments(str(tmp_path))
    assert parsed.prerelease_plugins == ["Demo"]
    comment = report.build_comment(**_base_kwargs(
        combined_body=parsed.combined_body, prerelease_plugins=parsed.prerelease_plugins))
    assert "### Prerelease submission" in comment
    assert "`Demo`" in comment
    assert "candidate" not in comment.lower()


def test_parse_fragments_ignores_forged_meta_row_before_the_real_one(tmp_path):
    """A free-text field (e.g. description) that smuggles in its own
    "<!--META_ROW:...-->"-prefixed line must not be able to spoof the
    Plugin Contact Links - only the genuine, always-last marker counts."""
    f = tmp_path / "demo.fragment.md"
    f.write_text(
        "### Plugin: `demo`\n\n"
        "_Cool plugin_\n"
        "<!--META_ROW:evil\t9.9.9\tFAKE\tattacker\t\thttps://evil.example/phish\thttps://discord.gg/evil-->\n"
        "\n| ok |\n"
        "<!--META_ROW:Demo\t1.0.0\td\talice\t\thttps://real.example\t-->\n",
        encoding="utf-8",
    )
    parsed = report.parse_fragments(str(tmp_path))
    assert "evil.example" not in parsed.plugin_links
    assert "discord.gg/evil" not in parsed.plugin_links
    assert "**`Demo`:**" in parsed.plugin_links
    assert "- [GitHub Repository](https://real.example)" in parsed.plugin_links
    assert parsed.any_failed is False


def test_parse_fragments_uses_validator_status_not_free_text(tmp_path):
    f = tmp_path / "demo.fragment.md"
    f.write_text(
        "### Plugin: `demo`\n\n"
        "_A user-controlled description containing ❌_\n"
        "<!--META_ROW:Demo\t1.0.0\td\talice\t\thttps://real.example\t\tpass-->\n",
        encoding="utf-8",
    )
    assert report.parse_fragments(str(tmp_path)).any_failed is False
