"""
test_rule2_block_separation.py — Tests for Rule 2: Block Separation.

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

from dataclasses import dataclass
from typing import List

import pytest

from check_md.models import LineContext, Severity, Violation
from check_md.rules import Rule2BlockSeparation


@dataclass
class BlockTypeTestCase:
    """Test case for block type violations (mirrors Kotlin TestCase pattern)."""

    lines: List[str]
    expected_line: int
    expected_message_fragment: str


@pytest.fixture
def rule() -> Rule2BlockSeparation:
    """Create rule instance for testing."""
    return Rule2BlockSeparation()


class TestRule2BlockSeparation:
    """Test suite for Rule 2: Block Separation."""

    @pytest.mark.parametrize("test_case", [
        # ==================================================================
        # Missing Blank Lines Before Various Block Types
        # ==================================================================
        pytest.param(
            BlockTypeTestCase(
                lines=[
                    "This is some text.\n",
                    "- List item 1\n",
                    "- List item 2\n",
                ],
                expected_line=2,
                expected_message_fragment="unordered list"
            ),
            id="unordered_list"
        ),
        pytest.param(
            BlockTypeTestCase(
                lines=[
                    "Here's a numbered list:\n",
                    "1. First item\n",
                    "2. Second item\n",
                ],
                expected_line=2,
                expected_message_fragment="ordered list"
            ),
            id="ordered_list"
        ),
        pytest.param(
            BlockTypeTestCase(
                lines=[
                    "Here's some code:\n",
                    "```python\n",
                    "print('hello')\n",
                    "```\n",
                ],
                expected_line=2,
                expected_message_fragment="code block"
            ),
            id="code_block"
        ),
        pytest.param(
            BlockTypeTestCase(
                lines=[
                    "Some text here.\n",
                    "> This is a quote\n",
                ],
                expected_line=2,
                expected_message_fragment="block quote"
            ),
            id="blockquote"
        ),
        pytest.param(
            BlockTypeTestCase(
                lines=[
                    "Intro paragraph:\n",
                    "> Line one of the quote,\n",
                    "> line two of the quote,\n",
                    "> line three.\n",
                ],
                expected_line=2,
                expected_message_fragment="block quote"
            ),
            id="multiline_blockquote"
        ),
        pytest.param(
            BlockTypeTestCase(
                lines=[
                    "Intro paragraph:\n",
                    "> Line one of the quote,\n",
                    ">\n",
                    "> Line two of the quote.\n",
                ],
                expected_line=2,
                expected_message_fragment="block quote"
            ),
            id="multiline_blockquote_with_paragraph_break"
        ),
        pytest.param(
            BlockTypeTestCase(
                lines=[
                    "Section one.\n",
                    "---\n",
                    "Section two.\n",
                ],
                expected_line=2,
                expected_message_fragment="horizontal rule"
            ),
            id="horizontal_rule"
        ),
        pytest.param(
            BlockTypeTestCase(
                lines=[
                    "Here's a table:\n",
                    "| Column 1 | Column 2 |\n",
                    "| -------- | -------- |\n",
                    "| Data 1   | Data 2   |\n",
                ],
                expected_line=2,
                expected_message_fragment="table"
            ),
            id="table"
        ),
    ])
    def test_detects_missing_blank_before_blocks(
        self, rule: Rule2BlockSeparation, test_case: BlockTypeTestCase
    ) -> None:
        """Should detect missing blank lines before various block types per ADR-002."""
        violations = rule.check_file(test_case.lines)

        assert len(violations) == 1, \
            f"Expected 1 violation, got {len(violations)}: {violations}"
        assert violations[0].rule_id == "ADR-002-R2", \
            f"Expected rule_id 'ADR-002-R2', got '{violations[0].rule_id}'"
        assert violations[0].line_number == test_case.expected_line, \
            f"Expected violation at line {test_case.expected_line}, got {violations[0].line_number}"
        assert violations[0].severity == Severity.ERROR, \
            f"Expected severity ERROR, got {violations[0].severity}"
        assert test_case.expected_message_fragment in violations[0].message.lower(), \
            f"Expected message to contain '{test_case.expected_message_fragment}', got '{violations[0].message}'"

    def test_allows_blank_line_before_list(self, rule: Rule2BlockSeparation) -> None:
        """Should not flag when blank line exists before list."""
        lines = [
            "This is some text.",
            "",
            "- List item 1",
            "- List item 2",
        ]

        violations = rule.check_file(lines)

        assert len(violations) == 0

    def test_allows_blank_line_before_code_block(self, rule: Rule2BlockSeparation) -> None:
        """Should not flag when blank line exists before code block."""
        lines = [
            "Here's some code:",
            "",
            "```python",
            "print('hello')",
            "```",
        ]

        violations = rule.check_file(lines)

        assert len(violations) == 0

    def test_ignores_list_at_file_start(self, rule: Rule2BlockSeparation) -> None:
        """Should not flag list at very start of file."""
        lines = [
            "- First item",
            "- Second item",
        ]

        violations = rule.check_file(lines)

        assert len(violations) == 0

    def test_ignores_list_continuation(self, rule: Rule2BlockSeparation) -> None:
        """Should not flag continuation of list items."""
        lines = [
            "Text before.",
            "",
            "- First item",
            "- Second item",
            "- Third item",
        ]

        violations = rule.check_file(lines)

        # Should only flag if first item was missing blank line (it's not)
        assert len(violations) == 0

    def test_detects_multiple_violations(self, rule: Rule2BlockSeparation) -> None:
        """Should detect multiple violations in same file."""
        lines = [
            "Text.",
            "- List 1",
            "",
            "More text.",
            "```python",
            "code",
            "```",
        ]

        violations = rule.check_file(lines)

        assert len(violations) == 2
        assert violations[0].line_number == 2  # List
        assert violations[1].line_number == 5  # Code block

    def test_handles_indented_lists(self, rule: Rule2BlockSeparation) -> None:
        """Should detect violations in indented lists."""
        lines = [
            "Text.",
            "  - Indented list",
        ]

        violations = rule.check_file(lines)

        assert len(violations) == 1
        assert violations[0].line_number == 2

    def test_handles_different_list_markers(self, rule: Rule2BlockSeparation) -> None:
        """Should detect violations with -, *, + list markers."""
        lines = [
            "Text.",
            "- Dash list",
            "",
            "Text.",
            "* Star list",
            "",
            "Text.",
            "+ Plus list",
        ]

        violations = rule.check_file(lines)

        assert len(violations) == 3

    def test_ignores_violations_inside_code_blocks(self, rule: Rule2BlockSeparation) -> None:
        """Should not check inside code blocks."""
        lines = [
            "```markdown",
            "Text here.",
            "- List without blank line",
            "```",
        ]

        violations = rule.check_file(lines)

        assert len(violations) == 0

    # ==================================================================
    # Edge Cases for fix_violation
    # ==================================================================

    def test_fix_handles_out_of_bounds_line_number(self, rule: Rule2BlockSeparation) -> None:
        """Should handle violation with invalid line number gracefully."""
        lines = [
            "Text.\n",
            "- List\n",
        ]

        # Create violation with out-of-bounds line number
        violation = Violation(
            rule_id="ADR-002-R2",
            line_number=999,  # Beyond file length
            severity=Severity.ERROR,
            message="Test",
            context="",
            fix_hint=""
        )

        fixed_lines = rule.fix_violation(lines, violation)

        # Should return lines unchanged when line number is invalid
        assert fixed_lines == lines

    def test_fix_inserts_blank_line_correctly(self, rule: Rule2BlockSeparation) -> None:
        """Should insert blank line before block construct."""
        lines = [
            "Text.\n",
            "- List\n",
        ]

        violations = rule.check_file(lines)
        assert len(violations) == 1

        fixed_lines = rule.fix_violation(lines, violations[0])

        # Should have blank line inserted before list
        expected = [
            "Text.\n",
            "\n",
            "- List\n",
        ]
        assert fixed_lines == expected

    def test_allows_multiline_blockquote_with_blank_line(self, rule: Rule2BlockSeparation) -> None:
        """Should not flag any violations for a multi-line block quote preceded by a blank line."""
        lines = [
            "Intro paragraph.\n",
            "\n",
            "> Line one of the quote,\n",
            "> line two of the quote,\n",
            ">\n",
            "> line three.\n",
        ]

        violations = rule.check_file(lines)

        assert len(violations) == 0, f"Expected 0 violations, got {len(violations)}: {violations}"

    def test_ignores_blockquote_at_file_start(self, rule: Rule2BlockSeparation) -> None:
        """Should not flag block quote at very start of file."""
        lines = [
            "> Line one of the quote,\n",
            "> line two of the quote.\n",
        ]

        violations = rule.check_file(lines)

        assert len(violations) == 0, f"Expected 0 violations, got {len(violations)}: {violations}"

    def test_fix_leaves_valid_multiline_blockquote_unchanged(self, rule: Rule2BlockSeparation) -> None:
        """Should not modify a valid multi-line block quote with or without paragraph breaks."""
        lines = [
            "Intro paragraph.\n",
            "\n",
            "> Line one of the quote,\n",
            "> line two of the quote,\n",
            ">\n",
            "> line three.\n",
        ]

        violations = rule.check_file(lines)
        assert len(violations) == 0, f"Expected 0 violations, got {len(violations)}: {violations}"

    def test_fix_only_inserts_blank_line_before_first_line_of_blockquote(self, rule: Rule2BlockSeparation) -> None:
        """Should only insert a blank line before the first line of a blockquote and leave the rest unchanged."""
        lines = [
            "Intro paragraph.\n",
            "> Line one of the quote,\n",
            "> line two of the quote,\n",
            ">\n",
            "> line three.\n",
        ]

        violations = rule.check_file(lines)
        assert len(violations) == 1, f"Expected 1 violation, got {len(violations)}: {violations}"
        assert violations[0].line_number == 2

        fixed_lines = rule.fix_violation(lines, violations[0])

        expected = [
            "Intro paragraph.\n",
            "\n",
            "> Line one of the quote,\n",
            "> line two of the quote,\n",
            ">\n",
            "> line three.\n",
        ]
        assert fixed_lines == expected

    # ==================================================================
    # Hard-Wrapped, Lazy, Nested, and Loose List Continuations (#64)
    # ==================================================================

    @pytest.mark.parametrize(
        "lines",
        [
            pytest.param(
                [
                    "Intro paragraph.\n",
                    "\n",
                    "- First item that wraps onto\n",
                    "  a second line.\n",
                    "- Second item.\n",
                ],
                id="unordered_dash_two_line_wrap",
            ),
            pytest.param(
                [
                    "Intro paragraph.\n",
                    "\n",
                    "- First item that wraps across\n",
                    "  a second line and continues\n",
                    "  onto a third line as well.\n",
                    "- Second item.\n",
                ],
                id="unordered_dash_three_line_wrap",
            ),
            pytest.param(
                [
                    "Intro paragraph.\n",
                    "\n",
                    "- First item wrapped onto\n",
                    "  continuation line one.\n",
                    "- Second item also wrapped onto\n",
                    "  continuation line two.\n",
                    "- Third item wrapped across\n",
                    "  continuation line three and\n",
                    "  continuation line four.\n",
                ],
                id="unordered_consecutive_wrapped_items",
            ),
            pytest.param(
                [
                    "Intro paragraph.\n",
                    "\n",
                    "* Star item wrapped onto\n",
                    "  a continuation line.\n",
                    "* Second star item.\n",
                ],
                id="unordered_star_marker_wrapped",
            ),
            pytest.param(
                [
                    "Intro paragraph.\n",
                    "\n",
                    "+ Plus item wrapped onto\n",
                    "  a continuation line.\n",
                    "+ Second plus item.\n",
                ],
                id="unordered_plus_marker_wrapped",
            ),
            pytest.param(
                [
                    "Intro paragraph.\n",
                    "\n",
                    "1. First ordered item that wraps onto\n",
                    "   a second line.\n",
                    "2. Second ordered item.\n",
                ],
                id="ordered_two_line_wrap",
            ),
            pytest.param(
                [
                    "Intro paragraph.\n",
                    "\n",
                    "1. First ordered item that wraps across\n",
                    "   a second line and continues\n",
                    "   onto a third line.\n",
                    "2. Second ordered item also wrapped onto\n",
                    "   another continuation line.\n",
                    "3. Third ordered item.\n",
                ],
                id="ordered_multiline_and_consecutive_wraps",
            ),
            pytest.param(
                [
                    "Intro paragraph.\n",
                    "\n",
                    "- Unordered item with a lazy\n",
                    "unindented continuation line.\n",
                    "- Next unordered sibling item.\n",
                ],
                id="unordered_lazy_unindented_continuation",
            ),
            pytest.param(
                [
                    "Intro paragraph.\n",
                    "\n",
                    "1. Ordered item with a lazy\n",
                    "unindented continuation line.\n",
                    "2. Next ordered sibling item.\n",
                ],
                id="ordered_lazy_unindented_continuation",
            ),
            pytest.param(
                [
                    "Intro paragraph.\n",
                    "\n",
                    "- Parent item that wraps onto\n",
                    "  a second line.\n",
                    "  - Nested child item that wraps onto\n",
                    "    a child continuation line.\n",
                    "  - Second nested child item.\n",
                    "- Next parent item after dedenting.\n",
                ],
                id="nested_unordered_wrapped_parent_and_child_with_dedent",
            ),
            pytest.param(
                [
                    "Intro paragraph.\n",
                    "\n",
                    "1. Ordered parent item that wraps onto\n",
                    "   a continuation line.\n",
                    "   - Nested unordered child that wraps onto\n",
                    "     a child continuation line.\n",
                    "2. Second ordered parent item after dedenting.\n",
                    "   1. Nested ordered child that wraps onto\n",
                    "      another continuation line.\n",
                    "3. Third ordered parent item.\n",
                ],
                id="mixed_ordered_and_unordered_nested_wraps",
            ),
            pytest.param(
                [
                    "Intro paragraph.\n",
                    "\n",
                    "- Loose item first paragraph that wraps onto\n",
                    "  a second line.\n",
                    "\n",
                    "  Indented second paragraph inside item one.\n",
                    "- Second sibling item.\n",
                ],
                id="loose_unordered_list_indented_paragraph_continuation",
            ),
            pytest.param(
                [
                    "Intro paragraph.\n",
                    "\n",
                    "1. Loose ordered item first paragraph.\n",
                    "\n",
                    "   Indented continuation paragraph in item one.\n",
                    "2. Second ordered sibling item.\n",
                ],
                id="loose_ordered_list_indented_paragraph_continuation",
            ),
            pytest.param(
                [
                    "Intro paragraph.\n",
                    "\n",
                    "- Item with a nested block quote:\n",
                    "\n",
                    "  > Indented quote inside list item.\n",
                    "- Next sibling item.\n",
                ],
                id="loose_list_with_indented_nested_blockquote",
            ),
            pytest.param(
                [
                    "- First item at file start that wraps onto\n",
                    "  a continuation line.\n",
                    "- Second item at file start.\n",
                ],
                id="hard_wrapped_list_at_file_start",
            ),
        ],
    )
    def test_allows_hard_wrapped_and_continued_list_items(
        self, rule: Rule2BlockSeparation, lines: list[str]
    ) -> None:
        """Should not report false-positive violations on valid wrapped/continued list items."""
        violations = rule.check_file(lines)

        assert len(violations) == 0, (
            f"Expected 0 violations for valid continued list, got {len(violations)}: {violations}"
        )

    @pytest.mark.parametrize(
        "test_case",
        [
            pytest.param(
                BlockTypeTestCase(
                    lines=[
                        "## Section Heading\n",
                        "- Item immediately after heading\n",
                        "- Second item\n",
                    ],
                    expected_line=2,
                    expected_message_fragment="unordered list",
                ),
                id="heading_directly_before_unordered_list",
            ),
            pytest.param(
                BlockTypeTestCase(
                    lines=[
                        "### Subheading\n",
                        "1. First ordered item after heading\n",
                        "2. Second ordered item\n",
                    ],
                    expected_line=2,
                    expected_message_fragment="ordered list",
                ),
                id="heading_directly_before_ordered_list",
            ),
            pytest.param(
                BlockTypeTestCase(
                    lines=[
                        "- Earlier list item wrapped onto\n",
                        "  a continuation line.\n",
                        "\n",
                        "New top-level paragraph closing the earlier list:\n",
                        "- New list missing blank line\n",
                        "- Second item of new list\n",
                    ],
                    expected_line=5,
                    expected_message_fragment="unordered list",
                ),
                id="closed_list_then_blank_then_paragraph_then_unordered_list",
            ),
            pytest.param(
                BlockTypeTestCase(
                    lines=[
                        "1. Earlier ordered list item.\n",
                        "\n",
                        "New top-level paragraph closing the earlier list:\n",
                        "1. New ordered list missing blank line\n",
                    ],
                    expected_line=4,
                    expected_message_fragment="ordered list",
                ),
                id="closed_list_then_blank_then_paragraph_then_ordered_list",
            ),
            pytest.param(
                BlockTypeTestCase(
                    lines=[
                        "- Earlier list item\n",
                        "## Interrupting Heading\n",
                        "- New list immediately after heading\n",
                    ],
                    expected_line=3,
                    expected_message_fragment="unordered list",
                ),
                id="interrupting_heading_closes_list",
            ),
            pytest.param(
                BlockTypeTestCase(
                    lines=[
                        "- Earlier list item\n",
                        "\n",
                        "---\n",
                        "- New list immediately after horizontal rule\n",
                    ],
                    expected_line=4,
                    expected_message_fragment="unordered list",
                ),
                id="interrupting_horizontal_rule_closes_list",
            ),
            pytest.param(
                BlockTypeTestCase(
                    lines=[
                        "- Earlier list item\n",
                        "\n",
                        "```python\n",
                        "x = 1\n",
                        "```\n",
                        "- New list immediately after code block\n",
                    ],
                    expected_line=6,
                    expected_message_fragment="unordered list",
                ),
                id="interrupting_code_fence_closes_list",
            ),
            pytest.param(
                BlockTypeTestCase(
                    lines=[
                        "- Earlier list item\n",
                        "\n",
                        "> Top-level block quote interrupting list.\n",
                        "- New list immediately after block quote\n",
                    ],
                    expected_line=4,
                    expected_message_fragment="unordered list",
                ),
                id="interrupting_blockquote_closes_list",
            ),
            pytest.param(
                BlockTypeTestCase(
                    lines=[
                        "- Earlier list item\n",
                        "\n",
                        "| Col A | Col B |\n",
                        "| ----- | ----- |\n",
                        "| 1     | 2     |\n",
                        "- New list immediately after table\n",
                    ],
                    expected_line=6,
                    expected_message_fragment="unordered list",
                ),
                id="interrupting_table_closes_list",
            ),
            pytest.param(
                BlockTypeTestCase(
                    lines=[
                        "Paragraph directly before wrapped unordered list:\n",
                        "- First item that wraps onto\n",
                        "  a second line.\n",
                        "- Second item that also wraps onto\n",
                        "  another continuation line.\n",
                    ],
                    expected_line=2,
                    expected_message_fragment="unordered list",
                ),
                id="wrapped_unordered_list_missing_blank_flags_only_first_item",
            ),
            pytest.param(
                BlockTypeTestCase(
                    lines=[
                        "Paragraph directly before wrapped ordered list:\n",
                        "1. First ordered item that wraps onto\n",
                        "   a second line.\n",
                        "2. Second ordered item that also wraps onto\n",
                        "   another continuation line.\n",
                    ],
                    expected_line=2,
                    expected_message_fragment="ordered list",
                ),
                id="wrapped_ordered_list_missing_blank_flags_only_first_item",
            ),
        ],
    )
    def test_detects_genuine_list_separation_violations_regression_guards(
        self, rule: Rule2BlockSeparation, test_case: BlockTypeTestCase
    ) -> None:
        """Should continue flagging genuine missing blank lines when lists open or reopen."""
        violations = rule.check_file(test_case.lines)

        assert len(violations) == 1, (
            f"Expected exactly 1 violation at line {test_case.expected_line}, "
            f"got {len(violations)}: {violations}"
        )
        assert violations[0].rule_id == "ADR-002-R2", (
            f"Expected rule_id 'ADR-002-R2', got '{violations[0].rule_id}'"
        )
        assert violations[0].line_number == test_case.expected_line, (
            f"Expected violation at line {test_case.expected_line}, got {violations[0].line_number}"
        )
        assert violations[0].severity == Severity.ERROR, (
            f"Expected severity ERROR, got {violations[0].severity}"
        )
        assert test_case.expected_message_fragment in violations[0].message.lower(), (
            f"Expected message to contain '{test_case.expected_message_fragment}', "
            f"got '{violations[0].message}'"
        )

    def test_check_line_preserves_standalone_behavior(
        self, rule: Rule2BlockSeparation
    ) -> None:
        """Direct check_line() calls should preserve backward-compatible Rule ABC behavior."""
        # Sibling item directly after another list item: allowed
        sibling_ctx = LineContext(
            line_number=2,
            line="- Second item\n",
            prev_line="- First item\n",
            next_line=None,
            in_code_block=False,
        )
        assert rule.check_line(sibling_ctx) == []

        # List item directly after a paragraph: flagged
        violation_ctx = LineContext(
            line_number=2,
            line="- First item\n",
            prev_line="Intro paragraph.\n",
            next_line=None,
            in_code_block=False,
        )
        violations = rule.check_line(violation_ctx)
        assert len(violations) == 1
        assert violations[0].line_number == 2
        assert "unordered list" in violations[0].message.lower()
