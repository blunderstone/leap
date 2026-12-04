# Check-MD Digit-Leading Inline LaTeX Math Preservation Goals

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-04<br>
**Tracking Issue:** [#99](https://github.com/blunderstone/leap/issues/99)

---

## Quick Summary

Fix `MD-MATH-001` (`RuleDollarMathCollision`) in `check-md` so legitimate paired inline LaTeX math expressions starting with a numeric digit are recognized and preserved before currency detection runs, eliminating false positives and destructive `--fix` mutations while preserving accurate currency collision detection.

## Executive Summary

In `check-md 1.6.1-rc.0`, `MD-MATH-001` (`RuleDollarMathCollision`) produces false-positive warnings and actively corrupts valid Markdown under `--fix` whenever a legitimate paired inline LaTeX math expression begins with a numeric digit (such as `` `$1583 \le Y \le 4099$` ``, `` `$2.18 \times 10^{14}$` ``, `` `$1024 \times 1024$` ``, `` `$99.18\%$` ``, `` `$500\text{ms} \times 2^{\text{attempt}-1} + \text{jitter}$` ``, `` `$1/S = 1/P_{J} - 1/P_{S}$` ``, `` `$235$` ``, or `` `$32, 16, 8, 4, 2, 1$` ``). Running `check-md` against a 1,083-file real-world Markdown corpus (`CountTheTime`) produced 39 false positives across 14 files—all legitimate digit-leading inline LaTeX math spans.

The root cause is that `RuleDollarMathCollision._find_block_offenses()` in `check-md/src/check_md/rules.py` evaluates Pattern B (`CURRENCY_AFTER_DOLLAR_PATTERN = re.compile(r"\d+[\w.,/]*")`) unconditionally on every unescaped `$` followed by a digit without first identifying and protecting legitimate paired inline math spans. On a line with a single digit-leading math span, Pattern B marks the opening `$` and Pattern C then flags the orphaned closing `$`, causing `--fix` to escape both delimiters and break LaTeX rendering. Worse, on a line with two digit-leading math spans (such as a coverage table row), Pattern B marks only the two opening `$` delimiters while the two closing `$` delimiters remain with even parity, causing `--fix` to escape only the opening delimiters and introduce a brand-new corrupted inline math span across the intervening Markdown prose or table separator. Identifying and protecting valid inline math spans before Pattern B resolves issue #99 and restores `RuleDollarMathCollision`'s contract of preserving legitimate inline math.

## Risk and Complexity Assessment

**Overall Risk:** MEDIUM

`MD-MATH-001` balances two competing goals: never breaking valid inline LaTeX math while reliably catching unescaped currency literals that break LaTeX renderers. An overly permissive inline-math matcher could silently miss genuine multi-currency prose (such as `` `$15–$79+/mo` ``, `` `$35, $50, or $100` ``, `` `$1.99/mo ($19/yr)` ``, or `` `Prices range from $10 to $20` ``), whereas an overly narrow heuristic would leave false positives on valid numeric LaTeX spans (such as `` `$235$` `` or `` `$32, 16, 8, 4, 2, 1$` ``). Furthermore, any mismatch between detection and `--fix` delimiter selection risks breaking delimiter parity.

**Overall Complexity:** MEDIUM

Distinguishing legitimate paired inline math from currency prose requires combining Pandoc/GFM inline-math flanking rules (non-whitespace after opening `$`, non-whitespace before closing `$`, closing `$` not immediately followed by a digit) with disciplined span-content classification and careful left-to-right scanning on lines that mix currency tokens, inline code spans, non-digit math spans (e.g., `` `$\rightarrow$` ``, `` `$\ge 95\%$` ``), and digit-leading math spans (e.g., `` `$100\%$` ``) in the same logical prose block.

## Objectives

1. Eliminate all `MD-MATH-001` false positives and destructive `--fix` mutations on legitimate paired inline LaTeX math expressions starting with a digit (including all reproduction cases from issue #99).
2. Implement Pandoc/GFM flanking-aware inline math span recognition and content classification in `RuleDollarMathCollision` before Pattern B currency evaluation so detection (`check_file`) and auto-fix (`fix_violation`) share a single consistent set of protected math spans.
3. Preserve full detection and safe auto-fix coverage for all genuine currency patterns (single currency, multi-currency ranges and lists, currency with `&`, and currency mixed on the same line with legitimate inline math).
4. Guarantee that `--fix` is strictly idempotent and never introduces unbalanced or newly paired `$` delimiters across prose or table cells.
5. Maintain 90%+ statement and branch test coverage on modified modules with zero regressions across the full `check-md` test suite and repository checks.

## Requirements

### Functional Requirements

- **REQ-1 (Flanking-Aware Inline Math Span Identification):**
  - Identify legitimate paired inline LaTeX math spans (`$...$`) within each logical prose block before running Pattern B currency detection, protecting both the opening and closing `$` delimiters of confirmed math spans from Pattern B and Pattern C.
  - Apply Pandoc/GFM inline-math flanking rules to candidate `$...$` pairs:
    - The opening `$` must not be immediately followed by whitespace.
    - The closing `$` must not be immediately preceded by whitespace.
    - The closing `$` must not be immediately followed by an ASCII digit (`[0-9]`), which naturally rejects currency sequences where a second `$` opens another currency value (e.g., `` `$15–$79+/mo` ``, `` `$35, $50, or $100` ``, `` `$1.99/mo ($19/yr)` ``).
  - Exclude any span containing `&` from protected inline math so Pattern A ampersand collisions (e.g., `` `$1/mo & $10/yr` ``, `` `$Alpha & $Beta` ``) remain detected with highest priority.
- **REQ-2 (Digit-Leading Inline Math Content Classification):**
  - For a tight-flanking candidate `$...$` pair whose content starts with a digit and contains no `&`, classify it as legitimate inline LaTeX math when its inner content either:
    - Contains LaTeX syntax or mathematical notation/operators (such as backslash commands `\le`, `\ge`, `\times`, `\text`, `\to`, `\%`, `\approx`, `\rightarrow`; superscripts/subscripts `^`, `_`; or math operators/relations `=`, `<`, `>`, `+`, `-`, `*`, `/`, braces `{`, `}` in mathematical expressions, while rejecting currency billing suffixes such as `/mo`, `/yr`, `/month`, `/year`), **or**
    - Consists strictly of numeric/mathematical tokens and separators (such as standalone math numbers `` `$235$` ``, comma-separated numeric sequences/tuples `` `$32, 16, 8, 4, 2, 1$` ``, or numeric ratios/expressions) without currency-prose words or billing suffixes.
  - Preserve legitimate non-digit inline math spans (single-line and multi-line wrapped paragraphs, such as `` `$E = mc^2$` ``, `` `$O(1)$` ``, `` `$\ge 95\%$` ``, `` `$\rightarrow$` ``, and wrapped `` `$x + y` `` / `` `= z$` ``) without regression.
- **REQ-3 (Genuine Currency Detection & Mixed-Line Accuracy):**
  - Continue detecting and escaping all genuine currency literals when `currency_detection=True`:
    - Single currency tokens (e.g., `(a $30 value)`, `under $100`, `$0.00`, `$25+/month`, `$50 USD`, `$1,250.00`, `$50k`).
    - Multi-currency prose, ranges, and lists (e.g., `` `$35, $50, or $100` ``, `` `$15–$79+/mo` ``, `` `$1.99/mo ($19/yr)` ``, `` `$1/mo & $10/yr` ``, `Prices range from $10 to $20`, `` `$1/mo, $10/yr, or $99.99 lifetime` ``).
    - Mixed currency and inline math on the same line (e.g., `` `**$1.00 / mo:** Payment fee of $0.33 $\rightarrow$ **33.0% loss** (Net: $0.67).` `` must flag `$1.00`, `$0.33`, and `$0.67` while preserving `` `$\rightarrow$` ``; `` `Pay $10 for \`$5\` when $x = 1$.` `` must flag `$10` while preserving inline code and `` `$x = 1$` ``; and lines combining currency with digit-leading math such as `` `Fee is $10 for $1024 \times 1024$ export.` `` must flag `$10` while preserving `` `$1024 \times 1024$` ``).
  - Preserve existing behavior for `currency_detection=False`, `flavor_target` (`commonmark`, `github`, `katex`, `intellij`), Pattern A, Pattern C, and already-escaped `\$` / backslash-parity rules.
- **REQ-4 (Safe, Idempotent, Parity-Preserving Auto-Fix):**
  - Ensure `RuleDollarMathCollision.fix_violation()` and `check-md --fix` produce zero violations and zero edits on lines with single, multiple, or mixed digit-leading inline LaTeX math spans (including Markdown table rows such as `` `| **Statements** | $99.18\%$ | $95.00\%$ | ✓ PASS |` ``).
  - Ensure `--fix` on lines containing genuine currency escapes only the offending non-math `$` delimiters, never orphans closing `$` delimiters of protected math spans, never creates a new unintended `$...$` math span across prose or table columns, and satisfies strict idempotency (`fix(fix(x)) == fix(x)` and `check_file(fix(x)) == []`).

### Non-Functional Requirements

- **Performance:** Keep per-block delimiter scanning linear or near-linear ($O(k)$ in the number of `$` delimiters per prose block) using pre-compiled regular expressions, with negligible overhead on large Markdown corpora (1,000+ files).
- **Backward Compatibility:** Preserve all existing public Python APIs (`Rule`, `RuleDollarMathCollision`, `MarkdownChecker`, `FileFixer`, `CheckMdConfig`), `.check-md.yml` configuration options (`currency_detection`, `flavor_target`), CLI flags, output formats (`text`, `json`, `github`), and exit codes.
- **Maintainability:** Encapsulate inline math span recognition and content classification in cohesive, cleanly named helper methods on `RuleDollarMathCollision` (or module-level helpers in `rules.py`) so `_find_block_offenses()` remains easy to reason about and maintain.
- **Portability:** Preserve LF (`\n`), CRLF (`\r\n`), and absent trailing line endings consistently across macOS, Linux, and Windows.

### Testing Requirements

- **Coverage Target:** Maintain 90%+ statement and branch coverage across all modified modules in `check-md/src/check_md/`.
- **Issue #99 Reproduction Cases (`check-md/tests/test_rule_math_collision.py`):**
  - All single digit-leading inline LaTeX math spans from Reproduction Case 1 (e.g., `` `$1583 \le Y \le 4099$` ``, `` `$500\text{ms} \times 2^{\text{attempt}-1} + \text{jitter}$` ``, `` `$2.18 \times 10^{14}$` ``, `` `$1024 \times 1024$` ``, `` `$8 \times 24 = 192$` ``, `` `$1/S = 1/P_{J} - 1/P_{S}$` ``, `` `$100\% \to 0\%$` ``, `` `$32, 16, 8, 4, 2, 1$` ``, `` `$235$` ``).
  - All multi-span digit-leading inline math cases from Reproduction Case 2, including the coverage table row `` `| **Statements** | $99.18\%$ | $95.00\%$ | ✓ PASS |` `` and multi-span prose lines (`` `$21 \times 21$` `` up to `` `$97 \times 97$` ``, `` `$3\text{ pts}$` `` / `` `$1\text{ pt}$` ``, `` `$50\%$` `` / `` `$10\text{ pts}$` `` / `` `$5\%$` ``).
  - Mixed non-digit and digit-leading inline math on one line from Reproduction Case 3 (`` `$\ge 95\%$` `` with `` `$100\%$` ``).
- **Currency & Edge-Case Regression Tests:**
  - Single currency values: `(a $30 value)`, `under $100`, `$0.00`, `$25+/month`.
  - Multi-currency prose, ranges, and lists: `` `$35, $50, or $100` ``, `` `$15–$79+/mo` ``, `` `$1.99/mo ($19/yr)` ``, `` `$1/mo & $10/yr` ``, `Prices range from $10 to $20`.
  - Mixed currency + inline math on the same line: `` `**$1.00 / mo:** Payment fee of $0.33 $\rightarrow$ **33.0% loss** (Net: $0.67).` ``, currency + digit-leading math on the same line, and currency + inline code + math.
  - Strict flavors (`katex`, `intellij`) still flagging space-padded `` `$ foo $` `` pairs while preserving tight digit-leading inline math.
  - Unbalanced single `$` alongside a legitimate digit-leading math span (only the truly unmatched `$` is flagged and escaped).
  - Ambiguous / adversarial cases: currency with trailing text before another `$`, billing suffixes (`/mo`, `/yr`, `/month`, `/year`), numeric prose ranges, and multi-line wrapped inline math.
- **Auto-Fix & Idempotency Tests (`check-md/tests/test_rule_math_collision.py`, `check-md/tests/test_fixer.py`):**
  - Verify `--fix` / `fix_violation()` makes zero modifications to valid digit-leading inline math lines (single, double, table rows, mixed math).
  - Verify `--fix` on mixed currency + math lines escapes only currency `$` tokens, preserves every valid math span intact, never introduces newly paired `$` delimiters, and leaves zero remaining violations on a second pass.
- **Full Suite Verification:** Run `pytest` with statement/branch coverage and `scripts/run-all-checks.sh` with zero failures.

### Documentation Requirements

- Add Google-style docstrings and concise *why*-focused inline comments on all new/updated helper methods and regex patterns in `check-md/src/check_md/rules.py` explaining the Pandoc/GFM flanking rules and currency-vs-math classification boundaries.
- Update `check-md/README.md` if `MD-MATH-001` documentation benefits from clarifying digit-leading inline math preservation.
- Ensure all ephemeral feature documents (`goals.md`, `plan.md`, `completion-summary.md`) pass `check-md` with zero violations.

## Success Criteria

- [ ] All reproduction cases (Cases 1–3) of legitimate paired inline LaTeX math starting with a digit produce zero `MD-MATH-001` violations and zero `--fix` edits.
- [ ] All genuine currency cases (single currency, multi-currency ranges/lists, currency with `&`, and currency alongside inline math such as `` `$\rightarrow$` `` or digit-leading math) continue to be detected accurately and escaped safely by `--fix`.
- [ ] `--fix` is strictly idempotent and never produces unbalanced or newly paired `$` delimiters across prose or table columns.
- [ ] Unit and integration tests cover single and double digit-leading inline LaTeX math spans, numeric math tuples, mixed math + currency lines, strict flavors, and `--fix` preservation and idempotency.
- [ ] Code coverage meets or exceeds 90% on modified modules, and `pytest` plus `scripts/run-all-checks.sh` pass with zero failures.
- [ ] All new/modified helper methods and regex patterns have Google-style docstrings and concise inline comments explaining non-obvious flanking and classification decisions.

## Constraints

- **No New External Dependencies:** Implement using Python standard library only (no third-party LaTeX or Markdown parser dependency).
- **Backward-Compatible Public APIs:** Keep all existing `Rule`, `RuleDollarMathCollision`, `MarkdownChecker`, `FileFixer`, `CheckMdConfig`, `.check-md.yml` schema, and CLI interfaces unchanged.
- **Conventional Commits:** Use `chore(workflow):` or `docs(workflow):` for ephemeral `kb/feature/` drafts and `fix(check-md):` for application code changes so `release-please` handles versioning appropriately.

## Assumptions

- Pandoc / GitHub Flavored Markdown inline math flanking conventions (opening `$` not followed by whitespace; closing `$` not preceded by whitespace and not immediately followed by an ASCII digit) serve as the authoritative baseline for identifying legitimate paired inline math spans.
- Genuine inline LaTeX math spans do not contain unescaped currency billing suffixes (`/mo`, `/yr`, `/month`, `/year`) or multi-word currency prose, and any `$...$` span containing `&` remains an invalid inline math collision under Pattern A (multi-column LaTeX alignments belong in `$$...$$` display math).
- Existing `MD-MATH-001` ignored-environment handling (fenced/indented code blocks, inline code spans, raw HTML/script/style/comments, display math `$$...$$`) is already verified and remains unchanged.

## Out of Scope

- Adopting a full third-party LaTeX or Markdown AST parser for `check-md`.
- Adding new `.check-md.yml` configuration options or changing default `MD-MATH-001` severity (`WARNING`) or `flavor_target` (`github`).
- Changing other `check-md` rules (`ADR-002-R1` through `ADR-002-R5`, `MD-DATE-001`) or fenced code block tracking logic.
