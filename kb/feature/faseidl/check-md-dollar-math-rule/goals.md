# Check-MD Unescaped Dollar Sign Math Collision Rule Goals

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-02<br>
**Tracking Issue:** [#18](https://github.com/blunderstone/leap/issues/18)

---

## Quick Summary

Add a new `check-md` lint rule (`MD-MATH-001` / `no-unescaped-dollar-math-collision`) and auto-fix capability that detects and escapes unescaped non-math dollar signs (`$`) in Markdown prose to prevent LaTeX inline math parser collisions while preserving code environments, HTML, and legitimate math expressions.

## Executive Summary

In Markdown editors, rendering engines, and static site generators that enable inline LaTeX/TeX math extensions (such as IntelliJ IDEA, GitHub Markdown, GitLab, KaTeX, MathJax, MkDocs, and Docusaurus), the dollar sign (`$`) is reserved as an inline math delimiter. When authors write unescaped currency values or bare dollar signs in standard prose, lists, or tables (for example, `Frictionless $1/mo & $10/yr pricing`), math-aware parsers treat the span between two `$` characters as a LaTeX formula. Any special TeX token in between—such as `&`, `_`, or `^`—causes parser syntax errors (e.g., `"Misplaced &"`) or corrupts downstream formatting. Similarly, an unbalanced `$` (or escaping only the first `$` in a pair) leaves an unclosed delimiter that swallows subsequent text into math mode.

Currently, `check-md` enforces the five ADR-002 rules (Semantic Headings, Block Separation, Heading Level Increment, Nested Code Blocks, and Label-Value Line Breaks) and supports `.check-md.yml` rule enablement and severity (`error`, `warning`, `info`), but it does not validate dollar sign usage or math collisions. Adding a context-aware rule (`MD-MATH-001`) with portable CommonMark Section 6.1 auto-fixing (`$` to `\$`) and `.check-md.yml` configuration options eliminates math-collision rendering bugs while keeping inline code spans, code blocks, raw HTML, display math, and legitimate inline LaTeX math completely untouched.

## Risk and Complexity Assessment

**Overall Risk:** MEDIUM

Introducing a new enabled-by-default rule touches `rules.py`, `config.py`, `checker.py`, and `fixer.py`, and runs across all Markdown files checked by `check-md`. The primary risks are (1) false positives on legitimate inline/display LaTeX math (e.g., `$O(1)$`, `$E = mc^2$`, `$$...$$`) or shell/template variables inside code or HTML blocks, (2) unsafe auto-fixes that double-escape `\$` or leave an unmatched delimiter, and (3) breaking `FileFixer`'s aggressive multi-pass convergence loop if a reported violation cannot be auto-fixed cleanly. Setting the rule's default severity to `warning` and rigorously testing edge cases mitigates adoption and regression risk.

**Overall Complexity:** MEDIUM

Accurate detection requires context-aware parsing beyond naive line regexes: tracking fenced code blocks (backticks and tildes of arbitrary length), indented code blocks, multi-backtick inline code spans, raw HTML/`<script>`/`<style>` regions, display math (`$$...$$`), backslash escape parity (`\$` vs `\\$`), and block-level delimiter balance across paragraphs, list items, and table rows. In addition, `config.py` must be extended cleanly to support per-rule default severities and rule-specific options (`currency_detection`, `flavor_target`) without breaking existing `ADR-002-R1` through `ADR-002-R5` behavior.

## Objectives

1. Detect unescaped non-math dollar sign collisions in Markdown prose (ampersand collisions, currency patterns, and unbalanced `$` delimiters) under rule ID `MD-MATH-001` (`no-unescaped-dollar-math-collision`).
2. Strictly ignore fenced code blocks, indented code blocks, inline code spans, raw HTML/`<script>`/`<style>` tags, display math (`$$...$$`), already-escaped `\$`, and legitimate inline LaTeX math expressions.
3. Provide safe, idempotent, CommonMark-compliant auto-fix (`--fix` and `--fix --dry-run`) that escapes colliding/currency `$` signs to `\$` without mutating code, HTML, or valid math, and converges cleanly in both `conservative` and `aggressive` fix modes.
4. Expose `.check-md.yml` configuration for `MD-MATH-001` / `no-unescaped-dollar-math-collision` (`enabled`, `severity` defaulting to `warning`, `currency_detection`, and `flavor_target`) without altering default behavior for ADR-002 Rules 1–5.
5. Achieve 90%+ test coverage on all new and modified modules and verify zero regressions across the existing `check-md` test suite and repository documentation.

## Requirements

### Functional Requirements

- **REQ-1 (Rule Registration, Identity, and Default Severity):**
  - Implement a new `Rule` subclass (e.g., `Rule6DollarMathCollision` / `DollarMathCollisionRule`) with canonical `rule_id="MD-MATH-001"` and default `severity=Severity.WARNING`.
  - Register the rule in `get_all_rules()` so it participates automatically in `MarkdownChecker`, `FileFixer`, compliance scoring (`--report`), and all CLI output formats (`text`, `json`, `github`).
  - Ensure `format_rule_id_for_display()` and `Violation.__str__()` display `[MD-MATH-001]` cleanly without altering `Rule 1`..`Rule 5` formatting for `ADR-002-R1`..`ADR-002-R5`.
- **REQ-2 (Ignored Contexts — Code, HTML, Escapes, and Display Math):**
  - Never flag or modify `$` characters occurring inside:
    - Fenced code blocks (` ``` ` / `~~~` and longer fences, matching opening fence character and length).
    - Indented code blocks (4+ leading spaces or leading tab following a blank line, excluding indented list continuations).
    - Inline code spans (single and multi-backtick spans such as `` `...` `` and `` ``...`` ``, respecting CommonMark backtick-count matching).
    - Raw HTML blocks and inline `<script>...</script>` / `<style>...</style>` tags (and HTML comments).
    - Display math blocks (`$$...$$`, both single-line and multi-line).
    - Already-escaped dollar signs (`\$`), evaluating preceding backslash parity so `\$` and `\\\$` are treated as escaped while `\\$` is treated as an unescaped `$`.
- **REQ-3 (Prose Detection Heuristics):**
  - Inspect prose outside ignored contexts (paragraphs, headings, blockquotes, list items, and Markdown table rows) for three patterns:
    - **Pattern A (Ampersand Math Collision):** Pairs of unescaped `$` signs on the same line/block whose enclosed text contains `&` (e.g., `Frictionless $1/mo & $10/yr pricing`), which breaks LaTeX math parsers with `"Misplaced &"` errors.
    - **Pattern B (Currency Patterns):** Unescaped `$` immediately followed by numeric currency notation (e.g., `$1`, `$10`, `$1/mo`, `$99.99`, `$1,000`, `$50k`), enabled when `currency_detection` is `true`.
    - **Pattern C (Unbalanced Delimiters):** An odd count of unescaped, non-display `$` signs within a logical prose block (paragraph, list item, or table row) indicating an unclosed inline math delimiter.
  - Do **not** flag legitimate balanced inline LaTeX math expressions (e.g., `$E = mc^2$`, `$O(1)$`, `$\alpha + \beta$`, `$x_1 + x_2 = y$`) that do not match Pattern A or Pattern B.
  - Emit clear, actionable `Violation` messages and `fix_hint` strings distinguishing the detected pattern (ampersand collision, currency pattern, or unbalanced delimiter).
- **REQ-4 (Auto-Fix Implementation & `FileFixer` Compatibility):**
  - Override `fix_violation()` to escape unescaped offending `$` characters to `\$` (valid CommonMark Section 6.1 punctuation escaping).
  - Preserve inline code spans, fenced/indented code blocks, HTML/`<script>`/`<style>`, display math (`$$...$$`), legitimate inline math, and already-escaped `\$` verbatim during fixing.
  - When a line contains multiple colliding/currency `$` signs (e.g., `$1/mo & $10/yr`), escape **all** offending `$` signs together so no trailing unmatched delimiter is left behind.
  - Guarantee idempotency: running `--fix` on an already-fixed line produces zero changes and never double-escapes `\$` into `\\$`.
  - Guarantee clean termination in both `FixStrategy.CONSERVATIVE` and `FixStrategy.AGGRESSIVE` modes (if a Pattern C unbalanced `$` is flagged on a line, either escape it cleanly or ensure `FileFixer._should_continue_fixing()` never enters an infinite loop or raises `RuntimeError` on intentionally non-auto-fixable violations).
- **REQ-5 (`.check-md.yml` Configuration & Per-Rule Options):**
  - Register `"MD-MATH-001": "no-unescaped-dollar-math-collision"` in `config.py`'s `RULE_KEY_MAP` so users can configure the rule using either `no-unescaped-dollar-math-collision` or `MD-MATH-001` (as a dict or simple boolean `false`/`true`).
  - Preserve per-rule default severity in `CheckMdConfig` / `resolve_configured_rules()`: when a rule is not configured in `.check-md.yml` (or its config block omits `severity`), retain the rule instance's own default severity (`warning` for `MD-MATH-001`, `error` for `ADR-002-R1`..`ADR-002-R5`). When `severity` is explicitly specified (`error`, `warning`, or `info`), apply the configured severity.
  - Extend `RuleConfig` to parse and expose rule-specific options for `MD-MATH-001`:
    - `currency_detection: bool = True` — toggles Pattern B (`$\d+`) currency detection.
    - `flavor_target: str = "github"` — controls math-parser dialect sensitivity; valid values are `"commonmark"`, `"github"`, `"katex"`, and `"intellij"` (case-insensitive normalization with stderr warning and fallback to `"github"` on unrecognized values):
      - `"commonmark"`: Pure CommonMark without math extensions — suppresses math-collision warnings (rule becomes a no-op).
      - `"github"`: GitHub Flavored Markdown math behavior — enforces Patterns A, B (when `currency_detection: true`), and C.
      - `"katex"` and `"intellij"`: Strict TeX/LaTeX parser targets — enforces Patterns A, B (when `currency_detection: true`), and C, including tighter detection of space-padded or punctuation-adjacent unescaped `$` pairs that math-aware IDEs/KaTeX interpret as delimiters.
  - Pass rule-specific options from `CheckMdConfig` into the rule instance inside `resolve_configured_rules()` without mutating shared default rule instances.
- **REQ-6 (Ignore Comment & Repository Compatibility):**
  - Honor all existing `check-md` HTML ignore comments (`<!-- check-md-ignore -->`, `<!-- check-md-ignore-next -->`, `<!-- check-md-ignore-begin -->`, `<!-- check-md-ignore-end -->`).
  - Verify that running `check-md` across the existing LEAP repository (`kb/`, `README.md`, `check-md/README.md`) succeeds without false positives on existing documentation (such as `$O(1)$` in `kb/feature/faseidl/check-md-apply-config/goals.md` and shell `$VAR` references inside code blocks).

### Non-Functional Requirements

- **Backward Compatibility:** With no `.check-md.yml` present, `MD-MATH-001` runs at `Severity.WARNING` so existing CI pipelines relying on exit code `0` when no `error`-severity violations exist are not unexpectedly broken by warnings on legacy currency text; existing `ADR-002-R1`..`ADR-002-R5` rules remain `Severity.ERROR`. All existing public Python API signatures (`MarkdownChecker()`, `FileFixer()`, `CheckMdConfig.load()`, `get_all_rules()`) remain backward-compatible.
- **Performance:** Single-pass $O(n)$ line/block scanning with pre-compiled regular expressions so checking large documentation trees introduces negligible overhead.
- **Portability:** Auto-fixed `\$` escapes strictly follow CommonMark Section 6.1 ASCII punctuation escaping so output renders identically in standard CommonMark parsers and math-aware engines (GitHub, GitLab, IntelliJ IDEA, KaTeX, MathJax, MkDocs, Docusaurus).
- **Maintainability:** Keep masked-span extraction (stripping inline code, HTML tags, display math, and escaped characters while preserving character offsets) cleanly encapsulated in well-documented helper methods so detection and auto-fix share one source of truth.

### Testing Requirements

- **Coverage Target:** Achieve 90%+ statement and branch coverage across new and modified code in `rules.py`, `config.py`, `checker.py`, `fixer.py`, and `cli.py`.
- **Unit Tests for Detection (`check-md/tests/test_rule_math.py` or `test_rules.py`):**
  - Pattern A: Currency pair with `&` (`Frictionless $1/mo & $10/yr pricing`), prose with `&` inside `$...$`.
  - Pattern B: Single and multiple currency values (`$50`, `$1/mo`, `$99.99`, `$1,250.00`, `$10k`), toggling `currency_detection: false`.
  - Pattern C: Single unbalanced `$` in a paragraph, list item, and table row; multi-line paragraph with balanced vs unbalanced `$`.
  - Valid / non-triggering cases: Legitimate inline LaTeX math (`$E = mc^2$`, `$O(1)$`, `$\alpha + \beta$`), display math (`$$x^2 + y^2 = z^2$$`, multi-line `$$` blocks), already-escaped `\$1/mo & \$10/yr`, backslash-parity edge cases (`\\$10` flagged vs `\\\$10` ignored).
  - Ignored environments: Fenced code blocks (` ``` ` and `~~~`, nested 4-backtick blocks), indented code blocks (4 spaces and tabs), single- and multi-backtick inline code spans (`` `$10` ``, `` ``$1 & $2`` ``), inline and multi-line `<script>`, `<style>`, and raw HTML tags, plus `check-md-ignore` comments.
- **Unit Tests for Auto-Fix (`check-md/tests/test_fixer.py` and rule fix tests):**
  - Escaping currency pairs with `&`, single unbalanced currency `$`, multiple `$` on a single line, and lines mixing prose `$` with inline code `` `$10` `` or valid math `$x$`.
  - Idempotency check (re-running `--fix` makes zero changes and produces zero violations).
  - Preservation of line endings (`\n` / `\r\n`), code blocks, HTML, and valid math.
  - Both `FixStrategy.CONSERVATIVE` and `FixStrategy.AGGRESSIVE` convergence tests (verifying no `RuntimeError` is raised).
- **Configuration & CLI End-to-End Integration Tests (`check-md/tests/test_config.py`, `check-md/tests/test_cli.py`):**
  - Disabling via `rules.no-unescaped-dollar-math-collision.enabled: false`, `rules.MD-MATH-001.enabled: false`, and boolean shorthand `no-unescaped-dollar-math-collision: false`.
  - Default severity `warning` (exit code `0` in check mode) vs explicit `severity: error` (exit code `1`) vs `severity: info` (`::notice` in GitHub format).
  - `currency_detection: false` and `flavor_target` (`commonmark`, `github`, `katex`, `intellij`, plus invalid value warning and fallback).
  - End-to-end CLI `--fix`, `--fix --dry-run`, `--format text|json|github`, and `--report` verification.
- **Full Suite Verification:** Run `pytest` (with coverage) and `scripts/run-all-checks.sh` with zero failures.

### Documentation Requirements

- Add structured Google-style docstrings to the new rule class, helper functions, and any new/updated `config.py` / `checker.py` APIs.
- Update `check-md/README.md` to document `MD-MATH-001` (`no-unescaped-dollar-math-collision`), its detection patterns, ❌/✅ examples, auto-fix behavior, and `.check-md.yml` configuration options (`enabled`, `severity`, `currency_detection`, `flavor_target`).
- Ensure all feature workflow documents (`goals.md`, `plan.md`, `completion-summary.md`) pass `check-md` with zero violations.

## Success Criteria

- [ ] `MD-MATH-001` detects Pattern A (ampersand collisions inside `$...$`), Pattern B (unescaped currency `$` patterns when `currency_detection: true`), and Pattern C (unbalanced `$` delimiters in paragraphs, list items, and table rows).
- [ ] Fenced code blocks, indented code blocks, inline code spans (single and multi-backtick), raw HTML/`<script>`/`<style>` blocks, display math (`$$...$$`), already-escaped `\$`, and legitimate inline LaTeX math (e.g., `$E = mc^2$`, `$O(1)$`) produce zero false positives and are never modified by `--fix`.
- [ ] `--fix` and `--fix --dry-run` safely and idempotently escape colliding/currency `$` to `\$` in both `conservative` and `aggressive` strategies without leaving unmatched trailing delimiters or double-escaping.
- [ ] `.check-md.yml` supports configuring `no-unescaped-dollar-math-collision` and `MD-MATH-001` with `enabled`, `severity` (defaulting to `warning` while Rules 1–5 keep default `error`), `currency_detection`, and `flavor_target` (`commonmark`, `github`, `katex`, `intellij`), with graceful validation/fallback on invalid option values.
- [ ] Existing `check-md` ignore comments (`check-md-ignore`, `check-md-ignore-next`, `check-md-ignore-begin`/`end`) suppress `MD-MATH-001` violations consistently.
- [ ] All CLI output formats (`text`, `json`, `github`) and compliance reporting (`--report`) handle `MD-MATH-001` cleanly.
- [ ] Code coverage meets or exceeds 90% for new and modified modules, and `scripts/run-all-checks.sh` (including `pytest` and `check-md`) passes with zero failures.
- [ ] `check-md/README.md` accurately documents `MD-MATH-001` and its configuration options.

## Constraints

- **No New External Dependencies:** Implement using Python standard library and existing `check-md` dependencies (`typer`, `pyyaml`, `pathspec`).
- **Configuration Filename:** Use `check-md`'s canonical `.check-md.yml` configuration file (note: issue #18 references `.checkmdrc` conceptually, whereas `check-md` standardizes on `.check-md.yml`).
- **Backward-Compatible Public APIs:** Preserve existing `Rule`, `MarkdownChecker`, `FileFixer`, and `CheckMdConfig` public interfaces.
- **Conventional Commits:** Use non-release prefixes (`chore(workflow):` / `docs(workflow):`) for ephemeral `kb/feature/` drafts and release-triggering prefixes (`feat(check-md):` / `fix(check-md):`) for application code deliverables.

## Assumptions

- `MD-MATH-001` is enabled by default at `Severity.WARNING`, matching issue #18's configuration example and allowing non-breaking adoption while still flagging collisions visibly and remaining eligible for `--fix` (consistent with `check-md` conventions established in #65).
- `MD-MATH-001` is a standalone math-collision rule (not a new ADR-002 rule), so its canonical rule ID is `MD-MATH-001` and its `.check-md.yml` alias is `no-unescaped-dollar-math-collision`; amending `leap-adr-002` is not required for this feature unless requested.
- Escaping `$` to `\$` is universally safe across CommonMark-compliant renderers and math-aware parsers (GitHub, GitLab, IntelliJ IDEA, KaTeX, MathJax, MkDocs, Docusaurus) per CommonMark Section 6.1.
- Compliance scoring (`FileScore.from_file_result()`) continues counting unique lines with active violations from enabled rules, so warning-level `MD-MATH-001` violations are reflected in scores unless the rule is disabled in `.check-md.yml` (matching #65 behavior).

## Out of Scope

- Full LaTeX/TeX grammar parsing or validating the internal syntax of legitimate math formulas (e.g., checking unmatched braces inside `$...$`).
- Supporting `.checkmdrc` as an alternate configuration filename (all `check-md` configuration lives in `.check-md.yml`).
- Auto-converting prose currency formats into alternative notations (e.g., `USD 10` or HTML entities `&#36;`) instead of CommonMark `\$` escaping.
- Amending `kb/adr/leap-adr-002__markdown-formatting-standards.md` with a formal ADR-002 rule revision (can be done separately if desired).
