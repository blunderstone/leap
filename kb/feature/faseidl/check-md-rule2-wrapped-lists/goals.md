# Check-MD Rule 2 Hard-Wrapped List Items Goals

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-02<br>
**Tracking Issue:** [#64](https://github.com/blunderstone/leap/issues/64)

---

## Quick Summary

Fix `Rule2BlockSeparation` in `check-md` so hard-wrapped unordered and ordered list items (including indented, multi-line, lazy, nested, and loose continuations) are no longer falsely flagged as missing a blank line before a new list, preventing `--fix` from silently mutating valid tight lists into loose lists.

## Executive Summary

`Rule2BlockSeparation` (`ADR-002-R2`) currently inspects only the immediately preceding line (`prev`) to decide whether a bullet or ordinal marker continues an existing list. Whenever a list item wraps onto a continuation line—a common house style for repositories that hard-wrap Markdown at a fixed column width—the continuation line does not start with a list marker, causing `check-md` to report a false-positive `Missing blank line before unordered list` (or `ordered list`) violation on the following sibling item. On real-world consuming repositories (such as `PhaseChangeSoftware/platform`), this single bug accounts for 74% of all reported violations, burying genuine findings and failing CI checks.

More dangerously, running `check-md --fix` resolves each false positive by inserting a blank line between consecutive items of the same list. Per CommonMark, inserting a blank line converts a tight list into a loose list (wrapping item contents in `<p>` elements and changing rendered vertical spacing), silently mutating valid documents that subsequently lint clean. Unlike multi-line block quotes (fixed in #12 via `BLOCKQUOTE_CONTINUATION_PATTERN`), list continuation lines are not self-identifying and cannot be distinguished from preceding paragraph lines using `prev` alone. Tracking open-list state across lines in `Rule2BlockSeparation.check_file()` eliminates these false positives and protects `--fix` while strictly preserving detection of genuine paragraph-to-list separation violations.

## Risk and Complexity Assessment

**Overall Risk:** MEDIUM

`Rule2BlockSeparation` runs on every Markdown file validated by `check-md` and directly drives `--fix` edits. An overly permissive guard would silently regress detection of genuine missing blank lines between paragraphs and lists, while an overly narrow guard would leave false positives that cause `--fix` to mutate valid lists.

**Overall Complexity:** MEDIUM

Distinguishing list continuation lines (including indented continuations, lazy unindented continuations, loose-list multi-paragraph items, and nested lists) from genuine post-list paragraphs and interrupting block constructs requires careful, CommonMark-aligned state transitions in `Rule2BlockSeparation.check_file()` without disturbing existing code-block, blockquote, table, or horizontal-rule handling.

## Objectives

1. Eliminate false-positive `ADR-002-R2` violations on sibling items following hard-wrapped unordered and ordered list items (including indented continuations, multi-line wraps, lazy unindented continuations, nested/mixed lists, and loose lists).
2. Prevent `check-md --fix` and `check-md --fix --dry-run` from inserting blank lines inside valid hard-wrapped lists.
3. Strictly preserve detection and auto-fixing of genuine Rule 2 violations—especially lists opening immediately after a paragraph, heading, or other non-list block without a blank line—as well as all other Rule 2 block constructs.
4. Implement stateful list tracking cleanly within `Rule2BlockSeparation.check_file()` without widening `LineContext` for unrelated rules.

## Requirements

### Functional Requirements

- **REQ-1 (Hard-Wrapped Unordered & Ordered List Items):** Suppress `ADR-002-R2` violations when an unordered (`-`, `*`, `+`) or ordered (`1.`, `2.`, etc.) list item follows one or more indented continuation lines of an already-open list item, including multi-line wraps and consecutive wrapped items.
- **REQ-2 (Lazy Continuation Lines):** Per CommonMark, treat an unindented (column-0) non-blank, non-block-starting line immediately following an open list item (with no intervening blank line) as a lazy continuation line so the subsequent sibling list item is not falsely flagged.
- **REQ-3 (Stateful List Lifecycle Tracking in `Rule2BlockSeparation.check_file()`):** Override `check_file()` in `Rule2BlockSeparation` to maintain open-list state during line-by-line traversal:
  - **Open:** A list opens when a line outside a fenced code block matches `LIST_PATTERN` or `ORDERED_LIST_PATTERN`.
  - **Stay Open:** The list remains open across blank-free continuation lines (indented or lazy), nested sub-list items (including mixed unordered/ordered nesting and dedenting back to outer list items), and blank lines followed by indented continuation content (loose list items or nested blocks inside a list item).
  - **Close:** The list closes when a blank line is followed by a non-indented, non-list line (such as a new top-level paragraph), or when an interrupting non-list block construct appears (such as a Markdown heading, horizontal rule, top-level code fence, block quote, or table).
  - **Suppress Sibling False Positives:** While a list is open, encountering a list item marker does not trigger a Rule 2 missing-blank-line violation.
- **REQ-4 (Genuine Violation Regression Guard):** Continue reporting `ADR-002-R2` violations whenever a list opens immediately against a preceding non-blank, non-list line:
  - Paragraph immediately followed by an unordered or ordered list (with no blank line).
  - Heading immediately followed by an unordered or ordered list (with no blank line).
  - New list opening immediately after a top-level paragraph that followed a closed earlier list (e.g., list, blank line, paragraph, list).
  - Hard-wrapped list that is missing a blank line before its first item: report **only** the first item (line where the list opens) and **never** subsequent wrapped sibling items.
- **REQ-5 (Safe `--fix` and `--fix --dry-run` Behavior):**
  - Running `check-md --fix` or `check-md --fix --dry-run` on valid documents with hard-wrapped lists (unordered, ordered, or lazy continuation) must propose and apply zero edits inside the list.
  - Running `check-md --fix` on a hard-wrapped list that lacks a blank line before its first item must insert a blank line only before the first item, keeping the list tight.
- **REQ-6 (Preserve Existing Rule 2 Constructs & Ignore Behavior):** Preserve exact existing behavior for code blocks, block quotes (including multi-line block quotes from #12), horizontal rules, tables, fenced code block exclusion, and HTML ignore comments (`<!-- check-md-ignore* -->`).

### Non-Functional Requirements

- **Performance:** File checking must remain single-pass $O(n)$ in the number of lines with constant memory overhead for state tracking.
- **Maintainability:** Encapsulate list-state transition logic cleanly within `Rule2BlockSeparation` using well-named helpers and clear docstrings/comments explaining the CommonMark invariants, without complicating `LineContext` or unrelated rules.
- **Backward Compatibility:** Keep the `ADR-002-R2` rule ID, `Severity.ERROR`, violation message strings, `fix_violation()` contract, and `Rule` base class interface backward-compatible.

### Testing Requirements

- **Coverage Target:** Maintain 90%+ statement and branch coverage across `check-md/src/check_md/rules.py` and specifically cover all new list-state transition branches in `Rule2BlockSeparation`.
- **Unit Tests (`check-md/tests/test_rule2_block_separation.py`):**
  - Hard-wrapped unordered lists (2-line wrap, 3+ line wrap, multiple consecutive wrapped items, all markers `-`, `*`, `+`).
  - Hard-wrapped ordered lists (2-line wrap, multi-line wrap, multiple consecutive wrapped items).
  - Lazy (unindented) continuation lines for both unordered and ordered lists.
  - Nested lists and mixed unordered/ordered lists with wrapped parent and child items, including dedenting from a wrapped child item back to a parent sibling.
  - Loose lists (blank line followed by indented continuation paragraph, then next sibling item).
  - Regression guards: paragraph directly before unordered/ordered list, heading directly before list, closed list followed by blank line + paragraph + new list, interrupting block constructs (heading, HR, code fence, blockquote, table) between lists, and a wrapped list missing a blank line before item 1 (expecting exactly 1 violation at item 1).
- **Auto-Fix & Integration Tests (`check-md/tests/test_fixer.py` / `check-md/tests/test_cli.py`):**
  - Verify `check-md` CLI exits `0` on both `t-wrapped.md` and `t-unwrapped.md` (unordered, ordered, and lazy variants).
  - Verify `check-md --fix` and `check-md --fix --dry-run` make no modifications and propose no blank-line insertions inside valid hard-wrapped lists.
  - Verify `check-md --fix` inserts only a single blank line before item 1 when a hard-wrapped list directly follows a paragraph.
- **Full Suite Verification:** Run `pytest` (including coverage) and `scripts/run-all-checks.sh` with zero failures.

### Documentation Requirements

- Update docstrings and concise *why*-focused inline comments on `Rule2BlockSeparation` (including `check_file()` and any state-transition helper methods) documenting how open-list tracking works and why `prev`-only inspection is insufficient.
- Ensure all feature workflow documents (`goals.md`, `plan.md`, `completion-summary.md`) pass `check-md` with zero violations.

## Success Criteria

- [x] Hard-wrapped unordered and ordered list items (single-line wrap, multi-line wrap, consecutive wrapped items, and lazy unindented continuations) report zero `ADR-002-R2` violations.
- [x] Nested lists, mixed unordered/ordered lists, and loose lists with indented continuation paragraphs report zero false-positive `ADR-002-R2` violations.
- [x] Genuine missing blank lines before lists (after paragraphs, headings, closed prior lists, or interrupting blocks) continue to be reported accurately, and a wrapped list missing a blank line before item 1 reports only item 1.
- [x] `check-md --fix` and `check-md --fix --dry-run` leave valid hard-wrapped lists untouched and insert blank lines only before genuine list-opening violations.
- [x] All other Rule 2 constructs (code blocks, multi-line block quotes, horizontal rules, tables) and ignore comments exhibit zero regressions.
- [x] Code coverage for `check-md` meets or exceeds the 90% target with comprehensive unit and `--fix`/CLI tests covering all list-continuation and regression scenarios.
- [x] `scripts/run-all-checks.sh` (including `pytest` and `check-md`) passes with zero failures.

## Constraints

- **No New External Dependencies:** Implement the fix using Python standard library primitives (`re`, existing rule infrastructure) without adding third-party Markdown parser dependencies.
- **Keep `LineContext` Focused:** Track list state inside `Rule2BlockSeparation.check_file()` rather than expanding `LineContext` for all rules.
- **Conventional Commits:** Follow repository commit conventions (`chore(workflow):` / `docs(workflow):` for ephemeral `kb/feature/` drafts; `fix(rules):` / `fix(check-md):` for application code fixes).

## Assumptions

- `MarkdownChecker` invokes `rule.check_file(lines)` for every rule and applies `build_ignore_set(lines)` filtering afterward, matching how `Rule3HeadingIncrement`, `Rule4NestedCodeBlocks`, and `Rule5LabelValueSequences` operate.
- `FileFixer` derives all auto-fix actions directly from violations returned by `Rule2BlockSeparation.check_file()`, so suppressing false-positive violations prevents `--fix` list mutations without requiring changes to `FileFixer` itself (to be verified by tests).
- Existing `LIST_PATTERN` (`^\s*[-*+]\s+\S`) and `ORDERED_LIST_PATTERN` (`^\s*\d+\.\s+\S`) remain the canonical list-item detectors for Rule 2.

## Out of Scope

- Fixing `.check-md.yml` `rules:` and `scoring:` configuration application (independent defect tracked in [#65](https://github.com/blunderstone/leap/issues/65)).
- Replacing `check-md`'s line-based rule engine with a full CommonMark AST parser.
- Modifying unrelated rules (`ADR-002-R1`, `ADR-002-R3`, `ADR-002-R4`, `ADR-002-R5`) or adding new Markdown lint rules.
- Modifying external repositories (such as `PhaseChangeSoftware/platform` or `PhaseChangeSoftware/studio`).
