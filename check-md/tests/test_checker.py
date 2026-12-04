"""
test_checker.py — Tests for MarkdownChecker.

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

import tempfile
from pathlib import Path

import pytest

from check_md.checker import MarkdownChecker
from check_md.config import CheckMdConfig, RuleConfig
from check_md.models import Severity
from check_md.rules import (
    Rule1SemanticHeadings,
    Rule2BlockSeparation,
    RuleDollarMathCollision,
)


@pytest.fixture
def checker() -> MarkdownChecker:
    """Create checker instance with all rules."""
    return MarkdownChecker()


class TestMarkdownChecker:
    """Test suite for MarkdownChecker."""

    def test_check_file_returns_file_result(self, checker: MarkdownChecker) -> None:
        """Should return FileResult with violations."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("Text\n")
            f.write("- List without blank line\n")
            temp_path = f.name

        try:
            result = checker.check_file(temp_path)

            assert result.file_path == temp_path
            assert result.total_lines == 2
            assert result.has_violations
            assert result.error_count > 0
        finally:
            Path(temp_path).unlink()

    def test_check_file_counts_violations(self, checker: MarkdownChecker) -> None:
        """Should correctly count errors and warnings."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            # Write content with known violations
            f.write("\n")  # Blank line to make next line flagged
            f.write("**Bold Label:**\n")  # ERROR: Rule 1 (standalone bold after blank)
            f.write("- List item\n")  # ERROR: Rule 2
            temp_path = f.name

        try:
            result = checker.check_file(temp_path)

            assert result.error_count == 2  # Rule 1 + Rule 2
            assert result.warning_count == 0  # No warnings
        finally:
            Path(temp_path).unlink()

    def test_check_file_raises_on_missing_file(self, checker: MarkdownChecker) -> None:
        """Should raise FileNotFoundError for missing files."""
        with pytest.raises(FileNotFoundError):
            checker.check_file("/nonexistent/file.md")

    def test_check_file_raises_on_non_markdown(self, checker: MarkdownChecker) -> None:
        """Should raise ValueError for non-Markdown files."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="Not a Markdown file"):
                checker.check_file(temp_path)
        finally:
            Path(temp_path).unlink()

    def test_check_file_sorts_violations_by_line(self, checker: MarkdownChecker) -> None:
        """Should return violations sorted by line number."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("Text\n")
            f.write("- List 1\n")  # Line 2: violation
            f.write("\n")
            f.write("Text\n")
            f.write("- List 2\n")  # Line 5: violation
            temp_path = f.name

        try:
            result = checker.check_file(temp_path)

            # Should be sorted by line number
            for i in range(len(result.violations) - 1):
                assert result.violations[i].line_number <= result.violations[i + 1].line_number
        finally:
            Path(temp_path).unlink()

    def test_check_files_handles_multiple_files(self, checker: MarkdownChecker) -> None:
        """Should check multiple files and return list of results."""
        temp_files = []

        try:
            # Create two temp files
            for i in range(2):
                with tempfile.NamedTemporaryFile(
                    mode="w", suffix=".md", delete=False
                ) as f:
                    f.write(f"File {i}\n")
                    f.write("- List item\n")
                    temp_files.append(f.name)

            results = checker.check_files(temp_files)

            assert len(results) == 2
            assert all(r.has_violations for r in results)
        finally:
            for path in temp_files:
                Path(path).unlink()

    def test_check_files_skips_invalid_files(
        self, checker: MarkdownChecker, capsys: pytest.CaptureFixture
    ) -> None:
        """Should skip invalid files and continue with others."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("Valid file\n")
            valid_file = f.name

        try:
            # Mix valid and invalid files
            files = ["/nonexistent.md", valid_file]
            results = checker.check_files(files)

            # Should only have result for valid file
            assert len(results) == 1
            assert results[0].file_path == valid_file

            # Should print warning
            captured = capsys.readouterr()
            assert "Warning" in captured.out
        finally:
            Path(valid_file).unlink()

    def test_check_file_handles_empty_file(self, checker: MarkdownChecker) -> None:
        """Should handle empty markdown files."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            temp_path = f.name  # Empty file

        try:
            result = checker.check_file(temp_path)

            assert result.total_lines == 0
            assert not result.has_violations
        finally:
            Path(temp_path).unlink()

    def test_check_file_handles_clean_markdown(self, checker: MarkdownChecker) -> None:
        """Should return no violations for properly formatted markdown."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("# Heading\n")
            f.write("\n")
            f.write("Some text here.\n")
            f.write("\n")
            f.write("- List item 1\n")
            f.write("- List item 2\n")
            temp_path = f.name

        try:
            result = checker.check_file(temp_path)

            assert not result.has_violations
            assert result.error_count == 0
            assert result.warning_count == 0
        finally:
            Path(temp_path).unlink()

    def test_check_file_handles_unicode(self, checker: MarkdownChecker) -> None:
        """Should handle markdown files with unicode characters."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".md", delete=False, encoding="utf-8"
        ) as f:
            f.write("# Heading with émojis 🎉\n")
            f.write("\n")
            f.write("Text with ñoñ-ÂSCII çhäracters.\n")
            temp_path = f.name

        try:
            result = checker.check_file(temp_path)

            # Should not crash
            assert isinstance(result.violations, list)
        finally:
            Path(temp_path).unlink()

    def test_rules_no_adr_008_references(self, checker: MarkdownChecker) -> None:
        """Should ensure that no loaded rules contain references to the obsolete 'ADR 008'."""
        for rule in checker.rules:
            # Check rule descriptions and docstrings
            rule_id = rule.rule_id
            description = rule.description or ""
            docstring = rule.__doc__ or ""

            assert "ADR 008" not in description, f"Rule {rule_id} description contains 'ADR 008'"
            assert "ADR-008" not in description, f"Rule {rule_id} description contains 'ADR-008'"
            assert "ADR 008" not in docstring, f"Rule {rule_id} docstring contains 'ADR 008'"
            assert "ADR-008" not in docstring, f"Rule {rule_id} docstring contains 'ADR-008'"


class TestMarkdownCheckerConfig:
    """Tests for CheckMdConfig integration in MarkdownChecker."""

    ALL_FIVE_VIOLATIONS_MD = (
        "# Title\n"
        "\n"
        "**Author:** Jane Doe\n"  # Rule 5
        "**Date:** 2026-12-02\n"
        "\n"
        "**Pseudo Heading**\n"  # Rule 1
        "\n"
        "Paragraph text\n"
        "- List without blank line\n"  # Rule 2
        "\n"
        "### Skipped Level 2\n"  # Rule 3
        "\n"
        # Placed last: per CommonMark Section 4.5, a malformed nested 3-backtick
        # block leaves the trailing fence open until EOF.
        "```markdown\n"  # Rule 4
        "```python\n"
        "print('hi')\n"
        "```\n"
        "```\n"
    )

    def test_config_none_preserves_default_behavior(self, tmp_path: Path) -> None:
        """MarkdownChecker(config=None) should run all 5 rules at Severity.ERROR."""
        md_file = tmp_path / "doc.md"
        md_file.write_text(self.ALL_FIVE_VIOLATIONS_MD, encoding="utf-8")

        checker = MarkdownChecker(config=None)
        result = checker.check_file(md_file)

        rule_ids = {v.rule_id for v in result.violations}
        assert rule_ids == {
            "ADR-002-R1",
            "ADR-002-R2",
            "ADR-002-R3",
            "ADR-002-R4",
            "ADR-002-R5",
        }
        assert all(v.severity == Severity.ERROR for v in result.violations)
        assert result.error_count == len(result.violations)
        assert result.warning_count == 0
        assert result.info_count == 0

    def test_config_disables_rule_2_while_keeping_other_rules(self, tmp_path: Path) -> None:
        """Disabling rule_2 via dict config should suppress ADR-002-R2 only."""
        md_file = tmp_path / "doc.md"
        md_file.write_text(
            "# Title\n\n**Pseudo Heading**\n\nParagraph\n- Missing blank line\n",
            encoding="utf-8",
        )
        config = CheckMdConfig(rules={"rule_2": RuleConfig(enabled=False)})

        checker = MarkdownChecker(config=config)
        result = checker.check_file(md_file)

        rule_ids = [v.rule_id for v in result.violations]
        assert "ADR-002-R2" not in rule_ids
        assert "ADR-002-R1" in rule_ids

    @pytest.mark.parametrize(
        ("config_key", "disabled_rule_id"),
        [
            ("rule_1", "ADR-002-R1"),
            ("rule_2", "ADR-002-R2"),
            ("rule_3", "ADR-002-R3"),
            ("rule_4", "ADR-002-R4"),
            ("rule_5", "ADR-002-R5"),
            ("ADR-002-R1", "ADR-002-R1"),
            ("ADR-002-R3", "ADR-002-R3"),
            ("ADR-002-R5", "ADR-002-R5"),
        ],
    )
    def test_config_disables_each_rule_via_short_key_or_full_id(
        self, tmp_path: Path, config_key: str, disabled_rule_id: str
    ) -> None:
        """Disabling any rule via short key or full ID should suppress only that rule."""
        md_file = tmp_path / "doc.md"
        md_file.write_text(self.ALL_FIVE_VIOLATIONS_MD, encoding="utf-8")
        config_path = tmp_path / ".check-md.yml"
        config_path.write_text(f"rules:\n  {config_key}: false\n", encoding="utf-8")
        config = CheckMdConfig.load(config_path)

        checker = MarkdownChecker(config=config)
        result = checker.check_file(md_file)

        found_ids = {v.rule_id for v in result.violations}
        assert disabled_rule_id not in found_ids
        expected_remaining = {
            "ADR-002-R1",
            "ADR-002-R2",
            "ADR-002-R3",
            "ADR-002-R4",
            "ADR-002-R5",
        } - {disabled_rule_id}
        assert found_ids == expected_remaining

    def test_config_applies_warning_and_info_severities(self, tmp_path: Path) -> None:
        """Configured warning and info severities should propagate to FileResult counts."""
        md_file = tmp_path / "doc.md"
        md_file.write_text(
            "# Title\n"
            "\n"
            "**Pseudo Heading**\n"  # Rule 1 -> error (default)
            "\n"
            "Paragraph\n"
            "- List without blank\n"  # Rule 2 -> warning
            "\n"
            "### Skipped Level 2\n",  # Rule 3 -> info
            encoding="utf-8",
        )
        config = CheckMdConfig(
            rules={
                "rule_2": RuleConfig(enabled=True, severity="warning"),
                "rule_3": RuleConfig(enabled=True, severity="info"),
            }
        )

        checker = MarkdownChecker(config=config)
        result = checker.check_file(md_file)

        by_rule = {v.rule_id: v.severity for v in result.violations}
        assert by_rule == {
            "ADR-002-R1": Severity.ERROR,
            "ADR-002-R2": Severity.WARNING,
            "ADR-002-R3": Severity.INFO,
        }
        assert result.error_count == 1
        assert result.warning_count == 1
        assert result.info_count == 1

    def test_explicit_rules_with_config_applies_filtering_without_mutating_caller_rules(
        self, tmp_path: Path
    ) -> None:
        """Passing explicit rules alongside config should filter and set severity safely."""
        md_file = tmp_path / "doc.md"
        md_file.write_text(
            "# Title\n\n**Pseudo Heading**\n\nParagraph\n- Missing blank\n",
            encoding="utf-8",
        )
        rule1 = Rule1SemanticHeadings()
        rule2 = Rule2BlockSeparation()
        config = CheckMdConfig(
            rules={
                "rule_1": RuleConfig(enabled=True, severity="warning"),
                "rule_2": RuleConfig(enabled=False),
            }
        )

        checker = MarkdownChecker(rules=[rule1, rule2], config=config)
        result = checker.check_file(md_file)

        assert len(result.violations) == 1
        assert result.violations[0].rule_id == "ADR-002-R1"
        assert result.violations[0].severity == Severity.WARNING
        assert rule1.severity == Severity.ERROR, "caller-provided rule instance must not be mutated"

    def test_default_checker_runs_math_rule_at_warning_severity(
        self, tmp_path: Path
    ) -> None:
        """Default MarkdownChecker should include MD-MATH-001 at Severity.WARNING."""
        md_file = tmp_path / "pricing.md"
        md_file.write_text(
            "# Pricing\n\n- Frictionless $1/mo & $10/yr pricing\n",
            encoding="utf-8",
        )

        checker = MarkdownChecker()
        result = checker.check_file(md_file)

        assert len(result.violations) == 1
        assert result.violations[0].rule_id == "MD-MATH-001"
        assert result.violations[0].severity == Severity.WARNING
        assert result.warning_count == 1
        assert result.error_count == 0

    def test_config_applies_math_rule_options_without_mutating_caller_rule(
        self, tmp_path: Path
    ) -> None:
        """Config options (currency_detection, flavor_target) must apply safely."""
        md_file = tmp_path / "doc.md"
        md_file.write_text(
            "# Note\n\nSymbol $ foo $ and range $10 to $20.\n",
            encoding="utf-8",
        )
        cfg_path = tmp_path / ".check-md.yml"
        cfg_path.write_text(
            """
rules:
  no-unescaped-dollar-math-collision:
    enabled: true
    currency_detection: false
    flavor_target: katex
""",
            encoding="utf-8",
        )
        config = CheckMdConfig.load(cfg_path)
        caller_rule = RuleDollarMathCollision()

        checker = MarkdownChecker(rules=[caller_rule], config=config)
        result = checker.check_file(md_file)

        assert len(result.violations) == 1
        assert result.violations[0].rule_id == "MD-MATH-001"
        assert result.violations[0].severity == Severity.WARNING
        assert caller_rule.currency_detection is True
        assert caller_rule.flavor_target == "github"

    def test_default_checker_runs_date_rule_at_error_severity(self, tmp_path: Path) -> None:
        """Default MarkdownChecker should include MD-DATE-001 at Severity.ERROR."""
        md_file = tmp_path / "doc.md"
        md_file.write_text("# Doc\n\n**Date:** August 27, 2026\n", encoding="utf-8")

        checker = MarkdownChecker()
        result = checker.check_file(md_file)

        assert len(result.violations) == 1
        assert result.violations[0].rule_id == "MD-DATE-001"
        assert result.violations[0].severity == Severity.ERROR
        assert result.error_count == 1
        assert result.warning_count == 0

    def test_config_controls_date_rule_enablement_and_severity(self, tmp_path: Path) -> None:
        """Config via iso-date-format should control MD-DATE-001 enablement and severity."""
        md_file = tmp_path / "doc.md"
        md_file.write_text("# Doc\n\n**Date:** August 27, 2026\n", encoding="utf-8")

        disabled_cfg = CheckMdConfig(rules={"iso-date-format": RuleConfig(enabled=False)})
        disabled_result = MarkdownChecker(config=disabled_cfg).check_file(md_file)
        assert disabled_result.violations == []

        warn_cfg = CheckMdConfig(
            rules={"iso-date-format": RuleConfig(enabled=True, severity="warning")}
        )
        warn_result = MarkdownChecker(config=warn_cfg).check_file(md_file)
        assert len(warn_result.violations) == 1
        assert warn_result.violations[0].rule_id == "MD-DATE-001"
        assert warn_result.violations[0].severity == Severity.WARNING
        assert warn_result.warning_count == 1
        assert warn_result.error_count == 0


