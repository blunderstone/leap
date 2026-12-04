# Check-MD Digit-Leading Inline LaTeX Math Preservation Implementation Plan

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-04<br>
**Tracking Issue:** [#99](https://github.com/blunderstone/leap/issues/99)

---

## Overview

This plan resolves issue #99 (`MD-MATH-001` false positives and destructive `--fix` edits on digit-leading inline LaTeX math) across three incremental, TDD-driven phases:

1. **Phase 1** introduces Pandoc/GFM flanking-aware inline math span recognition and digit-leading span classification directly into `RuleDollarMathCollision` in `check-md/src/check_md/rules.py`, protecting legitimate paired inline math spans before Pattern A, Pattern B, strict-flavor, and Pattern C evaluation so detection (`check_file`) and auto-fix (`fix_violation`) share a single source of truth.
2. **Phase 2** hardens auto-fix delimiter parity, idempotency, and mixed-line edge cases (e.g., table rows mixing currency and math cells, mixed currency + `$\rightarrow$` / digit-leading math, strict flavors, and `FileFixer` integration across `CONSERVATIVE`, `AGGRESSIVE`, and `preview_fixes()`).
3. **Phase 3** adds CLI end-to-end integration tests (`check-md`, `--fix`, `--fix --dry-run`, `--format json|github`), updates `check-md/README.md` (`MD-MATH-001` examples) and audits docstrings/inline comments, and executes final coverage and repository quality gates (`pytest`, `scripts/run-all-checks.sh`).

**Development Approach:** Use Test-Driven Development (TDD) throughout — write failing tests before implementation code in every phase (RED -> GREEN -> REFACTOR), maintaining 90%+ statement and branch coverage on modified modules and zero regressions across existing rules.

### Overall Assessment

- **Complexity:** MEDIUM - Accurately distinguishing legitimate digit-leading inline LaTeX math (including numeric tuples and LaTeX macros) from multi-currency prose and mixed currency/math lines requires combining Pandoc/GFM flanking rules with disciplined span-content classification and clean left-to-right scanning.
- **Risk:** MEDIUM - An overly permissive math classifier could mask real currency literals (e.g., `` `$15–$79+/mo` ``, `` `$1.99/mo ($19/yr)` ``, `` `$35, $50, or $100` ``), while an overly narrow heuristic could miss valid numeric LaTeX spans (e.g., `` `$235$` ``, `` `$32, 16, 8, 4, 2, 1$` ``) or break delimiter parity under `--fix`.

---

## Phase 1: Inline Math Span Recognition & Content Classification (`rules.py`)

### Goals

- Identify and protect legitimate paired inline LaTeX math spans (`$...$`) inside `RuleDollarMathCollision._find_block_offenses()` before Pattern B currency detection runs.
- Enforce Pandoc/GFM inline-math flanking rules (opening `$` not followed by whitespace; closing `$` not preceded by whitespace and not immediately followed by an ASCII digit `[0-9]`) and exclude spans containing `&` so Pattern A keeps highest priority.
- Classify digit-leading tight `$...$` spans accurately so all issue #99 reproduction cases produce zero violations while all genuine currency cases remain detected.

### Approach

- **TDD RED — Add Failing Unit Tests (`check-md/tests/test_rule_math_collision.py`):**
  - **Issue #99 Reproduction Case 1 (Single digit-leading inline LaTeX math spans):**
    - `` `($1583 \le Y \le 4099$)` ``
    - `` `($500\text{ms} \times 2^{\text{attempt}-1} + \text{jitter}$)` ``
    - `` `($2.18 \times 10^{14}$)` ``
    - `` `($1024 \times 1024$)` ``
    - `` `($8 \times 24 = 192$ URLs/day)` ``
    - `` `$1/S = 1/P_{J} - 1/P_{S}$.` ``
    - `` `($100\% \to 0\%$)` ``
    - `` `($32, 16, 8, 4, 2, 1$)` ``
    - `` `($235$ lunar months $= 19$ solar years)` `` (note: verify both `$235$` and `$= 19$` handling)
  - **Issue #99 Reproduction Case 2 (Multiple digit-leading inline LaTeX math spans on one line):**
    - Coverage table row: `` `| **Statements** | $99.18\%$ | $95.00\%$ | ✓ PASS |` ``
    - Multi-span prose lines: `` `($21 \times 21$ up to $97 \times 97$ modules)` ``, `` `($3\text{ pts}$ for 5, plus $1\text{ pt}$ for each additional module)` ``, `` `Deviation from $50\%$ ($10\text{ pts}$ per $5\%$ deviation)` ``.
  - **Issue #99 Reproduction Case 3 (Mixed non-digit and digit-leading inline math spans on one line):**
    - `` `($\ge 95\%$ global baseline, $100\%$ on core)` ``.
  - **Genuine Currency & Mixed Currency + Math Regression Cases:**
    - Single currency: `(a $30 value)`, `under $100`, `$0.00`, `$25+/month`.
    - Multi-currency prose/ranges/lists: `` `$35, $50, or $100` ``, `` `$15–$79+/mo` ``, `` `$1.99/mo ($19/yr)` ``, `` `$1/mo & $10/yr` ``, `Prices range from $10 to $20`.
    - Mixed currency + non-digit math: `` `**$1.00 / mo:** Payment fee of $0.33 $\rightarrow$ **33.0% loss** (Net: $0.67).` `` (flags `$1.00`, `$0.33`, `$0.67`; preserves `` `$\rightarrow$` ``).
    - Mixed currency + digit-leading math: `` `Fee is $10 for $1024 \times 1024$ export.` `` (flags `$10`; preserves `` `$1024 \times 1024$` ``).
    - Adversarial currency-adjacent cases: billing suffixes inside stray pairs (`` `$10/mo$` ``, `` `$10/yr$` ``, `` `$10/month$` ``), currency words (`` `$10 USD$` ``), currency abutting math without space (`` `Cost is $10($x = 1$)` ``, `` `Cost is $10/mo($x = 1$)` ``), trailing operators/punctuation (`` `$10+$` ``, `` `$10,$` ``).
    - Unbalanced single `$` alongside a legitimate digit-leading math span (e.g., `` `Scale $1024 \times 1024$ with $token` `` -> only `$token` flagged).
    - Strict flavors (`katex`, `intellij`) still flag space-padded `` `$ foo $` `` while preserving tight digit-leading math.
    - Wrapped multi-line digit-leading math (e.g., `` `$1 + 2` `` / `` `= 3$` ``).
  - Run `pytest check-md/tests/test_rule_math_collision.py` to confirm new tests fail (RED).
- **TDD GREEN — Implement Inline Math Protection in `RuleDollarMathCollision` (`check-md/src/check_md/rules.py`):**
  - Add pre-compiled module/class-level regexes for currency disqualifiers and digit-leading math classification:
    - Billing suffix disqualifier (e.g., `/mo`, `/yr`, `/month`, `/year`, `/wk`, `/week`, `/day`, `/hr`, `/hour`, `/user`, `/seat`, case-insensitive, outside `\text{...}`).
    - LaTeX command/symbol pattern (e.g., `\\[A-Za-z]+`, `\\%`, `\\[,;:! ]`, `^`, `_`).
    - Pure numeric / tuple pattern (e.g., `^\d+(?:\.\d+)?(?:\s*[,;]\s*\d+(?:\.\d+)?)*$`).
    - Math operator/expression check (balanced delimiters `()`, `[]`, `{}`; contains math relation/operator `=`, `<`, `>`, `+`, `-`, `*`, `/`, `:`; no dangling trailing operator/punctuation; no natural-language prose words outside `\text{...}`).
  - Implement cohesive helper methods on `RuleDollarMathCollision`:
    - `_can_open_inline_math(prose_block, block_idx, col) -> bool`: verifies `col + 1 < len(masked)` and `not masked[col + 1].isspace()`.
    - `_can_close_inline_math(prose_block, block_idx, col) -> bool`: verifies `col > 0`, `not masked[col - 1].isspace()`, and `not (col + 1 < len(masked) and masked[col + 1].isdigit())`.
    - `_has_balanced_delimiters(text: str) -> bool`: verifies `()`, `[]`, `{}` are balanced inside a candidate digit-leading math span.
    - `_is_digit_leading_inline_math(span_text: str) -> bool`: evaluates currency disqualifiers first, then checks LaTeX syntax, pure numeric/tuple form, or clean math-operator expressions.
    - `_find_protected_inline_math_dollars(prose_block, block_dollars) -> set[tuple[int, int]]`: scans adjacent pairs `(block_dollars[i], block_dollars[i + 1])` left-to-right; when `can_open` and `can_close` hold, `span_text` is non-empty and contains no `&`, and either `not span_text[0].isdigit()` or `_is_digit_leading_inline_math(span_text)`, adds both delimiters to `protected` and advances `i += 2`; otherwise advances `i += 1`.
  - Update `_find_block_offenses()` to:
    - Compute `protected_dollars = self._find_protected_inline_math_dollars(prose_block, block_dollars)` upfront.
    - Filter `active_dollars = [d for d in block_dollars if d not in protected_dollars]` before computing `paired_spans`, Pattern A, Pattern B, strict-flavor checks, and Pattern C (`remaining_dollars`).
    - Because `fix_violation()` delegates to `_find_block_offenses()`, auto-fix automatically inherits the exact same protected delimiter set.
  - Run `pytest check-md/tests/test_rule_math_collision.py` to confirm all new and existing tests pass (GREEN).
- **TDD REFACTOR — Post-GREEN Code Quality Review:**
  - Review helper naming, readability, type annotations, Google-style docstrings, and concise *why*-focused inline comments explaining Pandoc/GFM flanking rules and currency-vs-math classification decisions.
  - Check branch and statement coverage on `check-md/src/check_md/rules.py` to confirm >= 90% coverage on new/modified code.

### Testing

- Run `pytest check-md/tests/test_rule_math_collision.py -v` (RED before implementation, GREEN after).
- Run full `pytest check-md/tests/ -v` to confirm zero regressions across all existing test suites.

### Success Criteria

- [ ] Inline math flanking and digit-leading classification helpers are implemented in `RuleDollarMathCollision` (`check-md/src/check_md/rules.py`) with Google-style docstrings and concise inline comments.
- [ ] All issue #99 reproduction cases (Cases 1–3) produce zero `MD-MATH-001` violations.
- [ ] All genuine currency cases (single, multi-currency, `&` collisions, mixed currency + inline math, and adversarial boundary cases) are detected accurately.
- [ ] Phase 1 tests pass with 90%+ coverage on new/modified code and zero regressions in existing `check-md` tests.

### Explicitly Deferred

- `FileFixer` multi-strategy auto-fix integration tests and parity/idempotency stress tests (Phase 2).
- CLI end-to-end tests, `check-md/README.md` updates, and repository-wide `scripts/run-all-checks.sh` verification (Phase 3).

**Rationale:** Isolating the core delimiter-protection algorithm and classification heuristics in Phase 1 validates both false-positive elimination and currency recall at the rule layer before verifying full fixer and CLI workflows.

**Risk:** MEDIUM

Subtle interactions between adjacent `$` tokens on mixed currency + math lines (such as `**$1.00 / mo:** ... $0.33 $\rightarrow$ ... $0.67`) or currency-adjacent punctuation could misclassify a span if left-to-right scanning or disqualifiers are loose; targeted unit tests cover each boundary explicitly.

**Complexity:** MEDIUM

Designing crisp, stdlib-only regexes and balanced-delimiter checks that accept valid LaTeX numeric/operator expressions without false negatives on currency notation requires careful decomposition.

---

## Phase 2: Auto-Fix Parity, Idempotency & `FileFixer` Integration (`test_rule_math_collision.py`, `test_fixer.py`)

### Goals

- Verify that `RuleDollarMathCollision.fix_violation()` and `FileFixer` (`CONSERVATIVE`, `AGGRESSIVE`, `preview_fixes()`) preserve all legitimate digit-leading inline LaTeX math spans byte-for-byte with zero unintended edits.
- Prove that `--fix` on lines mixing currency and legitimate inline math (both non-digit and digit-leading) escapes only offending currency `$` delimiters, never orphans closing math `$` delimiters, never creates newly paired `$` spans across prose or table columns, and is strictly idempotent.
- Harden any remaining edge cases uncovered across multi-row tables, `currency_detection=False`, `flavor_target` dialects, and CRLF/LF/no-trailing-newline files.

### Approach

- **TDD RED — Add Auto-Fix & `FileFixer` Integration Tests (`check-md/tests/test_rule_math_collision.py`, `check-md/tests/test_fixer.py`):**
  - `test_rule_math_collision.py`:
    - `fix_violation()` on mixed currency + `$\rightarrow$` line (`**$1.00 / mo:** Payment fee of $0.33 $\rightarrow$ **33.0% loss** (Net: $0.67).`) produces `**\$1.00 / mo:** Payment fee of \$0.33 $\rightarrow$ **33.0% loss** (Net: \$0.67).` with 0 remaining violations and strict idempotency.
    - `fix_violation()` on mixed currency + digit-leading math (e.g., `Fee is $10 for $1024 \times 1024$ export.` and table row `| **Plan** | $10/mo | $99.18\%$ | $95.00\%$ |`) escapes ONLY currency `$` while preserving every math span intact and leaving 0 violations.
    - `fix_violation()` on unbalanced `$` + digit-leading math (`Scale $1024 \times 1024$ with $token`) escapes ONLY `$token`.
    - `fix_violation()` idempotency check across single/double currency, ranges (`$15–$79+/mo`), lists (`$35, $50, or $100`), and mixed lines with `\n`, `\r\n`, and absent trailing newline.
    - Verify `currency_detection=False` and `flavor_target` (`commonmark`, `github`, `katex`, `intellij`) edge cases with digit-leading inline math (e.g., `$235$`, `$99.18\%$`, space-padded `$ 99.18\% $` under `katex`/`intellij`).
  - `test_fixer.py`:
    - Document containing ONLY issue #99 Reproduction Cases 1–3 (including the Markdown coverage table row): verify `FileFixer.fix_file()` (both `FixStrategy.CONSERVATIVE` and `FixStrategy.AGGRESSIVE`) and `preview_fixes()` report 0 fixes and leave the file byte-for-byte unchanged.
    - Document combining issue #99 digit-leading inline math lines + table rows alongside genuine currency lines and mixed currency/math lines: verify `FileFixer.fix_file()` escapes only currency `$` signs, leaves all digit-leading and non-digit math spans intact, and a second `check_file()` pass reports 0 violations.
- **TDD GREEN & REFACTOR:**
  - Fix any edge case surfaced in `check-md/src/check_md/rules.py` (for example, any interaction with table cells, `\text{...}` containing punctuation, or strict-flavor space-padded digit pairs).
  - Run `pytest check-md/tests/test_rule_math_collision.py check-md/tests/test_fixer.py --cov=check_md --cov-branch --cov-report=term-missing` to confirm >= 90% coverage and 0 regressions.

### Dependencies

- Depends on Phase 1 completion (protected inline math span detection in `RuleDollarMathCollision`).

### Testing

- Run `pytest check-md/tests/test_rule_math_collision.py check-md/tests/test_fixer.py -v`.
- Run full `pytest check-md/tests/ --cov=check_md.rules --cov-branch --cov-report=term-missing` to confirm cumulative coverage meets or exceeds 90%.

### Success Criteria

- [ ] `RuleDollarMathCollision.fix_violation()` and `FileFixer` make zero modifications to files containing only legitimate digit-leading inline LaTeX math (including multi-span table rows).
- [ ] Mixed currency + math lines and table rows escape only currency `$` delimiters without creating unbalanced or newly paired `$` spans, and pass strict idempotency checks.
- [ ] All Phase 2 tests pass with 90%+ statement and branch coverage on modified modules and zero regressions.

### Explicitly Deferred

- CLI end-to-end integration tests, `check-md/README.md` updates, and repository-wide verification (Phase 3).

### Rationale

Issue #99's highest severity impact is destructive `--fix` corruption on real-world documentation tables and lists; dedicated `FileFixer` and parity/idempotency tests guarantee `--fix` is safe across every strategy and line ending.

### Risk

LOW-MEDIUM — `FileFixer` applies fixes iteratively per violation; verifying multi-violation documents ensures fixing one line never perturbs adjacent lines or introduces cascading math collisions.

---

## Phase 3: CLI End-to-End Verification, Documentation & Final Quality Gates

### Goals

- Verify end-to-end `check-md` CLI behavior (`check`, `--fix`, `--fix --dry-run`, `--format text|json|github`) on real-world issue #99 reproduction documents.
- Update `check-md/README.md` (`MD-MATH-001` valid use cases) to document digit-leading inline LaTeX math preservation clearly, and audit all docstrings and inline comments in `check-md/src/check_md/rules.py`.
- Confirm 90%+ statement and branch coverage across modified modules and pass all repository checks (`pytest`, `scripts/run-all-checks.sh`, `check-md`).

### Approach

- **TDD RED / Integration Tests (`check-md/tests/test_cli.py`):**
  - End-to-end CLI invocation on a temp file containing issue #99 Reproduction Cases 1–3 (`check-md repro.md`, `check-md repro.md --fix --dry-run`, `check-md repro.md --fix`, `--format json`, `--format github`): verify exit code `0`, `0` violations, and byte-for-byte unchanged file content.
  - End-to-end CLI invocation on a mixed temp file (issue #99 digit-leading math + genuine currency + mixed currency/`$\rightarrow$` line): verify only currency lines are reported and `--fix` escapes only currency `$` tokens while preserving all inline math spans, with a follow-up `check-md` invocation returning `0` violations.
- **Documentation & Code Quality Audit:**
  - Review all new/modified methods, constants, Google-style docstrings, and inline comments in `check-md/src/check_md/rules.py`.
  - Update `check-md/README.md` under `### MD-MATH-001` -> `#### Valid Use Cases (Ignored Automatically)` to mention digit-leading inline LaTeX math examples (e.g., `` `$1024 \times 1024$` ``, `` `$99.18\%$` ``, `` `$235$` ``).
- **Final Verification Gates:**
  - Run full `pytest` suite with statement and branch coverage (`pytest check-md/tests/ --cov=check_md --cov-branch --cov-report=term-missing`) and verify >= 90% coverage on modified modules.
  - Run `./scripts/run-all-checks.sh` from the repository root and verify `check-md` across `kb/`, `README.md`, and `check-md/README.md` passes with 0 failures and 0 violations.

### Dependencies

- Depends on Phase 1 and Phase 2 completion.

### Testing

- Run `pytest check-md/tests/test_cli.py -v`.
- Run full `pytest check-md/tests/ --cov=check_md --cov-branch --cov-report=term-missing`.
- Run `./scripts/run-all-checks.sh` from repository root.

### Success Criteria

- [ ] CLI end-to-end tests verify zero false positives and zero unintended `--fix` / `--fix --dry-run` edits on issue #99 reproductions while accurately reporting and fixing genuine currency lines.
- [ ] All requirements and success criteria from `goals.md` are verified against passing test evidence.
- [ ] Statement and branch coverage meets or exceeds 90% on all modified modules.
- [ ] `scripts/run-all-checks.sh` and `check-md` pass with zero failures and zero violations.
- [ ] Docstrings, inline comments, and `check-md/README.md` updates are complete and reviewed.

### Explicitly Deferred

- All items listed in `goals.md` Out of Scope (third-party LaTeX/Markdown parser adoption, new `.check-md.yml` schema options, changes to other rules or fenced code block tracking).

### Rationale

End-to-end CLI verification combined with README documentation updates and repository-wide quality checks guarantees the fix works seamlessly for downstream users running `check-md` and `check-md --fix` on large technical documentation corpora.

---

## Risk Mitigation

### Risk 1: False Negatives on Multi-Currency Prose or Currency Ranges

Relaxing Pattern B for digit-leading `$...$` spans could accidentally treat two currency tokens on the same line (such as `` `$15–$79+/mo` ``, `` `$35, $50, or $100` ``, `` `$1.99/mo ($19/yr)` ``, or `Prices range from $10 to $20`) as a paired inline math span.

#### Mitigation

Enforce Pandoc/GFM flanking rules strictly (closing `$` must not be preceded by whitespace and must not be immediately followed by an ASCII digit `[0-9]`), scan only adjacent unescaped `$` pairs so spans cannot jump over intervening `$` tokens, and apply explicit currency disqualifiers (billing suffixes like `/mo`, `/yr`, `/month`, `/year`, currency words, unbalanced delimiters, and dangling operators). Dedicated negative tests verify every multi-currency form continues to be flagged and escaped.

### Risk 2: Delimiter Parity Corruption on Mixed Currency + Inline Math Lines

If a line mixes currency tokens and valid math (e.g., `` `**$1.00 / mo:** Payment fee of $0.33 $\rightarrow$ **33.0% loss** (Net: $0.67).` `` or `` `Fee is $10 for $1024 \times 1024$ export.` ``), mis-pairing an opening currency `$` with a later math `$` would corrupt the math span or leave orphaned closing `$` delimiters.

#### Mitigation

Match protected inline math spans on adjacent `block_dollars` pairs using strict flanking rules before evaluating Pattern A, Pattern B, strict-flavor, and Pattern C, and share the exact same `_find_block_offenses()` delimiter set between `check_file()` and `fix_violation()`. Add dedicated parity and idempotency tests for mixed lines and Markdown tables.

### Risk 3: Edge-Case Numeric Expressions Misclassified in Either Direction

Valid numeric math spans without backslash commands (such as `` `$235$` ``, `` `$32, 16, 8, 4, 2, 1$` ``, or `` `$1/S = 1/P_{J} - 1/P_{S}$` ``) must be preserved, whereas currency shorthand or prose accidentally closed by a stray `$` (such as `` `$10/mo$` ``, `` `$10 USD$` ``, or `` `$50k$` ``) must still be caught.

#### Mitigation

Separate digit-leading classification into explicit, auditable branches (LaTeX commands/super/subscripts, pure numeric/tuple sequences, and balanced math-operator expressions with prose-word/billing-suffix rejection) and test each positive and negative branch individually to guarantee >= 90% branch coverage.

## Decision Points

### After Phase 1

- Continue to Phase 2 if all issue #99 Reproduction Cases 1–3, currency regression cases, and existing `test_rule_math_collision.py` tests pass cleanly with >= 90% coverage on modified code.
- Reassess digit-leading content classification rules if any real-world currency pattern or valid LaTeX expression conflicts with the proposed regexes or flanking checks.

### After Phase 2

- Continue to Phase 3 if `fix_violation()` and `FileFixer` pass all parity, idempotency, table-row, and mixed-line integration tests with zero regressions.
- Reassess `_find_block_offenses()` delimiter filtering if any strict-flavor (`katex`/`intellij`) or `currency_detection=False` interaction exhibits unexpected behavior.

## Notes

- **Scope Boundary:** Existing fenced/indented code block tracking (fixed in #96), inline code spans, raw HTML/script/style/comments, and display math (`$$...$$`) remain unchanged.
- **Note on `` `$= 19$` `` in Reproduction Case 1:** In the issue #99 corpus example `Metonic 19-year cycle ($235$ lunar months $= 19$ solar years)`, `$= 19$` starts with `=` (non-digit) and is already non-digit inline math, while `$235$` starts with a digit; both spans on that line will be tested together to confirm zero violations.
- **Conventional Commits Reminder:** Use `chore(workflow):` or `docs(workflow):` for commits under `kb/feature/`, and `fix(check-md):` for implementation commits under `check-md/`.
