# Check-MD Configuration Application (`rules:` & `scoring:`) Completion Summary

**Branch:** `faseidl/check-md-apply-config`<br>
**Base Branch:** `main`<br>
**Date:** 2026-12-02<br>
**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Tracking Issue:** Closes [#65](https://github.com/blunderstone/leap/issues/65)

---

## Overview

This feature wires the `.check-md.yml` `rules:` and `scoring:` configuration sections end-to-end across `check-md`'s configuration parser, data models, rules, checker, fixer, and CLI. Previously, `CheckMdConfig` parsed all three top-level YAML sections (`rules:`, `scoring:`, `exclude:`), but `cli.py` only consumed `config.exclude`; rule enablement, rule severity, and project/module score thresholds were silently ignored.

With this change, consuming repositories can disable any of the five ADR-002 rules (via short keys `rule_1`–`rule_5` or full IDs `ADR-002-R1`–`ADR-002-R5`), downgrade any rule's severity to `warning` or `info` (reflected across text, JSON, GitHub Actions output, summary tallies, and exit codes), and enforce custom `scoring.minimum_project_score` and `scoring.minimum_module_score` gates in `--report` mode while preserving 100% backward compatibility when no `.check-md.yml` is present.

## What Changed

### High-Level Summary

- Hardened `CheckMdConfig` in `config.py` with centralized rule-key mapping for all five ADR-002 rules, safe handling of empty YAML sections, case-insensitive severity normalization with stderr fallback warnings, and float score thresholds.
- Added `Severity.INFO`, updated `Violation.__str__()`, and added `FileResult.info_count` in `models.py`; made all five rules in `rules.py` emit violations using configurable `self.severity`.
- Wired `CheckMdConfig` into `MarkdownChecker` and `FileFixer` via a shared `resolve_configured_rules()` helper so checking, conservative fixing, dry-run previewing, and aggressive multi-pass fixing all honor disabled rules and configured severities.
- Wired loaded config into every `MarkdownChecker` and `FileFixer` call site in `cli.py`, added `Severity.INFO` formatting and non-error exit code semantics, implemented `--min-score` > config > default (`80.0`) precedence, and enforced `scoring.minimum_module_score` per module in `--report` mode.
- Added 57 unit and end-to-end CLI integration tests exercising real `.check-md.yml` files and updated `check-md/README.md`.

### Detailed Changes

#### Phase 1 — Configuration Hardening, `Severity.INFO`, and Rule Severity

- `check-md/src/check_md/config.py`:
  - Centralized `RULE_KEY_MAP` covering `ADR-002-R1`–`ADR-002-R5` ↔ `rule_1`–`rule_5` and added `_resolve_rule_config()` to look up either mapped short keys or full rule IDs.
  - Added `DEFAULT_SEVERITY = "error"`, `VALID_SEVERITIES`, `DEFAULT_MINIMUM_PROJECT_SCORE = 80.0`, and `_normalize_severity()` for case-insensitive normalization and stderr warning + fallback to `"error"` on invalid severities.
  - Guarded `rules` and `scoring` parsing with `isinstance(..., dict)` so empty/null YAML sections load cleanly with defaults.
  - Widened `ScoringConfig` fields to `float` (`minimum_project_score: float = 80.0`, `minimum_module_score: float | None = None`).
- `check-md/src/check_md/models.py`:
  - Added `Severity.INFO = "info"`.
  - Updated `Violation.__str__()` to render `self.severity.value.upper()` (`ERROR`, `WARNING`, `INFO`).
  - Added `FileResult.info_count`.
- `check-md/src/check_md/rules.py`:
  - Added optional `severity: Severity = Severity.ERROR` parameter/attribute to `Rule.__init__()` and `Rule1SemanticHeadings`–`Rule5LabelValueSequences`.
  - Replaced hardcoded `Severity.ERROR` with `self.severity` across all six `Violation(...)` construction sites.

#### Phase 2 — Config-Driven Checking and Fixing

- `check-md/src/check_md/checker.py`:
  - Extracted `resolve_configured_rules(rules, config)` to filter disabled rules and apply configured `Severity` on shallow-copied rule instances without mutating caller-owned objects.
  - Added optional `config: CheckMdConfig | None = None` parameter to `MarkdownChecker.__init__()`.
- `check-md/src/check_md/fixer.py`:
  - Added optional `config: CheckMdConfig | None = None` parameter to `FileFixer.__init__()`, using `resolve_configured_rules(config=config)` to build `self.rules`.
  - Updated `_should_continue_fixing()` to re-check against the already-configured `self.rules.values()` so aggressive multi-pass fixing never re-enables disabled rules.

#### Phase 3 — CLI Wiring, Scoring Gates, and Documentation

- `check-md/src/check_md/cli.py`:
  - Deduplicated `find_config_file()` to delegate to `CheckMdConfig.find_config(Path.cwd())`.
  - Passed `config=config` into all `MarkdownChecker` (`--clean-backups`, main check) and `FileFixer` (`--clean-backups`, `--dry-run`, `--fix`/`--fix-strategy`) instantiations.
  - Added module-level `_SEVERITY_COLORS` (`RED`/`YELLOW`/`CYAN`) and `_GITHUB_ANNOTATION_LEVELS` (`error`/`warning`/`notice`) mappings and updated text summary tallies to append `, K info` when `K > 0`.
  - Updated non-report exit code check from `total_violations > 0` to `total_errors > 0`.
  - Changed `--min-score` default to `None` and extracted `_resolve_min_project_score()` and `_evaluate_score_thresholds()` to enforce CLI > config > `80.0` project threshold precedence and per-module `scoring.minimum_module_score` gating.
- `check-md/README.md`:
  - Added `rule_3` to the `.check-md.yml` example and documented rule enablement, severity exit-code behavior, and `--min-score` / `scoring` threshold rules.

### New Files

- `check-md/tests/test_rule_severity.py` - Unit tests verifying default `Severity.ERROR` and configurable `error`/`warning`/`info` severities across all six `Violation` sites in Rules 1–5.
- `kb/feature/faseidl/check-md-apply-config/goals.md` - Feature goals and acceptance criteria.
- `kb/feature/faseidl/check-md-apply-config/plan.md` - Three-phase TDD implementation plan.
- `kb/feature/faseidl/check-md-apply-config/completion-summary.md` - This completion summary.

### Modified Files

- `check-md/src/check_md/config.py` - Centralized all-5-rule mapping, config hardening, and default constants.
- `check-md/src/check_md/models.py` - Added `Severity.INFO`, updated `Violation.__str__()`, and added `FileResult.info_count`.
- `check-md/src/check_md/rules.py` - Configurable `Rule.severity` across `Rule1`–`Rule5`.
- `check-md/src/check_md/checker.py` - Added `resolve_configured_rules()` and `MarkdownChecker(config=...)`.
- `check-md/src/check_md/fixer.py` - Added `FileFixer(config=...)` and disabled-rule-safe multi-pass aggressive fixing.
- `check-md/src/check_md/cli.py` - End-to-end config wiring, `Severity.INFO` output/exit semantics, `--min-score` precedence, and per-module threshold gating.
- `check-md/README.md` - Updated `.check-md.yml` example and documented configuration and exit-code behavior.
- `check-md/tests/test_config.py` - Added 7 unit tests for all 5 rules, full rule IDs, empty sections, case-insensitive/invalid severities, and float thresholds.
- `check-md/tests/test_models.py` - Added 4 unit tests for `Severity.INFO`, `Violation.__str__()`, and `FileResult.info_count`.
- `check-md/tests/test_checker.py` - Added 12 unit tests for config-driven rule filtering, severities, and non-mutating explicit rules.
- `check-md/tests/test_fixer.py` - Added 3 unit tests for config-driven conservative preview/fix and aggressive multi-pass fixing.
- `check-md/tests/test_cli.py` - Added 12 formatter and end-to-end CLI integration tests exercising real `.check-md.yml` files.

### Deleted Files

- None.

## Key Implementation Details

### Non-Mutating Rule Configuration (`resolve_configured_rules`)

Sharing `resolve_configured_rules()` between `MarkdownChecker` and `FileFixer` ensures a single source of truth for rule enablement and severity assignment. Using `copy.copy(rule)` before assigning `configured_rule.severity` guarantees that callers passing explicit `Rule` instances alongside a `CheckMdConfig` never observe unexpected mutation of their rule objects, while `FileFixer._should_continue_fixing()` reuses its already-configured active rule set without redundant re-filtering on every aggressive pass.

### Distinguishing Explicit `--min-score` from Omitted Flag

Changing Typer's `--min-score` default from `80.0` to `None` enables exact three-tier precedence via `_resolve_min_project_score()`: an explicit `--min-score 80` overrides a configured `scoring.minimum_project_score: 95`, while omitting `--min-score` honors `.check-md.yml` and falls back to `DEFAULT_MINIMUM_PROJECT_SCORE` (`80.0`) when no config file is present.

### Architecture Changes

- Configuration flows cleanly downward: `cli.py` loads `CheckMdConfig` once and passes it into `MarkdownChecker` and `FileFixer`, which resolve active rules via `resolve_configured_rules()`. `rules.py` remains decoupled from `config.py` and YAML parsing.

## Testing

### Test Coverage

- **Statement Coverage:** 93% overall across `check-md` (target: 90%+)
  - `config.py`: 100% statements / 99% combined with branches
  - `models.py`: 100% statements / 100% combined with branches
  - `checker.py`: 100% statements / 100% combined with branches
  - `fixer.py`: 98% statements / 94% combined with branches
  - `rules.py`: 96% statements / 94% combined with branches
  - `scorer.py`: 100% statements / 100% combined with branches
  - `cli.py`: 83% statements / 79% combined with branches (up from 54%; 100% of newly introduced lines covered)
- **Combined Statement + Branch Coverage:** 90% overall across `check-md` (`--cov-branch`)

### Test Strategy

- Followed strict TDD (RED -> GREEN -> REFACTOR) with atomic human-gated commits across all three phases.
- Unit tests cover config loading/hardening (`test_config.py`), `Severity.INFO` and `FileResult.info_count` (`test_models.py`), all six rule violation call sites (`test_rule_severity.py`), `MarkdownChecker(config=...)` (`test_checker.py`), and conservative/aggressive `FileFixer(config=...)` (`test_fixer.py`).
- End-to-end CLI integration tests (`test_cli.py`) run `CliRunner` inside isolated `tmp_path` directories via `monkeypatch.chdir(tmp_path)` against real `.check-md.yml` files, covering the exact #65 reproduction scenario, all output formats (`text`, `json`, `github`), exit codes, `--min-score` precedence, per-module `minimum_module_score` failure/pass cases, `--fix-strategy aggressive`, and `--clean-backups`.

### Test Results

- Total `check-md` tests: 377 (up from 320 baseline)
- Passing: 377 (0 failures, 0 skipped)
- New tests added: 57
- Workspace-wide `scripts/run-all-checks.sh`: All 6 checks passed (`check-md` 112 files / 0 violations, `pytest` 377 passed, `install-skills` 14 passed, `setup-leap flags` passed, `QMD config` 55 passed, `assert-lib` 29 passed)

## Documentation

### Structured API Documentation

- Updated docstrings in `config.py`, `models.py`, `rules.py`, `checker.py`, `fixer.py`, and `cli.py` documenting `config` parameters, `Severity.INFO`, `resolve_configured_rules()`, exit-code semantics, and `--min-score` precedence.

### Usage Documentation

- Updated `check-md/README.md` with complete 5-rule `.check-md.yml` example, configuration behavior section, and updated exit-code documentation.

## Permanent Documentation Assessment

Evaluated feature documentation for insights requiring permanent preservation:

### Documentation Preserved

- Updated `check-md/README.md` (permanent tool documentation) with complete 5-rule `.check-md.yml` example, severity exit-code behavior, and scoring threshold precedence.
- No new ADRs or `kb/meta/` lesson documents were required — this feature completes wiring of previously specified `.check-md.yml` behavior without introducing new architectural standards.

## Breaking Changes

None. When no `.check-md.yml` is present (or an empty `.check-md.yml` is loaded), all five rules remain enabled at `Severity.ERROR`, `--min-score` falls back to `80.0`, no module threshold gate is applied, and all public Python constructors remain backward-compatible via optional default parameters.

## Migration Guide

No action required for existing users or Python API callers. Repositories that already ship a `.check-md.yml` with `rules:` or `scoring:` entries will now have those configured settings enforced automatically.

## Known Limitations

- Per-directory or multi-config inheritance (loading distinct `.check-md.yml` files per target subdirectory within a single invocation) is out of scope.
- Severity-weighted compliance scoring in `scorer.py` is out of scope; disabled rules emit zero violations and do not count against scores, while enabled rules count regardless of severity level.

## Future Work

- Optional `--config <path>` flag to load an explicit config file outside the upward directory search path.
- Optional `--strict` CLI flag to treat `warning` violations as non-zero exit failures in CI pipelines.

## Performance Impact

- Config resolution occurs once per CLI/checker invocation using module-level $O(1)$ lookup tables (`RULE_KEY_MAP`, `VALID_SEVERITIES`, `_SEVERITY_COLORS`, `_GITHUB_ANNOTATION_LEVELS`).
- Impact: Neutral (negligible overhead; full 377-test suite runs in ~1.3s).

## Related Issues

- Closes [#65](https://github.com/blunderstone/leap/issues/65): `check-md`: `.check-md.yml` `rules:` and `scoring:` configuration settings are parsed but never applied
- Related to [#64](https://github.com/blunderstone/leap/issues/64): `check-md` Rule 2 hard-wrapped list handling (resolved in #89)

## Verification Steps

1. Checkout the branch: `git checkout faseidl/check-md-apply-config`
2. Run the full `check-md` test suite with statement and branch coverage:
   `check-md/.venv/bin/pytest check-md/tests/ --cov=check_md --cov-branch --cov-report=term-missing`
3. Run the unified workspace verification suite:
   `bash scripts/run-all-checks.sh`
4. Verify Markdown compliance across the entire repository:
   `check-md`
