# Check-MD Indented Fenced Code Block Tracking Implementation Plan

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-04<br>
**Tracking Issue:** [#96](https://github.com/blunderstone/leap/issues/96)

---

## Overview

This plan fixes CommonMark indented fenced code block tracking in `check-md` (issue #96) across three incremental, TDD-driven phases:

1. **Phase 1** introduces a reusable CommonMark list-container and code-block state tracker (`_CodeFenceTracker`) in `check-md/src/check_md/rules.py` and integrates it into `RuleDollarMathCollision._iter_prose_blocks()` (`MD-MATH-001`), resolving both detection false positives and unsafe `--fix` mutations from a single source of truth.
2. **Phase 2** adopts `_CodeFenceTracker` across `RuleDateFormatting` (`MD-DATE-001`) and the content-scanning ADR-002 rules (`Rule.check_file` / `ADR-002-R1`, `Rule3HeadingIncrement` / `ADR-002-R3`, and `Rule5LabelValueSequences` / `ADR-002-R5`), eliminating duplicated fence-tracking logic while preserving `ADR-002-R2` and `ADR-002-R4` semantics untouched.
3. **Phase 3** adds `FileFixer` and CLI end-to-end integration tests (`--fix`, `--fix --dry-run`, output formats), audits docstrings and `check-md/README.md`, and runs full coverage and repository quality gates (`pytest`, `scripts/run-all-checks.sh`).

**Development Approach:** Use Test-Driven Development (TDD) throughout — write failing tests before implementation code in every phase (RED -> GREEN -> REFACTOR), maintaining 90%+ coverage on modified modules and zero regressions across existing rules.

### Overall Assessment

- **Complexity:** MEDIUM - Accurately modeling CommonMark list-item container content columns (including nested bullet/ordered lists, multi-digit markers, tab stops, blank-line continuations, list-container exit closing unclosed fences, and distinguishing indented fences inside lists from top-level 4-space indented code blocks) requires careful state-machine design and thorough edge-case testing.
- **Risk:** MEDIUM - Fence tracking is foundational to `rules.py`. Overly loose fence matching would misclassify top-level 4-space indented code blocks containing literal triple backticks as fenced blocks and swallow downstream prose; updating shared fence tracking must also preserve existing `ADR-002-R1` through `ADR-002-R5` and `MD-DATE-001` behaviors.

---

## Phase 1: CommonMark List-Container Fence Tracker and `MD-MATH-001` Fix (`rules.py`)

### Goals

- Design and implement a cohesive, well-documented CommonMark list-container and code-block state tracker (`_CodeFenceTracker` plus small pure indentation/marker helpers) in `check-md/src/check_md/rules.py`.
- Replace the 0–3 space fence regexes in `RuleDollarMathCollision._iter_prose_blocks()` with `_CodeFenceTracker` so both `MD-MATH-001` detection (`check_file()`) and auto-fix (`fix_violation()`) accurately ignore fenced code blocks indented 4 or more spaces inside single or nested list items.
- Preserve top-level 4-space indented code block behavior, list-nested indented code blocks (`container_col + 4`), list continuation prose, and clean closure of unclosed indented fences upon list-container exit.

### Approach

- **TDD RED — Add Failing Unit Tests (`check-md/tests/test_rule_math_collision.py`):**
  - **Issue #96 Minimal Reproductions:**
    - 4-space ```` ```yaml ```` fence under `- Parent:` -> `  - Nested:` containing `if: ${{ needs.release-please.outputs.releases_created == 'true' }}`.
    - 5-space ```` ```bash ```` fence under `1. Step one:` -> `   - Sub-step:` containing `--tag "${{ github.ref_name }}"`.
  - **All 5 Real-World `count-the-time` Cases:**
    - 7-space ```` ```ts ```` fence with template literal `` `${signUpBase}?...` ``.
    - 4-space ```` ```javascript ```` fence with `'${REDEEM_VIEW_ELEMENT_IDS.userInfo}'`.
    - 4-space ```` ```yaml ```` fence with `${{ needs.release-please.outputs.releases_created == 'true' }}`.
    - 4-space ```` ```html ```` fence with `id="${REDEEM_VIEW_ELEMENT_IDS.codeInput}"`.
    - 5-space ```` ```bash ```` fence with `--tag "${{ github.ref_name }}"`.
  - **CommonMark Container & Fence Edge Cases:**
    - Tilde (`~~~`, `~~~~`) and longer backtick (````` ```` `````) indented fences, including shorter inner fences inside longer indented fences.
    - Indented fenced code blocks preceded by a blank line inside a list item, plus multiple sequential fenced code blocks in the same or sibling list items.
    - Multi-digit ordered list markers (e.g., `10. ` establishing content column 4) and tab-indented list items.
    - Genuine prose `$` collisions (Patterns A, B, and C) immediately before, between, and after indented fenced code blocks (including continuation prose inside the same list item) — must still be flagged and fixed cleanly.
    - Top-level 4-space indented code block (after a blank line, outside any list) containing a literal ```` ``` ```` line — must NOT open a fenced code block that swallows a subsequent `$10` paragraph.
    - List-nested indented code block (`container_col + 4` spaces after a blank line inside a list item) — must be ignored as indented code, while continuation prose at `container_col`..`container_col + 3` is still checked.
    - Unclosed indented fenced code block inside a list item followed by an outdented top-level heading/paragraph containing `$10` — fence closes when the list container exits so the following prose is still checked.
    - Backtick fence info string containing a backtick (e.g., ```` ```foo`bar ````) inside a list item — rejected as a fence opener per CommonMark.
    - CRLF (`\r\n`) line endings.
  - Run `pytest check-md/tests/test_rule_math_collision.py` to confirm new tests fail (RED).
- **TDD GREEN — Implement `_CodeFenceTracker` and Wire into `RuleDollarMathCollision` (`check-md/src/check_md/rules.py`):**
  - Implement small, pure CommonMark helpers:
    - `_leading_indent_columns(text: str) -> tuple[int, str]`: computes leading visual column width with 4-space CommonMark tab stops and returns `(indent_col, rest)`.
    - `_parse_list_marker_content_col(indent_col: int, rest: str) -> int | None`: matches CommonMark bullet (`-`, `*`, `+`) and ordered (`\d{1,9}[.)]`) list markers (excluding thematic breaks/horizontal rules like `---` or `* * *`), computing the item's content column per CommonMark Section 5.2 (empty item or 5+ trailing spaces -> `indent_col + marker_len + 1`; otherwise `indent_col + marker_len + spaces_after`).
    - `_match_fence_open(rest: str) -> tuple[str, int] | None` and `_match_fence_close(rest: str, fence_char: str, fence_len: int) -> bool`: enforce CommonMark Section 4.5 rules (3+ backticks or tildes; no backtick in backtick info string; closing fence uses same char, length `>= fence_len`, and only optional trailing whitespace).
  - Implement `_CodeFenceTracker` dataclass/class maintaining:
    - `list_indents: list[int]` (active enclosing list-item content columns).
    - `in_fenced_code: bool`, `fence_char: str`, `fence_len: int`, `fence_container_col: int`.
    - `in_indented_code: bool`, `prev_blank: bool`.
    - Step method classifying each line cleanly (handling blank lines, list-container exit for unclosed indented fences when `indent_col < fence_container_col`, closing fences within `fence_container_col <= indent_col <= fence_container_col + 3`, opening fences within `container_col <= indent_col <= container_col + 3`, indented code blocks at `indent_col >= container_col + 4` when `prev_blank` or continuing indented code, and list-container stack updates for list markers and structural breaks).
  - Refactor `RuleDollarMathCollision._iter_prose_blocks()` to delegate fenced-code, indented-code, and list-container tracking to `_CodeFenceTracker`:
    - Preserve `in_list` / `list_indents` across indented fenced code blocks (only top-level fences clear active list containers).
    - Preserve existing display math (`$$`), multi-line HTML (`<!--`, `<script>`, `<style>`), inline code span masking, and prose block flushing semantics.
    - Because `RuleDollarMathCollision.fix_violation()` already delegates to `_iter_prose_blocks()`, auto-fix automatically inherits the fix with zero duplicated parsing logic.
  - Run `pytest check-md/tests/test_rule_math_collision.py` to confirm all tests pass (GREEN).
- **TDD REFACTOR — Post-GREEN Code Quality Review:**
  - Review helper boundaries, naming, type annotations, Google-style docstrings, and concise inline comments explaining CommonMark Section 2.2 / 4.5 / 5.2 rules.
  - Run `pytest check-md/tests/test_rule_math_collision.py --cov=check_md.rules --cov-report=term-missing` to confirm 90%+ coverage on new tracker and `MD-MATH-001` logic.

### Testing

- Run `pytest check-md/tests/test_rule_math_collision.py -v` (RED before implementation, GREEN after).
- Run `pytest check-md/tests/ -v` to confirm zero regressions across all existing test suites.

### Success Criteria

- [x] `_CodeFenceTracker` and CommonMark indentation/list-marker helpers are implemented in `check-md/src/check_md/rules.py` with Google-style docstrings and inline comments.
- [x] Both minimal reproductions and all 5 real-world cases from issue #96 produce zero `MD-MATH-001` violations and zero `fix_violation()` edits.
- [x] All CommonMark edge cases (tilde/longer fences, blank lines before fences, nested/multi-digit/tabbed lists, top-level 4-space indented code blocks containing ```` ``` ````, unclosed indented fences on list exit, and surrounding prose collisions) pass.
- [x] Phase 1 tests pass with 90%+ coverage on new/modified code and zero regressions in existing tests.

### Explicitly Deferred

- Adopting `_CodeFenceTracker` in `MD-DATE-001` and `ADR-002-R1` / `ADR-002-R3` / `ADR-002-R5` (Phase 2).
- `FileFixer` and CLI end-to-end integration tests, README review, and full repository quality gates (Phase 3).
- Blockquote-nested fenced code blocks (`> ```yaml`) (deferred as a separate container construct; documented in Notes).

**Rationale:** Isolating the CommonMark state tracker and `MD-MATH-001` fix in Phase 1 directly validates the core algorithm against every scenario in issue #96 before rolling the shared tracker out to other rules.

**Risk:** MEDIUM

Subtle interactions between lazy list continuations, blank lines, indented code blocks, and unclosed fences could cause false negatives if mishandled; exhaustive unit tests covering both positive and negative cases mitigate this risk.

**Complexity:** MEDIUM

Accurately modeling CommonMark list-container stacks and tab-expanded column widths without introducing a third-party parser requires clean state transitions.

---

## Phase 2: Shared Fence Tracking Across `MD-DATE-001` and Applicable ADR-002 Rules (`rules.py`)

### Goals

- Replace duplicated fence-tracking loops in `RuleDateFormatting` (`MD-DATE-001`), `Rule.check_file()` (used by `Rule1SemanticHeadings` / `ADR-002-R1`), `Rule3HeadingIncrement` (`ADR-002-R3`), and `Rule5LabelValueSequences` (`ADR-002-R5`) with the shared `_CodeFenceTracker`.
- Ensure code examples inside indented fenced code blocks within list items do not trigger false positives in `MD-DATE-001`, `ADR-002-R1`, `ADR-002-R3`, or `ADR-002-R5`.
- Preserve `LineContext.in_code_block` / `LineContext.code_block_fence` compatibility and leave `ADR-002-R2` (`Rule2BlockSeparation`) and `ADR-002-R4` (`Rule4NestedCodeBlocks`) untouched.

### Approach

- **TDD RED — Add Failing Cross-Rule Indented Fence Tests:**
  - `check-md/tests/test_rule_date_formatting.py`:
    - Nested list item with 4-space and 5-space indented fenced code blocks (backticks and tildes) containing `**Date:** August 27, 2026` — must produce 0 violations.
    - Non-ISO `**Date:** August 27, 2026` after the indented fenced code block closes — must still be flagged.
    - Top-level 4-space indented code block containing ```` ``` ```` followed by non-ISO `**Date:** August 27, 2026` — must still flag the non-ISO date after the indented code block.
  - `check-md/tests/test_rule1_semantic_headings.py`:
    - Indented fenced code block (4+ spaces inside a nested list item, backticks and tildes) containing standalone bold text (`**Not a Heading**`) — must produce 0 violations, while standalone bold text after the block closes is still flagged.
  - `check-md/tests/test_rule3_heading_increment.py`:
    - Indented fenced code block (4+ spaces inside a nested list item) containing skipped headings (e.g., `#### Skipped Heading` or Bash comments `# comment`) — must produce 0 violations, while skipped headings outside the block are still flagged.
  - `check-md/tests/test_rule5_label_value_sequences.py`:
    - Indented fenced code block (4+ spaces inside a nested list item) containing consecutive `**Author:** ...` / `**Date:** ...` lines without `<br>` — must produce 0 violations, while consecutive label-value lines outside the block are still flagged.
  - Run `pytest` on those four test modules to confirm new tests fail (RED).
- **TDD GREEN — Wire `_CodeFenceTracker` into `RuleDateFormatting`, `Rule.check_file()`, `Rule3HeadingIncrement`, and `Rule5LabelValueSequences`:**
  - `RuleDateFormatting.check_file()`: replace its local `FENCE_OPEN_PATTERN`/`FENCE_CLOSE_PATTERN`/`INDENTED_CODE_PATTERN` loop with `_CodeFenceTracker` (enabling both fenced and indented code skipping, preserving exact `LineContext` construction). Remove redundant class-level fence regexes on `RuleDateFormatting` once unused.
  - `Rule.check_file()`: use `_CodeFenceTracker` (fenced-block tracking) so `LineContext.in_code_block` and `LineContext.code_block_fence` reflect both top-level and list-indented backtick/tilde fences accurately (note: preserve pre-line/post-line semantics for `Rule1SemanticHeadings` and any custom subclasses checking `context.in_code_block` / `context.code_block_fence`).
  - `Rule3HeadingIncrement.check_file()`: replace `re.match(r"^(`{3,})", line)` with `_CodeFenceTracker` (fenced-block tracking), ensuring ignore-comment skipping (`build_ignore_set`) does not break fence state tracking (update tracker state on every line, skip violation emission on ignored lines).
  - `Rule5LabelValueSequences.check_file()`: replace `re.match(r"^(`{3,})", line)` with `_CodeFenceTracker` (fenced-block tracking).
  - Leave `Rule2BlockSeparation` and `Rule4NestedCodeBlocks` untouched per `goals.md` Out of Scope.
  - Run `pytest check-md/tests/` to confirm all new and existing rule tests pass (GREEN).
- **TDD REFACTOR — Post-GREEN Code Quality Review:**
  - Verify there are no dead/unused fence regex attributes or duplicated fence loops across `Rule`, `Rule3HeadingIncrement`, `Rule5LabelValueSequences`, `RuleDollarMathCollision`, and `RuleDateFormatting`.
  - Confirm `Rule3HeadingIncrement`'s `ignore_comments` tests (`test_ignore_comments.py`) and all ADR-002 tests pass with 0 regressions and 90%+ coverage.

### Dependencies

- Depends on Phase 1 completion (`_CodeFenceTracker` implemented and verified).

### Testing

- Run `pytest check-md/tests/test_rule_date_formatting.py check-md/tests/test_rule1_semantic_headings.py check-md/tests/test_rule3_heading_increment.py check-md/tests/test_rule5_label_value_sequences.py -v`.
- Run full `pytest check-md/tests/ --cov=check_md.rules --cov-report=term-missing` to confirm zero regressions (especially in `test_rule2_block_separation.py`, `test_rule4_nested_code_blocks.py`, and `test_ignore_comments.py`) and 90%+ coverage.

### Success Criteria

- [x] `RuleDateFormatting`, `Rule.check_file()`, `Rule3HeadingIncrement`, and `Rule5LabelValueSequences` use the shared `_CodeFenceTracker`.
- [x] Indented fenced code blocks (4+ spaces inside list items) produce zero false positives in `MD-DATE-001`, `ADR-002-R1`, `ADR-002-R3`, and `ADR-002-R5`.
- [x] All existing tests in `check-md/tests/` pass with zero regressions and 90%+ coverage on `rules.py`.

### Explicitly Deferred

- `FileFixer` and CLI end-to-end tests, documentation review, and full repository checks (Phase 3).

### Rationale

Centralizing fence tracking removes four separate ad-hoc fence implementations in `rules.py` and fulfills issue #96's expectation that fence tracking across `check-md` consistently honors indented fenced code blocks inside list items.

### Risk

LOW-MEDIUM — `Rule.check_file()` and `Rule3HeadingIncrement` interact with `LineContext` and `build_ignore_set()`. Preserving exact `LineContext` semantics and verifying against the full ADR-002 and ignore-comment test suites mitigates regression risk.

---

## Phase 3: Auto-Fix, CLI End-to-End Integration, Documentation, and Final Verification

### Goals

- Verify end-to-end behavior through `FileFixer` (`CONSERVATIVE`, `AGGRESSIVE`, `preview_fixes`) and the `check-md` CLI (`check`, `--fix`, `--fix --dry-run`, `--format text|json|github`).
- Audit documentation (`check-md/src/check_md/rules.py` docstrings/comments and `check-md/README.md`) for accuracy and clarity.
- Confirm 90%+ coverage across modified modules and pass all repository validation checks (`pytest`, `scripts/run-all-checks.sh`, `check-md`).

### Approach

- **TDD RED / Integration Tests (`check-md/tests/test_fixer.py`, `check-md/tests/test_cli.py`):**
  - `test_fixer.py`:
    - File containing issue #96 indented fenced code blocks (`yaml`, `bash`, `ts`) with `${...}` / `${{ ... }}` alongside a genuine prose currency collision (`$1/mo & $10/yr`) in both `FixStrategy.CONSERVATIVE` and `FixStrategy.AGGRESSIVE` modes + `preview_fixes()`: verify prose is escaped to `\$1/mo & \$10/yr`, indented code blocks remain byte-for-byte identical, and re-running check produces 0 violations.
    - File containing ONLY issue #96 indented fenced code blocks: verify `FileFixer.fix_file()` reports 0 fixes and does not modify the file.
  - `test_cli.py`:
    - End-to-end CLI invocation on a temp file matching issue #96's minimal reproduction (`check-md repro.md`, `check-md repro.md --fix --dry-run`, `check-md repro.md --fix`, and `--format json` / `--format github`): verify exit code `0`, `0 violations`, and unchanged file content.
    - End-to-end CLI invocation on a mixed document (indented list code block + genuine prose `$` violation): verify only the prose line is reported/fixed.
- **Documentation & Code Quality Audit:**
  - Verify all new/modified classes and helpers in `check-md/src/check_md/rules.py` have complete Google-style docstrings and clean inline comments.
  - Review `check-md/README.md` (`MD-MATH-001` ignored contexts description) and clarify that fenced code blocks include list-indented CommonMark fences if helpful.
- **Final Verification Gates:**
  - Run `pytest` with branch/statement coverage report on `check-md` and confirm >= 90% coverage on modified modules.
  - Run `scripts/run-all-checks.sh` and `check-md` across the repository (`kb/`, `README.md`, `check-md/README.md`) to confirm 0 failures and 0 violations.

### Dependencies

- Depends on Phase 1 and Phase 2 completion.

### Testing

- Run `pytest check-md/tests/test_fixer.py check-md/tests/test_cli.py -v`.
- Run full test suite with coverage: `pytest --cov=check_md --cov-report=term-missing` inside `check-md/`.
- Run `scripts/run-all-checks.sh` from repository root.

### Success Criteria

- [x] `FileFixer` and CLI end-to-end tests verify zero false positives and zero unintended edits on indented fenced code blocks while fixing genuine prose violations cleanly.
- [x] All requirements and success criteria from `goals.md` are verified against test evidence.
- [x] Code coverage meets or exceeds 90% on all modified modules.
- [x] `scripts/run-all-checks.sh` and `check-md` pass with zero failures and zero violations.
- [x] Docstrings, inline comments, and any `check-md/README.md` clarifications are complete and reviewed.

### Explicitly Deferred

- All items listed in `goals.md` Out of Scope (third-party AST parser adoption, `ADR-002-R2` / `ADR-002-R4` structural rule changes, `MD-MATH-001` prose heuristic changes) and blockquote-nested fenced code blocks (`> ```yaml`).

### Rationale

End-to-end verification across `FileFixer`, CLI subcommands, and the repository's full quality-check harness guarantees that the bug fix works identically for real users running `check-md` and `check-md --fix` across repos like `blunderstone/count-the-time`.

---

## Risk Mitigation

### Risk 1: Top-Level Indented Code Blocks Misclassified as Fenced Code Blocks

If leading whitespace constraints on fence openers were relaxed unconditionally, a top-level 4-space indented code block containing a literal ```` ``` ```` line would enter fenced-code mode and silently swallow the rest of the document if unclosed.

#### Mitigation

Enforce CommonMark's container-relative indentation rule: fence openers are accepted only when `container_col <= indent_col <= container_col + 3` (where `container_col` is `0` outside lists, or the deepest active list-item content column `<= indent_col` inside lists). Dedicated unit tests verify top-level 4-space indented code blocks containing literal ```` ``` ```` never open a fenced block.

### Risk 2: Unclosed Indented Fences Inside List Items Swallowing Downstream Prose

If an author leaves a fenced code block unclosed inside a list item, naive fence tracking would stay in `in_fenced_code = True` until EOF and suppress warnings across subsequent headings and paragraphs.

#### Mitigation

Track `fence_container_col` on open fenced code blocks. When `fence_container_col > 0` and a non-blank line appears with `indent_col < fence_container_col`, close the unclosed fence and pop exited list containers before re-processing that line as outside the code block.

### Risk 3: Regressions in Existing ADR-002 Rules or `build_ignore_set()`

Shared fence tracking touches `Rule.check_file()`, `Rule3HeadingIncrement`, `Rule5LabelValueSequences`, and `RuleDateFormatting`. Subtle changes in `LineContext.in_code_block` or ignore-comment interaction could break existing behavior.

#### Mitigation

Keep `Rule2BlockSeparation` and `Rule4NestedCodeBlocks` untouched, preserve `LineContext` pre-line/post-line semantics in `Rule.check_file()`, update fence state even on ignore-commented lines in `Rule3HeadingIncrement`, and run the full existing `check-md/tests/` suite after every phase.

## Decision Points

### After Phase 1

- Continue to Phase 2 if all issue #96 reproductions, CommonMark container edge cases, and existing `test_rule_math_collision.py` tests pass cleanly with 90%+ coverage.
- Reassess `_CodeFenceTracker` state transitions if any subtle list/indented-code edge case conflicts with existing `MD-MATH-001` prose-block tests.

### After Phase 2

- Continue to Phase 3 if `MD-DATE-001`, `ADR-002-R1`, `ADR-002-R3`, and `ADR-002-R5` pass all new indented-fence tests and all existing ADR-002 / ignore-comment tests with zero regressions.
- Reassess whether any rule requires custom fence options if `Rule.check_file()`'s `LineContext` contract exhibits any edge-case friction.

## Notes

- **Blockquote-Nested Fenced Code Blocks (`> ```yaml`):** Deliberately deferred from this bug fix to keep `_CodeFenceTracker` focused cleanly on CommonMark list-container indentation (issue #96) without risking unintended interactions with blockquote prose, headings, or metadata lines. If needed later, blockquote prefix stripping can be layered cleanly onto `_CodeFenceTracker` as a follow-up enhancement.
- **Conventional Commits Reminder:** Use `docs(workflow):` or `chore(workflow):` for commits under `kb/feature/`, and `fix(check-md):` for implementation commits under `check-md/`.
