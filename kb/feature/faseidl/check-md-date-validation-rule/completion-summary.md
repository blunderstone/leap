# Check-MD Automated Date Validation Rule (`MD-DATE-001`) Completion Summary

**Branch:** `faseidl/check-md-date-validation-rule`<br>
**Base Branch:** `main`<br>
**Date:** 2026-12-03<br>
**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Tracking Issue:** Closes #41 (aligned with #91)

---

## Overview

Implemented `MD-DATE-001` (`iso-date-format`), an automated ISO 8601 (`YYYY-MM-DD`) metadata date validation and safe auto-fix rule in `check-md` enforcing [ADR leap-adr-003](../../../adr/leap-adr-003__standardize-date-formatting.md). Closes #41 while aligning rule naming and configuration slug conventions with #91.

`RuleDateFormatting` validates all seven canonical ADR-003 date metadata labels (`Date`, `Last Updated`, `Date Created`, `Date Started`, `Date Completed`, `Updated`, `Created`), ignores unpopulated template placeholders and code blocks, auto-converts unambiguous non-ISO date formats safely under `--fix` using Python's standard library only (`re`, `datetime`), and refuses to guess on ambiguous numeric dates (such as `01/02/2026`), partial/annotated dates, or invalid Gregorian calendar dates while converging cleanly in both `conservative` and `aggressive` `FileFixer` modes. Alongside the linter deliverable, this branch updates repository-local agent guidance in `GEMINI.md` to require moving active GitHub issues to **In Progress** on the **LEAP Development** project board during `/leap-start`, updates `check-md/README.md`, and normalizes the five non-ISO date metadata headers previously present in the workspace so `check-md` passes with zero errors across all 119 repository Markdown files.

## What Changed

### High-Level Summary

- Added `RuleDateFormatting` (`MD-DATE-001`, default `Severity.ERROR`) and stdlib-only metadata header parsing, Gregorian calendar validation, and ambiguity-aware auto-fix helpers in `check-md/src/check_md/rules.py`.
- Added backward-compatible `auto_fixable: bool = True` to `Violation` in `check-md/src/check_md/models.py` and updated `FileFixer._should_continue_fixing()` in `check-md/src/check_md/fixer.py` to terminate cleanly when only non-auto-fixable violations remain in `AGGRESSIVE` mode.
- Registered `"MD-DATE-001": "iso-date-format"` in `check-md/src/check_md/config.py`'s `RULE_KEY_MAP` and `RuleDateFormatting()` in `get_all_rules()`.
- Added 208 new unit and end-to-end integration tests across 7 test modules (660 total tests passing).
- Updated `check-md/README.md` with full `MD-DATE-001` / `iso-date-format` documentation and updated `GEMINI.md` with the repo-local `/leap-start` GitHub Project board **In Progress** rule.
- Normalized 5 legacy non-ISO metadata dates in `kb/` so workspace-wide `check-md` passes with zero errors.

### Detailed Changes

#### Detection & Auto-Fix Engine (`check-md/src/check_md/rules.py`)

- Defined `_DateMetadataMatch` and `_parse_date_metadata_line()` preserving the invariant `prefix + raw_value + suffix == original_line`, supporting `**Label:** value`, `**Label**: value`, and plain `Label: value` (including optional list bullets, YAML frontmatter keys, trailing `<br>`/`<br/>`/`<br />`, and LF/CRLF/no-newline endings).
- Implemented `_is_date_placeholder()` (skipping blank values and `[YYYY-MM-DD]`, `[Date]`, `<YYYY-MM-DD>`, `YYYY-MM-DD`) and `_is_valid_iso_date()` / `_format_calendar_date()` using `datetime.date` for exact Gregorian calendar and leap-year validation.
- Implemented `_try_parse_unambiguous_date()` and `_is_ambiguous_numeric_date()` for safe stdlib-only parsing of natural-language English dates (with optional weekday prefixes, abbreviated month periods, and ordinal day suffixes), year-first alternate-separator/unpadded numeric dates, and unambiguous 4-digit-year `DD/MM`/`MM/DD` numeric dates (strictly when one component is `> 12` or both are equal), while returning `None` on ambiguous, 2-digit-year, partial, annotated, or invalid dates.
- Implemented `RuleDateFormatting` with `check_line()`, CommonMark-aware `check_file()` (tracking backtick/tilde fenced code blocks including nested multi-character fences and 4-space/tab indented code blocks), `_build_diagnostic()`, and idempotent `fix_violation()`.
- Registered `RuleDateFormatting()` in `get_all_rules()`.

#### Fixer Convergence & Models (`check-md/src/check_md/models.py`, `check-md/src/check_md/fixer.py`)

- Added `auto_fixable: bool = True` to `Violation` (preserving full backward compatibility for existing callers and rules).
- Updated `FileFixer._should_continue_fixing()` to return `(False, result)` when all remaining violations have `auto_fixable=False`, avoiding spurious `RuntimeError` crashes in `FixStrategy.AGGRESSIVE` mode while retaining `RuntimeError` detection whenever a broken `auto_fixable=True` rule fails to modify lines.

#### Configuration (`check-md/src/check_md/config.py`)

- Mapped `"MD-DATE-001": "iso-date-format"` in `RULE_KEY_MAP`, enabling `.check-md.yml` configuration via either `iso-date-format` or `MD-DATE-001` (`enabled`, `severity`, and boolean shorthand) with default `error` severity.

#### Documentation, Local Guidance & Workspace Compliance

- Updated `check-md/README.md` with the `### MD-DATE-001: ISO 8601 Date Formatting` section, supported labels, ❌/✅ examples, safe vs. ambiguous `--fix` documentation, `.check-md.yml` example, and ADR-003 cross-link.
- Updated `GEMINI.md` with `### GitHub Project Board Synchronization` instructing agents to move the corresponding GitHub issue to **In Progress** on the **LEAP Development** board (`blunderstone` org Project #1) during `/leap-start`, and updated the `check-md` summary line.
- Normalized non-ISO metadata dates in `kb/best-practices-agent-sessions.md`, `kb/guide-methodology.md`, and `kb/feature/faseidl/sequential-phase-gating/{goals,plan,completion-summary}.md`.

### New Files

- `check-md/tests/test_rule_date_formatting.py` - 189 unit tests covering metadata extraction, all 7 canonical labels/syntaxes, placeholders, code-block/prose isolation, invalid Gregorian calendar dates, safe unambiguous auto-fixes, formatting preservation, idempotency, and refusal to guess on ambiguous/partial/invalid dates.
- `kb/feature/faseidl/check-md-date-validation-rule/goals.md` - Feature goals and success criteria.
- `kb/feature/faseidl/check-md-date-validation-rule/plan.md` - Three-phase TDD implementation plan.
- `kb/feature/faseidl/check-md-date-validation-rule/completion-summary.md` - This completion summary.

### Modified Files

- `check-md/src/check_md/rules.py` - Added `RuleDateFormatting` (`MD-DATE-001`), metadata/date parsing helpers, auto-fix implementation, and `get_all_rules()` registration.
- `check-md/src/check_md/models.py` - Added `auto_fixable: bool = True` attribute to `Violation`.
- `check-md/src/check_md/fixer.py` - Updated `FileFixer._should_continue_fixing()` for clean convergence on non-auto-fixable violations.
- `check-md/src/check_md/config.py` - Added `"MD-DATE-001": "iso-date-format"` to `RULE_KEY_MAP`.
- `check-md/tests/test_fixer.py` - Added 6 `FileFixer` integration and convergence tests (`TestFileFixerDateFormatting`).
- `check-md/tests/test_config.py` - Added 3 `iso-date-format` / `MD-DATE-001` configuration tests.
- `check-md/tests/test_rule_severity.py` - Added `MD-DATE-001` default and override severity tests.
- `check-md/tests/test_checker.py` - Added default checker and config enablement/severity tests for `MD-DATE-001`.
- `check-md/tests/test_ignore_comments.py` - Added inline, next-line, and range ignore-comment suppression tests for `MD-DATE-001`.
- `check-md/tests/test_cli.py` - Added 4 end-to-end CLI tests (`TestCliDateFormattingRule`) covering `text`/`json`/`github`, `.check-md.yml`, `--fix`/`--dry-run`/`--fix-strategy aggressive`, and `--report`.
- `check-md/README.md` - Documented `MD-DATE-001` (`iso-date-format`) and ADR-003 support.
- `GEMINI.md` - Added `/leap-start` GitHub Project board **In Progress** synchronization rule and updated `check-md` summary.
- `kb/best-practices-agent-sessions.md` - Normalized `**Last Updated:**` to `2026-08-23`.
- `kb/guide-methodology.md` - Normalized `**Date:**` to `2025-11-07`.
- `kb/feature/faseidl/sequential-phase-gating/goals.md` - Normalized `**Date:**` to `2026-08-24`.
- `kb/feature/faseidl/sequential-phase-gating/plan.md` - Normalized `**Date:**` to `2026-08-24`.
- `kb/feature/faseidl/sequential-phase-gating/completion-summary.md` - Normalized `**Date:**` to `2026-08-24`.

### Deleted Files

- None.

## Key Implementation Details

### Single-Source-of-Truth Metadata Line Parser

`_parse_date_metadata_line()` splits every canonical date header into `(prefix, label, raw_value, suffix)` such that `prefix + raw_value + suffix == original_line`. Both detection (`check_line()`) and auto-fix (`fix_violation()`) consume this exact structure, guaranteeing that auto-fix preserves bold/plain label markup (`**Date:**`, `**Date**:`, `Date:`), indentation, list markers, spacing, `<br>` tags, and LF/CRLF/no-newline endings verbatim.

### Explicit `auto_fixable` Convergence Flag

Rather than guessing on ambiguous numeric dates (`01/02/2026`) or weakening `FileFixer`'s bug-detection `RuntimeError` in `FixStrategy.AGGRESSIVE` mode, `Violation.auto_fixable` distinguishes intentionally manual-only diagnostics from broken fixers. `FileFixer._should_continue_fixing()` exits cleanly once only `auto_fixable=False` violations remain, while continuing to raise `RuntimeError` if an `auto_fixable=True` violation fails to mutate the file.

### Zero External Dependencies & Rule Naming Harmonization

All parsing and Gregorian calendar validation uses Python's standard library (`re` and `datetime.date`) with pre-compiled module-level regexes. Following #91, the rule adopts the domain-prefixed `MD-DATE-001` ID and `iso-date-format` config slug directly without introducing a legacy `Rule 6` / `rule_6` alias.

### Architecture Changes

- Extended `Violation` with an optional `auto_fixable: bool = True` flag so any current or future lint rule can safely emit non-auto-fixable diagnostics compatible with multi-pass `AGGRESSIVE` fixing.

## Testing

### Test Coverage

- **Overall `check-md` Package:** 94% statement coverage / 92% branch coverage (target: 90%+)
- **Modified Modules (Statement / Branch):**
  - `check_md/models.py`: **100% / 100%**
  - `check_md/checker.py`: **100% / 100%**
  - `check_md/config.py`: **99% / 98%**
  - `check_md/fixer.py`: **99% / 97%**
  - `check_md/rules.py`: **96% / 95%**

### Test Strategy

- **Unit Tests:** Parametrized tests across all 7 labels, 3 label syntaxes, trailing `<br>` variants, leap years, placeholders, code blocks (backtick/tilde/nested/indented), mid-sentence prose, natural-language English dates, unambiguous numeric dates, ambiguous numeric/2-digit-year dates, partial/annotated dates, invalid Gregorian dates, idempotency, and out-of-range line bounds.
- **Integration Tests:** Config loading (`iso-date-format` and `MD-DATE-001`), rule severity overrides, `MarkdownChecker` defaults, `<!-- check-md-ignore* -->` comment suppression, `FileFixer` convergence in `CONSERVATIVE` and `AGGRESSIVE` modes, and isolated end-to-end CLI tests (`text`, `json`, `github`, `--fix`, `--dry-run`, `--fix-strategy aggressive`, `--report`).
- **Workspace Suite:** Executed `scripts/run-all-checks.sh` covering repository-wide `check-md`, `pytest`, `install-skills`, `setup-leap flags`, `QMD config` (55/55), and `assert-lib` (29/29).

### Test Results

- Total `check-md` pytest tests: **660**
- Passing: **660** (0 failures)
- New tests added: **208** (189 in `test_rule_date_formatting.py`, 6 in `test_fixer.py`, 4 in `test_cli.py`, 3 in `test_config.py`, 3 in `test_rule_severity.py`, 2 in `test_checker.py`, 1 in `test_ignore_comments.py`)
- Unified check runner (`scripts/run-all-checks.sh`): **6/6 checks passed** (`check-md` 0 errors across all repository Markdown files)

## Documentation

### Structured API Documentation

- `check-md/src/check_md/rules.py` - Google-style docstrings and full type annotations on `_DateMetadataMatch`, `_parse_date_metadata_line()`, `_is_date_placeholder()`, `_format_calendar_date()`, `_is_valid_iso_date()`, `_try_parse_unambiguous_date()`, `_is_ambiguous_numeric_date()`, and `RuleDateFormatting`.
- `check-md/src/check_md/models.py` - Documented `Violation.auto_fixable` attribute.

### Implementation Documentation

- `kb/feature/faseidl/check-md-date-validation-rule/goals.md` - Feature requirements, risk assessment, and success criteria.
- `kb/feature/faseidl/check-md-date-validation-rule/plan.md` - Three-phase TDD plan and decision points.

### Source Comments

- All public APIs have structured docstrings and type annotations.
- Inline comments document label ordering, CommonMark fence behavior, and `FileFixer` convergence invariants.

### Usage Documentation

- `check-md/README.md` - Added full `MD-DATE-001` rule documentation, examples, safe vs. ambiguous `--fix` guidance, `.check-md.yml` config example, and ADR-003 reference.
- `GEMINI.md` - Added repo-local `/leap-start` GitHub Project board **In Progress** synchronization guidance and updated the `check-md` rule summary.

## Permanent Documentation Assessment

### Documentation Preserved

- Updated `check-md/README.md` with permanent user-facing documentation for `MD-DATE-001` (`iso-date-format`) and its `.check-md.yml` configuration.
- Updated `GEMINI.md` with the permanent repository-local `/leap-start` GitHub Project board **In Progress** synchronization convention.
- No additional ADRs or meta-guides are required because ADR-003 (`kb/adr/leap-adr-003__standardize-date-formatting.md`) already records the ISO 8601 date standardization decision.

## Breaking Changes

None. `MD-DATE-001` is enabled by default at `Severity.ERROR` in alignment with ADR-003 and can be downgraded (`severity: warning`) or disabled (`enabled: false`) via `iso-date-format` or `MD-DATE-001` in `.check-md.yml`.

## Migration Guide

### For Users

1. Run `check-md` across your repository to detect any non-ISO metadata date headers.
2. Run `check-md --fix` to automatically convert unambiguous English and numeric dates to `YYYY-MM-DD`.
3. Manually update any remaining ambiguous numeric (e.g., `01/02/2026`), partial, or invalid dates flagged by `[MD-DATE-001]`, or configure `iso-date-format` in `.check-md.yml` if a gradual rollout (`severity: warning`) is desired.

### For Developers

No action required. `Violation.auto_fixable` defaults to `True`, preserving backward compatibility for all existing rules and tests.

## Known Limitations

- Validates only start-of-line metadata headers matching the seven canonical ADR-003 date labels (`Date`, `Last Updated`, `Date Created`, `Date Started`, `Date Completed`, `Updated`, `Created`); inline dates embedded inside free-form prose paragraphs or tables are intentionally out of scope.
- Enforces date-only ISO 8601 (`YYYY-MM-DD`) per ADR-003 rather than full timestamps with time-of-day or timezone offsets (`YYYY-MM-DDTHH:MM:SSZ`).

## Future Work

- Harmonizing legacy `Rule 1`–`Rule 5` (`ADR-002-R1`–`ADR-002-R5`) rule IDs and config keys (tracked separately in #91).
- Potential per-rule inline HTML ignore comment syntax across the `check-md` ignore engine if needed in the future.

## Performance Impact

- **Baseline performance:** Single-pass line scanning across repository Markdown files.
- **After changes:** Single-pass $O(n)$ line scanning using pre-compiled regular expressions; full workspace check across 119 Markdown files completes in under 1 second, and all 660 pytest tests run in ~2 seconds.
- **Impact:** Neutral (negligible overhead).

## Related Issues

- Closes #41: Add automated ISO 8601 date validation linter rule (`MD-DATE-001`) to `check-md` per ADR-003.
- Related to #91: Rule ID and `.check-md.yml` slug harmonization (`MD-DATE-001` / `iso-date-format`).

## Verification Steps

1. Checkout the branch: `git checkout faseidl/check-md-date-validation-rule`
2. Run unit & integration tests with branch coverage: `check-md/.venv/bin/pytest check-md/tests/ --cov=check_md --cov-branch --cov-report=term-missing`
3. Run workspace-wide Markdown linter: `check-md/.venv/bin/check-md`
4. Run all workspace checks: `PATH="$PWD/check-md/.venv/bin:$PATH" bash scripts/run-all-checks.sh`
5. Verify CLI behavior manually on sample files with `--fix --dry-run`, `--fix`, `--fix-strategy aggressive`, `--format json`, `--format github`, and `--report`.
