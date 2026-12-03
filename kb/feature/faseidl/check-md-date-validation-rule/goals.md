# Check-MD Automated Date Validation Rule (`MD-DATE-001`) Goals

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-03<br>
**Tracking Issue:** [#41](https://github.com/blunderstone/leap/issues/41) (aligned with [#91](https://github.com/blunderstone/leap/issues/91))

---

## Quick Summary

Add an automated ISO 8601 (`YYYY-MM-DD`) date validation linter rule (`MD-DATE-001` / `iso-date-format`) with safe `--fix` auto-correction to `check-md` per ADR 003, and update repository-local agent guidance (`GEMINI.md`) with a rule to move a GitHub issue to **In Progress** on the project board when running `/leap-start`.

## Executive Summary

As ratified in [ADR leap-adr-003](../../../adr/leap-adr-003__standardize-date-formatting.md), all populated dates and timestamps across LEAP documentation templates, metadata headers, and active feature documents must strictly adhere to the ISO 8601 format (`YYYY-MM-DD`). Currently, `check-md` enforces ADR-002 Rules 1–5 and `MD-MATH-001`, but has no automated rule to detect or fix non-compliant dates (such as `August 23, 2026`, `Thursday, August 27, 2026`, `08/27/2026`, or `27-08-2026`). As a result, regional ambiguity and inconsistent date formatting can slip into guides and feature documentation unnoticed.

Implementing `MD-DATE-001` (`iso-date-format`) in `check-md` closes this gap by validating metadata date fields across Markdown files, safely auto-converting unambiguous alternative date formats under `--fix`, and refusing to guess on ambiguous inputs so authors fix them manually. Following the harmonized rule naming direction in [#91](https://github.com/blunderstone/leap/issues/91), this rule adopts the domain-prefixed `MD-DATE-001` canonical ID and concise kebab-case `.check-md.yml` slug (`iso-date-format`) directly rather than introducing a legacy `Rule 6` / `rule_6` alias. Alongside this tooling deliverable, this feature branch also updates our repository-local agent conventions in `GEMINI.md` so AI agents consistently move the associated GitHub issue to **In Progress** on the **LEAP Development** project board whenever starting work via `/leap-start`.

## Risk and Complexity Assessment

**Overall Risk:** MEDIUM

Adding a new enabled-by-default `Severity.ERROR` rule runs against every Markdown file in the repository (including `scripts/run-all-checks.sh`) and across downstream LEAP projects. The main risks are: (1) false positives on template placeholders (`[YYYY-MM-DD]`, `[Date]`), prose lines that happen to contain words like `Date:` or `Updated:`, or examples inside code blocks; (2) silent data corruption if `--fix` guesses wrong on ambiguous numeric dates like `01/02/2026`; and (3) `FileFixer` convergence issues in `aggressive` mode when an intentionally unfixable ambiguous date remains after a fix pass. Strict placeholder/code-block exclusions, conservative parsing, and verifying `FileFixer` convergence mitigate these risks.

**Overall Complexity:** LOW-MEDIUM

Line-level metadata header matching and ISO 8601 date validation are straightforward, but safe date parsing without external dependencies requires careful handling of month names, optional weekday prefixes, ordinal suffixes, trailing `<br>` tags, valid calendar bounds (including leap years), and explicit ambiguity detection (`MM/DD` vs `DD/MM`).

## Objectives

1. Implement `MD-DATE-001` (`iso-date-format`) in `check-md` to validate ISO 8601 (`YYYY-MM-DD`) formatting on Markdown date metadata headers per ADR 003.
2. Provide safe, idempotent `--fix` auto-correction for unambiguous alternative date formats while refusing to guess on ambiguous or incomplete dates.
3. Integrate `MD-DATE-001` cleanly with `.check-md.yml` configuration, existing `check-md` ignore comments, `FileFixer` convergence, compliance scoring (`--report`), and all CLI output formats (`text`, `json`, `github`).
4. Verify that running `check-md` and `scripts/run-all-checks.sh` across the entire LEAP workspace passes cleanly with zero errors.
5. Update `GEMINI.md` with a local agent rule requiring AI agents to move the corresponding GitHub issue to **In Progress** on the **LEAP Development** project board when running `/leap-start`.

## Requirements

### Functional Requirements

- **REQ-1 (Rule Registration, Identity, and Configuration):**
  - Implement a new `Rule` subclass (`RuleDateFormatting`) in `check-md/src/check_md/rules.py` with canonical `rule_id="MD-DATE-001"` and default `severity=Severity.ERROR`.
  - Confirm `format_rule_id_for_display("MD-DATE-001")` and `Violation._format_rule_id("MD-DATE-001")` render cleanly as `[MD-DATE-001]` across CLI output without altering `Rule 1`–`Rule 5` or `MD-MATH-001`.
  - Register `RuleDateFormatting()` in `get_all_rules()` so it participates automatically in `MarkdownChecker`, `FileFixer`, compliance scoring (`--report`), and all CLI output formats (`text`, `json`, `github`).
  - Register `"MD-DATE-001": "iso-date-format"` in `config.py`'s `RULE_KEY_MAP` so `.check-md.yml` supports configuring the rule via either `iso-date-format` or `MD-DATE-001` (`enabled`, `severity`, or boolean shorthand).
- **REQ-2 (Metadata Field Detection & ISO 8601 Validation):**
  - Detect common Markdown metadata header lines representing dates or timestamps (outside fenced and indented code blocks), matching the following field labels (supporting `**Label:** value`, `**Label**: value`, and plain `Label: value` lines, with optional trailing `<br>`, `<br/>`, or `<br />` tags):
    - `Date:`
    - `Last Updated:`
    - `Date Created:`
    - `Date Started:`
    - `Date Completed:`
    - `Updated:`
    - `Created:`
  - Ignore unpopulated template placeholders (such as `[YYYY-MM-DD]`, `[Date]`, `<YYYY-MM-DD>`, `YYYY-MM-DD`, or empty values) so canonical templates do not trigger violations.
  - Validate that every populated date value strictly matches `YYYY-MM-DD` and is a valid Gregorian calendar date (e.g., `2026-08-27` passes; `2026-02-30` and `2026-13-01` fail).
  - Flag any non-compliant date value (e.g., `Thursday, August 27, 2026`, `August 27, 2026`, `08/27/2026`, `27-08-2026`, `2026/08/27`, `October 2025`) with a clear `Violation` message and actionable `fix_hint`.
- **REQ-3 (Safe Auto-Fix Capability under `--fix`):**
  - Override `fix_violation()` to rewrite unambiguous non-compliant date values to `YYYY-MM-DD` while preserving the original label syntax (`**Date:**`, `**Date**:`, or `Date:`), indentation, spacing, and any trailing `<br>` tag.
  - Support safe auto-conversion for unambiguous formats:
    - Natural-language English dates with full or abbreviated month names and optional weekday prefixes or ordinal day suffixes (e.g., `August 27, 2026`, `Thursday, August 27, 2026`, `Aug 27, 2026`, `27 August 2026`, `27-Aug-2026`, `August 27th, 2026`).
    - Year-first numeric dates with alternate separators or unpadded single-digit month/day (e.g., `2026/08/27`, `2026.08.27`, `2026-8-7`).
    - Day/month numeric dates (`MM/DD/YYYY`, `DD/MM/YYYY`, `DD-MM-YYYY`, `MM-DD-YYYY`, `DD.MM.YYYY`) **only when unambiguous** — i.e., one of the first two components is strictly greater than 12 so month vs. day cannot be confused (e.g., `08/27/2026` → `2026-08-27`, `27-08-2026` → `2026-08-27`), or both components are equal (e.g., `05/05/2026` → `2026-05-05`).
  - **Refuse to guess on ambiguous, incomplete, or invalid dates:** Leave lines containing ambiguous numeric dates (e.g., `01/02/2026`, `02-01-2026` where both values are `<= 12` and distinct), partial dates (e.g., `October 2025`), annotated values, or invalid calendar dates (e.g., `2026-02-30`) unmodified during `--fix`, emitting a clear message instructing manual correction.
  - Ensure `fix_violation()` is idempotent and that `FileFixer` converges cleanly in both `FixStrategy.CONSERVATIVE` and `FixStrategy.AGGRESSIVE` modes without infinite loops or `RuntimeError` when an unfixable date violation remains.
- **REQ-4 (Ignore Comments & Code-Block Isolation):**
  - Never flag or modify lines inside fenced code blocks (`` ``` `` / `~~~` and longer fences) or indented code blocks.
  - Honor all existing `check-md` HTML ignore comments (`<!-- check-md-ignore -->`, `<!-- check-md-ignore-next -->`, `<!-- check-md-ignore-begin -->`, `<!-- check-md-ignore-end -->`) via `build_ignore_set()`.
- **REQ-5 (Workspace Validation & Cleanliness):**
  - Run `check-md` across the entire LEAP repository after implementing `MD-DATE-001`, updating any non-compliant date metadata headers (or adding ignore comments only where intentionally demonstrating bad formats) so `check-md` and `scripts/run-all-checks.sh` pass with zero errors.
- **REQ-6 (Local Agent Guidance Rule in `GEMINI.md`):**
  - Add a clear rule in `GEMINI.md` instructing AI agents that whenever starting work on a GitHub issue via `/leap-start`, they must move that issue to the **In Progress** column on the **LEAP Development** GitHub Project board (including concise `gh` workflow guidance or reference to `kb/guide-github-project-management.md`).
  - Keep `GEMINI.md` itself 100% compliant with `check-md` (including `MD-DATE-001`).

### Non-Functional Requirements

- **No New External Dependencies:** Implement all date validation and parsing using Python's standard library (`re`, `datetime`) without adding third-party packages like `python-dateutil`.
- **Performance:** Single-pass $O(n)$ line scanning using pre-compiled regular expressions so checking large documentation trees introduces negligible overhead.
- **Backward Compatibility:** Preserve all existing public Python APIs (`Rule`, `MarkdownChecker`, `FileFixer`, `CheckMdConfig`, `get_all_rules()`) and keep `ADR-002-R1`–`ADR-002-R5` and `MD-MATH-001` behavior unchanged.
- **Maintainability:** Encapsulate date metadata extraction, calendar validation, and unambiguous date parsing in clean, well-typed, well-documented helper functions so detection and auto-fix share a single source of truth.

### Testing Requirements

- **Coverage Target:** Achieve 90%+ statement and branch coverage across new and modified code in `rules.py`, `config.py`, `fixer.py`, and `checker.py`.
- **Unit Tests (`check-md/tests/test_rule_date_formatting.py`):**
  - All seven supported metadata labels (`Date`, `Last Updated`, `Date Created`, `Date Started`, `Date Completed`, `Updated`, `Created`) in `**Label:**`, `**Label**:`, and plain `Label:` formats, with and without trailing `<br>` tags.
  - Valid ISO 8601 dates (including leap day `2024-02-29`) and valid template placeholders (`[YYYY-MM-DD]`, `[Date]`, `<YYYY-MM-DD>`, `YYYY-MM-DD`).
  - Non-compliant formats: natural-language English dates (with/without weekday, full/abbreviated months, day-first/month-first, ordinals), numeric formats (`08/27/2026`, `27-08-2026`, `2026/08/27`, `2026-8-7`), ambiguous numeric formats (`01/02/2026`, `02-01-2026`), partial/annotated dates (`October 2025`, `October 2025 (updated 2025-11-07)`), and invalid calendar dates (`2026-02-30`, `2025-02-29`, `2026-13-01`).
  - Auto-fix tests: safe rewrites for unambiguous dates preserving label formatting and `<br>`, refusal to modify ambiguous/invalid/incomplete dates, idempotency on already-compliant files, and `FileFixer` convergence in both `conservative` and `aggressive` modes.
  - Ignored contexts: fenced code blocks, indented code blocks, inline prose sentences not matching metadata headers, and existing `check-md-ignore*` HTML comments.
- **Config, Checker, & CLI Integration Tests (`test_config.py`, `test_checker.py`, `test_fixer.py`, `test_cli.py`, `test_ignore_comments.py`):**
  - Enabling/disabling and overriding severity via `.check-md.yml` (`iso-date-format` and `MD-DATE-001`).
  - End-to-end CLI check, `--fix`, `--fix --dry-run`, `--format text|json|github`, and `--report` output.
- **Workspace Verification:** Run `pytest` with coverage and `scripts/run-all-checks.sh` with zero failures.

### Documentation Requirements

- Add structured Google-style docstrings to `RuleDateFormatting` and all new helper functions/methods.
- Update `check-md/README.md` to document `MD-DATE-001` (`iso-date-format`), supported metadata labels, ❌/✅ examples, safe vs. ambiguous `--fix` behavior, and `.check-md.yml` configuration (`iso-date-format`).
- Update `GEMINI.md` to document the `/leap-start` GitHub project board **In Progress** rule (and update the brief `check-md` summary in `GEMINI.md` where it still references "five" rules).
- Ensure all feature workflow documents (`goals.md`, `plan.md`, `completion-summary.md`) pass `check-md` cleanly.

## Success Criteria

- [ ] `RuleDateFormatting` (`MD-DATE-001`) validates all seven metadata date labels (`Date`, `Last Updated`, `Date Created`, `Date Started`, `Date Completed`, `Updated`, `Created`) against strict ISO 8601 (`YYYY-MM-DD`) and valid calendar dates.
- [ ] Unpopulated template placeholders (`[YYYY-MM-DD]`, `[Date]`, `<YYYY-MM-DD>`, `YYYY-MM-DD`) and lines inside code blocks produce zero false positives.
- [ ] `--fix` safely and idempotently converts unambiguous alternative date formats (natural English, year-first alternate separators, and unambiguous `DD/MM`/`MM/DD` dates) to `YYYY-MM-DD` while preserving label formatting and trailing `<br>` tags.
- [ ] Ambiguous numeric dates (e.g., `01/02/2026`), incomplete dates (e.g., `October 2025`), and invalid calendar dates are flagged for manual correction without auto-modifying them, and `FileFixer` converges cleanly in both `conservative` and `aggressive` strategies.
- [ ] `.check-md.yml` supports configuring `MD-DATE-001` via `iso-date-format` or `MD-DATE-001` (`enabled`, `severity`, boolean shorthand), and all existing `check-md-ignore*` HTML comments suppress `MD-DATE-001` violations consistently.
- [ ] `GEMINI.md` includes a clear repo-local rule instructing agents to move the corresponding GitHub issue to **In Progress** on the **LEAP Development** project board during `/leap-start`.
- [ ] Code coverage meets or exceeds 90% for new and modified modules, `check-md/README.md` is updated, and `scripts/run-all-checks.sh` (including workspace-wide `check-md` and `pytest`) passes with zero failures.

## Constraints

- **No New External Dependencies:** Use Python 3.10+ standard library only (`re`, `datetime`).
- **Existing Ignore Comment Syntax:** Use `check-md`'s existing ignore comment directives (`<!-- check-md-ignore -->`, `<!-- check-md-ignore-next -->`, `<!-- check-md-ignore-begin -->`, `<!-- check-md-ignore-end -->`).
- **Local Guidance Scope:** Keep the GitHub board **In Progress** rule strictly in repository-local `GEMINI.md` (do not couple the generic `.skills/leap-start/SKILL.md` framework skill to GitHub Projects).
- **Conventional Commits:** Use non-release prefixes (`chore(workflow):` / `docs(workflow):`) for ephemeral `kb/feature/` drafts, `docs(guidance):` or `chore(workflow):` for `GEMINI.md` local guidance, and release-triggering prefixes (`feat(check-md):` / `fix(check-md):`) for `check-md` deliverables.

## Assumptions

- Canonical rule ID is `MD-DATE-001` with `.check-md.yml` slug `iso-date-format` and default severity `Severity.ERROR`, aligning with [#91](https://github.com/blunderstone/leap/issues/91) and avoiding introducing a legacy `Rule 6` / `rule_6` alias.
- `MD-DATE-001` automatically honors `check-md`'s existing `<!-- check-md-ignore* -->` comment directives; per-rule inline ignore comment syntax is not needed.
- Non-compliant historical dates currently present in workspace files (such as `kb/best-practices-agent-sessions.md` and `kb/guide-methodology.md`) will be normalized to ISO 8601 (or intentionally ignored where illustrative) so workspace-wide `check-md` passes cleanly.

## Out of Scope

- Adding per-rule inline HTML ignore comment syntax across the `check-md` ignore engine.
- Harmonizing legacy `Rule 1`–`Rule 5` (`ADR-002-R1`–`ADR-002-R5`) rule IDs and config keys (tracked separately in [#91](https://github.com/blunderstone/leap/issues/91)).
- Validating inline dates appearing arbitrarily inside free-form prose paragraphs or Markdown tables outside metadata headers.
- Enforcing ISO 8601 timestamps with time-of-day or timezone offsets (e.g., `YYYY-MM-DDTHH:MM:SSZ`); ADR 003 specifies date-only `YYYY-MM-DD`.
- Modifying the generic `.skills/leap-start/SKILL.md` skill or `kb/guide-github-project-management.md` for the GitHub Project board **In Progress** rule.
