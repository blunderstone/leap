# Check-MD Unescaped Dollar Sign Math Collision Rule Implementation Plan

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-02<br>
**Tracking Issue:** [#18](https://github.com/blunderstone/leap/issues/18)

---

## Overview

This plan implements rule `MD-MATH-001` (`no-unescaped-dollar-math-collision`) and its portable CommonMark `\$` auto-fixer across `check-md` in three incremental phases:

1. **Phase 1** builds the context-aware prose masking helpers and `RuleDollarMathCollision` (`MD-MATH-001`) detection engine in `rules.py`, covering ignored environments (fenced/indented code blocks, inline code spans, raw HTML/`<script>`/`<style>`, display math `$$...$$`, and escaped `\$`) and all three detection heuristics (Pattern A ampersand collision, Pattern B currency patterns, and Pattern C unbalanced delimiters) plus rule-level `currency_detection` and `flavor_target` options.
2. **Phase 2** implements safe, idempotent auto-fixing in `RuleDollarMathCollision.fix_violation()` using the same prose-masking span locator, verifying full compatibility with `FileFixer` across both `CONSERVATIVE` and `AGGRESSIVE` strategies, `preview_fixes()`, and line-ending preservation.
3. **Phase 3** extends `config.py` and `checker.py` for per-rule default severity (`warning` for `MD-MATH-001`, `error` for Rules 1–5) and per-rule options (`currency_detection`, `flavor_target`), registers `MD-MATH-001` in `get_all_rules()`, updates existing tests and `check-md/README.md`, adds end-to-end CLI integration tests, and validates the entire repository via `scripts/run-all-checks.sh`.

**Development Approach:** Use Test-Driven Development (TDD) throughout — write failing unit/integration tests before implementation code in every phase (RED -> GREEN -> REFACTOR), maintaining 90%+ coverage and zero regressions across existing rules and documentation.

### Overall Assessment

- **Complexity:** MEDIUM - Accurate prose-vs-code/HTML/math discrimination requires stateful block tracking (fenced code, indented code, `<script>`/`<style>`/HTML blocks, multi-line `$$` display math, and logical prose blocks for Pattern C balance) plus shared offset-preserving span masking between detection and auto-fix.
- **Risk:** MEDIUM - False positives on legitimate inline LaTeX math (e.g., `$O(1)$`, `$E = mc^2$`) or non-convergent auto-fixes under `FileFixer`'s `AGGRESSIVE` multi-pass loop would disrupt users. Keeping `MD-MATH-001` decoupled from `get_all_rules()` until Phase 3 (after both detection and auto-fix are thoroughly verified) and defaulting severity to `warning` keeps risk low.

---

## Phase 1: Context-Aware Prose Masking and `MD-MATH-001` Detection Engine (`rules.py`)

### Goals

- Implement `RuleDollarMathCollision` (`rule_id="MD-MATH-001"`, default `severity=Severity.WARNING`, `currency_detection: bool = True`, `flavor_target: str = "github"`) in `check-md/src/check_md/rules.py`.
- Implement accurate, offset-preserving masking of ignored environments so `$` inside fenced code blocks, indented code blocks, inline code spans, raw HTML/`<script>`/`<style>` tags/blocks, HTML comments, display math (`$$...$$`), and backslash-escaped `\$` (with parity handling) are never flagged.
- Detect Pattern A (ampersand math collisions inside `$...$`), Pattern B (currency patterns `$\d+` when `currency_detection=True`), and Pattern C (unbalanced `$` delimiters across logical prose blocks: paragraphs, list items, and table rows) without flagging legitimate balanced inline LaTeX math.
- Support `flavor_target` (`"commonmark"`, `"github"`, `"katex"`, `"intellij"`) directly on the rule instance.

### Approach

- **TDD RED — Add Failing Unit Tests (`check-md/tests/test_rule_math_collision.py`):**
  - **Pattern A (Ampersand Collisions):** Currency pair with `&` (`Frictionless $1/mo & $10/yr pricing`), non-currency prose pair containing `&` (`Costs $A & $B`), table cells with `$1/mo & $10/yr`.
  - **Pattern B (Currency Patterns):** Single and multiple currency tokens (`$10`, `$1/mo`, `$99.99`, `$1,250.00`, `$50k`), verifying `currency_detection=False` disables Pattern B while keeping Pattern A and Pattern C active.
  - **Pattern C (Unbalanced Delimiters):** Odd unescaped `$` count in a single-line paragraph, multi-line paragraph, bullet/numbered list item, and table row; verify balanced pairs across lines in the same paragraph do not trigger Pattern C.
  - **Legitimate Math & Escapes (Must Pass):** Inline math (`$E = mc^2$`, `$O(1)$`, `$\alpha + \beta$`, `$x_1 + x_2 = y$`), single-line and multi-line display math (`$$x^2 + y^2 = z^2$$`), already-escaped `\$1/mo & \$10/yr`, backslash parity (`\\$10` flagged as unescaped vs `\\\$10` ignored as escaped).
  - **Ignored Environments (Must Pass):** Backtick and tilde fenced code blocks (including 4-backtick nested blocks), 4-space/tab indented code blocks (versus indented list continuations that ARE prose), single- and multi-backtick inline code spans (`` `$10` ``, ``` ``$1 & $2`` ```), inline and multi-line `<script>`/`<style>`/raw HTML tags and HTML comments.
  - **Dialect Targets & Severity:** `flavor_target="commonmark"` produces zero violations; `"github"`, `"katex"`, and `"intellij"` enforce their documented sensitivities (including space-padded `$ 10 $` / punctuation-adjacent pairs under `"katex"`/`"intellij"`); rule defaults to `Severity.WARNING` and honors explicit `Severity.ERROR` / `Severity.INFO`.
  - Run `pytest check-md/tests/test_rule_math_collision.py` to confirm failure (RED).
- **TDD GREEN — Implement `RuleDollarMathCollision` in `check-md/src/check_md/rules.py`:**
  - Add constants `VALID_MATH_FLAVORS = frozenset({"commonmark", "github", "katex", "intellij"})` and `DEFAULT_MATH_FLAVOR = "github"`.
  - Implement offset-preserving inline masking helper(s) that scan a line and return prose spans (or a same-length masked string with ignored regions replaced by spaces) covering:
    - CommonMark inline code spans (matching exact opening/closing backtick run lengths).
    - Inline `<script>...</script>`, `<style>...</style>`, HTML comments, and HTML tags (`<tag ...>`).
    - Display math spans (`$$...$$`).
    - Backslash-escaped dollar signs (checking contiguous preceding `\` count: odd count = escaped, even count = unescaped).
  - Implement stateful `check_file(lines)` pass tracking:
    - Fenced code blocks (` ``` ` and `~~~`, matching fence character and length `>= opening_len`, allowing up to 3 leading spaces per CommonMark).
    - Indented code blocks (4+ leading spaces or tab following a blank line / start of file, while tracking open list items so indented list continuations are still checked as prose).
    - Multi-line `<script>`, `<style>`, and HTML comment blocks.
    - Multi-line `$$` display math blocks.
    - Logical prose blocks (paragraphs, individual list items, headings, blockquotes, and individual table rows) for Pattern C odd-count delimiter detection.
  - Implement violation emission with clear, pattern-specific messages and `fix_hint` strings, emitting at most one cohesive violation per offending line (or deterministic deduplicated violations so multi-pattern lines such as `$1/mo & $10/yr` produce clean, non-redundant diagnostics).
  - Run `pytest check-md/tests/test_rule_math_collision.py` to confirm all tests pass (GREEN).
- **TDD REFACTOR — Post-GREEN Code Quality Review:**
  - Extract clean, single-purpose helper methods for block-state transitions, inline span masking, and unescaped-dollar position analysis so Phase 2 auto-fix can reuse the exact same span-detection helpers with zero duplicated regexes.
  - Verify docstrings, type annotations, and 90%+ coverage on all new code in `rules.py`.

### Testing

- Run `pytest check-md/tests/test_rule_math_collision.py -v` (RED before implementation, GREEN after).
- Run `pytest check-md/tests/ --cov=check_md.rules --cov-report=term-missing` to confirm zero regressions in existing tests and 90%+ coverage on new rule logic.

### Success Criteria

- [x] `RuleDollarMathCollision` (`MD-MATH-001`) accurately detects Pattern A, Pattern B (`currency_detection`), and Pattern C across prose, lists, headings, blockquotes, and tables.
- [x] Fenced code blocks, indented code blocks, single/multi-backtick inline code spans, raw HTML/`<script>`/`<style>` regions, display math (`$$...$$`), escaped `\$`, and legitimate inline LaTeX math (`$E = mc^2$`, `$O(1)$`, `$\alpha + \beta$`) produce zero false positives.
- [x] `flavor_target` (`commonmark`, `github`, `katex`, `intellij`) and `currency_detection` options behave as specified.
- [x] Phase 1 unit tests pass and coverage on new detection code meets or exceeds 90%.

### Explicitly Deferred

- `fix_violation()` auto-fix implementation and `FileFixer` integration (Phase 2).
- `.check-md.yml` config parsing, `get_all_rules()` registration, CLI integration tests, and README documentation (Phase 3).

**Rationale:** Building and thoroughly testing the context-aware masking and detection engine in isolation before registering the rule globally ensures zero false positives and establishes a clean, reusable span-locator foundation for Phase 2's auto-fixer.

---

## Phase 2: Auto-Fix Implementation and `FileFixer` Compatibility (`rules.py`, `fixer.py`)

### Goals

- Implement `RuleDollarMathCollision.fix_violation()` to escape offending unescaped `$` characters to `\$` (CommonMark Section 6.1) while keeping code, HTML, display math, legitimate inline math, already-escaped `\$`, and line endings untouched.
- Guarantee full idempotency and clean convergence in `FileFixer` under both `FixStrategy.CONSERVATIVE` and `FixStrategy.AGGRESSIVE`, as well as accurate `preview_fixes()` output.

### Approach

- **TDD RED — Add Failing Auto-Fix Tests (`check-md/tests/test_rule_math_collision.py`, `check-md/tests/test_fixer.py`):**
  - `test_rule_math_collision.py`:
    - Currency pair with `&`: `Frictionless $1/mo & $10/yr pricing` -> `Frictionless \$1/mo & \$10/yr pricing` (both `$` escaped, never only the first).
    - Single unbalanced currency: `Total cost: $50 USD` -> `Total cost: \$50 USD`.
    - Multiple currency tokens on one line: `Plans: $1/mo, $10/yr, or $99.99 lifetime.` -> all three escaped.
    - Mixed line with prose currency, inline code, and legitimate math: ``Pay $10 for `$5` when $x = 1$.`` -> ``Pay \$10 for `$5` when $x = 1$.``.
    - Non-currency Pattern A collision (`$a & $b`) -> both `$` escaped (`\$a & \$b`).
    - Non-currency Pattern C unbalanced `$` (`Use $foo here` or unmatched trailing `$`) -> offending `$` escaped to `\$` so re-checking reports zero violations.
    - Preserves already-escaped `\$` without double-escaping (`\$10` stays `\$10`), handles `\\$10` -> `\\\$10` safely.
    - Preserves CRLF (`\r\n`), LF (`\n`), and files without trailing newlines.
    - Idempotency: running `check_file` after `fix_violation` returns `[]`, and re-running `fix_violation` leaves lines byte-identical.
  - `test_fixer.py`:
    - `FileFixer` with `RuleDollarMathCollision` (in `CONSERVATIVE` mode, `AGGRESSIVE` mode, and `preview_fixes()`): fixes currency/ampersand/unbalanced violations cleanly in a single pass, leaves code blocks / HTML / valid math untouched, and never triggers `RuntimeError` in `AGGRESSIVE` multi-pass re-checking.
    - Multi-violation file combining `MD-MATH-001` with ADR-002 rules (e.g., Rule 2 + Rule 3 cascading headings + `MD-MATH-001`) under `AGGRESSIVE` mode converges to zero violations cleanly.
  - Run `pytest check-md/tests/test_rule_math_collision.py check-md/tests/test_fixer.py` to confirm new tests fail (RED).
- **TDD GREEN — Implement `fix_violation()`:**
  - In `RuleDollarMathCollision.fix_violation(lines, violation, strategy)`:
    - Reuse Phase 1's inline span-masking and offending-dollar index locator on the target line (`violation.line_number - 1`) — and block context when needed for Pattern C — to compute exact character indices of unescaped `$` tokens to escape.
    - Insert `\` at offending indices in reverse index order (right-to-left) so earlier character offsets remain valid, preserving original line ending (`\n` / `\r\n` / none) untouched.
    - Verify `FileFixer._apply_fixes_pass()` and `_should_continue_fixing()` handle `MD-MATH-001` cleanly (including when multiple violations existed on the same or adjacent lines, and ensuring `FileFixer` never raises `RuntimeError` during `AGGRESSIVE` convergence).
  - Run `pytest` to confirm all auto-fix and fixer tests pass (GREEN).
- **TDD REFACTOR — Post-GREEN Code Quality Review:**
  - Verify detection and auto-fix share a single helper for finding offending `$` indices on a line/block (eliminating any divergence between what `check_file()` flags and what `fix_violation()` escapes).
  - Review edge cases (empty lines, out-of-range line numbers, lines already fixed by an earlier violation on the same line) and verify 90%+ coverage.

### Dependencies

- Depends on Phase 1 completion, human review, and commit.

### Testing

- Run `pytest check-md/tests/test_rule_math_collision.py check-md/tests/test_fixer.py -v` (RED before implementation, GREEN after).
- Run `pytest check-md/tests/ --cov=check_md --cov-report=term-missing` to confirm cumulative coverage stays at 90%+.

### Success Criteria

- [x] `fix_violation()` escapes all offending unescaped `$` characters (Patterns A, B, and C) to `\$` without leaving trailing unmatched delimiters.
- [x] Inline code spans, fenced/indented code blocks, HTML/`<script>`/`<style>`, display math, legitimate inline LaTeX math, already-escaped `\$`, and line endings are preserved verbatim.
- [x] Auto-fix is idempotent and converges with zero errors under both `FixStrategy.CONSERVATIVE` and `FixStrategy.AGGRESSIVE` in `FileFixer` (and previews accurately via `preview_fixes()`).
- [x] All Phase 2 unit and fixer tests pass with 90%+ coverage.

### Explicitly Deferred

- `.check-md.yml` config extensions, global rule registration in `get_all_rules()`, CLI end-to-end tests, and README documentation (Phase 3).

**Rationale:** Completing and stress-testing auto-fix convergence and idempotency before registering `MD-MATH-001` globally prevents any `FileFixer` regressions when the rule activates across the CLI in Phase 3.

---

## Phase 3: Configuration, Global Registration, CLI Integration, Documentation, and Full Verification

### Goals

- Extend `config.py` and `checker.py` to support `MD-MATH-001` / `no-unescaped-dollar-math-collision`, per-rule default severities (`warning` for `MD-MATH-001`, `error` for `ADR-002-R1`..`R5`), and rule-specific options (`currency_detection`, `flavor_target` with validation and fallback).
- Register `RuleDollarMathCollision()` in `get_all_rules()` so it runs automatically in `MarkdownChecker`, `FileFixer`, compliance reporting, and all CLI commands.
- Add comprehensive unit and end-to-end CLI integration tests, update `check-md/README.md`, and verify the full repository passes `pytest` (90%+ coverage) and `scripts/run-all-checks.sh` with zero failures or false positives.

### Approach

- **TDD RED — Add Failing Config, Checker, Ignore-Comment, and End-to-End CLI Tests:**
  - `check-md/tests/test_config.py`:
    - `MD-MATH-001` mapped to `no-unescaped-dollar-math-collision` in `is_rule_enabled()`, `get_rule_severity()`, and `get_rule_options()`.
    - Default severity of `MD-MATH-001` is `"warning"` when unconfigured or when its config block omits `severity:`, while `ADR-002-R1`..`R5` retain `"error"`.
    - Explicit `severity: error` / `severity: info` overrides the default; invalid severity warns on stderr and falls back to the rule's default severity.
    - Parsing `currency_detection` (`true`/`false`) and `flavor_target` (`commonmark`, `github`, `katex`, `intellij`, case-insensitive, plus stderr warning and fallback to `"github"` on unknown flavor).
    - Simple boolean shorthand `no-unescaped-dollar-math-collision: false` and `MD-MATH-001: false`.
  - `check-md/tests/test_rule_severity.py`:
    - Update `test_all_rules_default_to_error_severity` to verify ADR-002 Rules 1–5 default to `Severity.ERROR` and `MD-MATH-001` defaults to `Severity.WARNING`, and add parametrized severity tests (`error`, `warning`, `info`) for `RuleDollarMathCollision`.
  - `check-md/tests/test_checker.py` and `check-md/tests/test_ignore_comments.py`:
    - Verify `MarkdownChecker()` includes `MD-MATH-001` at `Severity.WARNING`, honors `.check-md.yml` enablement/severity/`currency_detection`/`flavor_target` without mutating caller rule instances, and respects `check-md-ignore`, `check-md-ignore-next`, and `check-md-ignore-begin`/`end` comments.
  - `check-md/tests/test_cli.py`:
    - Isolated `tmp_path` + `monkeypatch.chdir(tmp_path)` end-to-end CLI tests covering:
      - Default behavior (no `.check-md.yml`): currency collision emits `[MD-MATH-001]` at `WARNING` and exits `0` (`0 errors, 1 warnings` in text; `"severity": "warning"` in JSON; `::warning` in GitHub format).
      - `.check-md.yml` with `severity: error`: exits `1`; `severity: info`: emits `::notice` and exits `0`.
      - `.check-md.yml` with `enabled: false`, `currency_detection: false`, and `flavor_target: commonmark`.
      - End-to-end `--fix`, `--fix --dry-run`, `--fix-strategy aggressive`, and `--report` with `MD-MATH-001`.
  - Run `pytest` on the updated test files to confirm failure (RED).
- **TDD GREEN — Wire Config, Checker, Registration, and Documentation:**
  - `check-md/src/check_md/config.py`:
    - Add `"MD-MATH-001": "no-unescaped-dollar-math-collision"` to `RULE_KEY_MAP`.
    - Add `RULE_DEFAULT_SEVERITIES = {"MD-MATH-001": "warning", "no-unescaped-dollar-math-collision": "warning"}` and `VALID_FLAVOR_TARGETS = frozenset({"commonmark", "github", "katex", "intellij"})`.
    - Extend `RuleConfig` with `severity: str | None = None` and `options: dict[str, Any] = field(default_factory=dict)` while keeping full backward compatibility for `RuleConfig(enabled=...)` and `RuleConfig(severity=...)`.
    - Update `CheckMdConfig.load()` to parse rule-specific options (`currency_detection`, `flavor_target` with normalization/warning/fallback) and only set `RuleConfig.severity` when `severity` is explicitly specified in YAML.
    - Update `CheckMdConfig.get_rule_severity(rule_id, default=None)` to resolve explicit severity -> passed `default` -> `RULE_DEFAULT_SEVERITIES.get(rule_id, DEFAULT_SEVERITY)` and add `CheckMdConfig.get_rule_options(rule_id) -> dict[str, Any]`.
  - `check-md/src/check_md/checker.py`:
    - Update `resolve_configured_rules()` to pass `default=rule.severity.value` into `config.get_rule_severity()` and apply any rule-specific options from `config.get_rule_options(rule.rule_id)` onto the copied rule instance (e.g., via a clean `configure(options)` hook on `Rule` or attribute assignment).
  - `check-md/src/check_md/rules.py`:
    - Register `RuleDollarMathCollision()` in `get_all_rules()`.
    - Add an optional `configure(self, options: dict[str, Any]) -> None` method on `Rule` (no-op by default, overridden by `RuleDollarMathCollision` for `currency_detection` and `flavor_target`) so `checker.py` stays decoupled from individual rule option names.
  - `check-md/README.md`:
    - Update the Features list, add a dedicated `MD-MATH-001: Unescaped Dollar Sign Math Collisions` section under `## Rules` with ❌/✅ examples, ignored environments, auto-fix behavior, and `.check-md.yml` configuration example (`enabled`, `severity`, `currency_detection`, `flavor_target`).
  - Run `pytest check-md/tests/` to confirm all tests pass (GREEN).
- **TDD REFACTOR & Full Repository Validation:**
  - Review all modified modules (`rules.py`, `config.py`, `checker.py`, `fixer.py`) for cohesion, clear docstrings, type safety (`mypy` / `ruff` if installed), and zero duplicated logic.
  - Run `pytest check-md/tests/ --cov=check_md --cov-report=term-missing` and confirm 90%+ overall and per-file coverage.
  - Run `check-md` across the entire LEAP repository (`kb/`, `README.md`, `check-md/README.md`) to confirm zero false positives on legitimate inline math (like `$O(1)$`) and code blocks.
  - Run `scripts/run-all-checks.sh` and confirm zero failures across all test suites.

### Dependencies

- Depends on Phase 2 completion, human review, and commit.

### Testing

- Run `pytest check-md/tests/test_config.py check-md/tests/test_rule_severity.py check-md/tests/test_checker.py check-md/tests/test_ignore_comments.py check-md/tests/test_cli.py -v` (RED before implementation, GREEN after).
- Run `pytest check-md/tests/ --cov=check_md --cov-report=term-missing` (verify 90%+ coverage).
- Run `scripts/run-all-checks.sh` (verify full repo Markdown validation, Python tests, and shell tests pass).

### Success Criteria

- [x] `.check-md.yml` configures `no-unescaped-dollar-math-collision` and `MD-MATH-001` (`enabled`, `severity` defaulting to `warning`, `currency_detection`, `flavor_target`) with graceful validation and fallback on invalid values.
- [x] `RuleDollarMathCollision` is registered in `get_all_rules()` and works end-to-end across checking, `--fix`, `--fix --dry-run`, `--fix-strategy aggressive`, `--report`, ignore comments, and `text`/`json`/`github` output formats.
- [x] `ADR-002-R1`..`ADR-002-R5` retain their `Severity.ERROR` default and 100% backward-compatible behavior.
- [x] `check-md/README.md` documents `MD-MATH-001` and its `.check-md.yml` options accurately.
- [x] Code coverage meets or exceeds 90%, and `scripts/run-all-checks.sh` (including repo-wide `check-md`) passes with zero failures.

### Explicitly Deferred

- Out-of-scope items documented in `goals.md` (full LaTeX grammar parsing, `.checkmdrc` filename support, alternative currency notations, and formal ADR-002 amendments).

**Rationale:** Finishing with config extensions, global registration, end-to-end CLI tests, README updates, and full-repo validation ensures `MD-MATH-001` integrates seamlessly with `.check-md.yml` (from #65) and causes zero friction across real documentation.

---

## Risk Mitigation

### Risk 1: False Positives on Legitimate Inline/Display LaTeX Math or Code

Over-eager dollar-sign matching could flag legitimate math expressions (`$O(1)$`, `$E = mc^2$`, `$$...$$`), shell variables inside fenced/indented/inline code (`$HOME`, `$1`), or template strings inside HTML/script blocks.

#### Mitigation

Mask all code, HTML, display-math, and escaped-dollar spans first using CommonMark-aware tracking (fence length/char, backtick-count matching, backslash parity) before applying prose heuristics. Exclude balanced inline math expressions that do not contain `&` or currency patterns, and test against the entire LEAP repository's Markdown corpus in Phase 3.

### Risk 2: Non-Convergent Auto-Fix in `FileFixer` Aggressive Mode

`FileFixer._should_continue_fixing()` re-checks the file after each pass in `AGGRESSIVE` mode and raises `RuntimeError` if violations remain after a pass that fixed `0` lines. If `MD-MATH-001` flags a violation that `fix_violation()` leaves unfixed, `AGGRESSIVE` mode will crash.

#### Mitigation

Share a single offending-dollar locator between `check_file()` and `fix_violation()` so every violation emitted by `MD-MATH-001` (Patterns A, B, and C) has a deterministic, idempotent `\$` fix that clears the violation in one pass. Cover both `CONSERVATIVE` and `AGGRESSIVE` multi-rule files in Phase 2 tests.

### Risk 3: Existing Tests Assuming All Rules Default to `Severity.ERROR`

`check-md/tests/test_rule_severity.py` currently asserts every rule returned by `get_all_rules()` defaults to `Severity.ERROR`, and `check-md/tests/test_config.py` assumes `DEFAULT_SEVERITY = "error"` when a rule has no explicit config.

#### Mitigation

Keep `ADR-002-R1`..`ADR-002-R5` defaulting to `Severity.ERROR`, introduce per-rule default severity resolution cleanly in `config.py` and `checker.py`, and explicitly update `test_rule_severity.py` in Phase 3 to assert per-rule defaults (`ERROR` for ADR-002 Rules 1–5, `WARNING` for `MD-MATH-001`).

---

## Decision Points

### After Phase 1

- Proceed to Phase 2 if all detection and ignored-environment unit tests pass with 90%+ coverage and zero false positives on legitimate inline/display math.
- Reassess Pattern C block-boundary rules if edge cases around multi-line blockquotes or nested lists produce unexpected balance results.

### After Phase 2

- Proceed to Phase 3 if `fix_violation()` is 100% idempotent, preserves code/HTML/math verbatim, and converges cleanly in both `CONSERVATIVE` and `AGGRESSIVE` `FileFixer` modes.
- Reassess non-currency Pattern C auto-fix behavior if escaping an ambiguous unmatched `$` in prose introduces unintended changes.

### After Phase 3

- Transition to `leap-finish` once config, CLI, ignore-comment, README, 90%+ coverage, and `scripts/run-all-checks.sh` all pass with zero failures.

## Notes

- Tracking issue: [#18](https://github.com/blunderstone/leap/issues/18)
- Builds directly on `.check-md.yml` config wiring completed in [#65](https://github.com/blunderstone/leap/issues/65) (`Severity.INFO`, `resolve_configured_rules()`, severity-aware CLI exit codes and formatters).
- Commit prefix conventions (per `GEMINI.md`):
  - Ephemeral files under `kb/feature/` must use `chore(workflow):` or `docs(workflow):` (never `feat` or `fix`).
  - Permanent `check-md` implementation changes committed during `leap-dev` should use `test(...)` / `feat(...)` / `refactor(...)` / `docs(...)` (e.g., `feat(check-md):`, `test(check-md):`, `refactor(check-md):`).
