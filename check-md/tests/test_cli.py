"""
test_cli.py — Tests for CLI functionality.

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

import json
import subprocess
from pathlib import Path
from typing import List

import pytest
import typer
from typer.testing import CliRunner

from check_md.cli import (
    app,
    find_markdown_files,
    format_github_output,
    format_json_output,
    format_score_report,
    format_text_output,
)
from check_md.formatting import format_rule_id_for_display
from check_md.models import FileResult, Severity, Violation

runner = CliRunner()


class TestFindMarkdownFiles:
    """Test markdown file discovery."""

    def test_finds_single_file(self, tmp_path: Path) -> None:
        """Should find a single markdown file."""
        md_file = tmp_path / "test.md"
        md_file.write_text("# Test")

        files = find_markdown_files([str(md_file)], None, None)

        assert len(files) == 1
        assert files[0] == md_file

    def test_finds_directory_recursively(self, tmp_path: Path) -> None:
        """Should find all markdown files in directory recursively."""
        (tmp_path / "file1.md").write_text("# File 1")
        (tmp_path / "file2.md").write_text("# File 2")
        subdir = tmp_path / "subdir"
        subdir.mkdir()
        (subdir / "file3.md").write_text("# File 3")
        (tmp_path / "other.txt").write_text("Not markdown")

        files = find_markdown_files([str(tmp_path)], None, None)

        assert len(files) == 3
        assert all(f.suffix == ".md" for f in files)

    def test_applies_include_filter(self, tmp_path: Path) -> None:
        """Should include only files matching pattern."""
        (tmp_path / "feature1.md").write_text("# Feature 1")
        (tmp_path / "feature2.md").write_text("# Feature 2")
        (tmp_path / "other.md").write_text("# Other")

        files = find_markdown_files([str(tmp_path)], "**/feature*.md", None)

        assert len(files) == 2
        assert all("feature" in f.name for f in files)

    def test_applies_exclude_filter(self, tmp_path: Path) -> None:
        """Should exclude files matching pattern."""
        (tmp_path / "keep1.md").write_text("# Keep 1")
        (tmp_path / "keep2.md").write_text("# Keep 2")
        (tmp_path / "skip.md").write_text("# Skip")

        files = find_markdown_files([str(tmp_path)], None, ["**/skip.md"])

        assert len(files) == 2
        assert all("skip" not in f.name for f in files)

    def test_applies_multiple_exclude_patterns(self, tmp_path: Path) -> None:
        """Should exclude files matching multiple distinct patterns via CLI."""
        # Create structure with two different exclusion areas
        (tmp_path / "keep.md").write_text("# Keep")

        # Feature dir to exclude
        feature_dir = tmp_path / "kb" / "feature" / "test"
        feature_dir.mkdir(parents=True)
        (feature_dir / "goals.md").write_text("# Goals")

        # Build dir to exclude (different pattern)
        build_dir = tmp_path / "build"
        build_dir.mkdir()
        (build_dir / "generated.md").write_text("# Generated")

        # Both should be excluded when passing multiple --exclude patterns
        files = find_markdown_files(
            [str(tmp_path)],
            None,
            ["**/kb/feature/**", "**/build/**"]
        )

        assert len(files) == 1
        assert files[0].name == "keep.md"

    def test_doublestar_pattern_matches_at_any_depth(self, tmp_path: Path) -> None:
        """Should support gitignore-style ** patterns that match at any depth."""
        # Create nested structure
        (tmp_path / "keep.md").write_text("# Keep")

        # Top-level feature dir
        feature_dir = tmp_path / "kb" / "feature" / "test"
        feature_dir.mkdir(parents=True)
        (feature_dir / "goals.md").write_text("# Goals")

        # Module-level feature dir (one level deep)
        module_feature_dir = tmp_path / "mymodule" / "kb" / "feature" / "test"
        module_feature_dir.mkdir(parents=True)
        (module_feature_dir / "plan.md").write_text("# Plan")

        # Deeper nested feature dir (two levels deep)
        deep_feature_dir = tmp_path / "some" / "deep" / "kb" / "feature" / "test"
        deep_feature_dir.mkdir(parents=True)
        (deep_feature_dir / "notes.md").write_text("# Notes")

        # Single pattern **/kb/feature/** should match at ANY depth (including zero)
        files = find_markdown_files(
            [str(tmp_path)],
            None,
            ["**/kb/feature/**"]
        )

        assert len(files) == 1
        assert files[0].name == "keep.md"

    def test_handles_glob_pattern(self, tmp_path: Path) -> None:
        """Should handle glob patterns."""
        (tmp_path / "test1.md").write_text("# Test 1")
        (tmp_path / "test2.md").write_text("# Test 2")
        (tmp_path / "other.md").write_text("# Other")

        # Use relative glob pattern from tmp_path
        import os
        old_cwd = os.getcwd()
        try:
            os.chdir(tmp_path)
            files = find_markdown_files(["test*.md"], None, None)
            assert len(files) == 2
        finally:
            os.chdir(old_cwd)


class TestFormatJsonOutput:
    """Test JSON output formatting."""

    def test_formats_single_violation(self) -> None:
        """Should format single violation as JSON."""
        violation = Violation(
            rule_id="TEST-R1",
            line_number=42,
            severity=Severity.ERROR,
            message="Test message",
            context="Test context",
            fix_hint="Test fix",
        )
        result = FileResult(
            file_path="test.md",
            violations=[violation],
            total_lines=100,
        )

        output = format_json_output([result])
        data = json.loads(output)

        assert len(data) == 1
        assert data[0]["file"] == "test.md"
        assert data[0]["line"] == 42
        assert data[0]["rule"] == "Rule 1"
        assert data[0]["severity"] == "error"
        assert data[0]["message"] == "Test message"

    def test_formats_multiple_violations(self) -> None:
        """Should format multiple violations as JSON array."""
        violations = [
            Violation("R1", 1, Severity.ERROR, "Msg 1", "Ctx 1", "Fix 1"),
            Violation("R2", 2, Severity.WARNING, "Msg 2", "Ctx 2", "Fix 2"),
        ]
        result = FileResult("test.md", violations, 100)

        output = format_json_output([result])
        data = json.loads(output)

        assert len(data) == 2
        assert data[0]["rule"] == "Rule 1"
        assert data[1]["rule"] == "Rule 2"

    def test_formats_empty_results(self) -> None:
        """Should format empty results as empty JSON array."""
        output = format_json_output([])
        data = json.loads(output)

        assert data == []


class TestFormatRuleId:
    """Test rule ID formatting for user-friendly display."""

    def test_formats_adr_002_r1(self) -> None:
        """Should format ADR-002-R1 as Rule 1."""
        result = format_rule_id_for_display("ADR-002-R1")
        assert result == "Rule 1"

    def test_formats_adr_002_r2(self) -> None:
        """Should format ADR-002-R2 as Rule 2."""
        result = format_rule_id_for_display("ADR-002-R2")
        assert result == "Rule 2"

    def test_formats_adr_002_r3(self) -> None:
        """Should format ADR-002-R3 as Rule 3."""
        result = format_rule_id_for_display("ADR-002-R3")
        assert result == "Rule 3"

    def test_formats_adr_002_r4(self) -> None:
        """Should format ADR-002-R4 as Rule 4."""
        result = format_rule_id_for_display("ADR-002-R4")
        assert result == "Rule 4"

    def test_formats_adr_002_r5(self) -> None:
        """Should format ADR-002-R5 as Rule 5."""
        result = format_rule_id_for_display("ADR-002-R5")
        assert result == "Rule 5"

    def test_formats_simple_r1(self) -> None:
        """Should format R1 as Rule 1."""
        result = format_rule_id_for_display("R1")
        assert result == "Rule 1"

    def test_formats_simple_r10(self) -> None:
        """Should format R10 as Rule 10."""
        result = format_rule_id_for_display("R10")
        assert result == "Rule 10"

    def test_preserves_unknown_format(self) -> None:
        """Should preserve unknown rule ID formats."""
        result = format_rule_id_for_display("CUSTOM-RULE")
        assert result == "CUSTOM-RULE"

    def test_preserves_format_without_r_suffix(self) -> None:
        """Should preserve formats without R suffix."""
        result = format_rule_id_for_display("ADR-002-X1")
        assert result == "ADR-002-X1"


class TestJsonOutputUsesFormattedRuleIds:
    """Test that JSON output uses user-friendly rule IDs."""

    def test_json_uses_rule_1_not_adr_002_r1(self) -> None:
        """JSON output should use 'Rule 1', not 'ADR-002-R1'."""
        violation = Violation(
            "ADR-002-R1", 1, Severity.ERROR, "Test message", "context", None
        )
        result = FileResult("test.md", [violation], 10)

        output = format_json_output([result])
        data = json.loads(output)

        assert len(data) == 1
        assert data[0]["rule"] == "Rule 1", \
            f"Expected 'Rule 1' but got '{data[0]['rule']}'"

    def test_json_formats_all_rule_ids(self) -> None:
        """JSON output should format all rule IDs consistently."""
        violations = [
            Violation("ADR-002-R1", 1, Severity.ERROR, "Msg 1", "ctx", None),
            Violation("ADR-002-R2", 2, Severity.ERROR, "Msg 2", "ctx", None),
            Violation("ADR-002-R3", 3, Severity.ERROR, "Msg 3", "ctx", None),
            Violation("ADR-002-R4", 4, Severity.ERROR, "Msg 4", "ctx", None),
            Violation("ADR-002-R5", 5, Severity.ERROR, "Msg 5", "ctx", None),
        ]
        result = FileResult("test.md", violations, 10)

        output = format_json_output([result])
        data = json.loads(output)

        assert data[0]["rule"] == "Rule 1"
        assert data[1]["rule"] == "Rule 2"
        assert data[2]["rule"] == "Rule 3"
        assert data[3]["rule"] == "Rule 4"
        assert data[4]["rule"] == "Rule 5"


class TestGithubOutputUsesFormattedRuleIds:
    """Test that GitHub Actions output uses user-friendly rule IDs."""

    def test_github_uses_rule_1_not_adr_002_r1(self) -> None:
        """GitHub output should use 'Rule 1', not 'ADR-002-R1'."""
        violation = Violation(
            "ADR-002-R1", 1, Severity.ERROR, "Test message", "context", None
        )
        result = FileResult("test.md", [violation], 10)

        output = format_github_output([result])

        assert "[Rule 1]" in output, \
            f"Expected '[Rule 1]' in output but got: {output}"
        assert "[ADR-002-R1]" not in output, \
            f"Should not contain '[ADR-002-R1]' but got: {output}"

    def test_github_formats_all_rule_ids(self) -> None:
        """GitHub output should format all rule IDs consistently."""
        violations = [
            Violation("ADR-002-R1", 1, Severity.ERROR, "Msg 1", "ctx", None),
            Violation("ADR-002-R2", 2, Severity.ERROR, "Msg 2", "ctx", None),
            Violation("ADR-002-R5", 3, Severity.ERROR, "Msg 5", "ctx", None),
        ]
        result = FileResult("test.md", violations, 10)

        output = format_github_output([result])

        assert "[Rule 1]" in output
        assert "[Rule 2]" in output
        assert "[Rule 5]" in output
        assert "[ADR-002-" not in output


class TestFormatGithubOutput:
    """Test GitHub Actions output formatting."""

    def test_formats_error_annotation(self) -> None:
        """Should format error as GitHub annotation."""
        violation = Violation(
            "TEST-R1", 42, Severity.ERROR, "Test message", "context", None
        )
        result = FileResult("test.md", [violation], 100)

        output = format_github_output([result])

        expected = "::error file=test.md,line=42,title=Test message::[Rule 1]"
        assert output == expected, \
            f"Expected GitHub annotation format.\nExpected: {expected}\nActual: {output}"

    def test_formats_warning_annotation(self) -> None:
        """Should format warning as GitHub annotation."""
        violation = Violation(
            "TEST-R1", 42, Severity.WARNING, "Test message", "context", None
        )
        result = FileResult("test.md", [violation], 100)

        output = format_github_output([result])

        expected = "::warning file=test.md,line=42,title=Test message::[Rule 1]"
        assert output == expected, \
            f"Expected GitHub annotation format.\nExpected: {expected}\nActual: {output}"

    def test_formats_multiple_annotations(self) -> None:
        """Should format multiple violations as separate annotations."""
        violations = [
            Violation("R1", 1, Severity.ERROR, "Msg 1", "Ctx", None),
            Violation("R2", 2, Severity.WARNING, "Msg 2", "Ctx", None),
        ]
        result = FileResult("test.md", violations, 100)

        output = format_github_output([result])

        expected = (
            "::error file=test.md,line=1,title=Msg 1::[Rule 1]\n"
            "::warning file=test.md,line=2,title=Msg 2::[Rule 2]"
        )
        assert output == expected, \
            f"Expected multiple annotations.\nExpected: {expected}\nActual: {output}"


class TestOutputFormatConsistency:
    """Test that all output formats follow consistent conventions."""

    def test_all_formats_use_same_rule_display(self) -> None:
        """All output formats should display rule IDs consistently as 'Rule N'."""
        violation = Violation(
            "ADR-002-R1", 1, Severity.ERROR, "Test message", "context", None
        )
        result = FileResult("test.md", [violation], 10)

        # Text output
        text_output = format_text_output([result], verbose=False)
        assert "Rule 1" in text_output, "Text output should use 'Rule 1'"

        # JSON output
        json_output = format_json_output([result])
        json_data = json.loads(json_output)
        assert json_data[0]["rule"] == "Rule 1", "JSON output should use 'Rule 1'"

        # GitHub output
        github_output = format_github_output([result])
        assert "[Rule 1]" in github_output, "GitHub output should use '[Rule 1]'"

    def test_all_formats_show_message_before_rule(self) -> None:
        """All output formats should show message before rule ID for readability."""
        violation = Violation(
            "ADR-002-R1", 1, Severity.ERROR, "Test message", "context", None
        )
        result = FileResult("test.md", [violation], 10)

        # Text output: message [Rule 1]
        text_output = format_text_output([result], verbose=False)
        assert "Test message" in text_output
        # Rule should appear after message
        msg_pos = text_output.find("Test message")
        rule_pos = text_output.find("[Rule 1]")
        assert msg_pos < rule_pos, "Text: message should come before rule"

        # GitHub output: title=message::[Rule 1]
        github_output = format_github_output([result])
        assert "title=Test message::[Rule 1]" in github_output, \
            "GitHub: message should come before rule in title"


class TestCliBasicUsage:
    """Test basic CLI invocations."""

    def test_shows_help(self) -> None:
        """Should display help with --help."""
        import re
        result = runner.invoke(app, ["--help"])

        assert result.exit_code == 0
        
        # Strip ANSI formatting
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        stdout = ansi_escape.sub('', result.stdout)

        assert "Check Markdown files" in stdout
        assert "--verbose" in stdout
        assert "--format" in stdout

    def test_checks_single_file(self, tmp_path: Path) -> None:
        """Should check a single markdown file."""
        md_file = tmp_path / "test.md"
        md_file.write_text("# Test\n\n**Bold heading**\n")

        result = runner.invoke(app, [str(md_file)])

        assert result.exit_code == 1  # Violations found
        assert "Rule 1" in result.stdout
        assert "1 files checked" in result.stdout

    def test_checks_clean_file(self, tmp_path: Path) -> None:
        """Should pass on clean markdown file."""
        md_file = tmp_path / "clean.md"
        md_file.write_text("# Title\n\n## Section\n\nParagraph text.\n")

        result = runner.invoke(app, [str(md_file)])

        assert result.exit_code == 0
        assert "No violations found" in result.stdout

    def test_checks_directory(self, tmp_path: Path) -> None:
        """Should check all markdown files in directory."""
        (tmp_path / "file1.md").write_text("# Clean")
        (tmp_path / "file2.md").write_text("# Test\n\n**Bad**")

        result = runner.invoke(app, [str(tmp_path)])

        assert result.exit_code == 1
        assert "2 files checked" in result.stdout

    def test_quiet_mode_suppresses_summary(self, tmp_path: Path) -> None:
        """Should suppress summary with --quiet."""
        md_file = tmp_path / "test.md"
        md_file.write_text("# Test\n\n**Bad**\n")

        result = runner.invoke(app, [str(md_file), "--quiet"])

        assert result.exit_code == 1
        assert "files checked" not in result.stdout
        assert "Rule 1" in result.stdout  # Violations still shown

    def test_verbose_mode_shows_context(self, tmp_path: Path) -> None:
        """Should show detailed context with --verbose."""
        md_file = tmp_path / "test.md"
        md_file.write_text("# Test\n\n**Bad**\n")

        result = runner.invoke(app, [str(md_file), "--verbose"])

        assert result.exit_code == 1
        assert "Context:" in result.stdout
        assert "Fix:" in result.stdout


class TestCliOutputFormats:
    """Test different output format options."""

    def test_json_format(self, tmp_path: Path) -> None:
        """Should output JSON with --format json."""
        md_file = tmp_path / "test.md"
        md_file.write_text("# Test\n\n**Bad**\n")

        result = runner.invoke(app, [str(md_file), "--format", "json"])

        assert result.exit_code == 1
        data = json.loads(result.stdout)

        # Verify exact JSON structure
        assert isinstance(data, list), "JSON output should be a list"
        assert len(data) == 1, f"Expected 1 violation, got {len(data)}"

        violation = data[0]
        assert set(violation.keys()) == {"file", "line", "rule", "severity", "message", "context", "fix_hint"}, \
            f"JSON keys mismatch. Expected: {{file, line, rule, severity, message, context, fix_hint}}, Got: {set(violation.keys())}"
        assert violation["file"] == str(md_file)
        assert violation["rule"] == "Rule 1"
        assert violation["severity"] == "error"
        assert violation["message"] == "Standalone bold text should be a heading"

    def test_github_format(self, tmp_path: Path) -> None:
        """Should output GitHub annotations with --format github."""
        md_file = tmp_path / "test.md"
        md_file.write_text("# Test\n\n**Bad**\n")

        result = runner.invoke(app, [str(md_file), "--format", "github"])

        assert result.exit_code == 1
        assert "::" in result.stdout
        assert "file=" in result.stdout
        assert "line=" in result.stdout


class TestCliErrorHandling:
    """Test CLI error handling."""

    def test_exits_with_error_on_no_files(self, tmp_path: Path) -> None:
        """Should exit with code 2 when no Markdown files found."""
        empty_dir = tmp_path / "empty"
        empty_dir.mkdir()

        result = runner.invoke(app, [str(empty_dir)])

        assert result.exit_code == 2
        # Typer writes errors to stderr
        assert "No Markdown files found" in result.stderr or result.exit_code == 2

    def test_handles_invalid_format(self, tmp_path: Path) -> None:
        """Should reject invalid format option."""
        md_file = tmp_path / "test.md"
        md_file.write_text("# Test")

        result = runner.invoke(app, [str(md_file), "--format", "invalid"])

        assert result.exit_code != 0
        # Typer will show error about invalid choice


class TestCliFixStrategies:
    """Test CLI fix strategy options."""

    def test_no_fix_flag_only_checks(self, tmp_path: Path) -> None:
        """Should only check without --fix flag."""
        md_file = tmp_path / "test.md"
        md_file.write_text("## Section\n\n#### Violation\n")

        result = runner.invoke(app, [str(md_file)])

        assert result.exit_code == 1  # Has violations
        assert "Violation" in md_file.read_text()  # File unchanged
        assert "Rule 3" in result.stdout

    def test_fix_shorthand_uses_conservative(self, tmp_path: Path) -> None:
        """Should use conservative strategy with --fix (shorthand)."""
        md_file = tmp_path / "test.md"
        md_file.write_text("## Section\n\n#### Violation\n\n##### Cascade\n")

        result = runner.invoke(app, [str(md_file), "--fix"])

        # Conservative mode fixes the violation but creates TODO, which is also a violation
        assert result.exit_code == 1  # Still has violations (TODO + cascade)
        content = md_file.read_text()
        # Conservative mode should insert TODO for cascade
        assert "TODO: check-md" in content
        assert "#### Violation" in content  # Original preserved

    def test_fix_strategy_none_only_checks(self, tmp_path: Path) -> None:
        """Should only check with --fix-strategy none."""
        md_file = tmp_path / "test.md"
        md_file.write_text("## Section\n\n#### Violation\n")

        result = runner.invoke(app, [str(md_file), "--fix-strategy", "none"])

        assert result.exit_code == 1  # Has violations
        assert "Violation" in md_file.read_text()  # File unchanged

    def test_fix_strategy_conservative_inserts_todos(self, tmp_path: Path) -> None:
        """Should insert TODOs with --fix-strategy conservative."""
        md_file = tmp_path / "test.md"
        md_file.write_text("## Section\n\n#### Violation\n\n##### Cascade\n")

        result = runner.invoke(app, [str(md_file), "--fix-strategy", "conservative"])

        # Conservative mode fixes the violation but creates TODO, which is also a violation
        assert result.exit_code == 1  # Still has violations (TODO + cascade)
        content = md_file.read_text()
        assert "TODO: check-md" in content
        assert "#### Violation" in content

    def test_fix_strategy_aggressive_applies_cascades(self, tmp_path: Path) -> None:
        """Should apply cascades with --fix-strategy aggressive in single call."""
        md_file = tmp_path / "test.md"
        md_file.write_text("## Section\n\n#### Violation\n\n##### Cascade\n")

        # Single call should completely fix file (multi-pass happens internally)
        result = runner.invoke(app, [str(md_file), "--fix-strategy", "aggressive"])
        assert result.exit_code == 0  # Clean after single call

        content = md_file.read_text()
        assert "### Violation" in content  # Downgraded
        assert "#### Cascade" in content  # Downgraded
        assert "TODO" not in content  # No TODOs in aggressive

    def test_fix_strategy_invalid_errors(self, tmp_path: Path) -> None:
        """Should error on invalid strategy."""
        md_file = tmp_path / "test.md"
        md_file.write_text("## Section\n")

        result = runner.invoke(app, [str(md_file), "--fix-strategy", "invalid"])

        assert result.exit_code == 2
        assert "Invalid fix strategy" in result.stderr or "Invalid fix strategy" in result.stdout

    def test_dry_run_with_fix_previews(self, tmp_path: Path) -> None:
        """Should preview fixes with --fix --dry-run."""
        md_file = tmp_path / "test.md"
        md_file.write_text("## Section\n\n#### Violation\n")

        result = runner.invoke(app, [str(md_file), "--fix", "--dry-run"])

        assert result.exit_code == 0
        # File should be unchanged
        assert "#### Violation" in md_file.read_text()
        # Should show preview
        assert "would be modified" in result.stdout.lower() or "dry run" in result.stdout.lower()


class TestCliVersion:
    """Test CLI version option."""

    def test_version_flag_prints_version_and_exits(self) -> None:
        """Should print check-md version and exit 0."""
        from check_md import __version__

        result = runner.invoke(app, ["--version"])

        assert result.exit_code == 0
        assert f"check-md {__version__}" in result.stdout
        # Verify it includes the absolute package path (enclosed in parentheses)
        package_dir = Path(__file__).parent.parent / "src" / "check_md"
        assert f"({package_dir.resolve()})" in result.stdout

    def test_version_flag_is_eager(self, tmp_path: Path) -> None:
        """Should print version and exit 0 even if combined with other arguments."""
        result = runner.invoke(app, ["nonexistent_file.md", "--version"])

        assert result.exit_code == 0
        from check_md import __version__
        assert f"check-md {__version__}" in result.stdout


class TestCliHardWrappedLists:
    """End-to-end CLI tests for hard-wrapped list handling (#64)."""

    @pytest.mark.parametrize(
        ("wrapped_content", "unwrapped_content"),
        [
            pytest.param(
                "# Title\n\nIntro paragraph.\n\n"
                "- First item that wraps onto\n"
                "  a second line.\n"
                "- Second item that also wraps onto\n"
                "  another continuation line.\n",
                "# Title\n\nIntro paragraph.\n\n"
                "- First item that wraps onto a second line.\n"
                "- Second item that also wraps onto another continuation line.\n",
                id="unordered_wrapped_vs_unwrapped",
            ),
            pytest.param(
                "# Title\n\nIntro paragraph.\n\n"
                "1. First ordered item that wraps onto\n"
                "   a second line.\n"
                "2. Second ordered item that also wraps onto\n"
                "   another continuation line.\n",
                "# Title\n\nIntro paragraph.\n\n"
                "1. First ordered item that wraps onto a second line.\n"
                "2. Second ordered item that also wraps onto another continuation line.\n",
                id="ordered_wrapped_vs_unwrapped",
            ),
            pytest.param(
                "# Title\n\nIntro paragraph.\n\n"
                "- First item with a lazy\n"
                "unindented continuation line.\n"
                "- Second item.\n",
                "# Title\n\nIntro paragraph.\n\n"
                "- First item with a lazy unindented continuation line.\n"
                "- Second item.\n",
                id="lazy_continuation_wrapped_vs_unwrapped",
            ),
        ],
    )
    def test_wrapped_and_unwrapped_lists_both_pass_cli(
        self, tmp_path: Path, wrapped_content: str, unwrapped_content: str
    ) -> None:
        """Both t-wrapped.md and t-unwrapped.md must exit 0 with no violations."""
        wrapped_file = tmp_path / "t-wrapped.md"
        unwrapped_file = tmp_path / "t-unwrapped.md"
        wrapped_file.write_text(wrapped_content, encoding="utf-8")
        unwrapped_file.write_text(unwrapped_content, encoding="utf-8")

        wrapped_result = runner.invoke(app, [str(wrapped_file)])
        assert wrapped_result.exit_code == 0, (
            f"Expected exit 0 for t-wrapped.md, got {wrapped_result.exit_code}:\n"
            f"{wrapped_result.stdout}"
        )
        assert "No violations found" in wrapped_result.stdout

        unwrapped_result = runner.invoke(app, [str(unwrapped_file)])
        assert unwrapped_result.exit_code == 0, (
            f"Expected exit 0 for t-unwrapped.md, got {unwrapped_result.exit_code}:\n"
            f"{unwrapped_result.stdout}"
        )
        assert "No violations found" in unwrapped_result.stdout

    @pytest.mark.parametrize(
        "content",
        [
            pytest.param(
                "# Title\n\nIntro paragraph.\n\n"
                "- First item that wraps onto\n"
                "  a second line.\n"
                "- Second item.\n",
                id="unordered_wrapped",
            ),
            pytest.param(
                "# Title\n\nIntro paragraph.\n\n"
                "1. First ordered item that wraps onto\n"
                "   a second line.\n"
                "2. Second ordered item.\n",
                id="ordered_wrapped",
            ),
            pytest.param(
                "# Title\n\nIntro paragraph.\n\n"
                "- First item with a lazy\n"
                "unindented continuation line.\n"
                "- Second item.\n",
                id="lazy_continuation",
            ),
        ],
    )
    def test_fix_and_dry_run_do_not_mutate_valid_wrapped_lists(
        self, tmp_path: Path, content: str
    ) -> None:
        """--fix --dry-run and --fix must propose zero edits and leave valid wrapped lists exact."""
        wrapped_file = tmp_path / "t-wrapped.md"
        wrapped_file.write_bytes(content.encode("utf-8"))
        original_bytes = wrapped_file.read_bytes()

        dry_run = runner.invoke(app, [str(wrapped_file), "--fix", "--dry-run"])
        assert dry_run.exit_code == 0, (
            f"Expected exit 0 for --fix --dry-run, got {dry_run.exit_code}:\n{dry_run.stdout}"
        )
        assert "0 files would be modified (dry run)" in dry_run.stdout
        assert "add blank line" not in dry_run.stdout.lower()
        assert wrapped_file.read_bytes() == original_bytes

        apply_fix = runner.invoke(app, [str(wrapped_file), "--fix"])
        assert apply_fix.exit_code == 0, (
            f"Expected exit 0 for --fix, got {apply_fix.exit_code}:\n{apply_fix.stdout}"
        )
        assert wrapped_file.read_bytes() == original_bytes

    @pytest.mark.parametrize(
        ("input_content", "expected_content", "expected_message"),
        [
            pytest.param(
                "# Title\n\nIntro paragraph without blank line:\n"
                "- First item that wraps onto\n"
                "  a second line.\n"
                "- Second item.\n",
                "# Title\n\nIntro paragraph without blank line:\n"
                "\n"
                "- First item that wraps onto\n"
                "  a second line.\n"
                "- Second item.\n",
                "Missing blank line before unordered list",
                id="unordered_list_after_paragraph",
            ),
            pytest.param(
                "# Title\n\nIntro paragraph without blank line:\n"
                "1. First ordered item that wraps onto\n"
                "   a second line.\n"
                "2. Second ordered item.\n",
                "# Title\n\nIntro paragraph without blank line:\n"
                "\n"
                "1. First ordered item that wraps onto\n"
                "   a second line.\n"
                "2. Second ordered item.\n",
                "Missing blank line before ordered list",
                id="ordered_list_after_paragraph",
            ),
        ],
    )
    def test_cli_flags_and_fixes_only_list_opening_violation(
        self,
        tmp_path: Path,
        input_content: str,
        expected_content: str,
        expected_message: str,
    ) -> None:
        """Paragraph followed directly by a wrapped list exits 1 and --fix fixes only item 1."""
        md_file = tmp_path / "missing_blank.md"
        md_file.write_text(input_content, encoding="utf-8")

        check_result = runner.invoke(app, [str(md_file)])
        assert check_result.exit_code == 1
        assert f"{md_file}:4: {expected_message} [Rule 2]" in check_result.stdout
        assert f"{md_file}:6:" not in check_result.stdout
        assert "1 violations in 1 files" in check_result.stdout

        fix_result = runner.invoke(app, [str(md_file), "--fix"])
        assert fix_result.exit_code == 0, (
            f"Expected exit 0 after --fix, got {fix_result.exit_code}:\n{fix_result.stdout}"
        )
        assert md_file.read_text(encoding="utf-8") == expected_content

        recheck_result = runner.invoke(app, [str(md_file)])
        assert recheck_result.exit_code == 0
        assert "No violations found" in recheck_result.stdout


class TestSeverityInfoFormatting:
    """Unit tests for Severity.INFO across text, JSON, and GitHub formatters."""

    def test_formats_info_annotation_as_notice(self) -> None:
        """GitHub output should emit ::notice for Severity.INFO violations."""
        violation = Violation(
            "ADR-002-R3", 42, Severity.INFO, "Test message", "context", None
        )
        result = FileResult("test.md", [violation], 100)

        output = format_github_output([result])

        expected = "::notice file=test.md,line=42,title=Test message::[Rule 3]"
        assert output == expected

    def test_formats_info_violation_as_json(self) -> None:
        """JSON output should emit 'info' severity."""
        violation = Violation(
            "ADR-002-R3", 42, Severity.INFO, "Test message", "context", None
        )
        result = FileResult("test.md", [violation], 100)

        data = json.loads(format_json_output([result]))

        assert len(data) == 1
        assert data[0]["severity"] == "info"

    def test_formats_info_violation_in_cyan(self) -> None:
        """Text output should style INFO violations in cyan (distinct from warning yellow)."""
        violation = Violation(
            "ADR-002-R3", 42, Severity.INFO, "Test message", "context", None
        )
        result = FileResult("test.md", [violation], 100)

        output = format_text_output([result], verbose=False)

        expected_styled = typer.style("Test message [Rule 3]", fg=typer.colors.CYAN)
        assert expected_styled in output


class TestCliConfigApplication:
    """End-to-end CLI integration tests exercising real .check-md.yml files (#65)."""

    def test_issue_65_reproduction_rule2_disabled_and_min_project_score(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Exact #65 scenario: rule_2 disabled + scoring.minimum_project_score: 99."""
        monkeypatch.chdir(tmp_path)
        (tmp_path / ".check-md.yml").write_text(
            "rules:\n"
            "  rule_2:\n"
            "    enabled: false\n"
            "scoring:\n"
            "  minimum_project_score: 99\n",
            encoding="utf-8",
        )
        original = (
            "# Title\n"
            "\n"
            "Line 1.\n"
            "Line 2.\n"
            "Line 3.\n"
            "Line 4.\n"
            "Line 5.\n"
            "Line 6.\n"
            "Paragraph without blank line:\n"
            "- List item\n"
        )
        md_file = tmp_path / "doc.md"
        md_file.write_bytes(original.encode("utf-8"))

        # Check: Rule 2 is disabled, so zero violations
        check_res = runner.invoke(app, [str(md_file)])
        assert check_res.exit_code == 0, check_res.output
        assert "No violations found" in check_res.stdout

        # --fix --dry-run and --fix must leave file byte-identical
        dry_res = runner.invoke(app, [str(md_file), "--fix", "--dry-run"])
        assert dry_res.exit_code == 0, dry_res.output
        assert "0 files would be modified" in dry_res.stdout
        assert md_file.read_bytes() == original.encode("utf-8")

        fix_res = runner.invoke(app, [str(md_file), "--fix"])
        assert fix_res.exit_code == 0, fix_res.output
        assert md_file.read_bytes() == original.encode("utf-8")

        # --report: 100.0% >= 99.0% passes
        report_pass = runner.invoke(app, [str(md_file), "--report"])
        assert report_pass.exit_code == 0, report_pass.output
        assert "99.0%" in report_pass.stdout

        # Introduce a Rule 1 violation -> 1 violation in 12 lines (~91.7% >= 80%, < 99%)
        md_file.write_text(original + "\n**Pseudo Heading**\n", encoding="utf-8")
        report_fail = runner.invoke(app, [str(md_file), "--report"])
        assert report_fail.exit_code == 1, report_fail.output
        assert "99.0%" in report_fail.stderr

    def test_warning_severity_formats_and_exits_zero(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Configured severity: warning should report warnings and exit 0 when no errors."""
        monkeypatch.chdir(tmp_path)
        (tmp_path / ".check-md.yml").write_text(
            "rules:\n"
            "  rule_2:\n"
            "    enabled: true\n"
            "    severity: warning\n",
            encoding="utf-8",
        )
        md_file = tmp_path / "doc.md"
        md_file.write_text("Paragraph\n- Missing blank line\n", encoding="utf-8")

        text_res = runner.invoke(app, [str(md_file)])
        assert text_res.exit_code == 0, text_res.output
        assert "1 violations in 1 files (0 errors, 1 warnings)" in text_res.stdout
        assert "info)" not in text_res.stdout

        json_res = runner.invoke(app, [str(md_file), "--format", "json"])
        assert json_res.exit_code == 0, json_res.output
        data = json.loads(json_res.stdout)
        assert len(data) == 1
        assert data[0]["severity"] == "warning"

        gh_res = runner.invoke(app, [str(md_file), "--format", "github"])
        assert gh_res.exit_code == 0, gh_res.output
        assert gh_res.stdout.strip().startswith("::warning ")

    def test_info_severity_formats_and_exits_zero(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Configured severity: info should report info/notice and exit 0 when no errors."""
        monkeypatch.chdir(tmp_path)
        (tmp_path / ".check-md.yml").write_text(
            "rules:\n"
            "  rule_2:\n"
            "    enabled: true\n"
            "    severity: info\n",
            encoding="utf-8",
        )
        md_file = tmp_path / "doc.md"
        md_file.write_text("Paragraph\n- Missing blank line\n", encoding="utf-8")

        text_res = runner.invoke(app, [str(md_file)])
        assert text_res.exit_code == 0, text_res.output
        assert "1 violations in 1 files (0 errors, 0 warnings, 1 info)" in text_res.stdout

        json_res = runner.invoke(app, [str(md_file), "--format", "json"])
        assert json_res.exit_code == 0, json_res.output
        data = json.loads(json_res.stdout)
        assert len(data) == 1
        assert data[0]["severity"] == "info"

        gh_res = runner.invoke(app, [str(md_file), "--format", "github"])
        assert gh_res.exit_code == 0, gh_res.output
        assert gh_res.stdout.strip().startswith("::notice ")

    def test_mixed_severities_exit_one_when_error_present(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Should exit 1 and report exact error/warning/info counts when errors exist."""
        monkeypatch.chdir(tmp_path)
        (tmp_path / ".check-md.yml").write_text(
            "rules:\n"
            "  rule_1:\n"
            "    severity: error\n"
            "  rule_2:\n"
            "    severity: warning\n"
            "  rule_3:\n"
            "    severity: info\n",
            encoding="utf-8",
        )
        md_file = tmp_path / "doc.md"
        md_file.write_text(
            "# Title\n\n**Pseudo Heading**\n\nParagraph\n- List\n\n### Skipped\n",
            encoding="utf-8",
        )

        res = runner.invoke(app, [str(md_file)])
        assert res.exit_code == 1
        assert "3 violations in 1 files (1 errors, 1 warnings, 1 info)" in res.stdout

    def test_min_score_precedence_cli_over_config_over_default(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Explicit --min-score overrides config (even at 80); no config falls back to 80."""
        monkeypatch.chdir(tmp_path)
        # 10 lines with 1 violation line => 90.0%
        doc_content = (
            "# Title\n\nL1\nL2\nL3\nL4\nL5\nL6\nParagraph\n- List\n"
        )
        md_file = tmp_path / "doc.md"
        md_file.write_text(doc_content, encoding="utf-8")

        # Without .check-md.yml: fallback 80.0% => 90.0% passes
        no_cfg_res = runner.invoke(app, [str(md_file), "--report"])
        assert no_cfg_res.exit_code == 0, no_cfg_res.output
        assert "80.0%" in no_cfg_res.stdout

        # With .check-md.yml minimum_project_score: 95 => 90.0% fails when flag omitted
        (tmp_path / ".check-md.yml").write_text(
            "scoring:\n  minimum_project_score: 95\n",
            encoding="utf-8",
        )
        cfg_res = runner.invoke(app, [str(md_file), "--report"])
        assert cfg_res.exit_code == 1, cfg_res.output
        assert "95.0%" in cfg_res.stderr

        # Explicit --min-score 80 overrides config 95 => 90.0% passes
        cli_override = runner.invoke(app, [str(md_file), "--report", "--min-score", "80"])
        assert cli_override.exit_code == 0, cli_override.output
        assert "80.0%" in cli_override.stdout

    def test_minimum_module_score_fails_when_one_module_below_threshold(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """--report should exit 1 when overall project passes but one module falls below gate."""
        monkeypatch.chdir(tmp_path)
        (tmp_path / ".check-md.yml").write_text(
            "scoring:\n"
            "  minimum_project_score: 80\n"
            "  minimum_module_score: 75\n",
            encoding="utf-8",
        )
        good_dir = tmp_path / "good"
        good_dir.mkdir()
        (good_dir / "clean.md").write_text(
            "# Clean\n\n" + "".join(f"Line {i}\n" for i in range(18)),
            encoding="utf-8",
        )

        # 5 lines, 2 violating lines (line 3 Rule 1, line 5 Rule 2) => 60.0%
        bad_dir = tmp_path / "bad"
        bad_dir.mkdir()
        (bad_dir / "messy.md").write_text(
            "# Bad\n\n**Pseudo**\nParagraph\n- List\n",
            encoding="utf-8",
        )

        # Overall weighted score = (25 - 2) / 25 = 92.0% >= 80.0%, but bad/ is 60.0% < 75.0%
        res = runner.invoke(app, [".", "--report"])
        assert res.exit_code == 1, res.output
        assert "bad" in res.stderr
        assert "60.0%" in res.stderr
        assert "75.0%" in res.stderr

    def test_minimum_module_score_passes_when_all_modules_meet_threshold(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """--report should exit 0 when both project and all modules meet thresholds."""
        monkeypatch.chdir(tmp_path)
        (tmp_path / ".check-md.yml").write_text(
            "scoring:\n"
            "  minimum_project_score: 80\n"
            "  minimum_module_score: 75\n",
            encoding="utf-8",
        )
        mod_a = tmp_path / "mod_a"
        mod_a.mkdir()
        (mod_a / "a.md").write_text("# A\n\nClean text.\n", encoding="utf-8")

        mod_b = tmp_path / "mod_b"
        mod_b.mkdir()
        (mod_b / "b.md").write_text(
            "# B\n\nL1\nL2\nL3\nL4\nL5\nL6\nParagraph\n- List\n",
            encoding="utf-8",
        )

        res = runner.invoke(app, [".", "--report"])
        assert res.exit_code == 0, res.output

    def test_aggressive_fix_honors_disabled_rule_in_config(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """--fix-strategy aggressive should fix enabled rules and leave disabled rules untouched."""
        monkeypatch.chdir(tmp_path)
        (tmp_path / ".check-md.yml").write_text(
            "rules:\n  rule_2:\n    enabled: false\n",
            encoding="utf-8",
        )
        md_file = tmp_path / "doc.md"
        md_file.write_text(
            "## Section\n\nParagraph\n- List without blank\n\n#### Sub\n\n##### Deep\n",
            encoding="utf-8",
        )

        res = runner.invoke(app, [str(md_file), "--fix-strategy", "aggressive"])
        assert res.exit_code == 0, res.output
        assert md_file.read_text(encoding="utf-8") == (
            "## Section\n\nParagraph\n- List without blank\n\n### Sub\n\n#### Deep\n"
        )

    def test_clean_backups_honors_disabled_rule_in_config(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """--clean-backups should remove backup when only disabled-rule issues exist."""
        monkeypatch.chdir(tmp_path)
        (tmp_path / ".check-md.yml").write_text(
            "rules:\n  rule_2:\n    enabled: false\n",
            encoding="utf-8",
        )
        md_file = tmp_path / "doc.md"
        md_file.write_text("Paragraph\n- List without blank\n", encoding="utf-8")
        backup_file = tmp_path / "doc.md.bak"
        backup_file.write_text("old content\n", encoding="utf-8")

        res = runner.invoke(app, [str(md_file), "--clean-backups"])
        assert res.exit_code == 0, res.output
        assert not backup_file.exists()


class TestCliMathCollisionRule:
    """End-to-end CLI integration tests for MD-MATH-001."""

    def test_default_warning_severity_across_text_json_and_github_formats(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """MD-MATH-001 defaults to WARNING (exit 0) across text, JSON, and GitHub formats."""
        monkeypatch.chdir(tmp_path)
        md_file = tmp_path / "pricing.md"
        md_file.write_text(
            "# Pricing\n\n- Frictionless $1/mo & $10/yr pricing\n",
            encoding="utf-8",
        )

        text_res = runner.invoke(app, [str(md_file)])
        assert text_res.exit_code == 0, text_res.output
        assert "[MD-MATH-001]" in text_res.stdout
        assert "0 errors, 1 warnings" in text_res.stdout

        json_res = runner.invoke(app, [str(md_file), "--format", "json"])
        assert json_res.exit_code == 0, json_res.output
        data = json.loads(json_res.stdout)
        assert data[0]["rule"] == "MD-MATH-001"
        assert data[0]["severity"] == "warning"

        gh_res = runner.invoke(app, [str(md_file), "--format", "github"])
        assert gh_res.exit_code == 0, gh_res.output
        assert "::warning " in gh_res.stdout
        assert "[MD-MATH-001]" in gh_res.stdout

    def test_config_severity_error_and_info_control_exit_code_and_annotations(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Escalating MD-MATH-001 to error exits 1; downgrading to info emits ::notice."""
        monkeypatch.chdir(tmp_path)
        md_file = tmp_path / "pricing.md"
        md_file.write_text("# Pricing\n\nTotal cost: $50 USD\n", encoding="utf-8")

        (tmp_path / ".check-md.yml").write_text(
            "rules:\n  no-unescaped-dollar-math-collision:\n    severity: error\n",
            encoding="utf-8",
        )
        err_res = runner.invoke(app, [str(md_file)])
        assert err_res.exit_code == 1, err_res.output

        (tmp_path / ".check-md.yml").write_text(
            "rules:\n  no-unescaped-dollar-math-collision:\n    severity: info\n",
            encoding="utf-8",
        )
        info_res = runner.invoke(app, [str(md_file), "--format", "github"])
        assert info_res.exit_code == 0, info_res.output
        assert "::notice " in info_res.stdout

    def test_config_disable_currency_option_and_commonmark_flavor(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """enabled: false, currency_detection: false, and flavor_target: commonmark work via CLI."""
        monkeypatch.chdir(tmp_path)
        md_file = tmp_path / "doc.md"
        md_file.write_text(
            "# Pricing\n\nRanges from $10 to $20 per month.\n",
            encoding="utf-8",
        )

        # Baseline without config: MD-MATH-001 flags the currency values
        baseline_res = runner.invoke(app, [str(md_file)])
        assert baseline_res.exit_code == 0, baseline_res.output
        assert "[MD-MATH-001]" in baseline_res.stdout

        # Disabled via config
        (tmp_path / ".check-md.yml").write_text(
            "rules:\n  no-unescaped-dollar-math-collision:\n    enabled: false\n",
            encoding="utf-8",
        )
        disabled_res = runner.invoke(app, [str(md_file)])
        assert disabled_res.exit_code == 0, disabled_res.output
        assert "No violations found" in disabled_res.stdout

        # currency_detection: false ignores balanced currency pair without '&'
        (tmp_path / ".check-md.yml").write_text(
            "rules:\n  no-unescaped-dollar-math-collision:\n    currency_detection: false\n",
            encoding="utf-8",
        )
        no_curr_res = runner.invoke(app, [str(md_file)])
        assert no_curr_res.exit_code == 0, no_curr_res.output
        assert "No violations found" in no_curr_res.stdout

        # flavor_target: commonmark suppresses even ampersand collisions
        md_file.write_text(
            "# Pricing\n\n- Frictionless $1/mo & $10/yr pricing\n",
            encoding="utf-8",
        )
        (tmp_path / ".check-md.yml").write_text(
            "rules:\n  no-unescaped-dollar-math-collision:\n    flavor_target: commonmark\n",
            encoding="utf-8",
        )
        cm_res = runner.invoke(app, [str(md_file)])
        assert cm_res.exit_code == 0, cm_res.output
        assert "No violations found" in cm_res.stdout

    def test_cli_fix_dry_run_aggressive_and_report_with_math_rule(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """End-to-end --fix --dry-run, --fix, --fix-strategy aggressive, and --report."""
        monkeypatch.chdir(tmp_path)
        original = (
            "# Pricing\n"
            "\n"
            "- Frictionless $1/mo & $10/yr pricing\n"
            "- Complexity is $O(1)$ with `$50` code\n"
        )
        expected = (
            "# Pricing\n"
            "\n"
            "- Frictionless \\$1/mo & \\$10/yr pricing\n"
            "- Complexity is $O(1)$ with `$50` code\n"
        )
        md_file = tmp_path / "pricing.md"
        md_file.write_text(original, encoding="utf-8")

        dry_res = runner.invoke(app, [str(md_file), "--fix", "--dry-run"])
        assert dry_res.exit_code == 0, dry_res.output
        assert "[MD-MATH-001]" in dry_res.stdout
        assert md_file.read_text(encoding="utf-8") == original

        report_before = runner.invoke(app, [str(md_file), "--report", "--min-score", "100"])
        assert report_before.exit_code == 1, report_before.output

        fix_res = runner.invoke(app, [str(md_file), "--fix-strategy", "aggressive"])
        assert fix_res.exit_code == 0, fix_res.output
        assert md_file.read_text(encoding="utf-8") == expected

        report_after = runner.invoke(app, [str(md_file), "--report", "--min-score", "100"])
        assert report_after.exit_code == 0, report_after.output

    def test_cli_issue_96_indented_fences_zero_violations_and_no_edits(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Issue #96 repro must report 0 violations across formats and leave file untouched."""
        monkeypatch.chdir(tmp_path)
        original = (
            "# Issue 96 Repro\n"
            "\n"
            "- Parent:\n"
            "  - Nested:\n"
            "    ```yaml\n"
            "    if: ${{ needs.release-please.outputs.releases_created == 'true' }}\n"
            "    ```\n"
            "1. Step one:\n"
            "   - Sub-step:\n"
            "     ```bash\n"
            '     --tag "${{ github.ref_name }}"\n'
            "     ```\n"
        )
        md_file = tmp_path / "repro.md"
        md_file.write_text(original, encoding="utf-8")

        text_res = runner.invoke(app, [str(md_file)])
        assert text_res.exit_code == 0, text_res.output
        assert "No violations found" in text_res.stdout

        json_res = runner.invoke(app, [str(md_file), "--format", "json"])
        assert json_res.exit_code == 0, json_res.output
        assert json.loads(json_res.stdout) == []

        gh_res = runner.invoke(app, [str(md_file), "--format", "github"])
        assert gh_res.exit_code == 0, gh_res.output
        assert "MD-MATH-001" not in gh_res.stdout

        dry_res = runner.invoke(app, [str(md_file), "--fix", "--dry-run"])
        assert dry_res.exit_code == 0, dry_res.output
        assert md_file.read_text(encoding="utf-8") == original

        fix_res = runner.invoke(app, [str(md_file), "--fix"])
        assert fix_res.exit_code == 0, fix_res.output
        assert md_file.read_text(encoding="utf-8") == original

    def test_cli_mixed_indented_fence_and_prose_violation_reports_and_fixes_only_prose(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """CLI check and --fix must flag and escape only prose '$' while preserving list fences."""
        monkeypatch.chdir(tmp_path)
        original = (
            "# Mixed Doc\n"
            "\n"
            "- Parent:\n"
            "  - Nested:\n"
            "    ```yaml\n"
            "    if: ${{ needs.release-please.outputs.releases_created == 'true' }}\n"
            "    ```\n"
            "- Pricing: $1/mo & $10/yr\n"
        )
        expected = original.replace("$1/mo & $10/yr", "\\$1/mo & \\$10/yr")
        md_file = tmp_path / "mixed.md"
        md_file.write_text(original, encoding="utf-8")

        json_res = runner.invoke(app, [str(md_file), "--format", "json"])
        assert json_res.exit_code == 0, json_res.output
        data = json.loads(json_res.stdout)
        assert len(data) == 1
        assert data[0]["rule"] == "MD-MATH-001"
        assert data[0]["line"] == 8

        dry_res = runner.invoke(app, [str(md_file), "--fix", "--dry-run"])
        assert dry_res.exit_code == 0, dry_res.output
        assert md_file.read_text(encoding="utf-8") == original

        fix_res = runner.invoke(app, [str(md_file), "--fix"])
        assert fix_res.exit_code == 0, fix_res.output
        assert md_file.read_text(encoding="utf-8") == expected

        after_res = runner.invoke(app, [str(md_file)])
        assert after_res.exit_code == 0, after_res.output
        assert "No violations found" in after_res.stdout

    def test_cli_issue_99_digit_leading_inline_math_reports_zero_violations_and_zero_edits(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Issue #99 repros 1-3 must exit 0 with 0 violations and 0 edits across CLI modes."""
        monkeypatch.chdir(tmp_path)
        original = (
            "# Math Verification Report\n"
            "\n"
            "Gregorian years ($1583 \\le Y \\le 4099$) and retry delay\n"
            "($500\\text{ms} \\times 2^{\\text{attempt}-1} + \\text{jitter}$) are bounded.\n"
            "\n"
            "State space ($2.18 \\times 10^{14}$), resolution ($1024 \\times 1024$),\n"
            "throughput ($8 \\times 24 = 192$ URLs/day), and synodic period\n"
            "$1/S = 1/P_{J} - 1/P_{S}$.\n"
            "\n"
            "Transitions ($100\\% \\to 0\\%$), weights ($32, 16, 8, 4, 2, 1$), and\n"
            "Metonic 19-year cycle ($235$ lunar months $= 19$ solar years).\n"
            "\n"
            "QR versions ($21 \\times 21$ up to $97 \\times 97$ modules), scoring\n"
            "($3\\text{ pts}$ for 5, plus $1\\text{ pt}$ extra), and deviation from\n"
            "$50\\%$ ($10\\text{ pts}$ per $5\\%$ deviation).\n"
            "\n"
            "Coverage target ($\\ge 95\\%$ global baseline, $100\\%$ on core).\n"
            "\n"
            "| Metric | Actual | Threshold | Status |\n"
            "| --- | --- | --- | --- |\n"
            "| **Statements** | $99.18\\%$ | $95.00\\%$ | ✓ PASS |\n"
        )
        md_file = tmp_path / "repro.md"
        md_file.write_text(original, encoding="utf-8")

        text_res = runner.invoke(app, [str(md_file)])
        assert text_res.exit_code == 0, text_res.output
        assert "No violations found" in text_res.stdout

        json_res = runner.invoke(app, [str(md_file), "--format", "json"])
        assert json_res.exit_code == 0, json_res.output
        assert json.loads(json_res.stdout) == []

        gh_res = runner.invoke(app, [str(md_file), "--format", "github"])
        assert gh_res.exit_code == 0, gh_res.output
        assert gh_res.stdout.strip() == ""

        dry_res = runner.invoke(app, [str(md_file), "--fix", "--dry-run"])
        assert dry_res.exit_code == 0, dry_res.output
        assert md_file.read_text(encoding="utf-8") == original

        fix_res = runner.invoke(app, [str(md_file), "--fix"])
        assert fix_res.exit_code == 0, fix_res.output
        assert md_file.read_text(encoding="utf-8") == original

    def test_cli_issue_99_mixed_math_and_currency_reports_and_fixes_only_currency(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """CLI check and --fix report and escape only currency while preserving inline math."""
        monkeypatch.chdir(tmp_path)
        original = (
            "# Pricing and Metrics\n"
            "\n"
            "Resolution ($1024 \\times 1024$) with target ($\\ge 95\\%$, $100\\%$ core).\n"
            "\n"
            "- Pricing tiers are $15–$79+/mo or $35, $50, or $100.\n"
            "- **$1.00 / mo:** Payment fee of $0.33 $\\rightarrow$ **33.0% loss** (Net: $0.67).\n"
            "- Fee is $10 for $1024 \\times 1024$ export.\n"
            "\n"
            "| Metric | Price | Actual | Threshold |\n"
            "| --- | --- | --- | --- |\n"
            "| **Statements** | Free | $99.18\\%$ | $95.00\\%$ |\n"
            "| **Pro Plan** | $10/mo | $99.18\\%$ | $95.00\\%$ |\n"
        )
        expected = (
            "# Pricing and Metrics\n"
            "\n"
            "Resolution ($1024 \\times 1024$) with target ($\\ge 95\\%$, $100\\%$ core).\n"
            "\n"
            "- Pricing tiers are \\$15–\\$79+/mo or \\$35, \\$50, or \\$100.\n"
            "- **\\$1.00 / mo:** Payment fee of \\$0.33 $\\rightarrow$ **33.0% loss** "
            "(Net: \\$0.67).\n"
            "- Fee is \\$10 for $1024 \\times 1024$ export.\n"
            "\n"
            "| Metric | Price | Actual | Threshold |\n"
            "| --- | --- | --- | --- |\n"
            "| **Statements** | Free | $99.18\\%$ | $95.00\\%$ |\n"
            "| **Pro Plan** | \\$10/mo | $99.18\\%$ | $95.00\\%$ |\n"
        )
        md_file = tmp_path / "mixed.md"
        md_file.write_text(original, encoding="utf-8")

        json_res = runner.invoke(app, [str(md_file), "--format", "json"])
        assert json_res.exit_code == 0, json_res.output
        data = json.loads(json_res.stdout)
        assert [item["line"] for item in data] == [5, 6, 7, 12]
        assert all(item["rule"] == "MD-MATH-001" for item in data)

        gh_res = runner.invoke(app, [str(md_file), "--format", "github"])
        assert gh_res.exit_code == 0, gh_res.output
        assert "::warning " in gh_res.stdout
        assert "[MD-MATH-001]" in gh_res.stdout

        dry_res = runner.invoke(app, [str(md_file), "--fix", "--dry-run"])
        assert dry_res.exit_code == 0, dry_res.output
        assert md_file.read_text(encoding="utf-8") == original

        fix_res = runner.invoke(app, [str(md_file), "--fix"])
        assert fix_res.exit_code == 0, fix_res.output
        assert md_file.read_text(encoding="utf-8") == expected

        after_res = runner.invoke(app, [str(md_file)])
        assert after_res.exit_code == 0, after_res.output
        assert "No violations found" in after_res.stdout

        after_json = runner.invoke(app, [str(md_file), "--format", "json"])
        assert after_json.exit_code == 0, after_json.output
        assert json.loads(after_json.stdout) == []


class TestCliDateFormattingRule:
    """End-to-end CLI integration tests for MD-DATE-001 (iso-date-format)."""

    def test_default_error_severity_across_text_json_and_github_formats(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """MD-DATE-001 defaults to ERROR (exit 1) across text, JSON, and GitHub formats."""
        monkeypatch.chdir(tmp_path)
        md_file = tmp_path / "doc.md"
        md_file.write_text(
            "# Guide\n\n**Date:** August 27, 2026\n",
            encoding="utf-8",
        )

        text_res = runner.invoke(app, [str(md_file)])
        assert text_res.exit_code == 1, text_res.output
        assert "[MD-DATE-001]" in text_res.stdout
        assert "1 errors, 0 warnings" in text_res.stdout

        json_res = runner.invoke(app, [str(md_file), "--format", "json"])
        assert json_res.exit_code == 1, json_res.output
        data = json.loads(json_res.stdout)
        assert data[0]["rule"] == "MD-DATE-001"
        assert data[0]["severity"] == "error"

        gh_res = runner.invoke(app, [str(md_file), "--format", "github"])
        assert gh_res.exit_code == 1, gh_res.output
        assert "::error " in gh_res.stdout
        assert "[MD-DATE-001]" in gh_res.stdout

    def test_config_disable_and_severity_overrides_via_slug(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """iso-date-format config controls enablement and warning/info severity via CLI."""
        monkeypatch.chdir(tmp_path)
        md_file = tmp_path / "doc.md"
        md_file.write_text("# Guide\n\n**Date:** August 27, 2026\n", encoding="utf-8")

        (tmp_path / ".check-md.yml").write_text(
            "rules:\n  iso-date-format:\n    enabled: false\n",
            encoding="utf-8",
        )
        disabled_res = runner.invoke(app, [str(md_file)])
        assert disabled_res.exit_code == 0, disabled_res.output
        assert "No violations found" in disabled_res.stdout

        (tmp_path / ".check-md.yml").write_text(
            "rules:\n  iso-date-format:\n    severity: warning\n",
            encoding="utf-8",
        )
        warn_res = runner.invoke(app, [str(md_file)])
        assert warn_res.exit_code == 0, warn_res.output
        assert "[MD-DATE-001]" in warn_res.stdout
        assert "0 errors, 1 warnings" in warn_res.stdout

        (tmp_path / ".check-md.yml").write_text(
            "rules:\n  iso-date-format:\n    severity: info\n",
            encoding="utf-8",
        )
        info_res = runner.invoke(app, [str(md_file), "--format", "github"])
        assert info_res.exit_code == 0, info_res.output
        assert "::notice " in info_res.stdout

    def test_cli_fix_dry_run_and_aggressive_with_unambiguous_and_ambiguous_dates(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """CLI --fix/--dry-run/--fix-strategy aggressive fixes unambiguous dates safely."""
        monkeypatch.chdir(tmp_path)
        original = (
            "# Guide\n"
            "\n"
            "**Date:** August 27, 2026<br>\n"
            "**Last Updated:** 01/02/2026\n"
        )
        expected_after_fix = (
            "# Guide\n"
            "\n"
            "**Date:** 2026-08-27<br>\n"
            "**Last Updated:** 01/02/2026\n"
        )
        md_file = tmp_path / "doc.md"
        md_file.write_text(original, encoding="utf-8")

        dry_res = runner.invoke(app, [str(md_file), "--fix", "--dry-run"])
        assert dry_res.exit_code == 0, dry_res.output
        assert "[MD-DATE-001]" in dry_res.stdout
        assert md_file.read_text(encoding="utf-8") == original

        fix_res = runner.invoke(app, [str(md_file), "--fix"])
        assert fix_res.exit_code == 1, fix_res.output
        assert "Fixed 1 violations" in fix_res.stdout
        assert "[MD-DATE-001]" in fix_res.stdout
        assert md_file.read_text(encoding="utf-8") == expected_after_fix

        # Re-seed with cascading heading skip + unambiguous + ambiguous dates in aggressive mode
        md_file.write_text(
            "# Guide\n"
            "\n"
            "**Date:** Thursday, August 27, 2026<br>\n"
            "**Last Updated:** 01/02/2026\n"
            "\n"
            "### Skipped Level\n",
            encoding="utf-8",
        )
        agg_res = runner.invoke(app, [str(md_file), "--fix-strategy", "aggressive"])
        assert agg_res.exit_code == 1, agg_res.output
        assert "Fixed 2 violations" in agg_res.stdout
        assert "[MD-DATE-001]" in agg_res.stdout
        assert md_file.read_text(encoding="utf-8") == (
            "# Guide\n"
            "\n"
            "**Date:** 2026-08-27<br>\n"
            "**Last Updated:** 01/02/2026\n"
            "\n"
            "## Skipped Level\n"
        )

    def test_cli_report_scoring_reflects_date_violations(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """--report compliance scoring should reflect MD-DATE-001 before and after --fix."""
        monkeypatch.chdir(tmp_path)
        md_file = tmp_path / "doc.md"
        md_file.write_text("# Guide\n\n**Date:** August 27, 2026\n", encoding="utf-8")

        report_before = runner.invoke(app, [str(md_file), "--report", "--min-score", "100"])
        assert report_before.exit_code == 1, report_before.output

        fix_res = runner.invoke(app, [str(md_file), "--fix"])
        assert fix_res.exit_code == 0, fix_res.output

        report_after = runner.invoke(app, [str(md_file), "--report", "--min-score", "100"])
        assert report_after.exit_code == 0, report_after.output


class TestCliLifecycleAndEdgeCases:
    """Coverage for config fallback, --staged, report sorting, rollback, and backup cleanup."""

    def test_malformed_config_warns_and_default_scans_cwd(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Malformed .check-md.yml emits warning and falls back; omitting files scans '.'."""
        monkeypatch.chdir(tmp_path)
        (tmp_path / ".check-md.yml").write_text("rules: [unclosed\n", encoding="utf-8")
        (tmp_path / "clean.md").write_text("# Clean\n\nAll good.\n", encoding="utf-8")

        res = runner.invoke(app, [])
        assert res.exit_code == 0, res.output
        assert "Warning: Failed to load config" in res.stderr
        assert "No violations found" in res.stdout

    def test_find_markdown_files_skips_explicit_non_markdown_file(self, tmp_path: Path) -> None:
        """Explicit non-.md file paths should be ignored by find_markdown_files()."""
        txt_file = tmp_path / "notes.txt"
        txt_file.write_text("plain text\n", encoding="utf-8")

        assert find_markdown_files([str(txt_file)], None, None) == []

    def test_staged_option_checks_staged_md_empty_and_git_failure(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """--staged checks only staged .md files, exits 0 when empty, and exits 2 on git error."""
        monkeypatch.chdir(tmp_path)
        (tmp_path / "clean.md").write_text("# Clean\n\nBody.\n", encoding="utf-8")

        # 1. Staged markdown + non-markdown files
        def fake_run_with_files(
            *_args: object, **_kwargs: object
        ) -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess(
                args=["git"], returncode=0, stdout="clean.md\nREADME.txt\n", stderr=""
            )

        monkeypatch.setattr(subprocess, "run", fake_run_with_files)
        ok_res = runner.invoke(app, ["--staged"])
        assert ok_res.exit_code == 0, ok_res.output
        assert "1 files checked" in ok_res.stdout

        # 2. No staged markdown files
        def fake_run_empty(*_args: object, **_kwargs: object) -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess(args=["git"], returncode=0, stdout="", stderr="")

        monkeypatch.setattr(subprocess, "run", fake_run_empty)
        empty_res = runner.invoke(app, ["--staged"])
        assert empty_res.exit_code == 0, empty_res.output
        assert "No staged Markdown files found" in empty_res.stderr

        # 3. Git failure triggers RuntimeError -> top-level exit code 2
        def fake_run_error(*_args: object, **_kwargs: object) -> subprocess.CompletedProcess[str]:
            raise subprocess.CalledProcessError(128, ["git", "diff"])

        monkeypatch.setattr(subprocess, "run", fake_run_error)
        err_res = runner.invoke(app, ["--staged"])
        assert err_res.exit_code == 2, err_res.output
        assert "Failed to get staged files" in err_res.stderr

    def test_score_report_empty_and_sort_by_score_and_violations(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """format_score_report handles empty input and --sort-by score/violations."""
        assert format_score_report([], "name") == "No files to score"

        monkeypatch.chdir(tmp_path)
        mod_clean = tmp_path / "aaa_clean"
        mod_clean.mkdir()
        (mod_clean / "a.md").write_text("# Clean\n\nLine 1.\nLine 2.\n", encoding="utf-8")

        mod_bad = tmp_path / "zzz_bad"
        mod_bad.mkdir()
        (mod_bad / "b.md").write_text(
            "# Bad\n\n**Pseudo**\nParagraph\n- List\n", encoding="utf-8"
        )

        score_res = runner.invoke(app, [".", "--report", "--sort", "score", "--min-score", "0"])
        assert score_res.exit_code == 0, score_res.output
        assert score_res.stdout.index("zzz_bad") < score_res.stdout.index("aaa_clean")

        viol_res = runner.invoke(
            app, [".", "--report", "--sort", "violations", "--min-score", "0"]
        )
        assert viol_res.exit_code == 0, viol_res.output
        assert viol_res.stdout.index("zzz_bad") < viol_res.stdout.index("aaa_clean")

    def test_rollback_restores_backup_quiet_and_errors_without_backups(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """--rollback restores .bak files (verbose and quiet) and exits 2 when none exist."""
        monkeypatch.chdir(tmp_path)
        doc = tmp_path / "doc.md"
        doc.write_text("# Modified\n", encoding="utf-8")

        none_res = runner.invoke(app, [str(doc), "--rollback"])
        assert none_res.exit_code == 2, none_res.output
        assert "No backup files found to rollback" in none_res.stderr

        backup = tmp_path / "doc.md.bak"
        backup.write_text("# Original\n", encoding="utf-8")
        ok_res = runner.invoke(app, [str(doc), "--rollback"])
        assert ok_res.exit_code == 0, ok_res.output
        assert "Rolled back" in ok_res.stdout
        assert doc.read_text(encoding="utf-8") == "# Original\n"

        # Quiet rollback path
        doc.write_text("# Modified Again\n", encoding="utf-8")
        backup.write_text("# Original 2\n", encoding="utf-8")
        quiet_res = runner.invoke(app, [str(doc), "--rollback", "--quiet"])
        assert quiet_res.exit_code == 0, quiet_res.output
        assert doc.read_text(encoding="utf-8") == "# Original 2\n"

    def test_clean_backups_standalone_none_skipped_and_force(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """--clean-backups handles no backups (exit 2), skips dirty files (exit 1), and --force."""
        monkeypatch.chdir(tmp_path)
        clean_file = tmp_path / "clean.md"
        clean_file.write_text("# Clean\n\nBody.\n", encoding="utf-8")
        dirty_file = tmp_path / "dirty.md"
        dirty_file.write_text("Paragraph\n- Missing blank\n", encoding="utf-8")

        # No backups exist -> exit 2
        none_res = runner.invoke(app, [".", "--clean-backups"])
        assert none_res.exit_code == 2, none_res.output
        assert "No backup files found to clean" in none_res.stderr

        # Dirty file has backup, clean file has none -> skipped (exit 1)
        dirty_bak = tmp_path / "dirty.md.bak"
        dirty_bak.write_text("backup\n", encoding="utf-8")
        skip_res = runner.invoke(app, [".", "--clean-backups"])
        assert skip_res.exit_code == 1, skip_res.output
        assert "Skipped" in skip_res.stdout
        assert dirty_bak.exists()

        # --force removes backup even when violations remain -> exit 0
        force_res = runner.invoke(app, [".", "--clean-backups", "--force"])
        assert force_res.exit_code == 0, force_res.output
        assert not dirty_bak.exists()

    def test_fix_with_clean_backups_and_quiet_mode(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """--fix --clean-backups removes backups for fixed clean files; --quiet suppresses logs."""
        monkeypatch.chdir(tmp_path)
        doc = tmp_path / "doc.md"
        doc.write_text("# Title\n\nParagraph\n- List\n", encoding="utf-8")

        res = runner.invoke(app, [str(doc), "--fix", "--clean-backups"])
        assert res.exit_code == 0, res.output
        assert "Cleaned backup" in res.stdout
        assert not (tmp_path / "doc.md.bak").exists()
        assert doc.read_text(encoding="utf-8") == "# Title\n\nParagraph\n\n- List\n"

        # Quiet fix run
        doc.write_text("# Title\n\nParagraph\n- List\n", encoding="utf-8")
        quiet_res = runner.invoke(app, [str(doc), "--fix", "--clean-backups", "--quiet"])
        assert quiet_res.exit_code == 0, quiet_res.output
        assert "Fixed" not in quiet_res.stdout
        assert not (tmp_path / "doc.md.bak").exists()



