"""
rules.py — Rule implementations for LEAP ADR 002 Markdown formatting standards.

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

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import Any, Optional, Set

from .config import DEFAULT_MATH_FLAVOR, VALID_FLAVOR_TARGETS
from .models import LineContext, Severity, Violation


class FixStrategy(Enum):
    """Strategy for applying auto-fixes to violations.

    NONE: Do not apply fixes (check-only mode)
    CONSERVATIVE: Safe fixes only, insert placeholders when uncertain
    AGGRESSIVE: Apply all fixes including cascading changes
    """

    NONE = "none"
    CONSERVATIVE = "conservative"
    AGGRESSIVE = "aggressive"


# Patterns for ignore comments
IGNORE_COMMENT_PATTERN = re.compile(r"<!--\s*check-md-ignore\s*-->")
IGNORE_NEXT_PATTERN = re.compile(r"<!--\s*check-md-ignore-next\s*-->")
IGNORE_BEGIN_PATTERN = re.compile(r"<!--\s*check-md-ignore-begin\s*-->")
IGNORE_END_PATTERN = re.compile(r"<!--\s*check-md-ignore-end\s*-->")


def build_ignore_set(lines: list[str]) -> Set[int]:
    """Build set of line numbers to ignore based on HTML comments.

    Supports four comment formats:
    - `<!-- check-md-ignore -->` - ignores the line with the comment
    - `<!-- check-md-ignore-next -->` - ignores the next line
    - `<!-- check-md-ignore-begin -->` - start ignoring all lines
    - `<!-- check-md-ignore-end -->` - stop ignoring

    Args:
        lines: List of file lines (1-indexed line numbers will be returned)

    Returns:
        Set of 1-indexed line numbers to ignore
    """
    ignored_lines: Set[int] = set()
    ignoring_range = False

    for i, line in enumerate(lines):
        line_num = i + 1  # Convert to 1-indexed

        # Check for range begin/end
        if IGNORE_BEGIN_PATTERN.search(line):
            ignoring_range = True
            ignored_lines.add(line_num)  # Ignore the begin comment line itself
            continue

        if IGNORE_END_PATTERN.search(line):
            ignoring_range = False
            ignored_lines.add(line_num)  # Ignore the end comment line itself
            continue

        # If we're in an ignore range, ignore this line
        if ignoring_range:
            ignored_lines.add(line_num)
            continue

        # Check for single-line ignore comment on current line
        if IGNORE_COMMENT_PATTERN.search(line):
            ignored_lines.add(line_num)

        # Check for ignore-next comment
        if IGNORE_NEXT_PATTERN.search(line):
            # Ignore the next line (if it exists)
            if i + 1 < len(lines):
                ignored_lines.add(line_num + 1)

    return ignored_lines


# CommonMark Section 2.2 / 4.1 / 4.5 / 5.2 constants and patterns
_TAB_STOP = 4
_MAX_FENCE_RELATIVE_INDENT = 3
_MAX_LIST_MARKER_SPACES = 4
_THEMATIC_BREAK_PATTERN = re.compile(
    r"^(?:(?:-[ \t]*){3,}|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,})$"
)
_LIST_MARKER_PATTERN = re.compile(r"^([-*+]|\d{1,9}[.)])(?:([ \t]+)(.*)|)$")
_FENCE_OPEN_PATTERN = re.compile(r"^(`{3,}|~{3,})(.*)$")
_FENCE_CLOSE_PATTERN = re.compile(r"^(`{3,}|~{3,})[ \t]*$")


class _LineKind(Enum):
    """Line classification produced by ``_CodeFenceTracker.step()``."""

    BLANK = "blank"
    FENCE_OPEN = "fence_open"
    FENCE_BODY = "fence_body"
    FENCE_CLOSE = "fence_close"
    INDENTED_CODE = "indented_code"
    LIST_ITEM = "list_item"
    NORMAL = "normal"


def _advance_columns(start_col: int, whitespace: str) -> int:
    """Advance visual column index across spaces and 4-column CommonMark tab stops."""
    col = start_col
    for ch in whitespace:
        if ch == "\t":
            col += _TAB_STOP - (col % _TAB_STOP)
        else:
            col += 1
    return col


def _leading_indent_columns(text: str) -> tuple[int, str]:
    """Compute leading indentation width using 4-column CommonMark tab stops.

    Args:
        text: Single line with trailing newline characters stripped

    Returns:
        Tuple of ``(indent_col, rest)`` where ``indent_col`` is the visual column
        index of the first non-space/non-tab character and ``rest`` is the remainder
    """
    col = 0
    idx = 0
    length = len(text)
    while idx < length:
        ch = text[idx]
        if ch == " ":
            col += 1
        elif ch == "\t":
            col += _TAB_STOP - (col % _TAB_STOP)
        else:
            break
        idx += 1
    return col, text[idx:]


def _parse_list_marker_content_col(indent_col: int, rest: str) -> int | None:
    """Parse a CommonMark list marker and compute its item content column.

    Implements CommonMark Section 5.2 list-item marker width rules while excluding
    thematic breaks (Section 4.1, e.g., ``---`` or ``* * *``):
    - Bullet markers: ``-``, ``*``, ``+``
    - Ordered markers: 1 to 9 ASCII digits followed by ``.`` or ``)``
    - Empty items or markers followed by 5+ spaces of indentation set the content
      column to ``indent_col + len(marker) + 1``; otherwise the separating spaces
      (with 4-column tab expansion) determine the content column.

    Args:
        indent_col: Expanded leading visual column of the line
        rest: Line content after leading indentation

    Returns:
        Item content column index if ``rest`` starts a list item, or ``None``
    """
    if _THEMATIC_BREAK_PATTERN.match(rest):
        return None

    match = _LIST_MARKER_PATTERN.match(rest)
    if not match:
        return None

    marker, whitespace, trailing = match.groups()
    after_marker_col = indent_col + len(marker)
    if not whitespace or not trailing:
        return after_marker_col + 1

    content_col = _advance_columns(after_marker_col, whitespace)
    if content_col - after_marker_col > _MAX_LIST_MARKER_SPACES:
        return after_marker_col + 1
    return content_col


def _match_fence_open(rest: str) -> tuple[str, int] | None:
    """Match a CommonMark opening code fence (Section 4.5).

    Args:
        rest: Line content after leading indentation

    Returns:
        ``(fence_char, fence_len)`` if valid opening fence, else ``None``
    """
    match = _FENCE_OPEN_PATTERN.match(rest)
    if not match:
        return None
    marker, info = match.groups()
    # CommonMark Section 4.5: backtick fence info strings cannot contain backticks
    if marker[0] == "`" and "`" in info:
        return None
    return marker[0], len(marker)


def _match_fence_close(rest: str, fence_char: str, fence_len: int) -> bool:
    """Return True if ``rest`` is a valid CommonMark closing fence for the active block."""
    match = _FENCE_CLOSE_PATTERN.match(rest)
    if not match:
        return False
    marker = match.group(1)
    return marker[0] == fence_char and len(marker) >= fence_len


class _CodeFenceTracker:
    """Track CommonMark list-item containers, fenced code blocks, and indented code blocks.

    Maintains a stack of active list-item content columns so fenced code blocks
    indented 4 or more spaces inside single or nested list items are recognized
    (``container_col <= indent_col <= container_col + 3``) while preserving
    CommonMark indented code block rules (``indent_col >= container_col + 4``
    after a blank line or continuing indented code) and closing unclosed indented
    fences whenever subsequent content exits the enclosing list container.
    """

    __slots__ = (
        "list_indents",
        "in_fenced_code",
        "fence_char",
        "fence_len",
        "fence_container_col",
        "in_indented_code",
        "prev_blank",
    )

    def __init__(self) -> None:
        self.list_indents: list[int] = []
        self.in_fenced_code: bool = False
        self.fence_char: str = ""
        self.fence_len: int = 0
        self.fence_container_col: int = 0
        self.in_indented_code: bool = False
        self.prev_blank: bool = True

    @property
    def fence_marker(self) -> str | None:
        """Return the active opening fence delimiter (e.g., ``'```'``), or ``None``."""
        return self.fence_char * self.fence_len if self.in_fenced_code else None

    def mark_blank(self) -> None:
        """Record a blank line outside fenced code (preserves open list containers)."""
        self.in_indented_code = False
        self.prev_blank = True

    def mark_non_blank(self) -> None:
        """Record a non-blank line consumed by an external multi-line construct."""
        self.in_indented_code = False
        self.prev_blank = False

    def _close_fence(self) -> None:
        """Reset active fenced code block state while preserving list containers."""
        self.in_fenced_code = False
        self.fence_char = ""
        self.fence_len = 0
        self.fence_container_col = 0

    def _step_in_fenced_code(self, indent_col: int, rest: str) -> _LineKind | None:
        """Handle a line while inside an open fenced code block.

        Returns ``FENCE_BODY`` or ``FENCE_CLOSE`` when the line belongs to the
        active fence, or ``None`` if an unclosed indented fence ended because the
        line outdented past ``fence_container_col`` and must be re-classified.
        """
        if not rest:
            self.prev_blank = False
            return _LineKind.FENCE_BODY

        # Unclosed indented fence ends when a non-blank line exits its list container
        if self.fence_container_col > 0 and indent_col < self.fence_container_col:
            self._close_fence()
            return None

        max_close_col = self.fence_container_col + _MAX_FENCE_RELATIVE_INDENT
        if self.fence_container_col <= indent_col <= max_close_col and _match_fence_close(
            rest, self.fence_char, self.fence_len
        ):
            self._close_fence()
            self.prev_blank = False
            return _LineKind.FENCE_CLOSE

        self.prev_blank = False
        return _LineKind.FENCE_BODY

    def step(self, raw_line: str) -> _LineKind:
        """Advance tracker state for one Markdown line and return its classification.

        Args:
            raw_line: Raw Markdown line (with or without trailing ``\\n`` / ``\\r\\n``)

        Returns:
            ``_LineKind`` indicating whether the line is blank, part of a fenced
            or indented code block, a list item opener, or normal prose
        """
        text = raw_line.rstrip("\r\n")
        indent_col, rest = _leading_indent_columns(text)

        if self.in_fenced_code:
            fenced_kind = self._step_in_fenced_code(indent_col, rest)
            if fenced_kind is not None:
                return fenced_kind

        if not rest:
            self.mark_blank()
            return _LineKind.BLANK

        # Pop list containers whose content column exceeds this line's indentation
        while self.list_indents and self.list_indents[-1] > indent_col:
            self.list_indents.pop()

        container_col = self.list_indents[-1] if self.list_indents else 0
        rel_indent = indent_col - container_col

        # CommonMark Section 4.4: 4+ spaces past active container starts/continues indented code
        if rel_indent > _MAX_FENCE_RELATIVE_INDENT:
            if self.in_indented_code or self.prev_blank:
                self.in_indented_code = True
                self.prev_blank = False
                return _LineKind.INDENTED_CODE
            self.mark_non_blank()
            return _LineKind.NORMAL

        self.mark_non_blank()

        # CommonMark Section 4.5: opening code fence within 0-3 spaces of container column
        fence_open = _match_fence_open(rest)
        if fence_open is not None:
            self.in_fenced_code = True
            self.fence_char, self.fence_len = fence_open
            self.fence_container_col = container_col
            return _LineKind.FENCE_OPEN

        # CommonMark Section 5.2: list item marker within 0-3 spaces of container column
        list_content_col = _parse_list_marker_content_col(indent_col, rest)
        if list_content_col is not None:
            self.list_indents.append(list_content_col)
            return _LineKind.LIST_ITEM

        return _LineKind.NORMAL


_FENCE_CONSUMED_KINDS: frozenset[_LineKind] = frozenset(
    {_LineKind.FENCE_BODY, _LineKind.FENCE_CLOSE}
)
_FENCE_LINE_KINDS: frozenset[_LineKind] = frozenset(
    {_LineKind.FENCE_OPEN, _LineKind.FENCE_BODY, _LineKind.FENCE_CLOSE}
)
_PROSE_BREAK_KINDS: frozenset[_LineKind] = frozenset(
    {_LineKind.BLANK, _LineKind.FENCE_OPEN, _LineKind.INDENTED_CODE}
)
_CODE_SKIP_KINDS: frozenset[_LineKind] = _FENCE_LINE_KINDS | _PROSE_BREAK_KINDS


class Rule(ABC):
    """Base class for all markdown linting rules.

    Subclasses must implement check_line() for line-by-line checking.
    Can override check_file() for rules requiring full file analysis.
    """

    def __init__(
        self, rule_id: str, description: str, severity: Severity = Severity.ERROR
    ) -> None:
        """Initialize rule.

        Args:
            rule_id: Unique identifier (e.g., "ADR-002-R1")
            description: Human-readable description
            severity: Severity attached to emitted violations (default: Severity.ERROR)
        """
        self.rule_id = rule_id
        self.description = description
        self.severity = severity

    @abstractmethod
    def check_line(self, context: LineContext) -> list[Violation]:
        """Check a single line for violations.

        Args:
            context: Line context with surrounding information

        Returns:
            List of violations found (empty if none)
        """
        pass

    def configure(self, options: dict[str, Any]) -> None:
        """Apply rule-specific options loaded from .check-md.yml.

        Subclasses that accept custom configuration options should override this.

        Args:
            options: Mapping of option names to normalized values
        """
        return None

    def fix_violation(
        self, lines: list[str], violation: Violation, strategy: FixStrategy = FixStrategy.CONSERVATIVE
    ) -> list[str]:
        """Fix a violation in the file.

        Default implementation returns lines unchanged (no auto-fix available).
        Rules that support auto-fix should override this method.

        Args:
            lines: All lines in the file (0-indexed)
            violation: The violation to fix
            strategy: Fix strategy (CONSERVATIVE or AGGRESSIVE)

        Returns:
            Modified lines with violation fixed
        """
        return lines

    def check_file(self, lines: list[str]) -> list[Violation]:
        """Check entire file for violations.

        Default implementation iterates through lines building context
        and calling check_line() for each. Rules requiring full file
        analysis (e.g., nested code blocks) should override this.

        Automatically tracks code block state for rules to use.

        Args:
            lines: All lines in the file

        Returns:
            List of all violations found
        """
        violations: list[Violation] = []
        tracker = _CodeFenceTracker()

        for i, line in enumerate(lines):
            prev_fence = tracker.fence_marker
            kind = tracker.step(line)
            in_code_block = kind in _FENCE_CONSUMED_KINDS
            code_block_fence = prev_fence if in_code_block else None

            context = LineContext(
                line_number=i + 1,
                line=line,
                prev_line=lines[i - 1] if i > 0 else None,
                next_line=lines[i + 1] if i < len(lines) - 1 else None,
                in_code_block=in_code_block,
                code_block_fence=code_block_fence,
            )

            violations.extend(self.check_line(context))

        return violations


class Rule1SemanticHeadings(Rule):
    """
    LEAP ADR 002 Rule 1: Use proper heading levels, not bold text for structure.

    Detects:
    - Standalone bold text that should be a heading
    - Bold text at start of line (likely pseudo-heading)
    """

    # Pattern: Line starting with **text** (possibly with leading spaces/list markers)
    # This matches standalone bold text that should be converted to a heading.
    # It only matches when there's NO content after the bold text (except optional colon).
    BOLD_HEADING_PATTERN = re.compile(r"^(\s*(?:[-*+]\s+)?)\*\*([^*]+)\*\*\s*:?\s*$")

    def __init__(self, severity: Severity = Severity.ERROR) -> None:
        super().__init__(
            rule_id="ADR-002-R1",
            description="Use semantic headings (##, ###) not bold text for structure",
            severity=severity,
        )

    def check_line(self, context: LineContext) -> list[Violation]:
        """Check for bold text used as pseudo-headings.

        Detects standalone bold text (entire line is **text** or **text:**) that
        should be converted to a semantic heading. Does NOT flag inline label-value
        pairs like **Author:** [Name] as these are intentional formatting.

        Does NOT flag bold text within list items (e.g., "- **Item:**") as these
        are legitimate emphasis, not pseudo-headings.

        Args:
            context: Line context

        Returns:
            List of violations (0-1 violations per line)
        """
        if context.in_code_block:
            return []

        violations: list[Violation] = []
        line = context.line

        # Check for standalone bold text (entire line is **text** or **text:**)
        # This pattern ONLY matches when there's no content after the bold text
        # (except optional colon and whitespace), so inline patterns like
        # **Author:** [Name] will NOT match.
        standalone_match = self.BOLD_HEADING_PATTERN.match(line)
        if standalone_match:
            prefix = standalone_match.group(1)  # Leading spaces/list markers
            bold_text = standalone_match.group(2)

            # Check if this is within a list item (has list marker)
            # List markers: -, *, +, or numbered (captured in prefix group)
            has_list_marker = bool(prefix.strip())  # Has list marker if prefix contains non-whitespace

            # Don't flag bold text within list items
            if has_list_marker:
                return []

            # Check if previous line is blank (indicates start of section)
            is_section_start = context.prev_line is None or context.prev_line.strip() == ""

            if is_section_start:
                violations.append(
                    Violation(
                        rule_id=self.rule_id,
                        line_number=context.line_number,
                        severity=self.severity,
                        message="Standalone bold text should be a heading",
                        context=line.strip(),
                        fix_hint=f"Replace with: ## {bold_text}",
                    )
                )

        return violations

    def fix_violation(
        self, lines: list[str], violation: Violation, strategy: FixStrategy = FixStrategy.CONSERVATIVE
    ) -> list[str]:
        """Fix bold text to proper heading.

        Converts **Text** or **Text:** to #### Text (removes bold and trailing colon).

        Args:
            lines: All lines in file (0-indexed)
            violation: Violation to fix
            strategy: Fix strategy (not used by this rule)

        Returns:
            Modified lines with fix applied
        """
        line_idx = violation.line_number - 1  # Convert to 0-indexed
        if line_idx < 0 or line_idx >= len(lines):
            return lines

        line = lines[line_idx]

        # Match standalone bold pattern (only pattern we detect now)
        standalone_match = self.BOLD_HEADING_PATTERN.match(line)
        if standalone_match:
            prefix = standalone_match.group(1)  # Leading spaces/list markers
            bold_text = standalone_match.group(2).strip()
            # Remove trailing colon if present
            if bold_text.endswith(':'):
                bold_text = bold_text[:-1].strip()
            lines[line_idx] = f"{prefix}#### {bold_text}\n"
            return lines

        return lines


class Rule2BlockSeparation(Rule):
    """
    LEAP ADR 002 Rule 2: Blank lines before block constructs.

    Detects missing blank lines before:
    - Lists (-, *, +, 1.)
    - Code blocks (```)
    - Block quotes (>)
    - Horizontal rules (---, ***)
    - Tables (|)

    Overrides check_file() to track open-list state across lines so hard-wrapped
    and continued list items (indented, lazy, nested, and loose) are not falsely
    flagged as new lists opening against a preceding paragraph.
    """

    # Patterns for block-level constructs
    LIST_PATTERN = re.compile(r"^\s*[-*+]\s+\S")  # Unordered list
    ORDERED_LIST_PATTERN = re.compile(r"^\s*\d+\.\s+\S")  # Ordered list
    HEADING_PATTERN = re.compile(r"^\s{0,3}#{1,6}(?:\s|$)")  # ATX heading
    CODE_FENCE_PATTERN = re.compile(r"^`{3,}")  # Code fence
    BLOCKQUOTE_PATTERN = re.compile(r"^\s*>\s")  # Block quote
    BLOCKQUOTE_CONTINUATION_PATTERN = re.compile(r"^\s*>")  # Block quote continuation
    HORIZONTAL_RULE_PATTERN = re.compile(r"^\s*(?:---+|\*\*\*+|___+)\s*$")  # HR
    TABLE_PATTERN = re.compile(r"^\s*\|")  # Table row

    def __init__(self, severity: Severity = Severity.ERROR) -> None:
        super().__init__(
            rule_id="ADR-002-R2",
            description="Blank lines required before block-level constructs",
            severity=severity,
        )

    def check_file(self, lines: list[str]) -> list[Violation]:
        """Check entire file for missing blank lines before block constructs.

        Inspecting only the immediately preceding line cannot distinguish a
        hard-wrapped list continuation line from a preceding paragraph line.
        Tracking open-list state across lines follows CommonMark continuation
        semantics while keeping single-pass O(n) traversal.

        Args:
            lines: All lines in the file

        Returns:
            List of all violations found
        """
        violations: list[Violation] = []
        in_code_block = False
        code_block_fence: str | None = None
        in_list = False
        saw_blank_in_list = False

        for i, line in enumerate(lines):
            context = LineContext(
                line_number=i + 1,
                line=line,
                prev_line=lines[i - 1] if i > 0 else None,
                next_line=lines[i + 1] if i < len(lines) - 1 else None,
                in_code_block=in_code_block,
                code_block_fence=code_block_fence,
            )

            violations.extend(self.check_line(context, in_list=in_list))

            if not in_code_block:
                in_list, saw_blank_in_list = self._update_list_state(
                    line, in_list, saw_blank_in_list
                )

            # Update fenced code block state AFTER checking the line (mirrors Rule.check_file)
            fence_match = self.CODE_FENCE_PATTERN.match(line)
            if fence_match:
                fence = fence_match.group(0)
                if not in_code_block:
                    in_code_block = True
                    code_block_fence = fence
                elif fence == code_block_fence:
                    in_code_block = False
                    code_block_fence = None

        return violations

    def _is_list_item(self, line: str) -> bool:
        """Return True if line begins an unordered or ordered list item."""
        return bool(self.LIST_PATTERN.match(line) or self.ORDERED_LIST_PATTERN.match(line))

    def _is_interrupting_block(self, line: str, is_indented: bool) -> bool:
        """Return True if line starts a block construct that closes an open list.

        ATX headings, horizontal rules, and column-0 code fences always close an
        open list. Block quotes and tables close the list only when unindented,
        allowing indented nested blocks inside loose list items.
        """
        if (
            self.HEADING_PATTERN.match(line)
            or self.HORIZONTAL_RULE_PATTERN.match(line)
            or self.CODE_FENCE_PATTERN.match(line)
        ):
            return True

        return not is_indented and bool(
            self.BLOCKQUOTE_CONTINUATION_PATTERN.match(line) or self.TABLE_PATTERN.match(line)
        )

    def _update_list_state(
        self, line: str, in_list: bool, saw_blank_in_list: bool
    ) -> tuple[bool, bool]:
        """Advance open-list state after examining a non-code-block line.

        Follows CommonMark list continuation rules:
        - Any list item marker opens or continues a list.
        - A blank line inside a list leaves it open (loose list) until either
          indented continuation content arrives or a column-0 line closes it.
        - Interrupting top-level block constructs (headings, horizontal rules,
          column-0 code fences, unindented block quotes or tables) close an open list.
        - Without an intervening blank line, both indented wraps and unindented
          CommonMark lazy continuation lines keep the list open.

        Args:
            line: Current non-code-block line
            in_list: Whether a list is currently open
            saw_blank_in_list: Whether a blank line was seen since the last list content

        Returns:
            Updated (in_list, saw_blank_in_list) tuple
        """
        if line.strip() == "":
            return (True, True) if in_list else (False, False)

        if self._is_list_item(line):
            return (True, False)

        if not in_list:
            return (False, False)

        is_indented = line.startswith((" ", "\t"))

        if self._is_interrupting_block(line, is_indented):
            return (False, False)

        # After a blank line, only indented content continues a loose list item.
        if saw_blank_in_list:
            return (True, False) if is_indented else (False, False)

        # Without a blank line, ordinary text continues the item (indented or lazy).
        return (True, False)

    def check_line(self, context: LineContext, in_list: bool = False) -> list[Violation]:
        """Check for missing blank lines before block constructs.

        Per CommonMark spec, block-level elements require blank lines
        before them when preceded by paragraph text. This prevents
        the block from being wrapped into the paragraph.

        Args:
            context: Line context
            in_list: Whether the line occurs inside an already-open list

        Returns:
            List containing 0 or 1 violation
        """
        if context.in_code_block:
            return []

        line = context.line
        prev = context.prev_line

        # Skip if this is first line or previous line is blank
        if prev is None or prev.strip() == "":
            return []

        violations: list[Violation] = []

        # Check each block construct type
        if self.LIST_PATTERN.match(line):
            # Suppress when inside an open list (or directly after a list item in standalone calls)
            if not (in_list or self._is_list_item(prev)):
                violations.append(self._create_violation(context, "unordered list"))
        elif self.ORDERED_LIST_PATTERN.match(line):
            # Suppress when inside an open list (or directly after a list item in standalone calls)
            if not (in_list or self._is_list_item(prev)):
                violations.append(self._create_violation(context, "ordered list"))
        elif self.CODE_FENCE_PATTERN.match(line):
            violations.append(self._create_violation(context, "code block"))
        elif self.BLOCKQUOTE_PATTERN.match(line):
            # Only flag first line of block quote
            if not self.BLOCKQUOTE_CONTINUATION_PATTERN.match(prev):
                violations.append(self._create_violation(context, "block quote"))
        elif self.HORIZONTAL_RULE_PATTERN.match(line):
            violations.append(self._create_violation(context, "horizontal rule"))
        elif self.TABLE_PATTERN.match(line):
            # Only flag first row of table
            if not self.TABLE_PATTERN.match(prev):
                violations.append(self._create_violation(context, "table"))

        return violations

    def _create_violation(self, context: LineContext, construct_type: str) -> Violation:
        """Create violation for missing blank line before construct.

        Args:
            context: Line context
            construct_type: Human-readable name of construct (e.g., "unordered list")

        Returns:
            Violation object with appropriate message and fix hint
        """
        return Violation(
            rule_id=self.rule_id,
            line_number=context.line_number,
            severity=self.severity,
            message=f"Missing blank line before {construct_type}",
            context=context.line.strip(),
            fix_hint="Add blank line before this element",
        )

    def fix_violation(
        self, lines: list[str], violation: Violation, strategy: FixStrategy = FixStrategy.CONSERVATIVE
    ) -> list[str]:
        """Fix missing blank line before block construct.

        Inserts a blank line before the violation line.

        Args:
            lines: All lines in file (0-indexed)
            violation: Violation to fix
            strategy: Fix strategy (not used by this rule)

        Returns:
            Modified lines with blank line inserted
        """
        line_idx = violation.line_number - 1  # Convert to 0-indexed
        if line_idx < 0 or line_idx >= len(lines):
            return lines

        # Insert blank line before the block construct
        lines.insert(line_idx, "\n")
        return lines


class Rule3HeadingIncrement(Rule):
    """
    LEAP ADR 002 Rule 3: Heading levels should only increment by 1.

    Aligned with MD001 (markdownlint) and remark-lint heading-increment.
    Enforces LEAP ADR 002: "Never skip heading levels".

    Valid sequences:
    - Increments of 1: # → ##, ## → ### → ####
    - Decrements of any size: #### → ## (closing sections)
    - Same level: ## → ## (sibling sections)

    Invalid sequences:
    - Increments > 1: ## → #### (skipped ###)
    """

    # Pattern to match heading lines: ^#{1,6}\s+
    HEADING_PATTERN = re.compile(r"^(#{1,6})\s+")

    def __init__(self, severity: Severity = Severity.ERROR) -> None:
        super().__init__(
            rule_id="ADR-002-R3",
            description="Heading levels should only increment by 1",
            severity=severity,
        )

    def check_line(self, context: LineContext) -> list[Violation]:
        """Not used - Rule3 overrides check_file() for full file analysis."""
        return []

    def check_file(self, lines: list[str]) -> list[Violation]:
        """Check entire file for heading level increment violations.

        Maintains heading level state across the document to detect when
        headings skip levels (e.g., ## → ####).

        Args:
            lines: All lines in the file

        Returns:
            List of all violations found
        """
        violations: list[Violation] = []
        previous_heading_level: int | None = None
        tracker = _CodeFenceTracker()

        # Build ignore set once for the whole file
        ignored_lines = build_ignore_set(lines)

        for i, line in enumerate(lines):
            line_num = i + 1  # Convert to 1-indexed

            # Advance fence state even on ignored lines so code-block tracking stays balanced
            kind = tracker.step(line)
            if kind in _FENCE_LINE_KINDS or line_num in ignored_lines:
                continue

            # Check for heading
            heading_match = self.HEADING_PATTERN.match(line)
            if not heading_match:
                continue

            current_level = len(heading_match.group(1))

            # Check if this is a TODO heading from check-md
            if "TODO: check-md" in line:
                violations.append(
                    Violation(
                        rule_id=self.rule_id,
                        line_number=line_num,
                        severity=self.severity,
                        message="Incomplete heading structure (TODO placeholder from previous fix)",
                        context=line.strip(),
                        fix_hint="Resolve document structure or use --aggressive to apply cascade fixes",
                    )
                )
                # Don't update previous_heading_level - TODOs don't count as real headings
                continue

            # First heading in document can be any level
            if previous_heading_level is None:
                previous_heading_level = current_level
                continue

            # Check for invalid increment (skipped levels)
            if current_level > previous_heading_level + 1:
                increment = current_level - previous_heading_level
                violations.append(
                    Violation(
                        rule_id=self.rule_id,
                        line_number=line_num,
                        severity=self.severity,
                        message=f"Heading level increased by {increment} "
                        f"(from {'#' * previous_heading_level} to {'#' * current_level})",
                        context=line.strip(),
                        fix_hint=f"Change {'#' * current_level} to {'#' * (previous_heading_level + 1)} "
                        f"or add intermediate {'#' * (previous_heading_level + 1)} heading",
                    )
                )

            # Update previous level for next iteration
            previous_heading_level = current_level

        return violations

    def fix_violation(
        self, lines: list[str], violation: Violation, strategy: FixStrategy = FixStrategy.CONSERVATIVE
    ) -> list[str]:
        """Fix heading level skip with cascade detection and TODO insertion.

        CONSERVATIVE: Inserts TODO heading if fix would create cascade.
        AGGRESSIVE: Removes existing TODOs and applies cascade fixes.

        Args:
            lines: All lines in file (0-indexed)
            violation: Violation to fix
            strategy: Fix strategy (CONSERVATIVE or AGGRESSIVE)

        Returns:
            Modified lines with violation fixed
        """
        line_idx = violation.line_number - 1  # Convert to 0-indexed
        if line_idx < 0 or line_idx >= len(lines):
            return lines

        line = lines[line_idx]

        # If this is a TODO violation, just remove it
        if "TODO: check-md" in line:
            return self._remove_todo_at_line(lines, line_idx)

        # Parse current heading
        heading_match = self.HEADING_PATTERN.match(line)
        if not heading_match:
            return lines

        current_level = len(heading_match.group(1))

        # Find previous heading level
        previous_level = self._find_previous_heading_level(lines, line_idx)
        if previous_level is None:
            return lines  # No previous heading found

        # Detect cascade: would fixing this create a new violation?
        would_cascade = self._would_create_cascade(lines, line_idx, previous_level)

        if would_cascade and strategy == FixStrategy.CONSERVATIVE:
            # Insert TODO heading instead of downgrading
            return self._insert_todo_heading(lines, line_idx, previous_level, current_level)

        # Apply heading downgrade (aggressive mode or no cascade)
        return self._apply_heading_downgrade(lines, line_idx, line, previous_level, strategy)

    def _find_previous_heading_level(self, lines: list[str], from_idx: int) -> Optional[int]:
        """Find the level of the previous heading by scanning backwards.

        Args:
            lines: All file lines
            from_idx: Index to start scanning backwards from (exclusive)

        Returns:
            Previous heading level, or None if no previous heading found
        """
        for j in range(from_idx - 1, -1, -1):
            prev_heading_match = self.HEADING_PATTERN.match(lines[j])
            if prev_heading_match:
                return len(prev_heading_match.group(1))
        return None

    def _apply_heading_downgrade(
        self, lines: list[str], line_idx: int, line: str, previous_level: int, strategy: FixStrategy
    ) -> list[str]:
        """Apply heading level downgrade, handling aggressive mode cleanup.

        Args:
            lines: All file lines
            line_idx: Index of heading to downgrade
            line: The heading line content
            previous_level: Previous heading level
            strategy: Fix strategy

        Returns:
            Modified lines with heading downgraded
        """
        current_line_idx = line_idx
        current_hashes = self.HEADING_PATTERN.match(line).group(1)

        # In aggressive mode, remove any existing TODO heading before this violation
        if strategy == FixStrategy.AGGRESSIVE:
            lines = self._remove_todo_heading_before(lines, line_idx)
            # Recalculate line_idx in case TODO was removed
            current_line_idx = self._find_line_index(lines, line)
            if current_line_idx is None:
                return lines  # Heading disappeared somehow
            current_hashes = self.HEADING_PATTERN.match(lines[current_line_idx]).group(1)

        # Apply downgrade
        target_level = previous_level + 1
        target_hashes = "#" * target_level
        lines[current_line_idx] = lines[current_line_idx].replace(current_hashes, target_hashes, 1)
        return lines

    def _find_line_index(self, lines: list[str], target_line: str) -> Optional[int]:
        """Find the index of a specific line in the file.

        Args:
            lines: All file lines
            target_line: Line content to find

        Returns:
            Index of line, or None if not found
        """
        for i in range(len(lines)):
            if lines[i] == target_line and self.HEADING_PATTERN.match(lines[i]):
                return i
        return None

    def _would_create_cascade(
        self, lines: list[str], current_idx: int, prev_level: int
    ) -> bool:
        """Check if fixing current heading would create a new violation.

        Args:
            lines: All file lines
            current_idx: Index of current heading being fixed
            prev_level: Previous heading level

        Returns:
            True if next heading would become a violation after fix
        """
        # After fix, current heading would be at prev_level + 1
        fixed_level = prev_level + 1

        # Look for next heading after current
        for i in range(current_idx + 1, len(lines)):
            next_match = self.HEADING_PATTERN.match(lines[i])
            if next_match:
                next_level = len(next_match.group(1))
                # Would next heading skip a level after our fix?
                if next_level > fixed_level + 1:
                    return True
                # Stop at first heading (no cascade if decrement or same level)
                return False

        return False  # No next heading found

    def _remove_todo_at_line(self, lines: list[str], line_idx: int) -> list[str]:
        """Remove TODO heading at specified line with surrounding blank lines.

        Args:
            lines: All file lines
            line_idx: Index of TODO heading line

        Returns:
            Modified lines with TODO removed
        """
        start_idx = line_idx
        if line_idx > 0 and lines[line_idx - 1].strip() == "":
            start_idx = line_idx - 1

        end_idx = line_idx + 1
        if line_idx + 1 < len(lines) and lines[line_idx + 1].strip() == "":
            end_idx = line_idx + 2

        del lines[start_idx:end_idx]
        return lines

    def _insert_todo_heading(
        self, lines: list[str], violation_idx: int, prev_level: int, current_level: int
    ) -> list[str]:
        """Insert TODO heading before violation to signal missing structure.

        Args:
            lines: All file lines
            violation_idx: Index of violation line
            prev_level: Previous heading level
            current_level: Current (violating) heading level

        Returns:
            Modified lines with TODO inserted
        """
        target_level = prev_level + 1
        skip_amount = current_level - prev_level

        # Construct placeholder heading text for insertion
        if skip_amount == 2:
            todo_text = f"{'#' * target_level} TODO: check-md - add missing level {target_level} heading\n"
        else:
            # Multi-level skip: ## → ##### (skipped 3 and 4)
            missing_levels = ", ".join(str(l) for l in range(target_level, current_level))
            todo_text = f"{'#' * target_level} TODO: check-md - add missing level {missing_levels} headings\n"

        # Insert placeholder before the violation
        # Add blank line before placeholder if previous line isn't blank
        insert_lines = []
        if violation_idx > 0 and lines[violation_idx - 1].strip() != "":
            insert_lines.append("\n")
        insert_lines.append(todo_text)
        insert_lines.append("\n")

        # Insert at violation position
        lines[violation_idx:violation_idx] = insert_lines

        return lines

    def _remove_todo_heading_before(self, lines: list[str], violation_idx: int) -> list[str]:
        """Remove check-md TODO heading immediately before the violation.

        Searches backwards from violation for a TODO heading inserted by check-md.

        Args:
            lines: All file lines
            violation_idx: Index of violation heading

        Returns:
            Modified lines with TODO heading removed (if found)
        """
        # Look backwards for TODO heading (should be within a few lines)
        for i in range(violation_idx - 1, max(0, violation_idx - 5), -1):
            line = lines[i]
            if "TODO: check-md" in line and self.HEADING_PATTERN.match(line):
                # Found TODO heading - remove it and surrounding blank lines
                # Remove blank line before TODO if present
                start_idx = i
                if i > 0 and lines[i - 1].strip() == "":
                    start_idx = i - 1

                # Remove blank line after TODO if present
                end_idx = i + 1
                if i + 1 < len(lines) and lines[i + 1].strip() == "":
                    end_idx = i + 2

                # Remove the TODO and its surrounding blank lines
                del lines[start_idx:end_idx]
                break

        return lines


class Rule4NestedCodeBlocks(Rule):
    """
    LEAP ADR 002 Rule 4: Proper escaping for nested code blocks.

    Detects:
    - Code blocks (```) inside other code blocks with insufficient fence length
    - Recommends using N+1 backticks for outer block when N backticks appear inside

    This requires full file analysis to track nesting depth.
    """

    CODE_FENCE_PATTERN = re.compile(r"^(`{3,})(\w*)\s*$")

    def __init__(self, severity: Severity = Severity.ERROR) -> None:
        super().__init__(
            rule_id="ADR-002-R4",
            description="Nested code blocks must use longer fence for outer block",
            severity=severity,
        )

    def check_file(self, lines: list[str]) -> list[Violation]:
        """
        Check entire file for nested code block violations.

        Per LEAP ADR 002 Rule 4 and CommonMark spec:
        - A fence with a language tag always opens a new block
        - A fence without a language tag closes the current block if length >= opening fence
        - A fence without a language tag opens a nested block if length < opening fence
        - Problem: An inner opening fence with length >= outer fence will cause premature closing
        - Solution: Outer fence must be longer than any inner opening fence

        Algorithm:
        1. Classify each fence as OPENING or CLOSING:
           - Has language tag → OPENING
           - No language tag, not in block → OPENING
           - No language tag, fence_len < current_block → OPENING (nested)
           - No language tag, fence_len >= current_block → CLOSING
        2. OPENING fence: Check if fence_len >= containing block → VIOLATION
        3. CLOSING fence: Pop from stack
        """
        violations: list[Violation] = []
        block_stack: list[tuple[int, int]] = []  # Stack of (line_num, fence_len)

        for i, line in enumerate(lines):
            match = self.CODE_FENCE_PATTERN.match(line)
            line_num = i + 1

            if not match:
                continue  # Not a fence

            fence = match.group(1)
            fence_len = len(fence)
            language_tag = match.group(2) if match.group(2) else ""

            # STEP 1: Classify fence as OPENING or CLOSING
            if language_tag:
                # Has language tag → OPENING
                fence_type = "OPENING"
            elif not block_stack:
                # No language tag, not in a block → OPENING
                fence_type = "OPENING"
            else:
                # No language tag, we're inside a block
                current_block_line, current_block_len = block_stack[-1]
                if fence_len < current_block_len:
                    # Shorter than current block → OPENING
                    fence_type = "OPENING"
                else:
                    # Same or longer than current block → CLOSING
                    fence_type = "CLOSING"

            # STEP 2: Process based on classification
            if fence_type == "OPENING":
                # Check for violation: opening must be nested in larger block
                if block_stack:
                    current_block_line, current_block_len = block_stack[-1]
                    if fence_len >= current_block_len:
                        # VIOLATION: Opening fence >= containing block size
                        violations.append(
                            Violation(
                                rule_id=self.rule_id,
                                line_number=current_block_line,
                                severity=self.severity,
                                message=(
                                    f"Nested code block detected: outer block uses {current_block_len} "
                                    f"backticks but inner block at line {line_num} uses {fence_len}"
                                ),
                                context=lines[current_block_line - 1].strip(),
                                fix_hint=(
                                    f"Change outer fence to {fence_len + 1} backticks "
                                    f"(and matching closing fence)"
                                ),
                            )
                        )

                # Push this opening onto stack
                block_stack.append((line_num, fence_len))

            else:  # fence_type == "CLOSING"
                # Pop the most recent opening from stack
                if block_stack:
                    block_stack.pop()
                # If stack is empty, this is a closing fence with no open block
                # We don't flag this as a violation (not part of Rule 4)

        return violations

    def check_line(self, context: LineContext) -> list[Violation]:
        """Not used - this rule requires full file analysis."""
        return []

    def fix_violation(
        self, lines: list[str], violation: Violation, strategy: FixStrategy = FixStrategy.CONSERVATIVE
    ) -> list[str]:
        """Fix nested code block by increasing outer fence length.

        When an inner fence is >= outer fence length, increase the outer
        fence to be longer than any inner fence.

        Args:
            lines: All lines in file (0-indexed)
            violation: Violation indicating outer fence that needs to be lengthened
            strategy: Fix strategy (not used by this rule)

        Returns:
            Modified lines with outer fence increased
        """
        # Violation line_number points to the outer fence that needs to be fixed
        outer_fence_idx = violation.line_number - 1  # Convert to 0-indexed
        if outer_fence_idx < 0 or outer_fence_idx >= len(lines):
            return lines

        # Get the outer fence length
        outer_match = self.CODE_FENCE_PATTERN.match(lines[outer_fence_idx])
        if not outer_match:
            return lines

        outer_fence_len = len(outer_match.group(1))

        # Extract the inner fence length from the violation message
        # Message format: "...inner block at line X uses Y"
        import re
        match = re.search(r'line \d+ uses (\d+)', violation.message)
        if not match:
            return lines

        inner_fence_len = int(match.group(1))

        # Increase outer fence to be 1 longer than inner fence
        new_outer_len = inner_fence_len + 1

        # Update opening fence
        old_fence = outer_match.group(1)
        new_fence = '`' * new_outer_len
        lines[outer_fence_idx] = lines[outer_fence_idx].replace(old_fence, new_fence, 1)

        # Find and update corresponding closing fence
        # Scan forward from outer_fence_idx to find its closing fence
        block_depth = 1
        for i in range(outer_fence_idx + 1, len(lines)):
            match = self.CODE_FENCE_PATTERN.match(lines[i])
            if match:
                fence_len = len(match.group(1))
                lang_tag = match.group(2)

                if lang_tag:
                    # Opening fence
                    block_depth += 1
                elif fence_len >= outer_fence_len:
                    # Potential closing fence
                    block_depth -= 1
                    if block_depth == 0:
                        # This is the closing fence for our outer block
                        old_fence = match.group(1)
                        new_fence = '`' * new_outer_len
                        lines[i] = lines[i].replace(old_fence, new_fence, 1)
                        break

        return lines


class Rule5LabelValueSequences(Rule):
    """
    LEAP ADR 002 Rule 5: Label-value sequences require line breaks.

    Detects consecutive label-value lines that are missing <br> tags.
    Label-value pattern: **Label:** value or **Label**: value

    When label-value lines appear consecutively, they should end with <br>
    (except the last line in the sequence) to prevent Markdown from wrapping
    them into a single paragraph.
    """

    # Pattern: **Label:** value or **Label**: value
    # Matches: optional leading spaces, **text**, optional colon inside/outside bold, content
    LABEL_VALUE_PATTERN = re.compile(
        r'^\s*\*\*([^*]+)\*\*\s*:?\s*(.+)$'
    )

    # Pattern to detect <br> tag at end of line (various formats)
    BR_TAG_PATTERN = re.compile(r'<br\s*/?>[\s\n]*$', re.IGNORECASE)

    def __init__(self, severity: Severity = Severity.ERROR) -> None:
        super().__init__(
            rule_id="ADR-002-R5",
            description="Label-value sequences require <br> tags between lines",
            severity=severity,
        )

    def check_line(self, context: LineContext) -> list[Violation]:
        """Not used - Rule5 requires full file analysis to detect sequences."""
        return []

    def check_file(self, lines: list[str]) -> list[Violation]:
        """Check entire file for label-value sequences missing <br> tags.

        Detects consecutive label-value lines and flags missing <br> tags.
        The last line in a sequence doesn't need <br>.

        Args:
            lines: All lines in the file

        Returns:
            List of all violations found
        """
        violations: list[Violation] = []
        tracker = _CodeFenceTracker()

        for i, line in enumerate(lines):
            line_num = i + 1

            if tracker.step(line) in _FENCE_LINE_KINDS:
                continue

            # Check if current line matches label-value pattern
            current_match = self.LABEL_VALUE_PATTERN.match(line)
            if not current_match:
                continue

            # Check if next line also matches label-value pattern
            next_line_idx = i + 1
            if next_line_idx >= len(lines):
                # Last line in file - no violation
                continue

            next_line = lines[next_line_idx]

            # Skip if next line is blank (breaks sequence)
            if next_line.strip() == "":
                continue

            # Check if next line matches label-value pattern
            next_match = self.LABEL_VALUE_PATTERN.match(next_line)
            if not next_match:
                # Next line doesn't match - current line is last in sequence
                continue

            # Both current and next line match pattern - current line should have <br>
            if not self.BR_TAG_PATTERN.search(line):
                violations.append(
                    Violation(
                        rule_id=self.rule_id,
                        line_number=line_num,
                        severity=self.severity,
                        message="Label-value line missing <br> tag (next line is also a label-value)",
                        context=line.strip(),
                        fix_hint="Add <br> at end of line to prevent wrapping with next line",
                    )
                )

        return violations

    def fix_violation(
        self, lines: list[str], violation: Violation, strategy: FixStrategy = FixStrategy.CONSERVATIVE
    ) -> list[str]:
        """Fix label-value line by adding <br> tag.

        Adds <br> at the end of the line (before newline if present).
        Strips trailing whitespace before adding <br>.

        Args:
            lines: All lines in file (0-indexed)
            violation: Violation to fix
            strategy: Fix strategy (not used by this rule)

        Returns:
            Modified lines with <br> added
        """
        line_idx = violation.line_number - 1  # Convert to 1-indexed
        if line_idx < 0 or line_idx >= len(lines):
            return lines

        line = lines[line_idx]

        # Strip trailing whitespace and newline
        stripped = line.rstrip()

        # Add <br> and restore newline if original had one
        if line.endswith('\n'):
            lines[line_idx] = stripped + "<br>\n"
        else:
            lines[line_idx] = stripped + "<br>"

        return lines


VALID_MATH_FLAVORS = VALID_FLAVOR_TARGETS
STRICT_MATH_FLAVORS = frozenset({"katex", "intellij"})


@dataclass(frozen=True, slots=True)
class _ProseLine:
    """Single masked prose line tracked inside a logical Markdown block."""

    line_number: int
    raw_line: str
    masked_line: str
    dollar_positions: tuple[int, ...]


def _mask_range(masked: list[str], start: int, end: int) -> None:
    """Replace characters in ``masked[start:end]`` with spaces while preserving offsets."""
    masked[start:end] = [" "] * (end - start)


class RuleDollarMathCollision(Rule):
    """
    MD-MATH-001: Detect unescaped non-math dollar signs ($) in Markdown prose.

    Prevents LaTeX inline math parser collisions in math-aware renderers and IDEs
    (GitHub, GitLab, IntelliJ IDEA, KaTeX, MathJax, MkDocs, Docusaurus) while
    preserving fenced/indented code blocks, inline code spans, raw HTML/script/style
    regions, display math ($$...$$), already-escaped \\$, and legitimate inline math.

    Detects:
    - Pattern A: Unescaped '$' pairs enclosing '&' (e.g., '$1/mo & $10/yr')
    - Pattern B: Unescaped '$' followed by numeric currency values (e.g., '$10', '$1/mo')
    - Pattern C: Odd count of unescaped '$' delimiters in a logical prose block
    """

    DISPLAY_MATH_LINE_PATTERN = re.compile(r"^\s*\$\$\s*$")
    HEADING_PATTERN = re.compile(r"^\s{0,3}#{1,6}(?:\s|$)")
    HORIZONTAL_RULE_PATTERN = re.compile(r"^\s*(?:---+|\*\*\*+|___+)\s*$")
    TABLE_ROW_PATTERN = re.compile(r"^\s*\|")
    BLOCKQUOTE_PATTERN = re.compile(r"^\s*>")
    SCRIPT_OPEN_PATTERN = re.compile(r"<script\b[^>]*>", re.IGNORECASE)
    SCRIPT_CLOSE_PATTERN = re.compile(r"</script\s*>", re.IGNORECASE)
    STYLE_OPEN_PATTERN = re.compile(r"<style\b[^>]*>", re.IGNORECASE)
    STYLE_CLOSE_PATTERN = re.compile(r"</style\s*>", re.IGNORECASE)
    COMMENT_OPEN_PATTERN = re.compile(r"<!--")
    COMMENT_CLOSE_PATTERN = re.compile(r"-->")
    INLINE_HTML_TAG_PATTERN = re.compile(r"</?[A-Za-z][A-Za-z0-9-]*(?:\s+[^<>]*)?/?>")
    CURRENCY_AFTER_DOLLAR_PATTERN = re.compile(r"\d+[\w.,/]*")

    # Patterns and delimiter tables for classifying tight digit-leading inline math ($...$)
    _LATEX_TEXT_MACRO_PATTERN = re.compile(
        r"\\(?:text|mathrm|textbf|textit|mathsf|mathtt)\{[^{}]*\}"
    )
    _CURRENCY_BILLING_SUFFIX_PATTERN = re.compile(
        r"/\s*(?:mo|yr|month|year|wk|week|day|hr|hour|user|seat)s?\b",
        re.IGNORECASE,
    )
    # Match LaTeX commands (\le, \times, \text), escaped math punctuation (\%, \,), and scripts
    _LATEX_SYNTAX_PATTERN = re.compile(r"\\(?:[A-Za-z]+|[%,;:! ])|[\^_]")
    _PURE_NUMERIC_MATH_PATTERN = re.compile(
        r"^\d+(?:\.\d+)?(?:\s*[,;]\s*\d+(?:\.\d+)?)*$"
    )
    _MATH_OPERATOR_PATTERN = re.compile(r"[=<>+\-*/:]")
    # Two or more letters signal prose/currency words (e.g., USD) while allowing single-letter vars
    _PROSE_WORD_PATTERN = re.compile(r"[A-Za-z]{2,}")
    _DANGLING_MATH_ENDINGS = frozenset({",", ";", "+", "-", "*", "/", "=", "<", ">", ":"})
    _MATH_CLOSING_DELIMITERS: dict[str, str] = {")": "(", "]": "[", "}": "{"}
    _MATH_OPENING_DELIMITERS: frozenset[str] = frozenset(_MATH_CLOSING_DELIMITERS.values())

    # Mapping of raw multi-line HTML openers to (token_key, close_pattern)
    _RAW_HTML_REGIONS: tuple[tuple[str, re.Pattern[str], re.Pattern[str]], ...] = (
        ("-->", COMMENT_OPEN_PATTERN, COMMENT_CLOSE_PATTERN),
        ("</script>", SCRIPT_OPEN_PATTERN, SCRIPT_CLOSE_PATTERN),
        ("</style>", STYLE_OPEN_PATTERN, STYLE_CLOSE_PATTERN),
    )
    _HTML_CLOSE_BY_TOKEN: dict[str, re.Pattern[str]] = {
        token: close_pat for token, _, close_pat in _RAW_HTML_REGIONS
    }

    def __init__(
        self,
        severity: Severity = Severity.WARNING,
        currency_detection: bool = True,
        flavor_target: str = DEFAULT_MATH_FLAVOR,
    ) -> None:
        super().__init__(
            rule_id="MD-MATH-001",
            description="Escape non-math dollar signs ($) to prevent inline LaTeX math collisions",
            severity=severity,
        )
        self.currency_detection = currency_detection
        self.flavor_target = flavor_target.strip().lower()

    def configure(self, options: dict[str, Any]) -> None:
        """Apply MD-MATH-001 options from .check-md.yml.

        Args:
            options: Optional ``currency_detection`` and ``flavor_target`` values
        """
        if "currency_detection" in options:
            self.currency_detection = bool(options["currency_detection"])
        if "flavor_target" in options:
            self.flavor_target = str(options["flavor_target"]).strip().lower()

    def check_line(self, context: LineContext) -> list[Violation]:
        """Not used - MD-MATH-001 overrides check_file() for block-level analysis."""
        return []

    def check_file(self, lines: list[str]) -> list[Violation]:
        """Check entire file for unescaped dollar sign math collisions.

        Args:
            lines: All lines in the file

        Returns:
            List of violations found
        """
        if self.flavor_target == "commonmark":
            return []

        violations: list[Violation] = []
        for prose_block in self._iter_prose_blocks(lines):
            violations.extend(self._analyze_prose_block(prose_block))
        return violations

    def _iter_prose_blocks(self, lines: list[str]) -> list[list[_ProseLine]]:
        """Partition non-ignored Markdown lines into logical prose blocks.

        Tracks fenced code blocks (including CommonMark list-indented fences),
        indented code blocks, multi-line HTML/script/style blocks, display math
        blocks, inline code spans, and logical prose boundaries (paragraphs, list
        items, headings, blockquotes, and table rows).
        """
        blocks: list[list[_ProseLine]] = []
        prose_block: list[_ProseLine] = []

        tracker = _CodeFenceTracker()
        in_display_math = False
        html_end_token: str | None = None

        def flush_block() -> None:
            if prose_block:
                blocks.append(prose_block.copy())
                prose_block.clear()

        for i, raw_line in enumerate(lines):
            line_num = i + 1
            text = raw_line.rstrip("\r\n")

            if tracker.in_fenced_code:
                kind = tracker.step(text)
                if kind in _FENCE_CONSUMED_KINDS:
                    continue
                # Unclosed indented fence exited its list container; re-process line normally
                text_for_inline = text
            elif in_display_math:
                if self.DISPLAY_MATH_LINE_PATTERN.match(text):
                    in_display_math = False
                tracker.mark_non_blank()
                continue
            elif html_end_token is not None:
                masked_after_html, html_end_token = self._consume_multiline_html(
                    text, html_end_token
                )
                if masked_after_html is None:
                    tracker.mark_non_blank()
                    continue
                if masked_after_html.strip() == "":
                    flush_block()
                    tracker.mark_blank()
                    continue
                text_for_inline = masked_after_html
                tracker.mark_non_blank()
                kind = _LineKind.NORMAL
            else:
                text_for_inline = text
                kind = tracker.step(text)

            if kind in _PROSE_BREAK_KINDS:
                flush_block()
                continue

            if kind == _LineKind.NORMAL and self.DISPLAY_MATH_LINE_PATTERN.match(text_for_inline):
                flush_block()
                in_display_math = True
                continue

            if kind == _LineKind.NORMAL and self.HORIZONTAL_RULE_PATTERN.match(text_for_inline):
                flush_block()
                continue

            is_list_item = kind == _LineKind.LIST_ITEM
            is_heading = not is_list_item and bool(self.HEADING_PATTERN.match(text_for_inline))
            is_table_row = not is_list_item and bool(self.TABLE_ROW_PATTERN.match(text_for_inline))
            is_blockquote = not is_list_item and bool(
                self.BLOCKQUOTE_PATTERN.match(text_for_inline)
            )

            if is_list_item or is_heading or is_table_row:
                flush_block()
            elif is_blockquote:
                if prose_block and not self.BLOCKQUOTE_PATTERN.match(prose_block[-1].raw_line):
                    flush_block()

            masked_line, opened_html = self._mask_inline_ignored(text_for_inline)
            if opened_html is not None:
                html_end_token = opened_html

            dollar_positions = tuple(idx for idx, ch in enumerate(masked_line) if ch == "$")
            prose_block.append(
                _ProseLine(
                    line_number=line_num,
                    raw_line=raw_line,
                    masked_line=masked_line,
                    dollar_positions=dollar_positions,
                )
            )

            # Headings and table rows are standalone single-line logical blocks
            if is_heading or is_table_row:
                flush_block()

        flush_block()
        return blocks

    def _consume_multiline_html(
        self, text: str, end_token: str
    ) -> tuple[str | None, str | None]:
        """Consume characters until the matching closing HTML delimiter on this line."""
        close_pattern = self._HTML_CLOSE_BY_TOKEN[end_token]
        match = close_pattern.search(text)
        if not match:
            return None, end_token
        end_pos = match.end()
        return " " * end_pos + text[end_pos:], None

    def _try_mask_html(
        self, text: str, start: int, masked: list[str]
    ) -> tuple[int | None, str | None]:
        """Mask HTML comments, ``<script>``, ``<style>``, or inline tags at ``start``.

        Returns:
            Tuple of (next scan index or None if no HTML matched, unclosed HTML token or None)
        """
        n = len(text)
        for token, open_pat, close_pat in self._RAW_HTML_REGIONS:
            open_match = open_pat.match(text, start)
            if not open_match:
                continue
            close_match = close_pat.search(text, open_match.end())
            if close_match:
                _mask_range(masked, start, close_match.end())
                return close_match.end(), None
            _mask_range(masked, start, n)
            return n, token

        tag_match = self.INLINE_HTML_TAG_PATTERN.match(text, start)
        if tag_match:
            _mask_range(masked, start, tag_match.end())
            return tag_match.end(), None

        return None, None

    def _mask_inline_ignored(self, text: str) -> tuple[str, str | None]:
        """Mask inline code spans, HTML, display math, and escaped '$' preserving offsets.

        Args:
            text: Single line without trailing newline

        Returns:
            Tuple of (same-length masked string, unclosed multi-line HTML end token or None)
        """
        n = len(text)
        masked = list(text)
        i = 0
        opened_html: str | None = None

        while i < n:
            ch = text[i]

            # Consume backslash pairs so odd/even parity before '$' or '`' is exact
            if ch == "\\" and i + 1 < n:
                nxt = text[i + 1]
                if nxt == "\\":
                    i += 2
                    continue
                if nxt in ("$", "`"):
                    _mask_range(masked, i, i + 2)
                    i += 2
                    continue
                i += 1
                continue

            # Inline code span (CommonMark exact backtick-count matching)
            if ch == "`":
                tick_end = i
                while tick_end < n and text[tick_end] == "`":
                    tick_end += 1
                close_end = self._find_closing_backticks(text, tick_end, tick_end - i)
                if close_end is not None:
                    _mask_range(masked, i, close_end)
                    i = close_end
                    continue
                i = tick_end
                continue

            # Raw HTML comments, <script>, <style>, and inline tags
            if ch == "<":
                next_pos, html_token = self._try_mask_html(text, i, masked)
                if html_token is not None:
                    opened_html = html_token
                    break
                if next_pos is not None:
                    i = next_pos
                    continue

            # Inline display math ($$ ... $$)
            if ch == "$" and i + 1 < n and text[i + 1] == "$":
                close_pos = self._find_closing_display_math(text, i + 2)
                if close_pos is not None:
                    _mask_range(masked, i, close_pos)
                    i = close_pos
                    continue
                i += 2
                continue

            i += 1

        return "".join(masked), opened_html

    def _find_closing_backticks(
        self, text: str, start: int, tick_len: int
    ) -> int | None:
        """Find end index of the next exact run of `tick_len` backticks."""
        n = len(text)
        pos = start
        while pos < n:
            if text[pos] == "`":
                run_end = pos
                while run_end < n and text[run_end] == "`":
                    run_end += 1
                if run_end - pos == tick_len:
                    return run_end
                pos = run_end
            else:
                pos += 1
        return None

    def _find_closing_display_math(self, text: str, start: int) -> int | None:
        """Find end index of the next unescaped '$$' after `start`."""
        n = len(text)
        pos = start
        while pos < n - 1:
            if text[pos] == "\\" and pos + 1 < n:
                pos += 2
                continue
            if text[pos] == "$" and text[pos + 1] == "$":
                return pos + 2
            pos += 1
        return None

    @staticmethod
    def _can_open_inline_math(
        prose_block: list[_ProseLine], block_idx: int, col: int
    ) -> bool:
        """Return True if ``$`` at ``(block_idx, col)`` satisfies Pandoc/GFM opening flanking.

        Per Pandoc/GFM inline math rules, an opening ``$`` must be followed immediately
        by a non-whitespace character on the same line.

        Args:
            prose_block: Logical prose block lines
            block_idx: Index of the line within ``prose_block``
            col: Column offset of the ``$`` delimiter

        Returns:
            True if the delimiter can legally open an inline math span
        """
        masked = prose_block[block_idx].masked_line
        return col + 1 < len(masked) and not masked[col + 1].isspace()

    @staticmethod
    def _can_close_inline_math(
        prose_block: list[_ProseLine], block_idx: int, col: int
    ) -> bool:
        """Return True if ``$`` at ``(block_idx, col)`` satisfies Pandoc/GFM closing flanking.

        Per Pandoc/GFM inline math rules, a closing ``$`` must be preceded immediately
        by a non-whitespace character and must not be followed immediately by an ASCII
        digit (which rejects multi-currency sequences such as ``$15–$79+/mo``).

        Args:
            prose_block: Logical prose block lines
            block_idx: Index of the line within ``prose_block``
            col: Column offset of the ``$`` delimiter

        Returns:
            True if the delimiter can legally close an inline math span
        """
        masked = prose_block[block_idx].masked_line
        if col <= 0 or masked[col - 1].isspace():
            return False
        return not (col + 1 < len(masked) and masked[col + 1].isdigit())

    @classmethod
    def _has_balanced_delimiters(cls, text: str) -> bool:
        """Return True if unescaped ``()``, ``[]``, and ``{}`` delimiters are balanced.

        Rejects currency fragments that accidentally abut math delimiters (such as
        ``10(`` in ``$10($x = 1$)``) while skipping backslash-escaped delimiters.

        Args:
            text: Inner text of a candidate inline math span

        Returns:
            True if all unescaped grouping delimiters match and close cleanly
        """
        stack: list[str] = []
        i = 0
        n = len(text)
        while i < n:
            ch = text[i]
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch in cls._MATH_OPENING_DELIMITERS:
                stack.append(ch)
            elif ch in cls._MATH_CLOSING_DELIMITERS:
                if not stack or stack[-1] != cls._MATH_CLOSING_DELIMITERS[ch]:
                    return False
                stack.pop()
            i += 1
        return not stack

    def _is_digit_leading_inline_math(self, span_text: str) -> bool:
        """Classify whether a tight digit-leading ``$...$`` span is legitimate inline math.

        Rejects empty spans, unbalanced delimiters, dangling trailing operators or
        punctuation, and currency billing suffixes outside LaTeX text macros, then
        accepts spans with LaTeX commands/scripts, pure numeric/tuple sequences, or
        clean math-operator expressions without multi-letter prose words.

        Args:
            span_text: Masked text strictly between a tight opening and closing ``$``

        Returns:
            True if ``span_text`` represents legitimate digit-leading inline LaTeX math
        """
        if not span_text or not self._has_balanced_delimiters(span_text):
            return False

        if span_text[-1] in self._DANGLING_MATH_ENDINGS:
            return False

        # Strip \text{...}-style macros so unit labels (e.g., \text{ pts}) do not
        # trigger currency billing-suffix or natural-language prose disqualifiers.
        without_text_macros = self._LATEX_TEXT_MACRO_PATTERN.sub(" ", span_text)
        if self._CURRENCY_BILLING_SUFFIX_PATTERN.search(without_text_macros):
            return False

        if self._LATEX_SYNTAX_PATTERN.search(span_text):
            return True

        if self._PURE_NUMERIC_MATH_PATTERN.match(span_text):
            return True

        return bool(
            self._MATH_OPERATOR_PATTERN.search(without_text_macros)
            and not self._PROSE_WORD_PATTERN.search(without_text_macros)
        )

    def _find_protected_inline_math_dollars(
        self,
        prose_block: list[_ProseLine],
        block_dollars: list[tuple[int, int]],
    ) -> set[tuple[int, int]]:
        """Identify opening/closing ``$`` positions of legitimate paired inline math spans.

        Scans adjacent unescaped ``$`` pairs left-to-right using Pandoc/GFM flanking
        rules. Excludes any span containing ``&`` so Pattern A keeps highest priority,
        and classifies digit-leading spans via ``_is_digit_leading_inline_math()``.

        Args:
            prose_block: Logical prose block lines
            block_dollars: Ordered ``(block_idx, col)`` positions of unescaped ``$`` signs

        Returns:
            Set of ``(block_idx, col)`` positions belonging to protected inline math spans
        """
        protected: set[tuple[int, int]] = set()
        idx = 0
        count = len(block_dollars)

        while idx + 1 < count:
            start_bidx, start_col = block_dollars[idx]
            end_bidx, end_col = block_dollars[idx + 1]
            if not (
                self._can_open_inline_math(prose_block, start_bidx, start_col)
                and self._can_close_inline_math(prose_block, end_bidx, end_col)
            ):
                idx += 1
                continue

            span_text = self._extract_block_span(
                prose_block, start_bidx, start_col, end_bidx, end_col
            )
            if not span_text or "&" in span_text:
                idx += 1
                continue

            if span_text[0].isdigit() and not self._is_digit_leading_inline_math(span_text):
                idx += 1
                continue

            protected.add((start_bidx, start_col))
            protected.add((end_bidx, end_col))
            idx += 2

        return protected

    def _find_block_offenses(
        self, prose_block: list[_ProseLine]
    ) -> tuple[dict[int, tuple[str, str]], dict[int, set[int]]]:
        """Locate offending '$' columns and highest-priority reasons per block line.

        Shared by detection (`check_file`) and auto-fix (`fix_violation`) so both
        agree on every Pattern A, Pattern B, strict-flavor, and Pattern C delimiter.
        """
        block_dollars: list[tuple[int, int]] = [
            (block_idx, col)
            for block_idx, prose_line in enumerate(prose_block)
            for col in prose_line.dollar_positions
        ]
        if not block_dollars:
            return {}, {}

        # Protect legitimate paired inline math spans before currency/parity checks
        protected_dollars = self._find_protected_inline_math_dollars(
            prose_block, block_dollars
        )
        active_dollars = [d for d in block_dollars if d not in protected_dollars]
        if not active_dollars:
            return {}, {}

        # Priority order per line: Pattern A > Pattern B > strict-flavor > Pattern C
        line_reasons: dict[int, tuple[str, str]] = {}
        offending_cols: dict[int, set[int]] = {}
        marked_dollars: set[tuple[int, int]] = set()

        def record_offense(
            block_idx: int, col: int, message: str, fix_hint: str
        ) -> None:
            if block_idx not in line_reasons:
                line_reasons[block_idx] = (message, fix_hint)
            offending_cols.setdefault(block_idx, set()).add(col)
            marked_dollars.add((block_idx, col))

        # Compute consecutive delimiter spans once for Pattern A and strict-flavor checks
        paired_spans: list[tuple[int, int, int, int, str]] = []
        for pair_idx in range(0, len(active_dollars) - 1, 2):
            start_bidx, start_col = active_dollars[pair_idx]
            end_bidx, end_col = active_dollars[pair_idx + 1]
            span_text = self._extract_block_span(
                prose_block, start_bidx, start_col, end_bidx, end_col
            )
            paired_spans.append((start_bidx, start_col, end_bidx, end_col, span_text))

        # Pattern A: ampersand math collision inside $...$
        for start_bidx, start_col, end_bidx, end_col, span_text in paired_spans:
            if "&" in span_text:
                msg = "Unescaped '$' pair contains '&', which breaks LaTeX math parsers"
                hint = "Escape non-math '$' delimiters as '\\$' (e.g., '\\$1/mo & \\$10/yr')"
                record_offense(start_bidx, start_col, msg, hint)
                record_offense(end_bidx, end_col, msg, hint)

        # Pattern B: currency patterns ($\d+)
        if self.currency_detection:
            msg = (
                "Unescaped '$' preceding numeric currency value "
                "may trigger inline math mode"
            )
            hint = "Escape currency '$' as '\\$'"
            for block_idx, col in active_dollars:
                if self.CURRENCY_AFTER_DOLLAR_PATTERN.match(
                    prose_block[block_idx].masked_line, col + 1
                ):
                    record_offense(block_idx, col, msg, hint)

        # Strict flavor check (katex / intellij): space-padded $ ... $ pairs
        if self.flavor_target in STRICT_MATH_FLAVORS:
            msg = (
                f"Unescaped '$' pair with padding may trigger inline math mode "
                f"under '{self.flavor_target}' parser"
            )
            hint = "Escape non-math '$' delimiters as '\\$'"
            for start_bidx, start_col, end_bidx, end_col, span_text in paired_spans:
                if span_text and (span_text[0].isspace() or span_text[-1].isspace()):
                    record_offense(start_bidx, start_col, msg, hint)
                    record_offense(end_bidx, end_col, msg, hint)

        # Pattern C: odd count of remaining unescaped '$' in logical block
        remaining_dollars = [d for d in active_dollars if d not in marked_dollars]
        if len(remaining_dollars) % 2 == 1:
            unmatched_bidx, unmatched_col = self._find_unmatched_dollar(
                prose_block, remaining_dollars
            )
            record_offense(
                unmatched_bidx,
                unmatched_col,
                "Unbalanced unescaped '$' delimiter may open inline math mode",
                "Escape literal '$' as '\\$' or close the math expression",
            )

        return line_reasons, offending_cols

    def _find_unmatched_dollar(
        self,
        prose_block: list[_ProseLine],
        remaining_dollars: list[tuple[int, int]],
    ) -> tuple[int, int]:
        """Identify the unmatched '$' in an odd-count block using flanking rules.

        Pairs valid tight inline-math spans (non-space after opening '$', non-space
        before closing '$') first so legitimate math like '$O(1)$' stays intact and
        the stray prose '$' (e.g., '$variable') is selected.
        """
        open_stack: list[tuple[int, int]] = []
        unmatched: list[tuple[int, int]] = []

        for block_idx, col in remaining_dollars:
            masked = prose_block[block_idx].masked_line
            can_open = self._can_open_inline_math(prose_block, block_idx, col)
            can_close = col > 0 and not masked[col - 1].isspace()

            if can_close and open_stack:
                open_stack.pop()
            elif can_open:
                open_stack.append((block_idx, col))
            else:
                unmatched.append((block_idx, col))

        candidates = unmatched + open_stack
        return candidates[-1] if candidates else remaining_dollars[-1]

    def _analyze_prose_block(self, prose_block: list[_ProseLine]) -> list[Violation]:
        """Analyze a logical prose block for Patterns A, B, C, and strict-flavor pairs."""
        line_reasons, _ = self._find_block_offenses(prose_block)
        return [
            Violation(
                rule_id=self.rule_id,
                line_number=prose_block[block_idx].line_number,
                severity=self.severity,
                message=line_reasons[block_idx][0],
                context=prose_block[block_idx].raw_line.strip(),
                fix_hint=line_reasons[block_idx][1],
            )
            for block_idx in sorted(line_reasons)
        ]

    def fix_violation(
        self,
        lines: list[str],
        violation: Violation,
        strategy: FixStrategy = FixStrategy.CONSERVATIVE,
    ) -> list[str]:
        """Escape offending unescaped '$' delimiters to '\\$' on the violation line.

        Preserves inline code spans, code blocks, raw HTML, display math, legitimate
        inline LaTeX math, already-escaped '\\$', and original line endings verbatim.

        Args:
            lines: All lines in the file (0-indexed)
            violation: Violation to fix
            strategy: Fix strategy (not used; fix is always safe and idempotent)

        Returns:
            Modified lines with offending '$' escaped
        """
        line_idx = violation.line_number - 1
        if line_idx < 0 or line_idx >= len(lines) or self.flavor_target == "commonmark":
            return lines

        for prose_block in self._iter_prose_blocks(lines):
            target_bidx = next(
                (
                    idx
                    for idx, prose_line in enumerate(prose_block)
                    if prose_line.line_number == violation.line_number
                ),
                None,
            )
            if target_bidx is None:
                continue

            _, offending_cols = self._find_block_offenses(prose_block)
            cols = offending_cols.get(target_bidx)
            if not cols:
                return lines

            line = lines[line_idx]
            for col in sorted(cols, reverse=True):
                line = line[:col] + "\\" + line[col:]
            lines[line_idx] = line
            return lines

        return lines

    def _extract_block_span(
        self,
        prose_block: list[_ProseLine],
        start_bidx: int,
        start_col: int,
        end_bidx: int,
        end_col: int,
    ) -> str:
        """Extract masked text strictly between two '$' delimiters in a prose block."""
        if start_bidx == end_bidx:
            return prose_block[start_bidx].masked_line[start_col + 1 : end_col]

        parts = [prose_block[start_bidx].masked_line[start_col + 1 :]]
        for bidx in range(start_bidx + 1, end_bidx):
            parts.append(prose_block[bidx].masked_line)
        parts.append(prose_block[end_bidx].masked_line[:end_col])
        return "\n".join(parts)


# Canonical ADR-003 date metadata labels (ordered longest-first for unambiguous matching)
_DATE_METADATA_LABELS: tuple[str, ...] = (
    "Last Updated",
    "Date Created",
    "Date Started",
    "Date Completed",
    "Date",
    "Updated",
    "Created",
)

_DATE_LABELS_ALTERNATION = "|".join(re.escape(label) for label in _DATE_METADATA_LABELS)

_DATE_METADATA_HEADER_PATTERN = re.compile(
    rf"^(?P<prefix>[ ]{{0,3}}(?:[-*+][ \t]+)?"
    rf"(?:\*\*(?P<bold_in>{_DATE_LABELS_ALTERNATION}):\*\*"
    rf"|\*\*(?P<bold_out>{_DATE_LABELS_ALTERNATION})\*\*:"
    rf"|(?P<plain>{_DATE_LABELS_ALTERNATION}):)"
    rf"[ \t]*)(?P<rest>.*)$"
)

_DATE_TRAILING_SUFFIX_PATTERN = re.compile(r"(?:[ \t]*<br\s*/?>)?[ \t]*$", re.IGNORECASE)
_ISO_DATE_PATTERN = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")

_WEEKDAY_PREFIX_PATTERN = re.compile(
    r"^(?:mon(?:day)?|tue(?:s(?:day)?)?|wed(?:nesday)?|thu(?:rs(?:day)?)?"
    r"|fri(?:day)?|sat(?:urday)?|sun(?:day)?)\.?,?\s+",
    re.IGNORECASE,
)
_MONTH_FIRST_ENGLISH_PATTERN = re.compile(
    r"^(?P<month>[A-Za-z]+)\.?\s+(?P<day>\d{1,2})(?:st|nd|rd|th)?,?\s+(?P<year>\d{4})$",
    re.IGNORECASE,
)
_DAY_FIRST_ENGLISH_PATTERN = re.compile(
    r"^(?P<day>\d{1,2})(?:st|nd|rd|th)?[\s-]+(?P<month>[A-Za-z]+)\.?[\s,-]+(?P<year>\d{4})$",
    re.IGNORECASE,
)
_YEAR_FIRST_NUMERIC_PATTERN = re.compile(
    r"^(?P<year>\d{4})(?P<sep>[/.\-])(?P<month>\d{1,2})(?P=sep)(?P<day>\d{1,2})$"
)
_DAY_MONTH_NUMERIC_PATTERN = re.compile(
    r"^(?P<first>\d{1,2})(?P<sep>[/.\-])(?P<second>\d{1,2})(?P=sep)(?P<year>\d{4})$"
)
_SHORT_YEAR_NUMERIC_PATTERN = re.compile(r"^\d{1,2}([/.\-])\d{1,2}\1\d{2}$")
_ENGLISH_DATE_PATTERNS: tuple[re.Pattern[str], ...] = (
    _MONTH_FIRST_ENGLISH_PATTERN,
    _DAY_FIRST_ENGLISH_PATTERN,
)
_MAX_MONTH = 12

_ENGLISH_MONTHS: dict[str, int] = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

_DATE_PLACEHOLDERS: frozenset[str] = frozenset(
    {
        "",
        "[yyyy-mm-dd]",
        "[date]",
        "<yyyy-mm-dd>",
        "yyyy-mm-dd",
    }
)


@dataclass(frozen=True)
class _DateMetadataMatch:
    """Parsed components of a Markdown date metadata header line.

    Invariants:
        ``prefix + raw_value + suffix == original_line`` so detection and
        auto-fix share a single parser that preserves formatting verbatim.

    Attributes:
        prefix: Leading indentation, optional bullet, label syntax, colon, and spacing
        label: Canonical date metadata label text (e.g., ``"Date"``, ``"Last Updated"``)
        raw_value: Trimmed date value text excluding any trailing ``<br>`` tag
        suffix: Trailing spacing, optional ``<br>`` tag, and original line ending
    """

    prefix: str
    label: str
    raw_value: str
    suffix: str


def _parse_date_metadata_line(line: str) -> _DateMetadataMatch | None:
    """Parse a Markdown metadata header line containing a canonical date label.

    Supports ``**Label:** value``, ``**Label**: value``, and plain ``Label: value``
    at the start of a line (with up to 3 leading spaces and optional list bullet),
    while preserving any trailing ``<br>`` tag and original line ending.

    Args:
        line: Raw line from a Markdown file (with or without trailing newline)

    Returns:
        Structured ``_DateMetadataMatch`` if the line is a canonical date metadata
        header, or ``None`` otherwise
    """
    if line.endswith("\r\n"):
        body, line_ending = line[:-2], "\r\n"
    elif line.endswith("\n"):
        body, line_ending = line[:-1], "\n"
    else:
        body, line_ending = line, ""

    header_match = _DATE_METADATA_HEADER_PATTERN.match(body)
    if not header_match:
        return None

    label = (
        header_match.group("bold_in")
        or header_match.group("bold_out")
        or header_match.group("plain")
    )
    rest = header_match.group("rest")
    suffix_match = _DATE_TRAILING_SUFFIX_PATTERN.search(rest)
    suffix_start = suffix_match.start() if suffix_match else len(rest)

    return _DateMetadataMatch(
        prefix=header_match.group("prefix"),
        label=label,
        raw_value=rest[:suffix_start],
        suffix=rest[suffix_start:] + line_ending,
    )


def _is_date_placeholder(raw_value: str) -> bool:
    """Check whether ``raw_value`` is an unpopulated template placeholder or blank.

    Args:
        raw_value: Extracted date value text from a metadata header line

    Returns:
        True if the value is blank or matches a canonical template placeholder
    """
    return raw_value.strip().lower() in _DATE_PLACEHOLDERS


def _format_calendar_date(year: int, month: int, day: int) -> str | None:
    """Validate Gregorian calendar bounds and return ``YYYY-MM-DD`` or ``None``."""
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def _is_valid_iso_date(raw_value: str) -> bool:
    """Validate that ``raw_value`` is a strict ISO 8601 ``YYYY-MM-DD`` calendar date.

    Args:
        raw_value: Extracted date value text from a metadata header line

    Returns:
        True if ``raw_value`` matches ``YYYY-MM-DD`` and represents a valid
        Gregorian calendar date (including leap years), False otherwise
    """
    match = _ISO_DATE_PATTERN.match(raw_value)
    if not match:
        return False

    return (
        _format_calendar_date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        is not None
    )


def _try_parse_unambiguous_date(raw_value: str) -> str | None:
    """Parse an unambiguous non-ISO date value into ``YYYY-MM-DD`` using stdlib only.

    Supports:
    - English month names/abbreviations with optional weekday prefix and ordinal
      day suffix (e.g., ``Thursday, August 27, 2026``, ``Aug. 27, 2026``,
      ``27-Aug-2026``, ``1st Jan 2026``)
    - Year-first numeric dates with alternate separators or unpadded digits
      (e.g., ``2026/08/27``, ``2026.08.27``, ``2026-8-7``)
    - Day/month numeric dates with 4-digit years only when unambiguous: one of
      the first two components is strictly greater than 12, or both are equal
      (e.g., ``08/27/2026``, ``27-08-2026``, ``05/05/2026``)

    Refuses to guess on ambiguous numeric dates (e.g., ``01/02/2026``), 2-digit
    years, partial/annotated dates, and invalid calendar dates.

    Args:
        raw_value: Extracted date value text from a metadata header line

    Returns:
        ISO 8601 ``YYYY-MM-DD`` string if unambiguously parseable and valid,
        or ``None`` otherwise
    """
    normalized = " ".join(raw_value.strip().split())
    if not normalized:
        return None

    without_weekday = _WEEKDAY_PREFIX_PATTERN.sub("", normalized)
    for english_pattern in _ENGLISH_DATE_PATTERNS:
        english_match = english_pattern.match(without_weekday)
        if english_match:
            month = _ENGLISH_MONTHS.get(english_match.group("month").lower())
            if month is None:
                return None
            return _format_calendar_date(
                int(english_match.group("year")), month, int(english_match.group("day"))
            )

    year_first = _YEAR_FIRST_NUMERIC_PATTERN.match(normalized)
    if year_first:
        return _format_calendar_date(
            int(year_first.group("year")),
            int(year_first.group("month")),
            int(year_first.group("day")),
        )

    dm_match = _DAY_MONTH_NUMERIC_PATTERN.match(normalized)
    if dm_match:
        first = int(dm_match.group("first"))
        second = int(dm_match.group("second"))
        year = int(dm_match.group("year"))
        if first > _MAX_MONTH and second <= _MAX_MONTH:
            return _format_calendar_date(year, second, first)
        if second > _MAX_MONTH and first <= _MAX_MONTH:
            return _format_calendar_date(year, first, second)
        if first == second:
            return _format_calendar_date(year, first, second)
        return None

    return None


def _is_ambiguous_numeric_date(raw_value: str) -> bool:
    """Return True when ``raw_value`` is an ambiguous numeric or 2-digit-year date."""
    normalized = raw_value.strip()
    if _SHORT_YEAR_NUMERIC_PATTERN.match(normalized):
        return True
    dm_match = _DAY_MONTH_NUMERIC_PATTERN.match(normalized)
    if not dm_match:
        return False
    first = int(dm_match.group("first"))
    second = int(dm_match.group("second"))
    return 1 <= first <= _MAX_MONTH and 1 <= second <= _MAX_MONTH and first != second


class RuleDateFormatting(Rule):
    """
    MD-DATE-001: Enforce ISO 8601 (YYYY-MM-DD) date formatting on metadata headers.

    Validates canonical Markdown date metadata headers (``Date``, ``Last Updated``,
    ``Date Created``, ``Date Started``, ``Date Completed``, ``Updated``, ``Created``)
    per LEAP ADR 003, while ignoring unpopulated template placeholders, fenced code
    blocks, indented code blocks, and free-form prose mentions.
    """

    def __init__(self, severity: Severity = Severity.ERROR) -> None:
        """Initialize MD-DATE-001 date formatting rule.

        Args:
            severity: Violation severity level (default: Severity.ERROR)
        """
        super().__init__(
            rule_id="MD-DATE-001",
            description="Format metadata dates using ISO 8601 standard (YYYY-MM-DD)",
            severity=severity,
        )

    def check_line(self, context: LineContext) -> list[Violation]:
        """Check a single line for non-ISO 8601 metadata date formatting.

        Args:
            context: Line context including code-block state

        Returns:
            List containing at most one Violation if the line has a non-compliant date
        """
        if context.in_code_block:
            return []

        metadata_match = _parse_date_metadata_line(context.line)
        if metadata_match is None or _is_date_placeholder(metadata_match.raw_value):
            return []

        raw_value = metadata_match.raw_value
        if _is_valid_iso_date(raw_value):
            return []

        message, fix_hint, auto_fixable = self._build_diagnostic(metadata_match.label, raw_value)
        return [
            Violation(
                rule_id=self.rule_id,
                line_number=context.line_number,
                severity=self.severity,
                message=message,
                context=context.line.strip(),
                fix_hint=fix_hint,
                auto_fixable=auto_fixable,
            )
        ]

    @staticmethod
    def _build_diagnostic(label: str, raw_value: str) -> tuple[str, str, bool]:
        """Build violation ``(message, fix_hint, auto_fixable)`` for a bad date value."""
        if _ISO_DATE_PATTERN.match(raw_value):
            return (
                f"Invalid calendar date '{raw_value}' in '{label}' metadata; "
                "must be a valid ISO 8601 date (YYYY-MM-DD)",
                "Manually replace with a valid ISO 8601 calendar date in YYYY-MM-DD format",
                False,
            )

        message = (
            f"Date '{raw_value}' in '{label}' metadata "
            "must use ISO 8601 format (YYYY-MM-DD)"
        )
        parsed_iso = _try_parse_unambiguous_date(raw_value)
        if parsed_iso is not None:
            return message, f"Replace with ISO 8601 date: {parsed_iso}", True

        if _is_ambiguous_numeric_date(raw_value):
            return (
                message,
                "Date is ambiguous (MM/DD vs DD/MM or 2-digit year); "
                "manually convert to ISO 8601 format (YYYY-MM-DD)",
                False,
            )

        return (
            message,
            "Manually convert to ISO 8601 format (YYYY-MM-DD), e.g., 2026-08-27",
            False,
        )

    def fix_violation(
        self,
        lines: list[str],
        violation: Violation,
        strategy: FixStrategy = FixStrategy.CONSERVATIVE,
    ) -> list[str]:
        """Auto-fix an unambiguous non-ISO date metadata line to ``YYYY-MM-DD``.

        Preserves original label syntax, indentation, spacing, optional trailing
        ``<br>`` tags, and line endings verbatim. Leaves ambiguous, partial, or
        invalid dates unmodified.

        Args:
            lines: All lines in the file (0-indexed)
            violation: Violation to fix
            strategy: Fix strategy (unused; auto-fix is always safe and idempotent)

        Returns:
            Modified lines if unambiguously fixable, or unchanged lines otherwise
        """
        line_idx = violation.line_number - 1
        if line_idx < 0 or line_idx >= len(lines):
            return lines

        metadata_match = _parse_date_metadata_line(lines[line_idx])
        if (
            metadata_match is None
            or _is_date_placeholder(metadata_match.raw_value)
            or _is_valid_iso_date(metadata_match.raw_value)
        ):
            return lines

        parsed_iso = _try_parse_unambiguous_date(metadata_match.raw_value)
        if parsed_iso is None:
            return lines

        lines[line_idx] = f"{metadata_match.prefix}{parsed_iso}{metadata_match.suffix}"
        return lines

    def check_file(self, lines: list[str]) -> list[Violation]:
        """Check entire file for non-ISO 8601 date metadata headers.

        Uses ``_CodeFenceTracker`` to skip backtick/tilde fenced code blocks
        (including list-indented and nested multi-character fences) and
        CommonMark indented code blocks.

        Args:
            lines: All lines in the file

        Returns:
            List of violations found across the file
        """
        violations: list[Violation] = []
        tracker = _CodeFenceTracker()

        for i, raw_line in enumerate(lines):
            if tracker.step(raw_line) in _CODE_SKIP_KINDS:
                continue

            context = LineContext(
                line_number=i + 1,
                line=raw_line,
                prev_line=lines[i - 1] if i > 0 else None,
                next_line=lines[i + 1] if i < len(lines) - 1 else None,
                in_code_block=False,
            )
            violations.extend(self.check_line(context))

        return violations


def get_all_rules() -> list[Rule]:
    """Get all enabled rules.

    Returns list of all currently enabled rule instances.
    Rules can be disabled by commenting them out in the return statement.

    Returns:
        List of instantiated rule objects
    """
    return [
        Rule1SemanticHeadings(),
        Rule2BlockSeparation(),
        Rule3HeadingIncrement(),
        Rule4NestedCodeBlocks(),
        Rule5LabelValueSequences(),
        RuleDollarMathCollision(),
        RuleDateFormatting(),
    ]
