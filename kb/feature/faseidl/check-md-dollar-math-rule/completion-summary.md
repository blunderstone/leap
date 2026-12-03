# Check-MD Unescaped Dollar Sign Math Collision Rule Completion Summary

**Branch:** `faseidl/check-md-dollar-math-rule`<br>
**Base Branch:** `main`<br>
**Date:** 2026-12-03<br>
**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Tracking Issue:** Closes [#18](https://github.com/blunderstone/leap/issues/18)

---

## Overview

This feature adds a sixth built-in lint rule to `check-md` — `MD-MATH-001` (`no-unescaped-dollar-math-collision`) — together with CommonMark Section 6.1 compliant auto-fixing (`$` to `\$`) and `.check-md.yml` configuration support. In math-aware Markdown renderers and IDEs (such as IntelliJ IDEA, GitHub Markdown, GitLab, KaTeX, MathJax, MkDocs, and Docusaurus), unescaped dollar signs in prose, lists, or tables (for example, `Frictionless $1/mo & $10/yr pricing`) trigger LaTeX inline math errors like `"Misplaced &"` or swallow downstream content when unbalanced.

`RuleDollarMathCollision` performs context-aware block and inline masking so code blocks (fenced and indented), inline code spans (including CommonMark multi-backtick spans), raw HTML/`<script>`/`<style>`/comment regions, display math (`$$...$$`), already-escaped `\$`, and legitimate inline LaTeX math (such as `$E = mc^2$` and `$O(1)$`) are never flagged or modified. The rule defaults to `warning` severity so legacy documentation surfaces clear diagnostics without unexpectedly breaking CI exit codes unless escalated to `severity: error` in `.check-md.yml`.

## What Changed

### High-Level Summary

- Implemented `RuleDollarMathCollision` (`MD-MATH-001`) in `rules.py` with CommonMark-aware block/inline masking and detection for Pattern A (ampersand collisions inside `$...$`), Pattern B (`$\d+` currency patterns), Pattern C (unbalanced `$` delimiters across logical prose blocks), and strict-parser space-padded pairs (`katex` / `intellij`).
- Implemented idempotent, offset-preserving auto-fix (`fix_violation()`) sharing the exact same offense-detection engine as `check_file()`, and added optional `rules` injection to `FileFixer.__init__()` (symmetric with `MarkdownChecker.__init__()`).
- Extended `config.py`, `checker.py`, and `rules.py` to support per-rule default severities (`warning` for `MD-MATH-001`, `error` for `ADR-002-R1`..`R5`) and per-rule configuration options (`currency_detection`, `flavor_target`) via `.check-md.yml` under either `no-unescaped-dollar-math-collision` or `MD-MATH-001`.
- Registered `RuleDollarMathCollision()` in `get_all_rules()`, updated `check-md/README.md`, and added 75 unit and end-to-end CLI integration tests.

### Detailed Changes

#### Phase 1 — Context-Aware Prose Masking and Detection Engine

- `check-md/src/check_md/rules.py`:
  - Added frozen slotted `_ProseLine` dataclass, `_mask_range()` slice-assignment helper, and `RuleDollarMathCollision` (`rule_id="MD-MATH-001"`, default `severity=Severity.WARNING`, `currency_detection=True`, `flavor_target="github"`).
  - Implemented `_iter_prose_blocks()` tracking backtick/tilde fenced code blocks (respecting fence character and length), 4-space/tab indented code blocks (excluding indented list continuations), multi-line `$$` display math blocks, multi-line `<script>`/`<style>`/`<!-- ... -->` blocks, and logical prose boundaries (paragraphs, list items, headings, blockquotes, and table rows).
  - Implemented `_mask_inline_ignored()` and `_try_mask_html()` preserving exact character offsets across backslash escape parity (`\$` vs `\\$` vs `\\\$`), CommonMark exact-length backtick code spans, inline HTML/script/style/comments, and single-line `$$...$$` display math.
  - Implemented `_analyze_prose_block()` enforcing Pattern A, Pattern B, strict-flavor (`katex`/`intellij`) padding checks, and Pattern C.

#### Phase 2 — Auto-Fix Implementation and `FileFixer` Compatibility

- `check-md/src/check_md/rules.py`:
  - Extracted `_find_block_offenses()` so `check_file()` and `fix_violation()` share one exact source of truth for offending `$` columns and priority-ordered violation reasons.
  - Added `_find_unmatched_dollar()` using CommonMark/GFM inline-math flanking rules so Pattern C pairs valid tight inline math (e.g., `$O(1)$`) before selecting the stray prose `$` (e.g., `$variable`).
  - Implemented `RuleDollarMathCollision.fix_violation()` inserting `\` right-to-left at offending `$` columns while preserving code, HTML, display/inline math, already-escaped `\$`, and line endings (`\n`, `\r\n`, none) idempotently.
- `check-md/src/check_md/fixer.py`:
  - Added optional `rules: list[Rule] | None = None` parameter to `FileFixer.__init__()`, forwarded to `resolve_configured_rules(rules=rules, config=config)`.

#### Phase 3 — Configuration, Global Registration, and Documentation

- `check-md/src/check_md/config.py`:
  - Mapped `"MD-MATH-001": "no-unescaped-dollar-math-collision"` in `RULE_KEY_MAP` and added `RULE_DEFAULT_SEVERITIES`, `DEFAULT_MATH_FLAVOR`, and `VALID_FLAVOR_TARGETS`.
  - Extended `RuleConfig` with `severity: str | None = None` and `options: dict[str, Any]`, consolidated choice validation into `_normalize_choice()`, extracted `_parse_rule_config()`, updated `get_rule_severity(rule_id, default=None)`, and added `get_rule_options(rule_id)`.
- `check-md/src/check_md/checker.py`:
  - Updated `resolve_configured_rules()` to preserve each rule's default severity when not overridden and apply `configured_rule.configure(config.get_rule_options(rule.rule_id))` on shallow-copied rule instances.
- `check-md/src/check_md/rules.py`:
  - Imported `DEFAULT_MATH_FLAVOR` and `VALID_FLAVOR_TARGETS` from `config.py` (single source of truth), added base `Rule.configure()` hook + `RuleDollarMathCollision.configure()`, and registered `RuleDollarMathCollision()` in `get_all_rules()`.
- `check-md/README.md`:
  - Documented `MD-MATH-001` under Features, Rules (patterns, ignored environments, auto-fix, default severity), and `.check-md.yml` Configuration.

### New Files

- `check-md/tests/test_rule_math_collision.py` - 59 unit tests covering `MD-MATH-001` detection (Patterns A/B/C, ignored environments, legitimate math/escapes, dialect flavors) and `fix_violation()` auto-fixing.
- `kb/feature/faseidl/check-md-dollar-math-rule/goals.md` - Feature goals and acceptance criteria.
- `kb/feature/faseidl/check-md-dollar-math-rule/plan.md` - Three-phase TDD implementation plan.
- `kb/feature/faseidl/check-md-dollar-math-rule/completion-summary.md` - This completion summary.

### Modified Files

- `check-md/src/check_md/rules.py` - Added `_ProseLine`, `_mask_range()`, `Rule.configure()`, `RuleDollarMathCollision` (detection + auto-fix + config hook), and `get_all_rules()` registration.
- `check-md/src/check_md/config.py` - Added `MD-MATH-001` key mapping, per-rule default severity resolution, `_normalize_choice()`, `_parse_rule_config()`, and `get_rule_options()`.
- `check-md/src/check_md/checker.py` - Wired per-rule default severity and `configure(options)` into `resolve_configured_rules()`.
- `check-md/src/check_md/fixer.py` - Added optional `rules` parameter to `FileFixer.__init__()`.
- `check-md/README.md` - Added `MD-MATH-001` documentation and `.check-md.yml` configuration example.
- `check-md/tests/test_fixer.py` - Added `TestFileFixerMathCollision` covering conservative preview/fix and aggressive multi-pass convergence with ADR-002 rules.
- `check-md/tests/test_config.py` - Added 4 unit tests for `MD-MATH-001` default severity, alias/ID resolution, boolean shorthand, `currency_detection`, `flavor_target`, and invalid-value fallbacks.
- `check-md/tests/test_rule_severity.py` - Updated `get_all_rules()` default-severity test and added parametrized `MD-MATH-001` severity coverage.
- `check-md/tests/test_checker.py` - Added 2 tests for default `MD-MATH-001` execution at `WARNING` and non-mutating option application.
- `check-md/tests/test_ignore_comments.py` - Added integration test for `check-md-ignore`, `check-md-ignore-next`, and `check-md-ignore-begin`/`end` with `MD-MATH-001`.
- `check-md/tests/test_cli.py` - Added 4 end-to-end CLI tests covering `text`/`json`/`github` formats, exit codes, `.check-md.yml` options, `--fix --dry-run`, `--fix-strategy aggressive`, and `--report`.

### Deleted Files

- None.

## Key Implementation Details

### Shared Offense Locator and Flanking-Rule Unmatched Detection

Both `check_file()` and `fix_violation()` delegate to `_iter_prose_blocks()` and `_find_block_offenses()`, eliminating any drift between what `MD-MATH-001` reports and what `--fix` escapes. For Pattern C (odd unescaped `$` counts), `_find_unmatched_dollar()` applies CommonMark/GFM inline-math flanking rules (non-space after opener, non-space before closer) to pair legitimate math spans like `$O(1)$` first so auto-fix escapes only the stray prose `$` (such as `$variable`) and converges cleanly in `FileFixer` `AGGRESSIVE` mode.

### Exact CommonMark Backtick Matching

`_mask_inline_ignored()` matches inline code spans by exact backtick run length rather than a naive regex. During repository-wide dogfood validation, this caught an actual malformed double-backtick span in our own `plan.md` (` `` ``$1 & $2`` `` `) that had spilled `$1 & $2` into prose and triggered IntelliJ's `"Misplaced &"` math error.

### Architecture Changes

- Introduced `Rule.configure(options)` as a clean, opt-in extension point so `resolve_configured_rules()` can forward rule-specific `.check-md.yml` options without coupling `checker.py` to individual rule attributes.
- Centralized `DEFAULT_MATH_FLAVOR` and `VALID_FLAVOR_TARGETS` in `config.py` and imported them in `rules.py` for a single source of truth with no circular imports.

## Testing

### Test Coverage

- **Statement Coverage:** 93% overall across `check-md` (target: 90%+)
  - `checker.py`: 100% statements / 100% combined with branches
  - `config.py`: 99% statements / 98% combined with branches
  - `fixer.py`: 98% statements / 95% combined with branches
  - `rules.py`: 95% statements / 94% combined with branches
  - `models.py`, `formatting.py`, `scorer.py`: 100% statements / 100% combined with branches
  - `cli.py`: 83% statements / 79% combined with branches
- **Combined Statement + Branch Coverage:** 91% overall across `check-md` (`--cov-branch`)

### Test Strategy

- Followed strict TDD (RED -> GREEN -> REFACTOR) with atomic human-gated commits across all three phases.
- Unit tests (`test_rule_math_collision.py`, `test_config.py`, `test_rule_severity.py`, `test_checker.py`, `test_ignore_comments.py`) cover all three detection patterns, all ignored environments, backslash parity, legitimate inline/display math, dialect targets, idempotent auto-fixing, and `.check-md.yml` option validation.
- Integration tests (`test_fixer.py`, `test_cli.py`) exercise `FileFixer` conservative/aggressive convergence and end-to-end CLI commands against real `.check-md.yml` files in isolated `tmp_path` directories.

### Test Results

- Total `check-md` tests: 452 (up from 377 baseline)
- Passing: 452 (0 failures, 0 skipped)
- New tests added: 75
- Workspace-wide `scripts/run-all-checks.sh`: All 6 checks passed (`check-md` 115 files / 0 errors, `pytest` 452 passed, `install-skills` passed, `setup-leap flags` passed, `QMD config` 55 passed, `assert-lib` 29 passed)

## Documentation

### Structured API Documentation

- Added Google-style docstrings to `_ProseLine`, `_mask_range()`, `Rule.configure()`, `RuleDollarMathCollision` and its helpers, `_normalize_choice()`, `_parse_rule_config()`, `CheckMdConfig.get_rule_options()`, and `FileFixer.__init__()`.

### Source Comments

- All public APIs have structured docstrings, and non-obvious invariants (backslash parity, CommonMark backtick fence rules, flanking-rule matching, and offense priority order) have concise inline *why* comments.

### Usage Documentation

- Updated `check-md/README.md` with a dedicated `MD-MATH-001` rule section, ❌/✅ examples, ignored environments, auto-fix behavior, default severity, and `.check-md.yml` configuration example.

## Permanent Documentation Assessment

Evaluated feature documentation for insights requiring permanent preservation:

### Documentation Preserved

- Updated `check-md/README.md` (permanent tool documentation) with complete `MD-MATH-001` usage and configuration guidance.
- No new ADRs or `kb/meta/` documents were required — `MD-MATH-001` is a standalone math-collision lint rule documented directly in `check-md/README.md`, and formal ADR-002 amendments were explicitly scoped out of this feature.

## Breaking Changes

None. `MD-MATH-001` defaults to `Severity.WARNING`, so existing CI pipelines relying on exit code `0` when no `error`-severity violations exist continue passing without breakage. `ADR-002-R1`..`ADR-002-R5` retain their `Severity.ERROR` default, and all Python API signatures remain backward-compatible.

## Migration Guide

No action required. Projects that want strict CI enforcement for dollar-sign math collisions can set `severity: error` under `rules.no-unescaped-dollar-math-collision` in `.check-md.yml`, or run `check-md <path> --fix` to escape existing currency dollar signs automatically. Projects targeting pure CommonMark without math extensions can set `flavor_target: commonmark` or `enabled: false`.

## Known Limitations

- Full LaTeX/TeX grammar validation inside legitimate `$...$` math formulas (such as checking unmatched braces) is intentionally out of scope.
- Only `.check-md.yml` is loaded for configuration (`.checkmdrc` is not supported).

## Future Work

- Optional formal amendment to `kb/adr/leap-adr-002__markdown-formatting-standards.md` if the team decides to promote math-delimiter escaping into the ADR-002 standard.

## Performance Impact

- Single-pass $O(n)$ block and inline scanning using pre-compiled regexes and slice-based masking.
- Impact: Neutral (negligible overhead; 115-file repository check and full 452-test suite complete in ~1.7s).

## Related Issues

- Closes [#18](https://github.com/blunderstone/leap/issues/18): `[check-md] Add lint rule & autofix for unescaped dollar sign ($) math collisions`
- Builds on [#65](https://github.com/blunderstone/leap/issues/65): `.check-md.yml` `rules:` and `scoring:` configuration support

## Verification Steps

1. Checkout the branch: `git checkout faseidl/check-md-dollar-math-rule`
2. Run the full `check-md` test suite with statement and branch coverage:
   `check-md/.venv/bin/pytest check-md/tests/ --cov=check_md --cov-branch --cov-report=term-missing`
3. Run the unified workspace verification suite:
   `PATH="$PWD/check-md/.venv/bin:$PATH" bash scripts/run-all-checks.sh`
4. Verify Markdown compliance on the feature directory and repository:
   `check-md/.venv/bin/check-md kb/feature/faseidl/check-md-dollar-math-rule/`
