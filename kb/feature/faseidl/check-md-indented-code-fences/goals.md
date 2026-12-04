# Check-MD Indented Fenced Code Block Tracking Goals

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-04<br>
**Tracking Issue:** [#96](https://github.com/blunderstone/leap/issues/96)

---

## Quick Summary

Fix `check-md`'s fenced code block tracking so CommonMark fenced code blocks indented 4 or more spaces inside single or nested list items are properly recognized and ignored by `MD-MATH-001` (and shared rule fence tracking), eliminating false positives and unsafe `--fix` mutations on code snippets.

## Executive Summary

In `check-md 1.6.0-rc.0`, `MD-MATH-001` (`RuleDollarMathCollision`) produces false-positive warnings (`Unbalanced unescaped '$' delimiter may open inline math mode`) for template literals and GitHub Actions expressions (such as `${...}` and `${{ ... }}`) inside valid CommonMark fenced code blocks indented 4 or more spaces under nested list items. Running `check-md --fix` on affected documents proposes escaping `$` as `\$` inside those code blocks, which would silently corrupt valid TypeScript, JavaScript, HTML, YAML, and Bash code snippets.

The root cause is that `FENCE_OPEN_PATTERN` and `FENCE_CLOSE_PATTERN` in `RuleDollarMathCollision` (and similarly in `RuleDateFormatting`, as well as column-0-only fence matching in `Rule.check_file`, `Rule3HeadingIncrement`, and `Rule5LabelValueSequences`) restrict leading fence indentation to 0–3 spaces (or 0 spaces) without accounting for enclosing CommonMark list-item container indentation. Under CommonMark, a fenced code block inside a list item is indented to the active list item's content column plus 0–3 spaces (commonly 4, 5, 6, or 7+ spaces in nested lists). Introducing CommonMark-aware list-container fence tracking resolves issue #96 while preserving top-level 4-space indented code block semantics and avoiding regressions across all existing `check-md` rules.

## Risk and Complexity Assessment

**Overall Risk:** MEDIUM

Code-block fence tracking sits at the core of `check-md`'s line classification in `rules.py`. An overly permissive fix (such as allowing arbitrary leading whitespace on fences outside list containers) would misclassify top-level 4-space indented code blocks containing literal triple backticks as fenced code blocks, potentially swallowing downstream prose and introducing false negatives or broken fixes. Conversely, modifying shared fence tracking across rules must not regress existing `ADR-002-R1` through `ADR-002-R5` or `MD-DATE-001` behavior (especially `ADR-002-R2` block-separation semantics and `ADR-002-R4` nested fence checking).

**Overall Complexity:** MEDIUM

CommonMark list-container indentation tracking requires maintaining an active list-item container stack (recording content columns for arbitrarily nested bullet and ordered list items such as `- `, `  - `, `1. `, `10. `, and tab-expanded indentation), matching opening and closing fences relative to active list-item content columns (0–3 spaces past a container's content column), preserving active list state across nested fenced blocks, handling blank lines inside list items, closing unclosed indented fences when the enclosing list container exits, and preserving top-level 4-space indented code blocks outside lists.

## Objectives

1. Eliminate all `MD-MATH-001` false positives and unsafe `--fix` mutations inside valid CommonMark fenced code blocks indented 4 or more spaces within single or nested list items (including all 5 real-world patterns reported in issue #96).
2. Implement CommonMark-compliant list-container and fenced code block tracking in a clean, reusable helper within `check-md/src/check_md/rules.py` so detection and auto-fix share one source of truth.
3. Preserve accurate top-level indented code block detection (4+ spaces or leading tab outside lists) and prevent unclosed fences inside list items from swallowing subsequent document sections once the enclosing list container ends.
4. Align fence tracking across other rules that ignore fenced code blocks (`MD-DATE-001` and base `Rule.check_file` / `Rule3HeadingIncrement` / `Rule5LabelValueSequences` where safe and applicable) without altering `ADR-002-R2` or `ADR-002-R4` semantics.
5. Maintain 90%+ test coverage on modified modules and verify zero regressions across the full `check-md` test suite and repository documentation.

## Requirements

### Functional Requirements

- **REQ-1 (CommonMark List-Container Indentation Tracking):**
  - Track active CommonMark list-item containers (bullet markers `-`, `*`, `+` and ordered markers `1.`, `1)`, including multi-digit markers such as `10.`) along with each container's content column (accounting for leading indentation, marker width, and separating whitespace, with tabs expanded to 4-column tab stops per CommonMark).
  - Support arbitrarily nested lists (e.g., bullet inside bullet at 4+ spaces, bullet inside ordered list at 5 spaces, deeply nested lists at 6–7+ spaces).
  - Pop closed list containers when a non-blank line's indentation falls below a container's content column, while keeping containers open across blank lines when followed by sufficiently indented continuation content or nested items.
- **REQ-2 (Indented Fenced Code Block Recognition in `MD-MATH-001`):**
  - Recognize opening backtick (```` ``` ````, ````` ```` `````, etc.) and tilde (`~~~`, `~~~~`, etc.) fences both at top level (0–3 leading spaces) and inside active list containers (indented from an active container's content column up to `content_column + 3` spaces, both immediately after a list item line and after a blank line within the list item).
  - Respect CommonMark fence rules: backtick fence info strings must not contain backticks; closing fences must use the same fence character, have length greater than or equal to the opening fence, contain only optional trailing whitespace, and have valid indentation within the active container (or at top level).
  - Ignore all lines inside recognized indented fenced code blocks (including template literals `${...}`, GitHub Actions expressions `${{ ... }}`, shell variables, currency literals, and nested code fences of shorter length or alternate fence character) during both `MD-MATH-001` detection (`check_file`) and auto-fix (`fix_violation`).
  - Preserve active list state after an indented fenced code block closes so subsequent continuation lines, sibling list items, or additional fenced code blocks in the same list are tracked accurately.
  - Ensure an unclosed indented fenced code block inside a list item terminates cleanly when a subsequent non-blank line exits the enclosing list container (indentation strictly less than the fence's enclosing list-item content column), preventing the remainder of the document from being silently ignored.
- **REQ-3 (Preservation of Top-Level Indented Code Blocks and List Continuation Prose):**
  - Outside active list containers, lines indented 4 or more spaces (or starting with a tab) after a blank line continue to be treated as CommonMark indented code blocks rather than opening a fenced code block (even if the indented code line begins with ```` ``` ```` or `~~~`).
  - Inside an active list container, lines indented 4 or more spaces beyond the active container's content column after a blank line are treated as indented code blocks rather than prose or fences, while normal list continuation prose (indented to the list item's content column) continues to be checked by `MD-MATH-001` as prose.
- **REQ-4 (Shared Fence Tracking Across Applicable Rules):**
  - Extract a cohesive, well-tested fenced code block / list-container state tracker helper in `rules.py` and use it in `RuleDollarMathCollision` (`MD-MATH-001`) and `RuleDateFormatting` (`MD-DATE-001`) so date metadata examples inside indented list code fences are likewise ignored.
  - Audit and align indented-fence ignoring in `Rule.check_file` (used by `ADR-002-R1`), `Rule3HeadingIncrement` (`ADR-002-R3`), and `Rule5LabelValueSequences` (`ADR-002-R5`) so code examples inside indented list fences do not trigger false positives for headings or label-value rules, while preserving `ADR-002-R2` (block separation) and `ADR-002-R4` (nested code blocks) behavior verbatim.
- **REQ-5 (Safe Auto-Fix and CLI Behavior):**
  - Confirm `check-md --fix` and `check-md --fix --dry-run` report zero violations and make zero modifications to files containing `${...}` or `${{ ... }}` inside indented fenced code blocks within list items.
  - Confirm `MD-MATH-001` still detects and safely fixes genuine unescaped dollar sign collisions in prose before, between, and after indented fenced code blocks (including within the same list item).

### Non-Functional Requirements

- **Performance:** Maintain single-pass $O(n)$ line scanning per file with pre-compiled regular expressions and negligible memory overhead (list-container stack depth is bounded by Markdown nesting depth).
- **Backward Compatibility:** Preserve all existing public Python APIs (`Rule`, `RuleDollarMathCollision`, `RuleDateFormatting`, `MarkdownChecker`, `FileFixer`, `CheckMdConfig`), CLI flags, output formats (`text`, `json`, `github`), and exit code semantics.
- **Maintainability:** Centralize CommonMark container/fence tracking logic in a clean helper class or functions in `rules.py` rather than duplicating divergent fence regexes across rules.
- **Portability:** Handle both LF (`\n`) and CRLF (`\r\n`) line endings consistently across macOS, Linux, and Windows.

### Testing Requirements

- **Coverage Target:** Maintain 90%+ statement and branch coverage across all modified modules in `check-md/src/check_md/`.
- **Issue #96 Reproduction & Real-World Regression Tests (`check-md/tests/test_rule_math_collision.py`):**
  - Both minimal reproductions from issue #96 (4-space YAML fence in nested bullet list with `${{ ... }}`; 5-space Bash fence in ordered + bullet nested list with `${{ ... }}`).
  - All 5 real-world cases reported from `blunderstone/count-the-time` (7-space `ts` fence, 4-space `javascript` fence, 4-space `yaml` fence, 4-space `html` fence, and 5-space `bash` fence).
- **Edge Cases and CommonMark Fidelity Tests:**
  - Tilde (`~~~`, `~~~~`) and longer backtick (````` ```` `````) indented fences, including nested shorter fences inside longer indented fences.
  - Indented fenced code blocks preceded by a blank line inside a list item, and multiple sequential fenced code blocks in the same list item or sibling list items.
  - Multi-digit ordered lists (e.g., `10. ` establishing content column 4) and tab-indented list items.
  - Prose containing genuine `$` collisions immediately before, between, and after indented fenced code blocks inside lists (must still be flagged and fixed cleanly).
  - Top-level 4-space indented code block containing a literal ```` ``` ```` line (must NOT open a fenced code block that swallows subsequent prose).
  - Unclosed indented fenced code block inside a list item followed by an outdented heading/paragraph (fence closes with list exit; subsequent prose is still checked).
  - Backtick fence with backtick in info string inside a list item (CommonMark rejects it as a fence opener).
  - CRLF line endings.
- **Cross-Rule & Auto-Fix Integration Tests (`check-md/tests/test_rule_date_formatting.py`, `check-md/tests/test_fixer.py`, `check-md/tests/test_cli.py`, and existing ADR-002 rule test suites):**
  - Verify `MD-DATE-001` ignores non-ISO date headers inside indented fenced code blocks within list items.
  - Verify `ADR-002-R1`, `ADR-002-R3`, and `ADR-002-R5` ignore code lines inside indented fenced code blocks within list items without regressing any existing ADR-002 tests.
  - Verify `check-md --fix` and `--fix --dry-run` leave indented fenced code blocks untouched while still fixing prose violations in the same file.
- **Full Suite Verification:** Run `pytest` with coverage and `scripts/run-all-checks.sh` (including `check-md`) with zero failures.

### Documentation Requirements

- Add clear Google-style docstrings and concise inline comments explaining CommonMark list-container indentation and fence-matching rules on all new/updated helper functions and classes in `check-md/src/check_md/rules.py`.
- Update `check-md/README.md` only if any documented behavior or examples for `MD-MATH-001` / ignored code environments warrant clarification.
- Ensure all ephemeral feature documents (`goals.md`, `plan.md`, `completion-summary.md`) pass `check-md` with zero violations.

## Success Criteria

- [ ] Both minimal reproductions and all 5 real-world indented-fence scenarios from issue #96 produce zero `MD-MATH-001` violations and zero `--fix` / `--fix --dry-run` edits.
- [ ] Single-level and deeply nested bullet/ordered lists with 4+ space (and tab) indented backtick and tilde fenced code blocks are accurately ignored while genuine prose `$` collisions before, between, and after them are still detected and fixed.
- [ ] Top-level 4-space indented code blocks (including ones containing literal ```` ``` ```` lines) are not misclassified as fenced code blocks, and unclosed indented fences inside list items close cleanly when the enclosing list exits.
- [ ] Shared fence tracking prevents indented list code-fence false positives in `MD-DATE-001` and applicable ADR-002 rules (`ADR-002-R1`, `ADR-002-R3`, `ADR-002-R5`) with zero regressions across all existing `check-md` rule tests.
- [ ] Code coverage meets or exceeds 90% on modified modules, and `pytest` plus `scripts/run-all-checks.sh` pass with zero failures.
- [ ] All new/modified helper functions and classes have Google-style docstrings and inline comments for non-obvious CommonMark indentation logic.

## Constraints

- **No New External Dependencies:** Implement using Python standard library only (no third-party Markdown AST parser dependency).
- **Backward-Compatible Public APIs:** Keep all existing `Rule`, `MarkdownChecker`, `FileFixer`, `CheckMdConfig`, and CLI interfaces unchanged.
- **Conventional Commits:** Use `chore(workflow):` or `docs(workflow):` for ephemeral `kb/feature/` drafts and `fix(check-md):` for application code changes so `release-please` triggers a patch/prerelease bump appropriately.

## Assumptions

- CommonMark Section 4.5 (Fenced code blocks) and Section 5.2 (List items) serve as the authoritative specification for list-container content columns and valid fence indentation.
- `ADR-002-R2` (`Rule2BlockSeparation`) and `ADR-002-R4` (`Rule4NestedCodeBlocks`) have specialized structural semantics for column-0 vs. indented fences and nested backtick fence lengths; preserving their existing behavior avoids unintended rule-scope changes while fixing false positives across content-scanning rules.
- Fenced code blocks inside blockquotes (e.g., `> ```yaml`) are distinct container constructs; if handled naturally by container prefix stripping or deferred, the choice will be explicitly documented in `plan.md`.

## Out of Scope

- Adopting a full third-party CommonMark AST parser (e.g., `markdown-it-py` or `mistune`) for `check-md`.
- Changing `ADR-002-R2` blank-line enforcement rules for indented code fences inside list items or `ADR-002-R4` nested fence-length rules.
- Altering `MD-MATH-001` prose detection heuristics (Patterns A, B, C), `.check-md.yml` schema, or default rule severities.
