"""
test_fixer.py — Tests for file fixing functionality.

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
from dataclasses import dataclass
from pathlib import Path

import pytest

from check_md.checker import MarkdownChecker
from check_md.config import CheckMdConfig, RuleConfig
from check_md.fixer import FileFixer
from check_md.models import FileResult, LineContext, Severity, Violation
from check_md.rules import (
    FixStrategy,
    Rule,
    RuleDateFormatting,
    RuleDollarMathCollision,
    get_all_rules,
)


@dataclass
class FixTestCase:
    """Test case for file fixing (mirrors Kotlin TestCase pattern)."""

    input_content: str
    expected_content: str
    expected_fixed_count: int
    create_backup: bool = False
    expected_previews: list = None  # Exact preview strings expected

    def __post_init__(self):
        if self.expected_previews is None:
            self.expected_previews = []


class TestFileFixer:
    """Tests for FileFixer class basic functionality."""

    @pytest.mark.parametrize("test_case", [
        pytest.param(
            FixTestCase(
                input_content="# Test\n\nNo violations here.\n",
                expected_content="# Test\n\nNo violations here.\n",
                expected_fixed_count=0,
                expected_previews=[]
            ),
            id="no_violations"
        ),
        pytest.param(
            FixTestCase(
                input_content="# Test\n\n**Bold Heading**\n",
                expected_content="# Test\n\n## Bold Heading\n",
                expected_fixed_count=2,  # R1 fix (bold → heading) + R3 fix (#### → ##) in multi-pass
                expected_previews=[
                    "Line 3: Standalone bold text should be a heading [Rule 1]\n  Fix: Replace with: ## Bold Heading"
                ]
            ),
            id="single_bold_heading"
        ),
        pytest.param(
            FixTestCase(
                input_content="# Test\n\n**Bold**\n",
                expected_content="# Test\n\n## Bold\n",
                expected_fixed_count=2,  # R1 fix (bold → heading) + R3 fix (#### → ##) in multi-pass
                expected_previews=[
                    "Line 3: Standalone bold text should be a heading [Rule 1]\n  Fix: Replace with: ## Bold"
                ]
            ),
            id="preserves_line_endings"
        ),
        pytest.param(
            FixTestCase(
                input_content="# Test\n\n**Bold Heading**\n",
                expected_content="# Test\n\n## Bold Heading\n",
                expected_fixed_count=2,
                create_backup=True,
                expected_previews=[
                    "Line 3: Standalone bold text should be a heading [Rule 1]\n  Fix: Replace with: ## Bold Heading"
                ]
            ),
            id="creates_backup_with_original_content"
        ),
        pytest.param(
            FixTestCase(
                input_content="# Test\n\n**Bold One**\n\n**Bold Two**\n",
                expected_content="# Test\n\n## Bold One\n\n### Bold Two\n",
                expected_fixed_count=4,  # Pass 1: R1 fixes both (→ ####), Pass 2: R3 downgrades first (→ ##), Pass 3: R3 downgrades second (→ ###)
                expected_previews=[
                    "Line 5: Standalone bold text should be a heading [Rule 1]\n  Fix: Replace with: ## Bold Two",
                    "Line 3: Standalone bold text should be a heading [Rule 1]\n  Fix: Replace with: ## Bold One"
                ]
            ),
            id="multiple_violations_multiple_passes"
        ),
        pytest.param(
            FixTestCase(
                input_content="# Test\n\n**Section:**\n",
                expected_content="# Test\n\n## Section\n",
                expected_fixed_count=2,  # R1 fix (bold with colon → ####), R3 fix (#### → ##)
                expected_previews=[
                    "Line 3: Standalone bold text should be a heading [Rule 1]\n  Fix: Replace with: ## Section:"
                ]
            ),
            id="colon_inside_bold"
        ),
        pytest.param(
            FixTestCase(
                input_content="# Test\n\n**Section**:\n",
                expected_content="# Test\n\n## Section\n",
                expected_fixed_count=2,  # R1 fix (bold with colon → ####), R3 fix (#### → ##)
                expected_previews=[
                    "Line 3: Standalone bold text should be a heading [Rule 1]\n  Fix: Replace with: ## Section"
                ]
            ),
            id="colon_outside_bold"
        ),
        pytest.param(
            FixTestCase(
                input_content="# Test\n\n**Label:** Some text here.\n",
                expected_content="# Test\n\n**Label:** Some text here.\n",
                expected_fixed_count=0,  # NOT a violation - inline label-value pair
                expected_previews=[]
            ),
            id="inline_label_value_not_violation"
        ),
        pytest.param(
            FixTestCase(
                input_content="# Test\n\n**Label**: Some text here.\n",
                expected_content="# Test\n\n**Label**: Some text here.\n",
                expected_fixed_count=0,  # NOT a violation - inline label-value pair
                expected_previews=[]
            ),
            id="inline_label_value_colon_outside_not_violation"
        ),
        pytest.param(
            FixTestCase(
                input_content="# Top\n\n##### Details\n",
                expected_content="# Top\n\n## Details\n",
                expected_fixed_count=1,  # Single pass: downgrade ##### to ##
                expected_previews=[
                    "Line 3: Heading level increased by 4 (from # to #####) [Rule 3]\n  Fix: Change ##### to ## or add intermediate ## heading"
                ]
            ),
            id="skip_four_levels"
        ),
        pytest.param(
            FixTestCase(
                input_content="## Section\n\n#### Subsection\n",
                expected_content="## Section\n\n### Subsection\n",
                expected_fixed_count=1,  # Single pass: just downgrade #### to ###
                expected_previews=[
                    "Line 3: Heading level increased by 2 (from ## to ####) [Rule 3]\n  Fix: Change #### to ### or add intermediate ### heading"
                ]
            ),
            id="single_pass_simple_downgrade"
        ),
        pytest.param(
            FixTestCase(
                input_content="## Section\n\n#### Subsection\n\n##### Details\n",
                expected_content="## Section\n\n### Subsection\n\n#### Details\n",
                expected_fixed_count=2,  # Two passes: #### → ###, then ##### → ####
                expected_previews=[
                    "Line 3: Heading level increased by 2 (from ## to ####) [Rule 3]\n  Fix: Change #### to ### or add intermediate ### heading"
                ]
            ),
            id="two_pass_cascade"
        ),
        pytest.param(
            FixTestCase(
                input_content="## Section\n\n#### Subsection\n\n##### Details\n\n###### More\n",
                expected_content="## Section\n\n### Subsection\n\n#### Details\n\n##### More\n",
                expected_fixed_count=3,  # Three passes: #### → ###, ##### → ####, ###### → #####
                expected_previews=[
                    "Line 3: Heading level increased by 2 (from ## to ####) [Rule 3]\n  Fix: Change #### to ### or add intermediate ### heading"
                ]
            ),
            id="three_pass_cascade"
        ),
    ])
    def test_fix_file(self, test_case: FixTestCase) -> None:
        """Parameterized test for fix_file behavior."""
        from check_md.rules import FixStrategy

        fixer = FileFixer(strategy=FixStrategy.AGGRESSIVE)
        checker = MarkdownChecker()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False, newline="") as f:
            f.write(test_case.input_content)
            temp_path = Path(f.name)

        backup_path = temp_path.with_suffix(temp_path.suffix + ".bak")

        try:
            # Get violations
            result = checker.check_file(temp_path)

            # Test preview (before modifying file)
            previews = fixer.preview_fixes(temp_path, result)

            # Verify exact preview match
            assert previews == test_case.expected_previews, \
                f"Expected previews:\n{test_case.expected_previews}\nActual:\n{previews}"

            # Verify preview doesn't modify file
            assert temp_path.read_text() == test_case.input_content, "Preview modified the file"

            # Apply fixes (with or without backup based on test case)
            fixed_count = fixer.fix_file(temp_path, result, create_backup=test_case.create_backup)

            # Verify fix count
            assert fixed_count == test_case.expected_fixed_count, \
                f"Expected {test_case.expected_fixed_count} fixes, got {fixed_count}"

            # Verify exact content match
            actual_content = temp_path.read_text()
            assert actual_content == test_case.expected_content, \
                f"Expected:\n{test_case.expected_content}\nActual:\n{actual_content}"

            # Verify backup if expected
            if test_case.create_backup:
                assert backup_path.exists(), "Expected backup file to exist"
                backup_content = backup_path.read_text()
                assert backup_content == test_case.input_content, \
                    f"Expected backup to contain original:\n{test_case.input_content}\nActual:\n{backup_content}"
            else:
                assert not backup_path.exists(), "Expected no backup file"

            # Verify no violations remain after fix
            result_after = checker.check_file(temp_path)
            assert len(result_after.violations) == 0, (
                f"Expected 0 violations after fix, got {len(result_after.violations)}: "
                f"{[v.message for v in result_after.violations]}"
            )

            # Verify line endings preserved (LF only, no CRLF)
            content_bytes = temp_path.read_bytes()
            assert b"\r\n" not in content_bytes, "Found CRLF line endings"
        finally:
            temp_path.unlink(missing_ok=True)
            backup_path.unlink(missing_ok=True)


class TestRule1Fixes:
    """Tests for Rule 1 (Semantic Headings) fixes."""

    def test_fix_standalone_bold(self) -> None:
        """Should convert standalone bold to heading."""
        fixer = FileFixer()
        checker = MarkdownChecker()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("# Test\n\n**Section Title**\n")
            temp_path = Path(f.name)

        try:
            result = checker.check_file(temp_path)
            fixed_count = fixer.fix_file(temp_path, result, create_backup=False)

            assert fixed_count == 1
            content = temp_path.read_text()
            assert "#### Section Title" in content
            assert "**Section Title**" not in content
        finally:
            temp_path.unlink()

    def test_fix_bold_with_colon(self) -> None:
        """Should convert standalone bold with colon to heading, but NOT inline labels."""
        fixer = FileFixer()
        checker = MarkdownChecker()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            # This is an inline label-value pair and should NOT be converted
            f.write("# Test\n\n**Label:** This is some text.\n")
            temp_path = Path(f.name)

        try:
            result = checker.check_file(temp_path)
            fixed_count = fixer.fix_file(temp_path, result, create_backup=False)

            # Inline label should NOT be fixed (no violations found)
            assert fixed_count == 0
            content = temp_path.read_text()
            # Original content should be preserved
            assert "**Label:** This is some text." in content
            assert "#### Label" not in content
        finally:
            temp_path.unlink()

    def test_fix_removes_trailing_colon(self) -> None:
        """Should remove trailing colon from converted heading."""
        fixer = FileFixer()
        checker = MarkdownChecker()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("# Test\n\n**Section:**\n")
            temp_path = Path(f.name)

        try:
            result = checker.check_file(temp_path)
            fixer.fix_file(temp_path, result, create_backup=False)

            content = temp_path.read_text()
            assert "#### Section" in content
            assert "Section:" not in content  # Colon removed
        finally:
            temp_path.unlink()

    def test_fix_multiple_bold_headings(self) -> None:
        """Should fix multiple bold headings in same file."""
        fixer = FileFixer()
        checker = MarkdownChecker()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("# Test\n\n**First**\n\nText.\n\n**Second**\n")
            temp_path = Path(f.name)

        try:
            result = checker.check_file(temp_path)
            fixed_count = fixer.fix_file(temp_path, result, create_backup=False)

            assert fixed_count == 2
            content = temp_path.read_text()
            assert "#### First" in content
            assert "#### Second" in content
        finally:
            temp_path.unlink()


class TestRule2Fixes:
    """Tests for Rule 2 (Block Separation) fixes."""

    def test_fix_missing_blank_before_list(self) -> None:
        """Should insert blank line before list."""
        fixer = FileFixer()
        checker = MarkdownChecker()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("# Test\n\nSome text\n- List item\n")
            temp_path = Path(f.name)

        try:
            result = checker.check_file(temp_path)
            fixed_count = fixer.fix_file(temp_path, result, create_backup=False)

            assert fixed_count == 1
            content = temp_path.read_text()
            lines = content.split("\n")
            # Find "Some text" and verify blank line follows
            text_idx = lines.index("Some text")
            assert lines[text_idx + 1] == ""  # Blank line
            assert lines[text_idx + 2] == "- List item"
        finally:
            temp_path.unlink()

    def test_fix_missing_blank_before_code_block(self) -> None:
        """Should insert blank line before code block."""
        fixer = FileFixer()
        checker = MarkdownChecker()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("# Test\n\nText here\n```python\ncode\n```\n")
            temp_path = Path(f.name)

        try:
            result = checker.check_file(temp_path)
            fixed_count = fixer.fix_file(temp_path, result, create_backup=False)

            assert fixed_count == 1
            content = temp_path.read_text()
            lines = content.split("\n")
            text_idx = lines.index("Text here")
            assert lines[text_idx + 1] == ""  # Blank line
            assert lines[text_idx + 2] == "```python"
        finally:
            temp_path.unlink()

    def test_fix_multiple_block_separations(self) -> None:
        """Should fix multiple missing blank lines."""
        fixer = FileFixer()
        checker = MarkdownChecker()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("Text\n- List\n\nMore text\n```\ncode\n```\n")
            temp_path = Path(f.name)

        try:
            result = checker.check_file(temp_path)
            fixed_count = fixer.fix_file(temp_path, result, create_backup=False)

            assert fixed_count == 2  # Before list and before code
            content = temp_path.read_text()
            # Verify blank lines were inserted
            assert "Text\n\n- List" in content
            assert "More text\n\n```" in content
        finally:
            temp_path.unlink()

    @pytest.mark.parametrize(
        "content",
        [
            pytest.param(
                "# Title\n\nIntro paragraph.\n\n"
                "- First item that wraps onto\n"
                "  a second line.\n"
                "- Second item that also wraps onto\n"
                "  another continuation line.\n",
                id="hard_wrapped_unordered_list",
            ),
            pytest.param(
                "# Title\n\nIntro paragraph.\n\n"
                "1. First ordered item that wraps onto\n"
                "   a second line.\n"
                "2. Second ordered item that also wraps onto\n"
                "   another continuation line.\n",
                id="hard_wrapped_ordered_list",
            ),
            pytest.param(
                "# Title\n\nIntro paragraph.\n\n"
                "- First item with a lazy\n"
                "unindented continuation line.\n"
                "- Second item.\n",
                id="lazy_continuation_unordered_list",
            ),
            pytest.param(
                "# Title\n\nIntro paragraph.\n\n"
                "1. First ordered item with a lazy\n"
                "unindented continuation line.\n"
                "2. Second ordered item.\n",
                id="lazy_continuation_ordered_list",
            ),
        ],
    )
    @pytest.mark.parametrize("strategy_name", ["conservative", "aggressive"])
    def test_fix_leaves_valid_hard_wrapped_lists_untouched(
        self, tmp_path: Path, content: str, strategy_name: str
    ) -> None:
        """Valid hard-wrapped tight lists must produce zero previews and zero file mutations."""
        from check_md.rules import FixStrategy

        strategy = FixStrategy(strategy_name)
        fixer = FileFixer(strategy=strategy)
        checker = MarkdownChecker()

        md_file = tmp_path / "wrapped.md"
        md_file.write_bytes(content.encode("utf-8"))
        original_bytes = md_file.read_bytes()

        result = checker.check_file(md_file)
        assert result.violations == [], f"Expected 0 violations, got: {result.violations}"

        previews = fixer.preview_fixes(md_file, result)
        assert previews == [], f"Expected empty previews, got: {previews}"

        fixed_count = fixer.fix_file(md_file, result, create_backup=False)
        assert fixed_count == 0, f"Expected 0 fixes applied, got {fixed_count}"
        assert md_file.read_bytes() == original_bytes, "Valid wrapped list file was mutated"

    @pytest.mark.parametrize(
        ("input_content", "expected_content"),
        [
            pytest.param(
                "# Title\n\nIntro paragraph without blank line:\n"
                "- First item that wraps onto\n"
                "  a second line.\n"
                "- Second item that also wraps onto\n"
                "  another continuation line.\n",
                "# Title\n\nIntro paragraph without blank line:\n"
                "\n"
                "- First item that wraps onto\n"
                "  a second line.\n"
                "- Second item that also wraps onto\n"
                "  another continuation line.\n",
                id="unordered_wrapped_list_after_paragraph",
            ),
            pytest.param(
                "# Title\n\nIntro paragraph without blank line:\n"
                "1. First ordered item that wraps onto\n"
                "   a second line.\n"
                "2. Second ordered item that also wraps onto\n"
                "   another continuation line.\n",
                "# Title\n\nIntro paragraph without blank line:\n"
                "\n"
                "1. First ordered item that wraps onto\n"
                "   a second line.\n"
                "2. Second ordered item that also wraps onto\n"
                "   another continuation line.\n",
                id="ordered_wrapped_list_after_paragraph",
            ),
        ],
    )
    @pytest.mark.parametrize("strategy_name", ["conservative", "aggressive"])
    def test_fix_inserts_blank_line_only_before_first_item_of_wrapped_list(
        self, tmp_path: Path, input_content: str, expected_content: str, strategy_name: str
    ) -> None:
        """Fixing a wrapped list missing a leading blank line must keep the list tight."""
        from check_md.rules import FixStrategy

        strategy = FixStrategy(strategy_name)
        fixer = FileFixer(strategy=strategy)
        checker = MarkdownChecker()

        md_file = tmp_path / "missing_blank.md"
        md_file.write_text(input_content, encoding="utf-8")

        result = checker.check_file(md_file)
        assert len(result.violations) == 1, f"Expected 1 violation, got: {result.violations}"
        assert result.violations[0].line_number == 4

        previews = fixer.preview_fixes(md_file, result)
        assert len(previews) == 1, f"Expected 1 preview, got: {previews}"
        assert "Line 4:" in previews[0]

        fixed_count = fixer.fix_file(md_file, result, create_backup=False)
        assert fixed_count == 1, f"Expected 1 fix applied, got {fixed_count}"
        assert md_file.read_text(encoding="utf-8") == expected_content

        result_after = checker.check_file(md_file)
        assert result_after.violations == [], (
            f"Expected 0 violations after fix, got: {result_after.violations}"
        )


class TestRule4Fixes:
    """Tests for Rule 4 (Nested Code Blocks) fixes."""

    def test_fix_nested_code_block_simple(self) -> None:
        """Should increase outer fence length for nested block."""
        fixer = FileFixer()
        checker = MarkdownChecker()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write(
                "# Test\n\n"
                "```markdown\n"
                "Example:\n"
                "```bash\n"
                "command\n"
                "```\n"
                "```\n"
            )
            temp_path = Path(f.name)

        try:
            result = checker.check_file(temp_path)
            fixed_count = fixer.fix_file(temp_path, result, create_backup=False)

            # Should fix the violation
            assert fixed_count >= 1

            content = temp_path.read_text()
            # Outer fences should now be 4 backticks
            assert "````markdown" in content
            assert "````\n" in content or content.endswith("````")
            # Inner fence stays at 3
            assert "```bash" in content
        finally:
            temp_path.unlink()


class TestBackupManagement:
    """Tests for backup management features."""

    def test_has_backup_true(self) -> None:
        """Should return True when backup exists."""
        fixer = FileFixer()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("# Test\n")
            temp_path = Path(f.name)

        try:
            # Create backup
            backup_path = temp_path.with_suffix(temp_path.suffix + ".bak")
            backup_path.write_text("# Backup\n")

            assert fixer.has_backup(temp_path) is True

            backup_path.unlink()
        finally:
            temp_path.unlink()

    def test_has_backup_false(self) -> None:
        """Should return False when no backup exists."""
        fixer = FileFixer()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("# Test\n")
            temp_path = Path(f.name)

        try:
            assert fixer.has_backup(temp_path) is False
        finally:
            temp_path.unlink()

    def test_rollback_file_success(self) -> None:
        """Should restore from backup and remove backup file."""
        fixer = FileFixer()
        checker = MarkdownChecker()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            original_content = "# Test\n\n**Bold**\n"
            f.write(original_content)
            temp_path = Path(f.name)

        try:
            # Fix file (creates backup)
            result = checker.check_file(temp_path)
            fixer.fix_file(temp_path, result, create_backup=True)

            # Verify file was modified
            modified_content = temp_path.read_text()
            assert modified_content != original_content

            # Rollback
            rollback_success = fixer.rollback_file(temp_path)
            assert rollback_success is True

            # Verify restored to original
            restored_content = temp_path.read_text()
            assert restored_content == original_content

            # Verify backup removed
            backup_path = temp_path.with_suffix(temp_path.suffix + ".bak")
            assert not backup_path.exists()
        finally:
            temp_path.unlink(missing_ok=True)

    def test_rollback_file_no_backup(self) -> None:
        """Should return False when no backup exists."""
        fixer = FileFixer()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("# Test\n")
            temp_path = Path(f.name)

        try:
            rollback_success = fixer.rollback_file(temp_path)
            assert rollback_success is False
        finally:
            temp_path.unlink()

    def test_clean_backup_success(self) -> None:
        """Should remove backup file."""
        fixer = FileFixer()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("# Test\n")
            temp_path = Path(f.name)

        try:
            # Create backup
            backup_path = temp_path.with_suffix(temp_path.suffix + ".bak")
            backup_path.write_text("# Backup\n")

            # Clean backup
            clean_success = fixer.clean_backup(temp_path)
            assert clean_success is True
            assert not backup_path.exists()
        finally:
            temp_path.unlink()

    def test_clean_backup_no_backup(self) -> None:
        """Should return False when no backup exists."""
        fixer = FileFixer()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("# Test\n")
            temp_path = Path(f.name)

        try:
            clean_success = fixer.clean_backup(temp_path)
            assert clean_success is False
        finally:
            temp_path.unlink()


class TestComplexFixes:
    """Tests for complex fix scenarios."""

    def test_fix_combines_multiple_rule_violations(self) -> None:
        """Should fix violations from multiple rules in same file."""
        fixer = FileFixer()
        checker = MarkdownChecker()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write(
                "# Test\n\n"
                "**Bold Heading**\n\n"
                "Text\n"
                "- List\n"
            )
            temp_path = Path(f.name)

        try:
            result = checker.check_file(temp_path)
            fixed_count = fixer.fix_file(temp_path, result, create_backup=False)

            # Rule 1 (bold) + Rule 2 (list)
            assert fixed_count == 2

            content = temp_path.read_text()
            assert "#### Bold Heading" in content
            assert "Text\n\n- List" in content
        finally:
            temp_path.unlink()

    def test_bottom_up_fixing_preserves_line_numbers(self) -> None:
        """Should fix from bottom up to preserve line numbers."""
        fixer = FileFixer()
        checker = MarkdownChecker()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write(
                "Text1\n"
                "- List1\n\n"
                "Text2\n"
                "- List2\n\n"
                "Text3\n"
                "- List3\n"
            )
            temp_path = Path(f.name)

        try:
            result = checker.check_file(temp_path)
            # Should have violations on lines 2, 5, 8
            assert len(result.violations) == 3

            fixed_count = fixer.fix_file(temp_path, result, create_backup=False)
            assert fixed_count == 3

            # All lists should now have blank lines before them
            content = temp_path.read_text()
            assert "Text1\n\n- List1" in content
            assert "Text2\n\n- List2" in content
            assert "Text3\n\n- List3" in content
        finally:
            temp_path.unlink()

    def test_integration_with_checker(self) -> None:
        """Should successfully fix real violations found by checker."""
        fixer = FileFixer()
        checker = MarkdownChecker()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write(
                "# Document\n\n"
                "**Important**\n\n"
                "Paragraph text here.\n"
                "- Item 1\n"
                "- Item 2\n\n"
                "More text\n"
                "```python\n"
                "code\n"
                "```\n"
            )
            temp_path = Path(f.name)

        try:
            # Initial check
            result_before = checker.check_file(temp_path)
            initial_violations = len(result_before.violations)
            assert initial_violations > 0

            # Fix
            fixer.fix_file(temp_path, result_before, create_backup=False)

            # Re-check
            result_after = checker.check_file(temp_path)
            final_violations = len(result_after.violations)

            # Should have fewer violations (ideally 0)
            assert final_violations < initial_violations
        finally:
            temp_path.unlink()


class TestRule3CascadeIntegration:
    """Integration tests for Rule 3 cascade handling with FileFixer."""

    def test_conservative_mode_inserts_todo_for_cascade(self) -> None:
        """Should insert TODO heading when cascade is detected in conservative mode."""
        from check_md.rules import FixStrategy

        fixer = FileFixer(strategy=FixStrategy.CONSERVATIVE)
        checker = MarkdownChecker()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write(
                "## Section\n"
                "\n"
                "#### Subsection (violation)\n"
                "\n"
                "##### Details (would cascade)\n"
            )
            temp_path = Path(f.name)

        try:
            # Check for violations
            result = checker.check_file(temp_path)
            assert len(result.violations) == 1
            assert result.violations[0].line_number == 3

            # Fix in conservative mode
            fixed_count = fixer.fix_file(temp_path, result, create_backup=False)
            assert fixed_count == 1

            # Should have inserted TODO
            content = temp_path.read_text()
            assert "TODO: check-md" in content
            assert "#### Subsection" in content  # Original preserved

            # Re-check: Now has 2 violations (TODO + original structure issue)
            # This is intentional - conservative mode nags user to fix structure
            result_after = checker.check_file(temp_path)
            assert len(result_after.violations) == 2

            # First violation is the TODO
            assert "TODO placeholder" in result_after.violations[0].message
            assert result_after.violations[0].line_number == 3

            # Second violation is the original structure issue (still present)
            assert "increased by 2" in result_after.violations[1].message
            assert result_after.violations[1].line_number == 5
        finally:
            temp_path.unlink()

    def test_aggressive_mode_applies_cascades(self) -> None:
        """Should apply cascade fixes in aggressive mode in a single call."""
        from check_md.rules import FixStrategy

        fixer = FileFixer(strategy=FixStrategy.AGGRESSIVE)
        checker = MarkdownChecker()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write(
                "## Section\n"
                "\n"
                "#### Subsection (violation)\n"
                "\n"
                "##### Details (cascade)\n"
                "\n"
                "###### More (cascade)\n"
            )
            temp_path = Path(f.name)

        try:
            # Check violations
            result = checker.check_file(temp_path)
            assert len(result.violations) == 1

            # Single fix call should handle all cascades
            fixer.fix_file(temp_path, result, create_backup=False)

            # Should be clean now (no manual re-runs needed!)
            result_final = checker.check_file(temp_path)
            assert len(result_final.violations) == 0

            # Verify cascades were applied
            content = temp_path.read_text()
            assert "### Subsection" in content
            assert "#### Details" in content
            assert "##### More" in content
            assert "TODO" not in content
        finally:
            temp_path.unlink()

    def test_todo_removal_workflow(self) -> None:
        """Should remove TODO violations when fixed."""
        from check_md.rules import FixStrategy

        fixer = FileFixer(strategy=FixStrategy.CONSERVATIVE)
        checker = MarkdownChecker()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write(
                "## Section\n"
                "\n"
                "### TODO: check-md - add missing level 3 heading\n"
                "\n"
                "### Real Heading\n"
            )
            temp_path = Path(f.name)

        try:
            # Check: TODO is a violation
            result = checker.check_file(temp_path)
            assert len(result.violations) == 1
            assert "TODO placeholder" in result.violations[0].message

            # Fix: removes TODO
            fixed_count = fixer.fix_file(temp_path, result, create_backup=False)
            assert fixed_count == 1

            # Re-check: should be clean
            result_after = checker.check_file(temp_path)
            assert len(result_after.violations) == 0

            # Verify TODO was removed
            content = temp_path.read_text()
            assert "TODO" not in content
            assert "### Real Heading" in content
        finally:
            temp_path.unlink()

    def test_preview_fixes_with_no_violations(self) -> None:
        """Should return empty list when no violations to preview."""
        fixer = FileFixer()
        result = FileResult(file_path="test.md", violations=[], total_lines=10)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write("# Test\n\nNo violations here.\n")
            temp_path = Path(f.name)

        try:
            previews = fixer.preview_fixes(temp_path, result)
            assert previews == []
        finally:
            temp_path.unlink()

    def test_read_file_without_newline_ending(self) -> None:
        """Should handle files without newline at end correctly."""
        fixer = FileFixer()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            # Write file without trailing newline
            f.write("# Test")
            temp_path = Path(f.name)

        try:
            lines = fixer._read_file(temp_path)
            assert len(lines) == 1
            assert lines[0] == "# Test"
        finally:
            temp_path.unlink()


class TestFileFixerConfig:
    """Tests for CheckMdConfig integration in FileFixer."""

    def test_conservative_fix_and_preview_skip_disabled_rules(self, tmp_path: Path) -> None:
        """Conservative fix_file() and preview_fixes() should ignore disabled rules."""
        content = "# Title\n\n**Pseudo Heading**\n\nParagraph\n- Missing blank line\n"
        md_file = tmp_path / "doc.md"
        md_file.write_text(content, encoding="utf-8")

        config = CheckMdConfig(rules={"rule_2": RuleConfig(enabled=False)})
        fixer = FileFixer(strategy=FixStrategy.CONSERVATIVE, config=config)

        # Even if a FileResult contains a violation for the disabled rule,
        # FileFixer must not preview or apply fixes for disabled rules.
        synthetic_result = FileResult(
            file_path=str(md_file),
            total_lines=6,
            violations=[
                Violation(
                    rule_id="ADR-002-R2",
                    line_number=6,
                    severity=Severity.ERROR,
                    message="Missing blank line before unordered list",
                    context="- Missing blank line",
                    fix_hint="Add blank line before this element",
                )
            ],
        )

        previews = fixer.preview_fixes(md_file, synthetic_result)
        assert previews == []

        fixed_count = fixer.fix_file(md_file, synthetic_result, create_backup=False)
        assert fixed_count == 0
        assert md_file.read_text(encoding="utf-8") == content

    def test_aggressive_multipass_respects_disabled_rule(self, tmp_path: Path) -> None:
        """Aggressive multi-pass fixing should fix cascading enabled rules without
        touching disabled-rule lines or raising RuntimeError.
        """
        content = (
            "## Section\n"
            "\n"
            "Paragraph\n"
            "- List without blank line\n"
            "\n"
            "#### Subsection\n"
            "\n"
            "##### Details\n"
        )
        expected = (
            "## Section\n"
            "\n"
            "Paragraph\n"
            "- List without blank line\n"
            "\n"
            "### Subsection\n"
            "\n"
            "#### Details\n"
        )
        md_file = tmp_path / "doc.md"
        md_file.write_text(content, encoding="utf-8")

        config = CheckMdConfig(rules={"rule_2": RuleConfig(enabled=False)})
        checker = MarkdownChecker(config=config)
        fixer = FileFixer(strategy=FixStrategy.AGGRESSIVE, config=config)

        result = checker.check_file(md_file)
        assert [v.rule_id for v in result.violations] == ["ADR-002-R3"]

        fixed_count = fixer.fix_file(md_file, result, create_backup=False)

        assert fixed_count == 2
        assert md_file.read_text(encoding="utf-8") == expected
        result_after = checker.check_file(md_file)
        assert result_after.violations == []

    def test_fixer_config_none_preserves_default_rules(self, tmp_path: Path) -> None:
        """FileFixer(config=None) should keep all 5 rules active."""
        content = "Paragraph\n- Missing blank line\n"
        md_file = tmp_path / "doc.md"
        md_file.write_text(content, encoding="utf-8")

        checker = MarkdownChecker(config=None)
        fixer = FileFixer(strategy=FixStrategy.CONSERVATIVE, config=None)

        result = checker.check_file(md_file)
        fixed_count = fixer.fix_file(md_file, result, create_backup=False)

        assert fixed_count == 1
        assert md_file.read_text(encoding="utf-8") == "Paragraph\n\n- Missing blank line\n"


class TestFileFixerMathCollision:
    """Tests for FileFixer integration with MD-MATH-001 (RuleDollarMathCollision)."""

    def test_conservative_fix_and_preview_with_math_collision_rule(
        self, tmp_path: Path
    ) -> None:
        """Conservative FileFixer and preview_fixes() should fix MD-MATH-001 cleanly."""
        content = (
            "# Pricing\n"
            "\n"
            "- Frictionless $1/mo & $10/yr pricing\n"
            "- Valid math $O(1)$ and inline code `$50` stay untouched\n"
            "\n"
            "```bash\n"
            "price=$10\n"
            "```\n"
            "\n"
            "Total cost: $50 USD\n"
        )
        expected = (
            "# Pricing\n"
            "\n"
            "- Frictionless \\$1/mo & \\$10/yr pricing\n"
            "- Valid math $O(1)$ and inline code `$50` stay untouched\n"
            "\n"
            "```bash\n"
            "price=$10\n"
            "```\n"
            "\n"
            "Total cost: \\$50 USD\n"
        )
        md_file = tmp_path / "pricing.md"
        md_file.write_text(content, encoding="utf-8")

        math_rules = [RuleDollarMathCollision()]
        checker = MarkdownChecker(rules=math_rules)
        fixer = FileFixer(strategy=FixStrategy.CONSERVATIVE, rules=math_rules)

        result = checker.check_file(md_file)
        assert [v.line_number for v in result.violations] == [3, 10]

        previews = fixer.preview_fixes(md_file, result)
        assert len(previews) == 2
        assert all("[MD-MATH-001]" in p for p in previews)
        assert md_file.read_text(encoding="utf-8") == content

        fixed_count = fixer.fix_file(md_file, result, create_backup=False)
        assert fixed_count == 2
        assert md_file.read_text(encoding="utf-8") == expected
        assert checker.check_file(md_file).violations == []

    def test_aggressive_multipass_converges_with_math_and_adr002_rules(
        self, tmp_path: Path
    ) -> None:
        """Aggressive mode should fix ADR-002 cascades and MD-MATH-001 without RuntimeError."""
        content = (
            "## Overview\n"
            "\n"
            "Pricing summary:\n"
            "- Frictionless $1/mo & $10/yr pricing\n"
            "- Uses $variable in prose alongside $O(1)$ math\n"
            "\n"
            "#### Deep Heading\n"
            "\n"
            "##### Deeper Heading\n"
        )
        expected = (
            "## Overview\n"
            "\n"
            "Pricing summary:\n"
            "\n"
            "- Frictionless \\$1/mo & \\$10/yr pricing\n"
            "- Uses \\$variable in prose alongside $O(1)$ math\n"
            "\n"
            "### Deep Heading\n"
            "\n"
            "#### Deeper Heading\n"
        )
        md_file = tmp_path / "combined.md"
        md_file.write_text(content, encoding="utf-8")

        all_rules = [*get_all_rules(), RuleDollarMathCollision()]
        checker = MarkdownChecker(rules=all_rules)
        fixer = FileFixer(strategy=FixStrategy.AGGRESSIVE, rules=all_rules)

        result = checker.check_file(md_file)
        assert {v.rule_id for v in result.violations} == {
            "ADR-002-R2",
            "ADR-002-R3",
            "MD-MATH-001",
        }

        fixed_count = fixer.fix_file(md_file, result, create_backup=False)
        assert fixed_count >= 4
        assert md_file.read_text(encoding="utf-8") == expected
        assert checker.check_file(md_file).violations == []

    @pytest.mark.parametrize("strategy", [FixStrategy.CONSERVATIVE, FixStrategy.AGGRESSIVE])
    def test_indented_fenced_code_blocks_untouched_while_fixing_prose_collision(
        self, tmp_path: Path, strategy: FixStrategy
    ) -> None:
        """Issue #96 indented fences must stay byte-for-byte identical while prose '$' is fixed."""
        content = (
            "# Release Guide\n"
            "\n"
            "- Pricing summary: $1/mo & $10/yr tiers\n"
            "- Workflows:\n"
            "  - Release guard:\n"
            "    ```yaml\n"
            "    if: ${{ needs.release-please.outputs.releases_created == 'true' }}\n"
            "    ```\n"
            "1. Deploy:\n"
            "   - Tag image:\n"
            "     ```bash\n"
            '     --tag "${{ github.ref_name }}"\n'
            "     ```\n"
            "   - Callback:\n"
            "     - Redirect:\n"
            "       ```ts\n"
            "       const url = `${signUpBase}?\n"
            "         next=/dashboard`;\n"
            "       ```\n"
        )
        expected = content.replace("$1/mo & $10/yr", "\\$1/mo & \\$10/yr")
        md_file = tmp_path / "release.md"
        md_file.write_text(content, encoding="utf-8")

        all_rules = get_all_rules()
        checker = MarkdownChecker(rules=all_rules)
        fixer = FileFixer(strategy=strategy, rules=all_rules)

        result = checker.check_file(md_file)
        assert [v.line_number for v in result.violations] == [3]
        assert result.violations[0].rule_id == "MD-MATH-001"

        previews = fixer.preview_fixes(md_file, result)
        assert len(previews) == 1
        assert "[MD-MATH-001]" in previews[0]
        assert md_file.read_text(encoding="utf-8") == content

        fixed_count = fixer.fix_file(md_file, result, create_backup=False)
        assert fixed_count == 1
        assert md_file.read_text(encoding="utf-8") == expected
        assert checker.check_file(md_file).violations == []

    def test_file_with_only_indented_fenced_code_blocks_makes_zero_modifications(
        self, tmp_path: Path
    ) -> None:
        """A file with only issue #96 indented fences must produce 0 violations and 0 edits."""
        content = (
            "# CI Snippets\n"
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
        md_file.write_text(content, encoding="utf-8")

        all_rules = get_all_rules()
        checker = MarkdownChecker(rules=all_rules)
        fixer = FileFixer(strategy=FixStrategy.CONSERVATIVE, rules=all_rules)

        result = checker.check_file(md_file)
        assert result.violations == []
        assert fixer.preview_fixes(md_file, result) == []
        assert fixer.fix_file(md_file, result, create_backup=False) == 0
        assert md_file.read_text(encoding="utf-8") == content

    @pytest.mark.parametrize("strategy", [FixStrategy.CONSERVATIVE, FixStrategy.AGGRESSIVE])
    def test_issue_99_digit_leading_inline_math_file_makes_zero_modifications(
        self, tmp_path: Path, strategy: FixStrategy
    ) -> None:
        """Issue #99 repros 1-3 must report 0 violations, 0 fixes, and remain byte-identical."""
        content = (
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
        md_file = tmp_path / "issue_99_repro.md"
        md_file.write_text(content, encoding="utf-8")

        all_rules = get_all_rules()
        checker = MarkdownChecker(rules=all_rules)
        fixer = FileFixer(strategy=strategy, rules=all_rules)

        result = checker.check_file(md_file)
        assert result.violations == []
        assert fixer.preview_fixes(md_file, result) == []
        assert fixer.fix_file(md_file, result, create_backup=False) == 0
        assert md_file.read_text(encoding="utf-8") == content

    @pytest.mark.parametrize("strategy", [FixStrategy.CONSERVATIVE, FixStrategy.AGGRESSIVE])
    def test_issue_99_mixed_currency_and_digit_leading_math_fixes_only_currency(
        self, tmp_path: Path, strategy: FixStrategy
    ) -> None:
        """FileFixer escapes only currency '$' and preserves all inline math spans intact."""
        content = (
            "# Pricing and Coverage Summary\n"
            "\n"
            "Output resolution ($1024 \\times 1024$) and target ($\\ge 95\\%$, $100\\%$ core).\n"
            "\n"
            "- Pricing tiers are $15–$79+/mo or options $35, $50, or $100.\n"
            "- **$1.00 / mo:** Payment fee of $0.33 $\\rightarrow$ **33.0% loss** (Net: $0.67).\n"
            "- Fee is $10 for $1024 \\times 1024$ export.\n"
            "\n"
            "| Metric | Price | Actual | Threshold |\n"
            "| --- | --- | --- | --- |\n"
            "| **Statements** | Free | $99.18\\%$ | $95.00\\%$ |\n"
            "| **Pro Plan** | $10/mo | $99.18\\%$ | $95.00\\%$ |\n"
        )
        expected = (
            "# Pricing and Coverage Summary\n"
            "\n"
            "Output resolution ($1024 \\times 1024$) and target ($\\ge 95\\%$, $100\\%$ core).\n"
            "\n"
            "- Pricing tiers are \\$15–\\$79+/mo or options \\$35, \\$50, or \\$100.\n"
            "- **\\$1.00 / mo:** Payment fee of \\$0.33 $\\rightarrow$ **33.0% loss** "
            "(Net: \\$0.67).\n"
            "- Fee is \\$10 for $1024 \\times 1024$ export.\n"
            "\n"
            "| Metric | Price | Actual | Threshold |\n"
            "| --- | --- | --- | --- |\n"
            "| **Statements** | Free | $99.18\\%$ | $95.00\\%$ |\n"
            "| **Pro Plan** | \\$10/mo | $99.18\\%$ | $95.00\\%$ |\n"
        )
        md_file = tmp_path / "issue_99_mixed.md"
        md_file.write_text(content, encoding="utf-8")

        all_rules = get_all_rules()
        checker = MarkdownChecker(rules=all_rules)
        fixer = FileFixer(strategy=strategy, rules=all_rules)

        result = checker.check_file(md_file)
        assert [v.line_number for v in result.violations] == [5, 6, 7, 12]
        assert all(v.rule_id == "MD-MATH-001" for v in result.violations)

        previews = fixer.preview_fixes(md_file, result)
        assert len(previews) == 4
        assert all("[MD-MATH-001]" in p for p in previews)
        assert md_file.read_text(encoding="utf-8") == content

        fixed_count = fixer.fix_file(md_file, result, create_backup=False)
        assert fixed_count == 4
        assert md_file.read_text(encoding="utf-8") == expected

        second_result = checker.check_file(md_file)
        assert second_result.violations == []
        assert fixer.fix_file(md_file, second_result, create_backup=False) == 0
        assert md_file.read_text(encoding="utf-8") == expected


class TestFileFixerDateFormatting:
    """Tests for FileFixer integration and convergence with MD-DATE-001."""

    @pytest.mark.parametrize("strategy", [FixStrategy.CONSERVATIVE, FixStrategy.AGGRESSIVE])
    def test_fixes_unambiguous_dates_and_previews_cleanly(
        self, tmp_path: Path, strategy: FixStrategy
    ) -> None:
        """Unambiguous non-ISO dates should preview and fix in one pass."""
        content = (
            "# Release Notes\n"
            "\n"
            "**Author:** F. Andy Seidl<br>\n"
            "**Date:** August 27, 2026<br>\n"
            "**Last Updated:** 27-Aug-2026\n"
        )
        expected = (
            "# Release Notes\n"
            "\n"
            "**Author:** F. Andy Seidl<br>\n"
            "**Date:** 2026-08-27<br>\n"
            "**Last Updated:** 2026-08-27\n"
        )
        md_file = tmp_path / "notes.md"
        md_file.write_text(content, encoding="utf-8")

        date_rules = [RuleDateFormatting()]
        checker = MarkdownChecker(rules=date_rules)
        fixer = FileFixer(strategy=strategy, rules=date_rules)

        result = checker.check_file(md_file)
        assert [v.line_number for v in result.violations] == [4, 5]

        previews = fixer.preview_fixes(md_file, result)
        assert len(previews) == 2
        assert all("[MD-DATE-001]" in p for p in previews)
        assert md_file.read_text(encoding="utf-8") == content

        fixed_count = fixer.fix_file(md_file, result, create_backup=False)
        assert fixed_count == 2
        assert md_file.read_text(encoding="utf-8") == expected
        assert checker.check_file(md_file).violations == []

    @pytest.mark.parametrize("strategy", [FixStrategy.CONSERVATIVE, FixStrategy.AGGRESSIVE])
    def test_ambiguous_date_converges_cleanly_without_modifying_or_raising(
        self, tmp_path: Path, strategy: FixStrategy
    ) -> None:
        """Ambiguous dates must remain untouched without bogus previews or RuntimeError."""
        content = "# Doc\n\n**Date:** 01/02/2026\n"
        md_file = tmp_path / "ambiguous.md"
        md_file.write_text(content, encoding="utf-8")

        date_rules = [RuleDateFormatting()]
        checker = MarkdownChecker(rules=date_rules)
        fixer = FileFixer(strategy=strategy, rules=date_rules)

        result = checker.check_file(md_file)
        assert len(result.violations) == 1
        assert result.violations[0].auto_fixable is False

        assert fixer.preview_fixes(md_file, result) == []

        fixed_count = fixer.fix_file(md_file, result, create_backup=False)
        assert fixed_count == 0
        assert md_file.read_text(encoding="utf-8") == content

        remaining = checker.check_file(md_file)
        assert len(remaining.violations) == 1
        assert remaining.violations[0].rule_id == "MD-DATE-001"

    def test_aggressive_mixed_file_fixes_cascades_and_leaves_ambiguous_date(
        self, tmp_path: Path
    ) -> None:
        """Aggressive mode fixes ADR-002 cascades + unambiguous date and stops on ambiguous date."""
        content = (
            "# Title\n"
            "\n"
            "**Date:** August 23, 2026<br>\n"
            "**Last Updated:** 01/02/2026\n"
            "\n"
            "**Section Heading**\n"
            "\n"
            "#### Skipped Level\n"
            "\n"
            "##### Deep Level\n"
        )
        expected = (
            "# Title\n"
            "\n"
            "**Date:** 2026-08-23<br>\n"
            "**Last Updated:** 01/02/2026\n"
            "\n"
            "## Section Heading\n"
            "\n"
            "## Skipped Level\n"
            "\n"
            "### Deep Level\n"
        )
        md_file = tmp_path / "mixed.md"
        md_file.write_text(content, encoding="utf-8")

        all_rules = get_all_rules()
        checker = MarkdownChecker(rules=all_rules)
        fixer = FileFixer(strategy=FixStrategy.AGGRESSIVE, rules=all_rules)

        result = checker.check_file(md_file)
        fixed_count = fixer.fix_file(md_file, result, create_backup=False)

        assert fixed_count >= 4
        assert md_file.read_text(encoding="utf-8") == expected

        remaining = checker.check_file(md_file)
        assert len(remaining.violations) == 1
        assert remaining.violations[0].rule_id == "MD-DATE-001"
        assert remaining.violations[0].line_number == 4
        assert remaining.violations[0].auto_fixable is False

    def test_aggressive_still_raises_runtime_error_for_broken_auto_fixable_rule(
        self, tmp_path: Path
    ) -> None:
        """A broken auto_fixable=True rule failing to modify lines must still raise RuntimeError."""

        class _BrokenFixableRule(Rule):
            def __init__(self) -> None:
                super().__init__(
                    rule_id="TEST-BROKEN-001",
                    description="Broken fixable rule for testing RuntimeError safeguard",
                )

            def check_line(self, context: LineContext) -> list[Violation]:
                if "BROKEN" in context.line:
                    return [
                        Violation(
                            rule_id=self.rule_id,
                            line_number=context.line_number,
                            severity=self.severity,
                            message="Broken test violation",
                            context=context.line.strip(),
                            auto_fixable=True,
                        )
                    ]
                return []

        md_file = tmp_path / "broken.md"
        md_file.write_text("BROKEN line\n", encoding="utf-8")

        rules = [_BrokenFixableRule()]
        checker = MarkdownChecker(rules=rules)
        fixer = FileFixer(strategy=FixStrategy.AGGRESSIVE, rules=rules)

        result = checker.check_file(md_file)
        assert len(result.violations) == 1

        with pytest.raises(RuntimeError, match="Unable to fix violations"):
            fixer.fix_file(md_file, result, create_backup=False)


