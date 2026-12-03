# Check-MD Rule 2 Hard-Wrapped List Items Implementation Plan

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-02<br>
**Tracking Issue:** [#64](https://github.com/blunderstone/leap/issues/64)

---

## Overview

This plan fixes `Rule2BlockSeparation` (`ADR-002-R2`) in `check-md/src/check_md/rules.py` by overriding `check_file()` to track open-list state across lines per CommonMark continuation semantics, eliminating false-positive violations on hard-wrapped unordered and ordered list items while strictly preserving genuine paragraph-to-list violation detection and safe `--fix` behavior.

**Development Approach:** Use Test-Driven Development (TDD) throughout — write failing unit tests before implementing the stateful list tracking in Phase 1 (RED -> GREEN -> REFACTOR), then verify end-to-end `FileFixer`, CLI (`--fix` and `--fix --dry-run`), coverage targets, and the full repository check suite in Phase 2.

### Overall Assessment

- **Complexity:** MEDIUM - Stateful list tracking must accurately handle indented continuations, multi-line wraps, lazy unindented continuations, nested/mixed lists, loose lists with indented paragraphs, and interrupting block constructs without complicating `LineContext`.
- **Risk:** MEDIUM - Rule 2 runs on every checked Markdown file and drives `--fix` edits; an imprecise state transition could either leave false positives or regress genuine missing-blank-line detection.

---

## Phase 1: Stateful List Tracking in `Rule2BlockSeparation`

### Goals

- Write comprehensive failing unit tests in `check-md/tests/test_rule2_block_separation.py` reproducing issue #64 across unordered, ordered, multi-line, lazy-continuation, nested/mixed, and loose list scenarios alongside strict regression guards.
- Implement CommonMark-aligned open-list state tracking in `Rule2BlockSeparation.check_file()` (`check-md/src/check_md/rules.py`) so sibling items in an open list are never flagged while genuine list-opening violations remain accurately detected.
- Preserve existing behavior for all other Rule 2 block constructs (code blocks, multi-line block quotes, horizontal rules, tables), fenced code block exclusion, and backward compatibility of `check_line()`.

### Approach

- **TDD RED — Add Comprehensive Unit Tests (`check-md/tests/test_rule2_block_separation.py`):**
  - Add parameterized and targeted test cases covering:
    - Hard-wrapped unordered lists (2-line wrap, 3+ line wrap, consecutive wrapped items, `-` / `*` / `+` markers).
    - Hard-wrapped ordered lists (2-line wrap, multi-line wrap, consecutive wrapped items).
    - Lazy (unindented column-0) continuation lines for unordered and ordered lists.
    - Nested and mixed unordered/ordered lists with wrapped parent and child items, including dedenting from a wrapped child item back to a parent sibling item.
    - Loose lists where a blank line is followed by an indented continuation paragraph and then the next sibling item.
    - Regression guards confirming genuine violations are still flagged: paragraph directly before unordered/ordered list, heading directly before list, closed list followed by blank line + column-0 paragraph + new list, interrupting non-list block constructs (heading, horizontal rule, column-0 code fence, column-0 block quote, column-0 table) between lists, and a hard-wrapped list missing a blank line before item 1 (expecting exactly 1 violation at item 1, never at subsequent sibling items).
  - Run `pytest check-md/tests/test_rule2_block_separation.py` to verify the new hard-wrapped/lazy/loose/nested tests fail as expected (RED) while existing tests remain passing.
- **TDD GREEN — Implement `Rule2BlockSeparation.check_file()` (`check-md/src/check_md/rules.py`):**
  - Add `HEADING_PATTERN = re.compile(r"^\s{0,3}#{1,6}(?:\s|$)")` (to detect ATX headings that interrupt an open list).
  - Override `check_file(self, lines: list[str]) -> list[Violation]` in `Rule2BlockSeparation` maintaining single-pass $O(n)$ state:
    - Existing fenced code block tracking (`in_code_block`, `code_block_fence`, matching `Rule.check_file()`).
    - Open-list state (`in_list: bool = False`, `saw_blank_in_list: bool = False`).
  - Pass `in_list` into line evaluation (e.g., via helper or optional keyword parameter `in_list: bool = False` on `check_line()`, preserving the `Rule` ABC signature) so list-item checks suppress violations whenever `in_list` is `True` (or `prev` is a list item for direct standalone `check_line()` calls).
  - Implement clean state-transition helper `_update_list_state(self, line: str, in_list: bool, saw_blank_in_list: bool) -> tuple[bool, bool]` executed after checking each non-code-block line:
    - **Blank line (`line.strip() == ""`):** If `in_list`, keep `in_list = True` and set `saw_blank_in_list = True`.
    - **List item (`LIST_PATTERN` or `ORDERED_LIST_PATTERN`):** Set `in_list = True, saw_blank_in_list = False`.
    - **Interrupting block construct:** Close list (`in_list = False, saw_blank_in_list = False`) on ATX heading, horizontal rule, column-0 code fence, or unindented block quote / table. (Indented nested blocks inside a list item preserve `in_list = True, saw_blank_in_list = False`.)
    - **Ordinary text line:** If `in_list` and `saw_blank_in_list`, keep `in_list = True, saw_blank_in_list = False` only if indented (`line[0] in (" ", "\t")`); otherwise close list (`in_list = False, saw_blank_in_list = False`). If `in_list` and `not saw_blank_in_list`, keep `in_list = True` (handles both indented hard-wrapped continuations and CommonMark lazy column-0 continuations).
  - Run `pytest check-md/tests/test_rule2_block_separation.py` and confirm all new and existing tests pass (GREEN).
- **TDD REFACTOR — Post-GREEN Code Quality Review:**
  - Review `Rule2BlockSeparation` and its new tests against the 6-dimension checklist (cohesion/SRP, clarity/naming/docstrings, duplication, resource hygiene, edge-case boundaries, test hygiene).
  - Ensure concise *why*-focused docstrings and inline comments document the CommonMark list-state transitions and why `prev`-only inspection is insufficient.
  - Re-run tests and coverage check to confirm 90%+ coverage and zero linter failures.

### Testing

- Run `pytest check-md/tests/test_rule2_block_separation.py -v` (confirm RED before implementation, GREEN after implementation).
- Run `pytest check-md/tests/ --cov=check_md --cov-report=term-missing` to confirm zero regressions across all rules and 90%+ coverage on `rules.py`.
- Run `ruff check check-md/` (if configured in the environment) to confirm code style compliance.

### Success Criteria

- [x] Failing unit tests covering hard-wrapped unordered/ordered lists, lazy continuations, nested/mixed lists, loose lists, interrupting blocks, and paragraph-to-list regression guards are written and committed (TDD RED).
- [x] `Rule2BlockSeparation.check_file()` implements single-pass $O(n)$ CommonMark-aligned list state tracking without widening `LineContext`, and all unit tests in `test_rule2_block_separation.py` pass (TDD GREEN).
- [x] All existing `check-md` unit tests (including multi-line block quotes from #12, code blocks, horizontal rules, tables, and ignore comments) pass with zero regressions.
- [x] Statement and branch coverage on `Rule2BlockSeparation` meets or exceeds 90%.
- [x] Docstrings and inline comments clearly explain list-state invariants, and post-GREEN refactoring review is completed.

### Explicitly Deferred

- End-to-end `FileFixer` (`--fix` / `--fix --dry-run`) and CLI verification tests plus full repository validation suite (addressed in Phase 2).

**Rationale:** Isolating the core state machine and unit tests in Phase 1 validates every CommonMark edge case and regression guard at the rule layer before exercising the full fixer and CLI stack in Phase 2.

---

## Phase 2: Auto-Fix (`--fix` / `--dry-run`), CLI Verification, and Full Suite Validation

### Goals

- Verify end-to-end `FileFixer` and CLI (`check-md`, `check-md --fix`, `check-md --fix --dry-run`) behavior against hard-wrapped list documents and genuine paragraph-to-list violations.
- Confirm that running `--fix` on valid hard-wrapped tight lists performs zero mutations and keeps the list tight, while fixing a genuine missing blank line before a wrapped list inserts a blank line only before item 1.
- Validate repository-wide health across all test suites, coverage targets, and Markdown linters.

### Approach

- **Auto-Fix Integration Tests (`check-md/tests/test_fixer.py`):**
  - Add test cases verifying `FileFixer.fix_file()` and `FileFixer.preview_fixes()` (both conservative and aggressive strategies) on:
    - Valid hard-wrapped unordered list, hard-wrapped ordered list, and lazy-continuation list -> `expected_fixed_count == 0`, empty previews, byte-identical output.
    - Hard-wrapped list opening immediately after a paragraph (no blank line before item 1) -> `expected_fixed_count == 1`, blank line inserted only before item 1, tight spacing between wrapped item 1 and item 2 preserved.
- **CLI End-to-End Tests (`check-md/tests/test_cli.py`):**
  - Add CLI tests mirroring the issue #64 verification steps using `CliRunner` and `tmp_path`:
    - `t-wrapped.md` and `t-unwrapped.md` (unordered, ordered, and lazy-continuation variants) -> both exit `0` with no violations.
    - `check-md <wrapped-file> --fix --dry-run` -> exit `0`, no blank-line insertion proposed.
    - `check-md <wrapped-file> --fix` -> exit `0`, file content byte-identical after running `--fix`.
    - Regression guard via CLI: paragraph directly followed by a list -> exit `1`, reports `Missing blank line before unordered list [Rule 2]` at the list opening line, and `--fix` fixes only the list opening line.
  - Note: If any unexpected interaction in `FileFixer` or `cli.py` is uncovered by these tests, address it following strict RED -> GREEN -> REFACTOR TDD before proceeding.
- **Full Repository Validation:**
  - Run `pytest` with coverage on `check-md/` and confirm 90%+ overall and per-file coverage.
  - Run `scripts/run-all-checks.sh` (including `check-md`, `pytest`, `unittest`, and shell test suites) and confirm zero failures across the entire workspace.

### Dependencies

- Depends on Phase 1 completion, human review, and commit.

### Testing

- Run `pytest check-md/tests/test_fixer.py check-md/tests/test_cli.py -v`.
- Run `pytest check-md/tests/ --cov=check_md --cov-report=term-missing` to verify cumulative coverage meets or exceeds 90%.
- Run `check-md kb/` and `scripts/run-all-checks.sh` to verify zero violations or test failures workspace-wide.

### Success Criteria

- [ ] `FileFixer` tests confirm valid hard-wrapped unordered, ordered, and lazy-continuation lists produce zero previews and zero file mutations under `--fix`, while genuine list-opening violations insert a blank line only before item 1.
- [ ] CLI tests confirm `t-wrapped.md` and `t-unwrapped.md` (unordered, ordered, lazy variants) exit `0`, `--fix --dry-run` proposes no edits inside lists, and genuine paragraph-to-list violations still exit `1`.
- [ ] Cumulative `check-md` code coverage meets or exceeds 90%.
- [ ] `scripts/run-all-checks.sh` passes completely with zero failures or violations.

### Explicitly Deferred

- Independent `.check-md.yml` `rules:` / `scoring:` configuration bug (tracked in [#65](https://github.com/blunderstone/leap/issues/65)) and other items listed in `goals.md` Out of Scope.

### Rationale

Issue #64's highest-severity impact is silent document mutation under `--fix`. Exercising `FileFixer` and the CLI (`--fix` and `--fix --dry-run`) end-to-end ensures the rule fix protects real-world agent and developer workflows and prevents regressions across the full stack.

---

## Risk Mitigation

### Risk 1: Regressing Genuine Paragraph-to-List Violation Detection

An overly broad open-list condition (such as failing to close a list after a blank line followed by a column-0 paragraph, or after an interrupting heading) could silently suppress genuine `ADR-002-R2` violations.

#### Mitigation

Include dedicated regression-guard unit and CLI tests covering paragraph-to-list, heading-to-list, closed-list-plus-paragraph-to-list, and interrupting-block-to-list sequences, and verify each reports the exact expected line number.

### Risk 2: Tension Between Lazy Continuations and Column-0 Dedents

CommonMark permits unindented (column-0) lazy continuation lines immediately following a list item without a blank line, whereas a column-0 paragraph *after* a blank line closes the list. Treating every column-0 non-list line as closing the list would break lazy continuations.

#### Mitigation

Track `saw_blank_in_list` explicitly alongside `in_list`: without an intervening blank line, non-block-starting column-0 text continues the list lazily; after a blank line, only indented content keeps the list open while column-0 text closes it. Cover both branches with explicit unit tests.

### Risk 3: Interaction with Fenced Code Blocks and Ignore Comments

Overriding `check_file()` in `Rule2BlockSeparation` replaces the base class loop that tracks `in_code_block` / `code_block_fence`. Divergence in code-block handling could break code-fence ignoring or ignore-comment filtering.

#### Mitigation

Mirror `Rule.check_file()`'s exact fenced code block state-update order (checking the line before toggling `in_code_block`, then updating code-fence state) and rely on `MarkdownChecker`'s post-rule `build_ignore_set(lines)` filtering, verified by `test_ignore_comments.py` and existing code-block tests.

---

## Decision Points

### After Phase 1

- Proceed to Phase 2 if all unit tests in `test_rule2_block_separation.py` and existing `check-md` tests pass with 90%+ coverage and clear, well-documented list-state logic.
- Reassess state-transition rules if any existing test or CommonMark edge case (such as indented code blocks or nested block quotes inside lists) reveals ambiguity.

### After Phase 2

- Transition to `leap-finish` once all `FileFixer`, CLI, and full repository checks (`scripts/run-all-checks.sh`) pass with zero failures and 90%+ coverage.

## Notes

- Tracking issue: [#64](https://github.com/blunderstone/leap/issues/64)
- Related issue (out of scope, tracked separately): [#65](https://github.com/blunderstone/leap/issues/65) (`.check-md.yml` `rules:` and `scoring:` application)
- Related prior fix for reference: #12 (`BLOCKQUOTE_CONTINUATION_PATTERN` in `Rule2BlockSeparation`)
- Commit prefix conventions (per `GEMINI.md`):
  - Ephemeral files under `kb/feature/` must use `chore(workflow):` or `docs(workflow):` (never `feat` or `fix`).
  - Permanent `check-md` code fixes committed during `leap-dev` should use `test(rules):` / `fix(rules):` / `refactor(rules):` (and `test(fixer):` / `test(cli):` for Phase 2 tests).
