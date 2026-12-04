# Check-MD Indented Fenced Code Block Tracking Completion Summary

**Branch:** `faseidl/check-md-indented-code-fences`<br>
**Base Branch:** `main`<br>
**Date:** 2026-12-04<br>
**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Tracking Issue:** Closes [#96](https://github.com/blunderstone/leap/issues/96)

---

## Overview

This branch fixes [issue #96](https://github.com/blunderstone/leap/issues/96) (`Closes #96`), where `check-md 1.6.0-rc.0` produced false-positive `MD-MATH-001` warnings (`Unbalanced unescaped '$' delimiter may open inline math mode`) and proposed unsafe `--fix` mutations inside valid CommonMark fenced code blocks indented 4 or more spaces within single or nested list items.

To resolve the root cause cleanly without adding third-party dependencies, we introduced a reusable CommonMark list-container and code-block state tracker (`_CodeFenceTracker`) in `check-md/src/check_md/rules.py` and integrated it across `MD-MATH-001` (`RuleDollarMathCollision`), `MD-DATE-001` (`RuleDateFormatting`), and content-scanning ADR-002 rules (`Rule.check_file()` / `ADR-002-R1`, `Rule3HeadingIncrement` / `ADR-002-R3`, and `Rule5LabelValueSequences` / `ADR-002-R5`). All 698 tests pass with 98% overall statement coverage (97% combined statement + branch coverage, and 95%+ across every module in `check-md/src/check_md/`).

## What Changed

### High-Level Summary

- Added a CommonMark-compliant, stdlib-only list-container and code-block tracker (`_CodeFenceTracker`, `_LineKind`, and pure indentation/marker/fence helpers) in `check-md/src/check_md/rules.py`.
- Integrated `_CodeFenceTracker` into `RuleDollarMathCollision._iter_prose_blocks()`, eliminating all `MD-MATH-001` false positives and unsafe `--fix` mutations on 4+ space list-indented fenced code blocks while preserving top-level 4-space indented code blocks and list continuation prose.
- Adopted `_CodeFenceTracker` across `RuleDateFormatting`, `Rule.check_file()`, `Rule3HeadingIncrement`, and `Rule5LabelValueSequences`, removing four duplicated ad-hoc fence-tracking loops (`-74` net lines in Phase 2) while leaving `Rule2BlockSeparation` and `Rule4NestedCodeBlocks` untouched.
- Added 38 new tests covering all issue #96 minimal reproductions and real-world `count-the-time` cases, CommonMark edge cases, cross-rule indented-fence behavior, `FileFixer` and CLI end-to-end workflows, and CLI / `__main__` lifecycle coverage (raising every module to 95%+).
- Clarified list-indented and nested fenced code block support in `check-md/README.md`.

### Detailed Changes

#### CommonMark Container & Fence Tracker (`check-md/src/check_md/rules.py`)

- Implemented `_advance_columns()` and `_leading_indent_columns()` for CommonMark Section 2.2 4-column tab-stop expansion.
- Implemented `_parse_list_marker_content_col()` for CommonMark Section 5.2 bullet (`-`, `*`, `+`) and ordered (`\d{1,9}[.)]`) list-item content columns while excluding Section 4.1 thematic breaks (`---`, `* * *`, `___`).
- Implemented `_match_fence_open()` and `_match_fence_close()` enforcing CommonMark Section 4.5 backtick/tilde fence syntax (rejecting backticks in backtick info strings and requiring matching closing character, length `>=` opening fence, and no info string).
- Implemented slotted `_CodeFenceTracker` (`__slots__`) with `_step_in_fenced_code()`, `fence_marker`, `mark_blank()`, and `mark_non_blank()`, tracking active list-item content columns (`list_indents`), container-relative fence indentation (`container_col <= indent_col <= container_col + 3`), list-nested indented code blocks (`rel_indent >= 4`), and clean closure of unclosed indented fences when subsequent non-blank content exits the enclosing list container (`indent_col < fence_container_col`).

#### Rule Integrations (`check-md/src/check_md/rules.py`)

- `RuleDollarMathCollision._iter_prose_blocks()`: Delegated fenced code, indented code, and list-container tracking to `_CodeFenceTracker` using module-level frozensets (`_FENCE_CONSUMED_KINDS`, `_PROSE_BREAK_KINDS`); `fix_violation()` automatically inherited the fix with zero duplicated parsing logic.
- `Rule.check_file()`: Replaced column-0 backtick matching with `_CodeFenceTracker` while preserving `LineContext.in_code_block` / `LineContext.code_block_fence` pre-line semantics and cleanly closing unclosed list-indented fences on container exit.
- `Rule3HeadingIncrement.check_file()`: Adopted `_CodeFenceTracker` and moved `tracker.step(line)` ahead of `build_ignore_set()` filtering so ignore comments on fence lines keep code-block state balanced.
- `Rule5LabelValueSequences.check_file()`: Adopted `_CodeFenceTracker` in place of column-0 backtick matching.
- `RuleDateFormatting`: Adopted `_CodeFenceTracker` (`_CODE_SKIP_KINDS`) and removed redundant `FENCE_OPEN_PATTERN`, `FENCE_CLOSE_PATTERN`, and `INDENTED_CODE_PATTERN` class attributes (also fixing top-level `\t` indented code blocks with backticks and unclosed list-indented fence exits).

#### Tests and Documentation

- Added `TestIndentedFencedCodeBlocks` (17 test cases) in `check-md/tests/test_rule_math_collision.py`.
- Added 8 cross-rule tests across `test_rule_date_formatting.py`, `test_rule1_semantic_headings.py`, `test_rule3_heading_increment.py`, and `test_rule5_label_value_sequences.py`.
- Reordered `TestMarkdownCheckerConfig.ALL_FIVE_VIOLATIONS_MD` in `check-md/tests/test_checker.py` so the intentional malformed Rule 4 nested 3-backtick block appears last (per CommonMark Section 4.5, a closing fence cannot carry an info string, so a malformed nested 3-backtick block leaves the trailing fence open until EOF).
- Added 5 `FileFixer` and CLI end-to-end integration tests for issue #96 in `test_fixer.py` and `test_cli.py`.
- Added 8 CLI and `__main__` lifecycle tests (`TestCliLifecycleAndEdgeCases` in `test_cli.py`, `test_main_module_in_process_invokes_app` in `test_main.py`) raising `cli.py` from 83% to 99% and `__main__.py` from 0% to 100%.
- Updated `check-md/README.md` under `MD-MATH-001` and `MD-DATE-001` to note CommonMark list-indented and nested fenced code blocks.

### New Files

- `kb/feature/faseidl/check-md-indented-code-fences/goals.md` - Feature goals, requirements, and success criteria for issue #96
- `kb/feature/faseidl/check-md-indented-code-fences/plan.md` - Three-phase TDD implementation plan
- `kb/feature/faseidl/check-md-indented-code-fences/completion-summary.md` - This completion summary

### Modified Files

- `check-md/src/check_md/rules.py` - Added CommonMark helpers and `_CodeFenceTracker`; wired into `MD-MATH-001`, `MD-DATE-001`, `Rule.check_file()`, `Rule3HeadingIncrement`, and `Rule5LabelValueSequences`
- `check-md/README.md` - Clarified CommonMark list-indented and nested fenced code block support in `MD-MATH-001` and `MD-DATE-001` sections
- `check-md/tests/test_rule_math_collision.py` - Added 17 unit/regression tests for issue #96 and CommonMark list-container fence edge cases
- `check-md/tests/test_rule_date_formatting.py` - Added 3 tests for indented list fences, top-level tab/space indented code with backticks, and unclosed list fence exit
- `check-md/tests/test_rule1_semantic_headings.py` - Added 2 tests for indented list fences and unclosed list fence exit
- `check-md/tests/test_rule3_heading_increment.py` - Added 2 tests for tilde/indented fences and ignore comments on fence opener lines
- `check-md/tests/test_rule5_label_value_sequences.py` - Added 1 test for indented backtick/tilde fences in nested lists
- `check-md/tests/test_checker.py` - Reordered `ALL_FIVE_VIOLATIONS_MD` fixture so malformed Rule 4 nested fence appears last per CommonMark Section 4.5
- `check-md/tests/test_fixer.py` - Added 3 `FileFixer` integration tests (`CONSERVATIVE`, `AGGRESSIVE`, `preview_fixes`) verifying indented fences remain untouched
- `check-md/tests/test_cli.py` - Added 2 issue #96 CLI end-to-end tests plus 7 CLI lifecycle/edge-case tests (`--staged`, `--rollback`, `--clean-backups`, `--sort`, malformed config fallback)
- `check-md/tests/test_main.py` - Added in-process `runpy` test covering `check_md.__main__`

### Deleted Files

- None

## Key Implementation Details

### Container-Relative Fence Indentation (CommonMark Sections 4.4, 4.5, 5.2)

Rather than relaxing fence indentation regexes unconditionally (which would misclassify top-level 4-space indented code blocks containing literal triple backticks as fenced code blocks), `_CodeFenceTracker` maintains an active `list_indents` stack recording each enclosing list item's CommonMark content column. Opening and closing fences are accepted only when `container_col <= indent_col <= container_col + 3` (where `container_col` is `0` outside lists or the deepest active list-item content column `<= indent_col`). Lines at `rel_indent >= 4` after a blank line (or continuing indented code) are classified as indented code blocks rather than opening fences.

### Unclosed Indented Fence Termination on List Exit

Each open fenced code block records `fence_container_col`. When `fence_container_col > 0` and a subsequent non-blank line appears with `indent_col < fence_container_col`, `_step_in_fenced_code()` closes the unclosed fence and returns `None` so `step()` pops exited list containers and re-classifies that outdented line normally. This prevents a single unclosed indented fence inside a list item from suppressing diagnostics across the remainder of a document.

### Architecture Changes

Centralized CommonMark list-container and fence tracking in `_CodeFenceTracker` inside `check-md/src/check_md/rules.py` as a single source of truth shared across five rules (`MD-MATH-001`, `MD-DATE-001`, `ADR-002-R1`, `ADR-002-R3`, and `ADR-002-R5`), with no new external dependencies and full backward compatibility across all public Python APIs and CLI flags. `Rule2BlockSeparation` (`ADR-002-R2`) and `Rule4NestedCodeBlocks` (`ADR-002-R4`) intentionally retain their specialized structural fence logic unchanged.

## Testing

### Test Coverage

- **Statement Coverage (overall):** 98% (target: 90%+)
- **Combined Statement + Branch Coverage (overall):** 97% (target: 90%+)
- **Modified module `check-md/src/check_md/rules.py`:** 96% statement / 95% combined statement + branch coverage (100% statement and branch coverage across all new/modified lines in Phases 1–2)
- **Per-module breakdown (all modules >= 95%):**
  - `__init__.py`, `__main__.py`, `checker.py`, `formatting.py`, `models.py`, `scorer.py`: 100% statement / 100% branch
  - `cli.py`: 99% statement / 98% branch (up from 83% / 79%)
  - `config.py`: 99% statement / 98% branch
  - `fixer.py`: 99% statement / 97% branch
  - `rules.py`: 96% statement / 95% branch

### Test Strategy

- **Unit & Regression Tests:** Covered both minimal reproductions and all 5 real-world `count-the-time` cases (7-space `ts`, 4-space `javascript`, 4-space `yaml`, 4-space `html`, 5-space `bash`), tilde and longer fences, blank lines before fences, multi-digit ordered lists, 4-column tab stops, empty/5+-space markers, thematic breaks, deep paragraph wraps, top-level 4-space/tab indented code blocks with literal backticks, unclosed indented fences exiting lists, backticks in info strings, and CRLF line endings.
- **Cross-Rule Tests:** Verified indented list fences and edge cases in `MD-DATE-001`, `ADR-002-R1`, `ADR-002-R3` (including ignore comments on fence lines), and `ADR-002-R5`.
- **Integration Tests:** Verified `FileFixer` (`CONSERVATIVE`, `AGGRESSIVE`, `preview_fixes`), CLI (`text`, `json`, `github`, `--fix`, `--fix --dry-run`, `--staged`, `--rollback`, `--clean-backups`, `--sort`, malformed config fallback), and `python -m check_md` entry point.
- **Repository Quality Gates:** Verified full `scripts/run-all-checks.sh` suite (`check-md`, `pytest`, `install-skills`, `pre-commit-qmd`, `assert-lib`).

### Test Results

- Total `pytest` tests: 698
- Passing: 698 (0 failures, 0 warnings)
- New tests added: 38 (up from 660 on `main`)
- Repository checks (`scripts/run-all-checks.sh`): All checks passed (`0` errors across 128 Markdown files, `0` test failures)

## Documentation

### Structured API Documentation

- `check-md/src/check_md/rules.py` - Complete Google-style docstrings on `_LineKind`, `_advance_columns()`, `_leading_indent_columns()`, `_parse_list_marker_content_col()`, `_match_fence_open()`, `_match_fence_close()`, `_CodeFenceTracker` (including `fence_marker`, `mark_blank()`, `mark_non_blank()`, `_close_fence()`, `_step_in_fenced_code()`, and `step()`), and updated docstrings on `RuleDollarMathCollision._iter_prose_blocks()` and `RuleDateFormatting.check_file()`.

### Implementation Documentation

- `kb/feature/faseidl/check-md-indented-code-fences/goals.md` - Complete requirements and success criteria
- `kb/feature/faseidl/check-md-indented-code-fences/plan.md` - Three-phase TDD plan and risk mitigations

### Source Comments

- All new/modified helpers and classes have structured Google-style docstrings.
- Non-obvious CommonMark Section 2.2, 4.1, 4.4, 4.5, and 5.2 invariants (tab stops, backtick info strings, list container exit, ignore-comment ordering) are documented with concise *why*-focused inline comments.

### Usage Documentation

- `check-md/README.md` - Clarified CommonMark list-indented and nested fenced code block support for `MD-MATH-001` and `MD-DATE-001`.

## Permanent Documentation Assessment

### Documentation Preserved

- Updated `check-md/README.md` with clarified code-block scope for `MD-MATH-001` and `MD-DATE-001`.
- No separate `kb/adr/` or `kb/meta/` document required: the fix aligns `check-md`'s internal line scanner with existing CommonMark Sections 4.4, 4.5, and 5.2 without changing public APIs, CLI flags, rule semantics, or architectural standards.

## Breaking Changes

None. All public Python APIs (`Rule`, `RuleDollarMathCollision`, `RuleDateFormatting`, `MarkdownChecker`, `FileFixer`, `CheckMdConfig`), CLI flags, output formats, and exit codes are fully backward compatible.

## Migration Guide

No action required. Existing `.check-md.yml` configurations and workflows work without modification; repositories containing fenced code blocks indented 4 or more spaces inside nested lists will no longer see false-positive `MD-MATH-001` warnings or unintended `--fix` edits.

## Known Limitations

- **Blockquote-nested fenced code blocks (`> ```yaml`):** Deliberately out of scope for issue #96 so `_CodeFenceTracker` stays focused on CommonMark list-container indentation without altering blockquote prose, heading, or metadata handling.
- **`ADR-002-R2` and `ADR-002-R4` structural fence rules:** Intentionally left unchanged per `goals.md` Out of Scope.

## Future Work

- Layer optional blockquote container prefix stripping onto `_CodeFenceTracker` if fenced code blocks inside blockquotes (`> ```yaml`) become a reported false-positive source.

## Performance Impact

- **Baseline performance:** Single-pass $O(n)$ line scanning per file using pre-compiled regexes.
- **After changes:** Single-pass $O(n)$ line scanning per file using pre-compiled module-level regexes, a slotted `_CodeFenceTracker` (`__slots__`), and module-level `frozenset` line-kind lookups; full 698-test suite runs in ~2.2s.
- **Impact:** Neutral (negligible memory overhead bounded by Markdown list nesting depth).

## Related Issues

- Closes [#96](https://github.com/blunderstone/leap/issues/96): Fix `check-md` false positives and unsafe `--fix` edits inside CommonMark fenced code blocks indented 4+ spaces within nested list items.

## Verification Steps

1. Checkout the branch: `git checkout faseidl/check-md-indented-code-fences`
2. Run the full `check-md` test suite with statement and branch coverage:
   `check-md/.venv/bin/pytest check-md/tests/ -q --cov=check_md --cov-branch --cov-report=term-missing`
3. Run the full repository check suite: `./scripts/run-all-checks.sh`
4. Verify Markdown linting across the feature directory and READMEs:
   `check-md/.venv/bin/check-md kb/feature/faseidl/check-md-indented-code-fences/ README.md check-md/README.md`
5. Confirm all 698 tests pass with 98% statement / 97% branch+statement coverage (95%+ per module) and `0` errors across repository checks.
