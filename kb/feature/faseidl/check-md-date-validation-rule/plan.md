# Check-MD Automated Date Validation Rule (`MD-DATE-001`) Implementation Plan

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-03<br>
**Tracking Issue:** [#41](https://github.com/blunderstone/leap/issues/41) (aligned with [#91](https://github.com/blunderstone/leap/issues/91))

---

## Overview

This plan implements `MD-DATE-001` (`iso-date-format`) for automated ISO 8601 (`YYYY-MM-DD`) date validation and safe `--fix` auto-correction in `check-md`, along with the repository-local `GEMINI.md` guidance rule to move GitHub issues to **In Progress** on `/leap-start`, across three incremental phases:

1. **Phase 1** builds metadata date header parsing, placeholder/code-block exclusions, Gregorian calendar validation, and the `RuleDateFormatting` (`MD-DATE-001`) detection engine in `rules.py` (kept decoupled from `get_all_rules()` until Phase 3).
2. **Phase 2** implements safe, ambiguity-aware date parsing and `RuleDateFormatting.fix_violation()` in `rules.py`, plus non-auto-fixable violation convergence support in `models.py` and `fixer.py` so `FileFixer` handles ambiguous/unfixable dates cleanly in both `CONSERVATIVE` and `AGGRESSIVE` modes.
3. **Phase 3** registers `MD-DATE-001` / `iso-date-format` in `config.py` and `get_all_rules()`, adds config/checker/ignore-comment/CLI integration tests, updates `check-md/README.md` and `GEMINI.md` (with the `/leap-start` **In Progress** board rule), resolves any non-compliant dates across the workspace, and verifies 90%+ coverage and a clean `scripts/run-all-checks.sh` run.

**Development Approach:** Use Test-Driven Development (TDD) throughout — write failing unit and integration tests before implementation code in every phase (RED -> GREEN -> REFACTOR), maintaining 90%+ coverage and zero regressions across existing rules and documentation.

### Overall Assessment

- **Complexity:** LOW-MEDIUM - Header detection and strict ISO 8601 calendar checks are straightforward, while unambiguous stdlib-only date parsing (`re` + `datetime`) and `FileFixer` convergence on intentionally unfixable ambiguous dates require careful edge-case design.
- **Risk:** MEDIUM - `MD-DATE-001` defaults to `Severity.ERROR` and runs across the entire workspace. False positives on template placeholders or code blocks, accidental guesses on ambiguous numeric dates (e.g., `01/02/2026`), or `FileFixer` `RuntimeError` crashes in `AGGRESSIVE` mode are the primary risks; isolating detection and auto-fix before global registration mitigates them cleanly.

---

## Phase 1: Metadata Date Extraction and `MD-DATE-001` Detection Engine (`rules.py`)

### Goals

- Implement `RuleDateFormatting` (`rule_id="MD-DATE-001"`, default `severity=Severity.ERROR`) in `check-md/src/check_md/rules.py`.
- Accurately detect date metadata header lines across all seven ADR-003 labels (`Date`, `Last Updated`, `Date Created`, `Date Started`, `Date Completed`, `Updated`, `Created`) in `**Label:** value`, `**Label**: value`, and plain `Label: value` syntax, preserving optional trailing `<br>` tags.
- Validate strict ISO 8601 (`YYYY-MM-DD`) format and valid Gregorian calendar dates while ignoring template placeholders, fenced code blocks, and indented code blocks.

### Approach

- **TDD RED — Add Failing Unit Tests (`check-md/tests/test_rule_date_formatting.py`):**
  - **Valid ISO 8601 Dates (Must Pass):** All seven labels in `**Label:**`, `**Label**:`, and plain `Label:` formats; with and without trailing `<br>`, `<br/>`, `<br />`; valid leap day (`2024-02-29`); YAML frontmatter `Date: 2026-12-03`.
  - **Template Placeholders & Empty Values (Must Pass):** `[YYYY-MM-DD]`, `[Date]`, `<YYYY-MM-DD>`, `YYYY-MM-DD`, and blank values after `**Date:**`.
  - **Ignored Contexts (Must Pass):** Fenced code blocks (backticks and tildes, including 4-backtick nested blocks), 4-space/tab indented code blocks, and free-form prose sentences that merely mention words like `Date:` mid-sentence rather than as a metadata header line.
  - **Non-Compliant Dates (Must Fail with `MD-DATE-001`):**
    - Natural-language English dates (`August 27, 2026`, `Thursday, August 27, 2026`, `Aug 27, 2026`, `27 August 2026`, `27-Aug-2026`, `August 27th, 2026`).
    - Numeric alternative formats (`08/27/2026`, `27-08-2026`, `27/08/2026`, `2026/08/27`, `2026.08.27`, `2026-8-7`).
    - Ambiguous numeric dates (`01/02/2026`, `02-01-2026`, `03.04.2026`).
    - Partial/annotated dates (`October 2025`, `October 2025 (updated 2025-11-07)`, `Q3 2026`).
    - Structurally `YYYY-MM-DD` but invalid calendar dates (`2026-02-30`, `2025-02-29`, `2026-13-01`, `2026-00-10`).
  - **Diagnostic Quality:** Verify `rule_id == "MD-DATE-001"`, `severity == Severity.ERROR` (plus explicit `Severity.WARNING`/`Severity.INFO` override), `format_rule_id_for_display("MD-DATE-001") == "MD-DATE-001"`, and clear `message` / `fix_hint` strings.
  - Run `pytest check-md/tests/test_rule_date_formatting.py` to confirm failure (RED).
- **TDD GREEN — Implement `RuleDateFormatting` Detection in `check-md/src/check_md/rules.py`:**
  - Define compiled patterns and a lightweight structured match dataclass (e.g., `_DateMetadataMatch`) capturing line prefix, label text, raw date value, and trailing suffix (`<br>` tag + trailing whitespace) so Phase 2 auto-fix can reuse the exact same parser.
  - Match only metadata header lines at the start of a line (allowing optional list bullet or YAML frontmatter key without matching arbitrary mid-sentence prose), restricted to the seven canonical labels (`Date`, `Last Updated`, `Date Created`, `Date Started`, `Date Completed`, `Updated`, `Created`).
  - Skip fenced code blocks (matching fence char and length) and indented code blocks (4+ spaces or leading tab after a blank line / start of file).
  - Skip recognized unpopulated placeholders (`[YYYY-MM-DD]`, `[Date]`, `<YYYY-MM-DD>`, `YYYY-MM-DD`, empty value).
  - Validate populated values with strict `^\d{4}-\d{2}-\d{2}$` plus `datetime.date(year, month, day)` validation.
  - Run `pytest check-md/tests/test_rule_date_formatting.py` to confirm all tests pass (GREEN).
- **TDD REFACTOR — Post-GREEN Code Quality Review:**
  - Ensure helper functions (`_parse_date_metadata_line()`, `_is_valid_iso_date()`, `_is_date_placeholder()`) are clean, well-typed, and have Google-style docstrings.
  - Confirm zero regressions across existing `check-md` tests and 90%+ coverage on new detection code.

### Testing

- Run `pytest check-md/tests/test_rule_date_formatting.py -v` (RED before implementation, GREEN after).
- Run `pytest check-md/tests/ --cov=check_md.rules --cov-report=term-missing` to confirm zero regressions and 90%+ coverage on new logic.

### Success Criteria

- [ ] `RuleDateFormatting` (`MD-DATE-001`) validates all seven metadata date labels in `**Label:**`, `**Label**:`, and plain `Label:` formats (with or without `<br>`).
- [ ] Valid ISO 8601 dates, leap days, template placeholders, code blocks, and mid-sentence prose produce zero false positives.
- [ ] Non-ISO formats, partial/annotated dates, and invalid Gregorian calendar dates are flagged with clear `MD-DATE-001` diagnostics.
- [ ] Phase 1 unit tests pass with 90%+ coverage on new code.

### Explicitly Deferred

- Unambiguous date parsing, `fix_violation()`, and `FileFixer` convergence for non-auto-fixable violations (Phase 2).
- `.check-md.yml` registration (`iso-date-format`), `get_all_rules()` registration, CLI integration tests, `check-md/README.md`, `GEMINI.md`, and workspace date cleanup (Phase 3).

**Rationale:** Building and stress-testing metadata header extraction and ISO 8601 calendar validation before registering the rule globally ensures zero false positives on templates and prose and establishes a single shared line parser for Phase 2's auto-fixer.

---

## Phase 2: Safe Ambiguity-Aware Auto-Fix and `FileFixer` Convergence (`rules.py`, `models.py`, `fixer.py`)

### Goals

- Implement stdlib-only unambiguous date parsing and `RuleDateFormatting.fix_violation()` to rewrite unambiguous alternative date formats to `YYYY-MM-DD` while preserving label syntax, spacing, trailing `<br>` tags, and line endings.
- Refuse to guess on ambiguous numeric dates (e.g., `01/02/2026`), partial/annotated dates, and invalid calendar dates, emitting clear manual-correction hints.
- Update `Violation` (`auto_fixable: bool = True`) and `FileFixer._should_continue_fixing()` so intentionally non-auto-fixable violations converge cleanly in `FixStrategy.AGGRESSIVE` mode without raising `RuntimeError`, while still raising `RuntimeError` if an `auto_fixable=True` violation fails to fix.

### Approach

- **TDD RED — Add Failing Auto-Fix & Fixer Convergence Tests (`check-md/tests/test_rule_date_formatting.py`, `check-md/tests/test_fixer.py`):**
  - `test_rule_date_formatting.py`:
    - Natural-language English conversions: `August 27, 2026` -> `2026-08-27`, `Thursday, August 27, 2026` -> `2026-08-27`, `Aug 27, 2026` -> `2026-08-27`, `Aug. 27, 2026` -> `2026-08-27`, `27 August 2026` -> `2026-08-27`, `27-Aug-2026` -> `2026-08-27`, `August 27th, 2026` -> `2026-08-27`, `1st Jan 2026` -> `2026-01-01`.
    - Unambiguous numeric conversions: `2026/08/27` -> `2026-08-27`, `2026.08.27` -> `2026-08-27`, `2026-8-7` -> `2026-08-07`, `08/27/2026` -> `2026-08-27`, `27-08-2026` -> `2026-08-27`, `27/08/2026` -> `2026-08-27`, `05/05/2026` -> `2026-05-05`.
    - Formatting preservation: `**Date:**`, `**Date**:`, plain `Date:`, trailing `<br>` / `<br />`, CRLF (`\r\n`), LF (`\n`), and no trailing newline.
    - Refusal to guess (lines remain byte-identical, `violation.auto_fixable is False`): `01/02/2026`, `02-01-2026`, `12/11/2026`, `October 2025`, `October 2025 (updated 2025-11-07)`, `2026-02-30`, `February 30, 2026`, `TBD`.
    - Idempotency: fixing an already-fixed line produces zero changes and zero violations.
  - `test_fixer.py`:
    - `FileFixer` with `RuleDateFormatting` in `CONSERVATIVE` and `AGGRESSIVE` modes + `preview_fixes()`:
      - Unambiguous non-ISO dates are fixed in one pass and previewed cleanly.
      - Ambiguous/unfixable date (`**Date:** 01/02/2026`) is left unmodified in both `CONSERVATIVE` and `AGGRESSIVE` modes without raising `RuntimeError` (and does not appear as a bogus modification in `preview_fixes()`).
      - Mixed file containing an ADR-002 Rule 1/Rule 3 cascade, an unambiguous date (`August 23, 2026`), and an ambiguous date (`01/02/2026`) in `AGGRESSIVE` mode fixes the cascade and unambiguous date cleanly and stops without `RuntimeError` while leaving the ambiguous date untouched.
      - Broken fixable rule (`auto_fixable=True` violation that `fix_violation()` fails to change) still raises `RuntimeError` in `AGGRESSIVE` mode (preserving existing safeguard).
  - Run `pytest check-md/tests/test_rule_date_formatting.py check-md/tests/test_fixer.py` to confirm failure (RED).
- **TDD GREEN — Implement Safe Date Parser, `fix_violation()`, and `FileFixer` Convergence:**
  - `check-md/src/check_md/models.py`:
    - Add optional `auto_fixable: bool = True` attribute to `Violation` (fully backward-compatible default).
  - `check-md/src/check_md/rules.py`:
    - Implement `_try_parse_unambiguous_date(raw_value: str) -> str | None` using `re` and `datetime.date`:
      - Normalize whitespace and handle English month names/abbreviations (with optional weekday prefix and optional ordinal suffix `st`/`nd`/`rd`/`th`), validating via `datetime.date(year, month, day)`.
      - Handle year-first numeric dates (`YYYY/M/D`, `YYYY.M.D`, `YYYY-M-D`).
      - Handle `A/B/YYYY`, `A-B-YYYY`, `A.B.YYYY` only when either `A > 12` (so `A` is day and `B` is month), `B > 12` (so `B` is day and `A` is month), or `A == B` (unambiguous same-number month/day), validating the resulting `datetime.date`.
      - Return `None` for all ambiguous (`A <= 12`, `B <= 12`, `A != B`), partial, annotated, or invalid calendar dates.
    - Use `_try_parse_unambiguous_date()` inside `RuleDateFormatting.check_line()` / `check_file()` to set `auto_fixable=True` with `fix_hint=f"Replace with ISO 8601 date: {parsed}"` when safely parseable, or `auto_fixable=False` with a clear manual-correction `fix_hint` (explicitly calling out ambiguity when applicable) when not safely parseable.
    - Implement `RuleDateFormatting.fix_violation()` reusing `_parse_date_metadata_line()` and `_try_parse_unambiguous_date()` so detection and auto-fix share one source of truth, preserving line endings and trailing `<br>` verbatim.
  - `check-md/src/check_md/fixer.py`:
    - Update `_should_continue_fixing()` so when `fixed_count == 0` (or when only non-auto-fixable violations remain after a pass): if `all(not v.auto_fixable for v in result.violations)`, return `(False, result)` cleanly; otherwise preserve the existing `RuntimeError` safeguard.
  - Run `pytest` to confirm all auto-fix and fixer tests pass (GREEN).
- **TDD REFACTOR — Post-GREEN Code Quality Review:**
  - Review date parsing edge cases (case-insensitivity of months/weekdays, period after abbreviated month like `Aug.`, 2-digit years refused as ambiguous, out-of-range line indices in `fix_violation()`).
  - Verify docstrings, type hints, and 90%+ coverage across `rules.py`, `models.py`, and `fixer.py`.

### Dependencies

- Depends on Phase 1 completion, human review, and commit.

### Testing

- Run `pytest check-md/tests/test_rule_date_formatting.py check-md/tests/test_fixer.py -v` (RED before implementation, GREEN after).
- Run `pytest check-md/tests/ --cov=check_md --cov-report=term-missing` to confirm cumulative coverage stays at 90%+.

### Success Criteria

- [ ] `fix_violation()` safely and idempotently converts unambiguous natural-language and numeric dates to `YYYY-MM-DD`, preserving label syntax, trailing `<br>`, and line endings.
- [ ] Ambiguous numeric dates, incomplete/annotated dates, and invalid calendar dates are left unmodified (`auto_fixable=False`) with clear manual-correction hints.
- [ ] `FileFixer` converges cleanly in both `CONSERVATIVE` and `AGGRESSIVE` modes on files with ambiguous dates (alone or mixed with fixable violations), while preserving `RuntimeError` detection for broken `auto_fixable=True` rules.
- [ ] All Phase 2 tests pass with 90%+ coverage.

### Explicitly Deferred

- `.check-md.yml` mapping (`iso-date-format`), global registration in `get_all_rules()`, CLI end-to-end tests, `check-md/README.md`, `GEMINI.md` local guidance update, and workspace compliance fixes (Phase 3).

**Rationale:** Solving `FileFixer` convergence on intentionally unfixable ambiguous dates cleanly before global registration guarantees `--fix` and `--fix-strategy aggressive` are safe across every real-world Markdown file.

---

## Phase 3: Configuration, Global Registration, Local Guidance (`GEMINI.md`), Workspace Compliance, and Documentation

### Goals

- Register `"MD-DATE-001": "iso-date-format"` in `config.py` and `RuleDateFormatting()` in `get_all_rules()` so `MD-DATE-001` is active across `MarkdownChecker`, `FileFixer`, compliance scoring (`--report`), and all CLI output formats.
- Add comprehensive config, severity, checker, ignore-comment, and end-to-end CLI integration tests.
- Update `check-md/README.md` with complete `MD-DATE-001` documentation.
- Update `GEMINI.md` with the repo-local rule requiring AI agents to move the corresponding GitHub issue to **In Progress** on the **LEAP Development** project board during `/leap-start` (and update `GEMINI.md`'s rule-count summary).
- Run `check-md` across the entire LEAP repository, resolve any non-compliant date metadata headers, and verify `pytest` (90%+ coverage) and `scripts/run-all-checks.sh` pass cleanly.

### Approach

- **TDD RED — Add Failing Config, Severity, Checker, Ignore-Comment, and End-to-End CLI Tests:**
  - `check-md/tests/test_config.py`:
    - `MD-DATE-001` mapped to `iso-date-format` in `RULE_KEY_MAP`; verify `is_rule_enabled()` and `get_rule_severity()` work via both `iso-date-format` and `MD-DATE-001` (dict config and boolean shorthand `iso-date-format: false`).
    - Default severity of `MD-DATE-001` is `"error"`; explicit `severity: warning` and `severity: info` override cleanly.
  - `check-md/tests/test_rule_severity.py`:
    - Verify `MD-DATE-001` defaults to `Severity.ERROR` alongside ADR-002 Rules 1–5 (while `MD-MATH-001` stays `Severity.WARNING`) and supports `error`, `warning`, and `info` overrides.
  - `check-md/tests/test_checker.py` and `check-md/tests/test_ignore_comments.py`:
    - Verify `MarkdownChecker()` includes `MD-DATE-001` at `Severity.ERROR`, honors `.check-md.yml` enablement/severity, and respects `<!-- check-md-ignore -->`, `<!-- check-md-ignore-next -->`, and `<!-- check-md-ignore-begin -->` / `<!-- check-md-ignore-end -->`.
  - `check-md/tests/test_cli.py`:
    - Isolated `tmp_path` + `monkeypatch.chdir(tmp_path)` end-to-end CLI tests covering:
      - Non-compliant date emits `[MD-DATE-001]` at `ERROR` and exits `1` (verified across `text`, `json`, and `github` output formats).
      - `.check-md.yml` with `iso-date-format: { enabled: false }` exits `0`; `severity: warning` reports warning and exits `0`.
      - End-to-end `--fix`, `--fix --dry-run`, and `--fix-strategy aggressive` with both auto-fixable (`August 27, 2026`) and ambiguous (`01/02/2026`) dates.
      - End-to-end `--report` scoring reflects `MD-DATE-001` violations.
  - Run `pytest` on the updated test files to confirm failure (RED).
- **TDD GREEN — Wire Registration, Update Documentation & `GEMINI.md`, and Clean Workspace Dates:**
  - `check-md/src/check_md/config.py`:
    - Add `"MD-DATE-001": "iso-date-format"` to `RULE_KEY_MAP`.
  - `check-md/src/check_md/rules.py`:
    - Register `RuleDateFormatting()` in `get_all_rules()`.
  - `check-md/README.md`:
    - Update the Features list to include `MD-DATE-001`, add a dedicated `### MD-DATE-001: ISO 8601 Date Formatting` section under `## Rules` (supported labels, ❌/✅ examples, safe vs. ambiguous `--fix` behavior, ADR-003 reference), and add `iso-date-format` to the `.check-md.yml` configuration example.
  - `GEMINI.md`:
    - Add a concise, clear rule under `## AI Workspace Skills & Phase Gating` (or a dedicated `### GitHub Project Board Synchronization` subsection) instructing agents to move the corresponding GitHub issue to the **In Progress** column on the **LEAP Development** project board (`blunderstone` org Project #1) whenever starting work via `/leap-start`, including the `gh project item-edit` workflow note and reference to `kb/guide-github-project-management.md`.
    - Update `GEMINI.md`'s `check-md` summary line so it no longer hardcodes "five LEAP documentation rules".
  - Run `check-md` across the entire LEAP repository to identify any existing non-compliant date headers (such as `kb/best-practices-agent-sessions.md` and `kb/guide-methodology.md`), normalize them to ISO 8601 (or add `<!-- check-md-ignore -->` only where intentionally illustrating non-compliant formats), and verify zero workspace errors.
  - Run `pytest check-md/tests/` to confirm all tests pass (GREEN).
- **TDD REFACTOR & Full Repository Verification:**
  - Audit all modified Python files (`rules.py`, `models.py`, `fixer.py`, `config.py`) for cohesion, docstrings, type annotations, and clean formatting (`ruff`/`mypy` if available).
  - Run `pytest check-md/tests/ --cov=check_md --cov-branch --cov-report=term-missing` and verify 90%+ coverage.
  - Run `scripts/run-all-checks.sh` (including workspace-wide `check-md`, `pytest`, and all shell/Python script tests) and verify zero failures.

### Dependencies

- Depends on Phase 2 completion, human review, and commit.

### Testing

- Run `pytest check-md/tests/test_config.py check-md/tests/test_rule_severity.py check-md/tests/test_checker.py check-md/tests/test_ignore_comments.py check-md/tests/test_cli.py -v` (RED before implementation, GREEN after).
- Run `pytest check-md/tests/ --cov=check_md --cov-branch --cov-report=term-missing` (verify 90%+ coverage).
- Run `scripts/run-all-checks.sh` (verify full repo Markdown validation, Python tests, and shell tests pass with zero failures).

### Success Criteria

- [ ] `MD-DATE-001` is registered in `get_all_rules()` and mapped to `iso-date-format` in `config.py`'s `RULE_KEY_MAP`.
- [ ] All config, severity, checker, ignore-comment, and end-to-end CLI integration tests pass across `text`, `json`, `github`, `--fix`, `--dry-run`, `--fix-strategy aggressive`, and `--report`.
- [ ] `check-md/README.md` accurately documents `MD-DATE-001` and its `.check-md.yml` configuration.
- [ ] `GEMINI.md` documents the repo-local `/leap-start` GitHub Project board **In Progress** rule and passes `check-md`.
- [ ] Code coverage meets or exceeds 90%, and `scripts/run-all-checks.sh` (including workspace-wide `check-md`) passes with zero failures.

### Explicitly Deferred

- Out-of-scope items documented in `goals.md` (per-rule inline ignore comment syntax, harmonizing legacy `Rule 1`–`Rule 5` IDs tracked in [#91](https://github.com/blunderstone/leap/issues/91), free-form inline prose dates, ISO 8601 time-of-day timestamps, and changes to `.skills/leap-start/SKILL.md`).

**Rationale:** Completing registration, end-to-end CLI tests, documentation, `GEMINI.md` local guidance, and workspace-wide validation together ensures the entire repository and test suite are green before transitioning to `leap-finish`.

---

## Risk Mitigation

### Risk 1: False Positives on Templates, Code Blocks, or Prose

Naive regexes matching `Date:` or `Updated:` could fire on canonical template placeholders (`[YYYY-MM-DD]`, `[Date]`), code-block examples, or narrative sentences containing `Date:` or `Created:`.

#### Mitigation

Restrict matching to start-of-line metadata header patterns (`**Label:**`, `**Label**:`, or plain `Label:`), skip fenced and indented code blocks using CommonMark-aware state tracking, ignore standard placeholder forms, and verify against the entire LEAP repository in Phase 3.

### Risk 2: Mis-Parsing Ambiguous Numeric Dates During `--fix`

Guessing between `MM/DD/YYYY` and `DD/MM/YYYY` for inputs like `01/02/2026` could silently corrupt document dates.

#### Mitigation

Only auto-convert numeric day/month dates when one of the first two components is strictly `> 12` (or both components are equal) and the resulting calendar date is valid. Leave all ambiguous, partial, or invalid dates untouched and emit an explicit manual-correction hint.

### Risk 3: `FileFixer` `RuntimeError` on Unfixable Ambiguous Dates in Aggressive Mode

`FileFixer._should_continue_fixing()` currently raises `RuntimeError` whenever `fixed_count == 0` and any violations remain after a pass in `FixStrategy.AGGRESSIVE`.

#### Mitigation

Add a backward-compatible `auto_fixable: bool = True` flag to `Violation` and update `_should_continue_fixing()` in Phase 2 to terminate cleanly when all remaining violations are intentionally non-auto-fixable (`auto_fixable=False`), while retaining `RuntimeError` for broken `auto_fixable=True` rules.

---

## Decision Points

### After Phase 1

- Proceed to Phase 2 if all detection, placeholder, calendar-bound, and code-block isolation unit tests pass with 90%+ coverage.
- Reassess metadata line pattern strictness if edge cases around list-item metadata lines or YAML frontmatter reveal unexpected matches.

### After Phase 2

- Proceed to Phase 3 if `fix_violation()` is 100% idempotent, refuses all ambiguous/invalid dates, and `FileFixer` converges cleanly in both `CONSERVATIVE` and `AGGRESSIVE` modes.
- Reassess any borderline natural-language date formats if parser complexity grows unnecessarily.

### After Phase 3

- Transition to `leap-finish` once all unit/CLI tests, `check-md/README.md`, `GEMINI.md`, 90%+ coverage, and `scripts/run-all-checks.sh` pass with zero failures.

## Notes

- Tracking issue: [#41](https://github.com/blunderstone/leap/issues/41); rule naming aligned with [#91](https://github.com/blunderstone/leap/issues/91).
- Standard reference: [ADR leap-adr-003](../../../adr/leap-adr-003__standardize-date-formatting.md).
- Commit prefix conventions (per `GEMINI.md`):
  - Ephemeral files under `kb/feature/` must use `chore(workflow):` or `docs(workflow):` (never `feat` or `fix`).
  - `GEMINI.md` local guidance updates should use `docs(guidance):` or `chore(workflow):`.
  - Permanent `check-md` implementation changes committed during `leap-dev` should use `test(check-md):` / `feat(check-md):` / `refactor(check-md):` / `docs(check-md):`.
