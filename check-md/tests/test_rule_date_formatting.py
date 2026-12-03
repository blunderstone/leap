"""
test_rule_date_formatting.py — Tests for MD-DATE-001: ISO 8601 Date Formatting.

Author: F. Andy Seidl (https://www.linkedin.com/in/faseidl/)

Copyright 2026 Blunderstone LLC

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
"""

import pytest

from check_md.formatting import format_rule_id_for_display
from check_md.models import LineContext, Severity
from check_md.rules import RuleDateFormatting

CANONICAL_LABELS = [
    "Date",
    "Last Updated",
    "Date Created",
    "Date Started",
    "Date Completed",
    "Updated",
    "Created",
]


@pytest.fixture
def rule() -> RuleDateFormatting:
    """Create default MD-DATE-001 rule instance."""
    return RuleDateFormatting()


class TestRuleMetadataAndDiagnostics:
    """Tests for MD-DATE-001 metadata, severity handling, and diagnostic output."""

    def test_default_metadata(self, rule: RuleDateFormatting) -> None:
        """Rule should expose canonical ID MD-DATE-001 and default ERROR severity."""
        assert rule.rule_id == "MD-DATE-001"
        assert rule.severity == Severity.ERROR
        assert rule.description

    @pytest.mark.parametrize("severity", [Severity.ERROR, Severity.WARNING, Severity.INFO])
    def test_custom_severity_attached_to_violations(self, severity: Severity) -> None:
        """Emitted violations should carry the configured severity."""
        custom_rule = RuleDateFormatting(severity=severity)
        violations = custom_rule.check_file(["**Date:** August 27, 2026"])

        assert len(violations) == 1
        assert violations[0].rule_id == "MD-DATE-001"
        assert violations[0].severity == severity
        assert violations[0].line_number == 1

    def test_rule_id_display_formatting(self, rule: RuleDateFormatting) -> None:
        """MD-DATE-001 should render cleanly as [MD-DATE-001] across display utilities."""
        assert format_rule_id_for_display("MD-DATE-001") == "MD-DATE-001"

        violations = rule.check_file(["**Date:** August 27, 2026"])
        assert len(violations) == 1
        rendered = str(violations[0])
        assert "[MD-DATE-001]" in rendered
        assert "ERROR" in rendered

    def test_diagnostic_message_context_and_fix_hint(self, rule: RuleDateFormatting) -> None:
        """Violations should include informative message, context, and actionable fix_hint."""
        violations = rule.check_file(["**Date:** Thursday, August 27, 2026<br>"])

        assert len(violations) == 1
        violation = violations[0]
        assert "YYYY-MM-DD" in violation.message or "ISO 8601" in violation.message
        assert "Thursday, August 27, 2026" in violation.context
        assert violation.fix_hint is not None
        assert "YYYY-MM-DD" in violation.fix_hint or "ISO 8601" in violation.fix_hint


class TestValidIso8601Dates:
    """Tests that valid ISO 8601 dates across supported labels and syntaxes pass."""

    @pytest.mark.parametrize("label", CANONICAL_LABELS)
    @pytest.mark.parametrize(
        "template",
        [
            "**{label}:** 2026-08-27",
            "**{label}**: 2026-08-27",
            "{label}: 2026-08-27",
            "**{label}:** 2026-08-27<br>",
            "**{label}:** 2026-08-27<br/>",
            "**{label}:** 2026-08-27<br />",
            "**{label}:** 2026-08-27 <br>",
        ],
    )
    def test_all_canonical_labels_and_syntaxes_pass(
        self, rule: RuleDateFormatting, label: str, template: str
    ) -> None:
        """All seven canonical labels with valid ISO 8601 dates must pass."""
        line = template.format(label=label)
        assert rule.check_file([line]) == []

    @pytest.mark.parametrize(
        "line",
        [
            "**Date:** 2024-02-29",
            "**Date:** 2000-02-29",
            "**Date:** 2026-01-01\n",
            "**Date:** 2026-12-31<br>\r\n",
            "- **Date:** 2026-08-27",
            "* **Last Updated:** 2026-08-27",
        ],
    )
    def test_leap_days_line_endings_and_list_metadata_pass(
        self, rule: RuleDateFormatting, line: str
    ) -> None:
        """Valid leap days, CRLF/LF endings, and list-item metadata must pass."""
        assert rule.check_file([line]) == []

    def test_yaml_frontmatter_valid_iso_date_passes(self, rule: RuleDateFormatting) -> None:
        """Valid ISO 8601 date keys inside YAML frontmatter must pass."""
        lines = [
            "---",
            "Title: Sample Guide",
            "Date: 2026-12-03",
            "Last Updated: 2026-12-03",
            "---",
            "",
            "# Heading",
        ]
        assert rule.check_file(lines) == []


class TestPlaceholdersAndEmptyValues:
    """Tests that template placeholders and empty metadata values produce zero false positives."""

    @pytest.mark.parametrize(
        "line",
        [
            "**Date:** [YYYY-MM-DD]",
            "**Date:** [YYYY-MM-DD]<br>",
            "**Date**: [YYYY-MM-DD]",
            "Date: [YYYY-MM-DD]",
            "**Last Updated:** [Date]",
            "**Date Created:** <YYYY-MM-DD>",
            "**Date Started:** YYYY-MM-DD",
            "**Date Completed:** YYYY-MM-DD<br />",
            "**Date:**",
            "**Date:**   ",
            "**Date:** <br>",
            "**Date:**<br>",
            "Date:",
            "Updated:   ",
        ],
    )
    def test_placeholders_and_empty_values_pass(
        self, rule: RuleDateFormatting, line: str
    ) -> None:
        """Standard template placeholders and empty values must not be flagged."""
        assert rule.check_file([line]) == []


class TestIgnoredContexts:
    """Tests that code blocks, mid-sentence prose, and unrelated labels are ignored."""

    def test_fenced_backtick_code_block_ignored(self, rule: RuleDateFormatting) -> None:
        """Non-compliant dates inside triple-backtick code blocks must be ignored."""
        lines = [
            "```markdown",
            "**Date:** August 27, 2026",
            "Last Updated: 08/27/2026",
            "```",
        ]
        assert rule.check_file(lines) == []

    def test_nested_four_backtick_code_block_ignored(self, rule: RuleDateFormatting) -> None:
        """Outer 4-backtick block containing inner 3-backtick fences must remain ignored."""
        lines = [
            "````markdown",
            "```markdown",
            "**Date:** August 27, 2026",
            "```",
            "**Date:** Thursday, August 27, 2026",
            "````",
        ]
        assert rule.check_file(lines) == []

    def test_fenced_tilde_code_block_ignored(self, rule: RuleDateFormatting) -> None:
        """Tilde-fenced code blocks (~~~ and ~~~~) must be ignored."""
        lines = [
            "~~~markdown",
            "**Date:** August 27, 2026",
            "~~~",
            "",
            "~~~~markdown",
            "~~~",
            "Date: 08/27/2026",
            "~~~",
            "~~~~",
        ]
        assert rule.check_file(lines) == []

    def test_indented_code_block_four_spaces_and_tab_ignored(
        self, rule: RuleDateFormatting
    ) -> None:
        """Indented code blocks after blank lines or start of file must be ignored."""
        lines = [
            "    **Date:** August 27, 2026",
            "    Updated: 08/27/2026",
            "",
            "Normal paragraph.",
            "",
            "\tDate: October 2025",
        ]
        assert rule.check_file(lines) == []

    def test_violation_after_code_block_closes_is_still_detected(
        self, rule: RuleDateFormatting
    ) -> None:
        """Metadata lines following a closed fenced or indented code block must be checked."""
        lines = [
            "```markdown",
            "**Date:** August 27, 2026",
            "```",
            "",
            "**Date:** August 27, 2026",
        ]
        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].line_number == 5

    @pytest.mark.parametrize(
        "line",
        [
            "Please note Date: August 27, 2026 in your calendar.",
            "The field Updated: October 2025 appears in legacy exports.",
            "See the header **Date:** August 27, 2026 as a bad example in prose.",
            "Records marked Created: 08/27/2026 were migrated last quarter.",
        ],
    )
    def test_mid_sentence_prose_mentions_ignored(
        self, rule: RuleDateFormatting, line: str
    ) -> None:
        """Free-form prose lines mentioning Date:/Updated: mid-sentence must pass."""
        assert rule.check_file([line]) == []

    @pytest.mark.parametrize(
        "line",
        [
            "**Author:** August Smith<br>",
            "**Status:** October 2025",
            "**Release Date:** August 27, 2026",
            "Title: Q3 2026 Planning",
        ],
    )
    def test_unrelated_metadata_labels_ignored(
        self, rule: RuleDateFormatting, line: str
    ) -> None:
        """Non-date or non-canonical labels must not trigger MD-DATE-001."""
        assert rule.check_file([line]) == []


class TestNonCompliantDateDetection:
    """Tests that non-ISO, ambiguous, partial, and invalid calendar dates are flagged."""

    @pytest.mark.parametrize(
        "bad_date",
        [
            "August 27, 2026",
            "Thursday, August 27, 2026",
            "Aug 27, 2026",
            "27 August 2026",
            "27-Aug-2026",
            "August 27th, 2026",
        ],
    )
    def test_flags_natural_language_english_dates(
        self, rule: RuleDateFormatting, bad_date: str
    ) -> None:
        """Natural-language English date formats must be flagged."""
        violations = rule.check_file([f"**Date:** {bad_date}"])

        assert len(violations) == 1
        assert violations[0].rule_id == "MD-DATE-001"
        assert violations[0].line_number == 1

    @pytest.mark.parametrize(
        "bad_date",
        [
            "08/27/2026",
            "27-08-2026",
            "27/08/2026",
            "2026/08/27",
            "2026.08.27",
            "2026-8-7",
        ],
    )
    def test_flags_numeric_alternative_formats(
        self, rule: RuleDateFormatting, bad_date: str
    ) -> None:
        """Non-ISO numeric formats and unpadded ISO dates must be flagged."""
        violations = rule.check_file([f"**Date:** {bad_date}"])

        assert len(violations) == 1
        assert violations[0].rule_id == "MD-DATE-001"
        assert violations[0].line_number == 1

    @pytest.mark.parametrize("bad_date", ["01/02/2026", "02-01-2026", "03.04.2026"])
    def test_flags_ambiguous_numeric_dates(
        self, rule: RuleDateFormatting, bad_date: str
    ) -> None:
        """Ambiguous numeric dates (both components <= 12) must be flagged."""
        violations = rule.check_file([f"**Date:** {bad_date}"])

        assert len(violations) == 1
        assert violations[0].rule_id == "MD-DATE-001"
        assert violations[0].line_number == 1

    @pytest.mark.parametrize(
        "bad_date",
        [
            "October 2025",
            "October 2025 (updated 2025-11-07)",
            "Q3 2026",
        ],
    )
    def test_flags_partial_and_annotated_dates(
        self, rule: RuleDateFormatting, bad_date: str
    ) -> None:
        """Partial or annotated date values must be flagged."""
        violations = rule.check_file([f"**Last Updated:** {bad_date}"])

        assert len(violations) == 1
        assert violations[0].rule_id == "MD-DATE-001"
        assert violations[0].line_number == 1

    @pytest.mark.parametrize(
        "invalid_iso",
        [
            "2026-02-30",
            "2025-02-29",
            "1900-02-29",
            "2026-13-01",
            "2026-00-10",
            "2026-04-31",
        ],
    )
    def test_flags_invalid_gregorian_calendar_dates(
        self, rule: RuleDateFormatting, invalid_iso: str
    ) -> None:
        """Structurally YYYY-MM-DD strings that are invalid calendar dates must be flagged."""
        violations = rule.check_file([f"**Date:** {invalid_iso}"])

        assert len(violations) == 1
        assert violations[0].rule_id == "MD-DATE-001"
        assert violations[0].line_number == 1
        assert "invalid" in violations[0].message.lower()

    @pytest.mark.parametrize("label", CANONICAL_LABELS)
    @pytest.mark.parametrize(
        "template",
        [
            "**{label}:** August 27, 2026",
            "**{label}**: August 27, 2026<br>",
            "{label}: August 27, 2026<br />",
            "- **{label}:** August 27, 2026",
        ],
    )
    def test_flags_all_canonical_labels_and_syntaxes(
        self, rule: RuleDateFormatting, label: str, template: str
    ) -> None:
        """All seven canonical labels in supported formats must detect bad dates."""
        line = template.format(label=label)
        violations = rule.check_file([line])

        assert len(violations) == 1
        assert violations[0].rule_id == "MD-DATE-001"

    def test_flags_non_compliant_yaml_frontmatter_date(
        self, rule: RuleDateFormatting
    ) -> None:
        """Non-compliant date inside YAML frontmatter must be flagged."""
        lines = [
            "---",
            "Title: Sample Guide",
            "Date: August 27, 2026",
            "---",
        ]
        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].line_number == 3

    def test_multiline_document_reports_exact_line_numbers(
        self, rule: RuleDateFormatting
    ) -> None:
        """Multiple violations across a document should report accurate 1-indexed line numbers."""
        lines = [
            "# Document Title",
            "",
            "**Author:** F. Andy Seidl<br>",
            "**Date:** August 27, 2026<br>",
            "**Last Updated:** 2026-12-03<br>",
            "**Date Created:** 08/27/2026",
            "",
            "```markdown",
            "**Date:** October 2025",
            "```",
            "",
            "**Date Completed:** 2026-02-30",
        ]
        violations = rule.check_file(lines)

        assert [v.line_number for v in violations] == [4, 6, 12]

    def test_check_line_direct_invocation(self, rule: RuleDateFormatting) -> None:
        """check_line() should validate a single LineContext and honor in_code_block."""
        outside = LineContext(
            line_number=3,
            line="**Date:** August 27, 2026",
            in_code_block=False,
        )
        inside = LineContext(
            line_number=4,
            line="**Date:** August 27, 2026",
            in_code_block=True,
        )

        outside_violations = rule.check_line(outside)
        assert len(outside_violations) == 1
        assert outside_violations[0].line_number == 3
        assert rule.check_line(inside) == []
