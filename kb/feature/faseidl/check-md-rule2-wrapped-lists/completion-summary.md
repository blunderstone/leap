# Check-MD Rule 2 Hard-Wrapped List Items Completion Summary

**Branch:** `faseidl/check-md-rule2-wrapped-lists`<br>
**Base Branch:** `main`<br>
**Date:** 2026-12-02<br>
**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Tracking Issue:** Closes [#64](https://github.com/blunderstone/leap/issues/64)

---

## Overview

This branch fixes `Rule2BlockSeparation` (`ADR-002-R2`) in `check-md` so hard-wrapped unordered and ordered list items—including indented continuations, multi-line wraps, CommonMark lazy (column-0) continuations, nested/mixed lists, and loose lists with indented continuation paragraphs or nested blocks—are no longer falsely flagged as missing a blank line before a new list. Closes #64.

Previously, `Rule2BlockSeparation` inspected only the immediately preceding line (`prev`) to decide whether a list item continued an existing list. On hard-wrapped Markdown files, any continuation line lacks a leading bullet or ordinal marker, causing every subsequent sibling item to trigger a false-positive `ADR-002-R2` violation—and causing `check-md --fix` to silently insert blank lines between items, converting valid tight lists into loose lists per CommonMark. Tracking open-list state across lines inside `Rule2BlockSeparation.check_file()` eliminates both the false positives and the silent `--fix` list mutations while strictly preserving detection of genuine paragraph-to-list and block-to-list separation violations.

## What Changed

### High-Level Summary

- Overrode `Rule2BlockSeparation.check_file()` in `check-md/src/check_md/rules.py` with single-pass $O(n)$ CommonMark-aligned open-list state tracking (`in_list` and `saw_blank_in_list`).
- Extracted cohesive helpers `_is_list_item()`, `_is_interrupting_block()`, and `_update_list_state()` on `Rule2BlockSeparation` and kept `check_line()` backward-compatible via an optional `in_list: bool = False` parameter.
- Added 27 unit tests in `check-md/tests/test_rule2_block_separation.py` covering wrapped unordered/ordered items, lazy continuations, nested/mixed lists, loose lists, interrupting block constructs, and regression guards.
- Added 12 `FileFixer` integration tests in `check-md/tests/test_fixer.py` and 8 end-to-end CLI tests in `check-md/tests/test_cli.py` verifying `--fix` and `--fix --dry-run` leave valid hard-wrapped tight lists byte-identical while fixing genuine list-opening violations cleanly.

### Detailed Changes

#### Rule 2 Block Separation (`check-md/src/check_md/rules.py`)

- Added `HEADING_PATTERN = re.compile(r"^\s{0,3}#{1,6}(?:\s|$)")` to detect ATX headings that interrupt an open list.
- Overrode `check_file()` to track open-list state (`in_list`, `saw_blank_in_list`) alongside fenced code block state (`in_code_block`, `code_block_fence`), mirroring `Rule.check_file()`'s exact code-fence toggle ordering without widening `LineContext`.
- Implemented `_is_list_item()` to centralize unordered/ordered list marker checks across `check_line()` and `_update_list_state()`.
- Implemented `_is_interrupting_block()` to close an open list on ATX headings, horizontal rules, column-0 code fences, and unindented block quotes or tables while allowing indented nested blocks inside loose list items to keep the list open.
- Implemented `_update_list_state()` so blank lines inside a list set `saw_blank_in_list = True`; after a blank line only indented content keeps the list open while column-0 prose closes it, whereas without a blank line both indented wraps and unindented CommonMark lazy continuation lines keep the list open.
- Updated `check_line(self, context: LineContext, in_list: bool = False)` to suppress unordered and ordered list violations when `in_list` is `True` while preserving standalone `check_line()` compatibility.

#### Unit, Fixer, and CLI Tests

- `check-md/tests/test_rule2_block_separation.py`: Added `test_allows_hard_wrapped_and_continued_list_items` (15 parameterized scenarios), `test_detects_genuine_list_separation_violations_regression_guards` (11 parameterized regression guards), and `test_check_line_preserves_standalone_behavior`.
- `check-md/tests/test_fixer.py`: Added `test_fix_leaves_valid_hard_wrapped_lists_untouched` (8 parameterized cases across `conservative` and `aggressive` strategies) and `test_fix_inserts_blank_line_only_before_first_item_of_wrapped_list` (4 parameterized cases).
- `check-md/tests/test_cli.py`: Added `TestCliHardWrappedLists` with 8 end-to-end CLI tests covering `t-wrapped.md` vs. `t-unwrapped.md`, `--fix --dry-run`, `--fix` byte-identical preservation, and paragraph-to-wrapped-list opening-line fixes.

### New Files

- `kb/feature/faseidl/check-md-rule2-wrapped-lists/goals.md` - Feature goals, requirements, and success criteria for issue #64
- `kb/feature/faseidl/check-md-rule2-wrapped-lists/plan.md` - Two-phase TDD implementation plan
- `kb/feature/faseidl/check-md-rule2-wrapped-lists/completion-summary.md` - This completion summary

### Modified Files

- `check-md/src/check_md/rules.py` - Added CommonMark-aligned open-list state tracking and helpers to `Rule2BlockSeparation` (+135/-10 lines net across GREEN and REFACTOR)
- `check-md/tests/test_rule2_block_separation.py` - Added 27 unit tests for hard-wrapped/lazy/nested/loose lists and regression guards (+392/-1 lines)
- `check-md/tests/test_fixer.py` - Added 12 `FileFixer` integration tests for hard-wrapped list `--fix` and preview safety (+124 lines)
- `check-md/tests/test_cli.py` - Added 8 CLI end-to-end tests in `TestCliHardWrappedLists` (+170 lines)

### Deleted Files

None.

## Key Implementation Details

### Encapsulating List State Inside `Rule2BlockSeparation.check_file()`

Unlike block quote continuation lines (which self-identify via a leading `>`), list continuation lines look like ordinary prose and cannot be recognized from `prev_line` alone. Rather than widening `LineContext` with list-specific fields that unrelated rules do not need, `Rule2BlockSeparation` overrides `check_file()` following the established pattern of `Rule3HeadingIncrement`, `Rule4NestedCodeBlocks`, and `Rule5LabelValueSequences`. `check_line()` accepts an optional `in_list: bool = False` argument so direct callers remain fully backward-compatible with the `Rule` ABC.

### Separating Tight/Lazy Continuations from Loose-List Closures

Tracking `saw_blank_in_list` alongside `in_list` resolves the CommonMark tension between column-0 lazy continuations and column-0 post-list paragraphs:

- Without an intervening blank line (`saw_blank_in_list == False`), non-interrupting column-0 text is treated as a lazy continuation of the open list item.
- After a blank line (`saw_blank_in_list == True`), only indented lines (`line.startswith((" ", "\t"))`) continue a loose list item, whereas unindented text closes the list so any subsequent list missing a blank line is accurately flagged.

### Architecture Changes

No public API or rule interface changes. `ADR-002-R2` rule ID, `Severity.ERROR`, violation message strings, `fix_violation()`, `LineContext`, `MarkdownChecker`, `FileFixer`, and CLI interfaces remain unchanged and backward-compatible.

## Testing

### Test Coverage

- **Modified Module (`check-md/src/check_md/rules.py`):** 96% statement coverage (410/429 statements), 94% combined statement+branch coverage; 100% statement and branch coverage across `_is_list_item()`, `_is_interrupting_block()`, `_update_list_state()`, and `check_line()` (target: 90%+).
- **Fixer Module (`check-md/src/check_md/fixer.py`):** 98% statement coverage, 93% combined statement+branch coverage.
- **Core Library Modules (`checker.py`, `config.py`, `formatting.py`, `models.py`, `scorer.py`):** 100% statement coverage.
- **Cumulative `check-md` Package Total:** 85% statement coverage / 82% combined statement+branch coverage (unchanged baseline due to pre-existing uncovered interactive and git-staged CLI paths in `cli.py` at 54% statement / 53% branch).

### Test Strategy

- **Strict TDD (Phase 1):** Wrote 27 unit tests first (17 failing on assertions reproducing issue #64, committed in `a9d0960`), implemented minimal stateful list tracking to turn all 49 Rule 2 tests and 300 suite tests green (`c4c44f3`), then audited and refactored `_is_interrupting_block()` (`67dc822`).
- **End-to-End Integration & CLI Verification (Phase 2):** Verified `FileFixer.preview_fixes()`, `FileFixer.fix_file()`, `check-md`, `check-md --fix --dry-run`, and `check-md --fix` across unordered, ordered, and lazy-continuation wrapped lists under both `conservative` and `aggressive` strategies (`e18defc`).
- **Workspace-Wide Regression Suite:** Verified all 6 repository checks via `scripts/run-all-checks.sh` (`check-md`, `pytest`, `install-skills`, `setup-leap flags`, `QMD config`, `assert-lib`).

### Test Results

- Total `check-md` tests: 320
- Passing: 320 (0 failed)
- New tests added: 47 (27 unit tests in `test_rule2_block_separation.py`, 12 integration tests in `test_fixer.py`, 8 CLI tests in `test_cli.py`)
- Full workspace suite (`scripts/run-all-checks.sh`): All 6 checks passed (`check-md`: 109+ files with 0 violations; `pytest`: 320 passed; `install-skills`: 14 passed; `setup-leap flags`: passed; `QMD config`: 55 passed; `assert-lib`: 29 passed)

## Documentation

### Structured API Documentation

- `check-md/src/check_md/rules.py` - Updated class docstring on `Rule2BlockSeparation` and added full docstrings for `check_file()`, `_is_list_item()`, `_is_interrupting_block()`, `_update_list_state()`, and the `in_list` parameter on `check_line()`.

### Implementation Documentation

- `kb/feature/faseidl/check-md-rule2-wrapped-lists/goals.md` - Feature goals and requirements
- `kb/feature/faseidl/check-md-rule2-wrapped-lists/plan.md` - Implementation plan and risk mitigation
- `kb/feature/faseidl/check-md-rule2-wrapped-lists/completion-summary.md` - Completion summary

### Source Comments

- All new and modified methods in `Rule2BlockSeparation` include docstrings explaining why `prev`-only inspection is insufficient and documenting CommonMark list-state transition invariants.
- Concise inline comments explain fenced code block state ordering, blank-line loose-list continuation semantics, and lazy continuation handling.

### Usage Documentation

- No CLI flags, configuration keys, or user-facing workflows changed; existing usage guides remain accurate.

## Permanent Documentation Assessment

### Assessment Summary

Evaluated feature artifacts against permanent knowledge base categories (`kb/adr/`, `kb/meta/lessons-*.md`, `kb/meta/best-practices-*.md`, `kb/meta/tech-debt-*.md`, `kb/impl-*.md`):

- **Architectural decisions:** None requiring a new ADR — overriding `check_file()` in stateful rules follows the existing architecture already established by Rules 3, 4, and 5.
- **Lessons / best practices / implementation docs:** The CommonMark open-list state transitions are concise, self-contained, and documented directly in `Rule2BlockSeparation`'s docstrings and comments where future maintainers read the code.
- **Technical debt:** Independent `.check-md.yml` configuration defect is already tracked in issue [#65](https://github.com/blunderstone/leap/issues/65); no new technical debt was introduced.

### Documentation Preserved

None - no insights require permanent preservation beyond the updated docstrings and inline comments in `check-md/src/check_md/rules.py`.

## Breaking Changes

None.

## Migration Guide

No action required. This fix is fully backward-compatible for both CLI users and Python callers of `Rule2BlockSeparation`.

## Known Limitations

- **Line-based heuristic vs. full CommonMark AST:** As designed (and per `goals.md` Out of Scope), `check-md` remains a lightweight, dependency-free line-based linter rather than a full CommonMark AST parser. Exotic nested indentation constructs (such as deeply indented multi-block list items mixed with column-0 thematic breaks) follow the documented line-based rules in `_update_list_state()`.
- **Pre-existing `cli.py` coverage:** Cumulative `check-md` package coverage sits at 85% statement (82% branch) due to pre-existing uncovered interactive/git-staged paths in `cli.py` (54%), which were untouched by this feature.

## Future Work

- Resolve `.check-md.yml` `rules:` and `scoring:` configuration application defect tracked separately in [#65](https://github.com/blunderstone/leap/issues/65).

## Performance Impact

- **Baseline performance:** Single-pass $O(n)$ line traversal over each file.
- **After changes:** Single-pass $O(n)$ line traversal with constant $O(1)$ boolean state (`in_list`, `saw_blank_in_list`), pre-compiled class-level regex patterns, and early short-circuiting when `not in_list`.
- **Impact:** Neutral (full 320-test suite executes in ~1.3s; repo-wide `check-md` lint completes in <1s).

## Related Issues

- Closes [#64](https://github.com/blunderstone/leap/issues/64): `check-md` Rule 2 false positives on hard-wrapped list items and silent `--fix` tight-to-loose list mutation.
- Related to [#12](https://github.com/blunderstone/leap/issues/12): Prior Rule 2 fix for multi-line block quotes (`BLOCKQUOTE_CONTINUATION_PATTERN`).
- Related to [#65](https://github.com/blunderstone/leap/issues/65): Out-of-scope `.check-md.yml` `rules:` / `scoring:` configuration application issue.

## Verification Steps

1. Checkout the branch: `git checkout faseidl/check-md-rule2-wrapped-lists`
2. Run Rule 2 unit tests: `check-md/.venv/bin/pytest check-md/tests/test_rule2_block_separation.py -v`
3. Run full `check-md` suite with branch coverage: `check-md/.venv/bin/pytest check-md/tests/ --cov=check_md --cov-branch --cov-report=term-missing`
4. Validate Markdown across the repository: `check-md/.venv/bin/check-md`
5. Run all repository checks: `PATH="$PWD/check-md/.venv/bin:$PATH" bash scripts/run-all-checks.sh`
6. Verify manually on hard-wrapped tight lists: run `check-md <file> --fix --dry-run` and confirm exit code `0` with `0 files would be modified (dry run)`.
