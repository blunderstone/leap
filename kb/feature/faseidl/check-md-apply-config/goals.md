# Check-MD Configuration Application (`rules:` & `scoring:`) Goals

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-02<br>
**Tracking Issue:** [#65](https://github.com/blunderstone/leap/issues/65)

---

## Quick Summary

Wire the `.check-md.yml` `rules:` and `scoring:` configuration sections into `check-md`'s checker, fixer, models, and CLI so that rule enablement, rule severity, and project/module score thresholds actually take effect end-to-end.

## Executive Summary

`.check-md.yml` advertises three top-level configuration sections—`rules:`, `scoring:`, and `exclude:`—and `CheckMdConfig` locates, parses, and exposes accessors for all three. However, `cli.py` reads only `config.exclude`; `is_rule_enabled()`, `get_rule_severity()`, `ScoringConfig.minimum_project_score`, and `ScoringConfig.minimum_module_score` have zero callers outside `config.py` and unit tests. Additionally, `config.py`'s rule-key mapping omits `ADR-002-R3` (`rule_3`) and `ADR-002-R5` (`rule_5`), `Severity` lacks an `INFO` level despite `config.py` and documentation advertising `info`, every violation in `rules.py` hardcodes `Severity.ERROR`, `FileFixer` re-instantiates all rules during aggressive multi-pass fixing, and `--min-score` defaults directly to `80.0` in Typer so configured score thresholds are silently overridden.

As a result, consuming repositories cannot disable a rule, downgrade its severity to `warning` or `info`, or enforce custom project or per-module compliance thresholds through `.check-md.yml`. Wiring `CheckMdConfig` cleanly through `MarkdownChecker`, `FileFixer`, `models.py`, and `cli.py`—and closing the testing gap with end-to-end integration tests that drive real `.check-md.yml` files through both `MarkdownChecker` and the CLI—ensures configuration behaves exactly as documented and prevents silent configuration regressions.

## Risk and Complexity Assessment

**Overall Risk:** MEDIUM

Changes touch core execution paths across `config.py`, `models.py`, `rules.py`, `checker.py`, `fixer.py`, and `cli.py`. Care is required to preserve exact default behavior when no `.check-md.yml` is present (all 5 rules enabled at `Severity.ERROR`, default project threshold `80.0`, no module threshold) and to ensure explicit CLI flags (such as `--min-score`) override `.check-md.yml` consistently.

**Overall Complexity:** MEDIUM

Applying configuration touches multiple layers cleanly—rule filtering and severity assignment across checking and multi-pass fixing, severity propagation across text/JSON/GitHub formatters and exit codes, and project plus per-module threshold gating in `--report` mode—without introducing breaking changes to public Python APIs.

## Objectives

1. Enforce `.check-md.yml` `rules.<id>.enabled` across checking, compliance scoring, `--fix` (both `conservative` and `aggressive` strategies), `--fix --dry-run`, and `--clean-backups`.
2. Enforce `.check-md.yml` `rules.<id>.severity` (`error`, `warning`, `info`) across violation construction, text/JSON/GitHub output formatting, summary tallies, and CLI exit codes.
3. Enforce `.check-md.yml` `scoring.minimum_project_score` (when `--min-score` is not explicitly passed on the CLI) and `scoring.minimum_module_score` (per module) in `--report` mode.
4. Complete `config.py` rule-key mappings for all five ADR-002 rules (`rule_1` through `rule_5` as well as full rule IDs `ADR-002-R1` through `ADR-002-R5`) and harden config parsing against empty/invalid values.
5. Add comprehensive unit and end-to-end CLI/checker integration tests exercising `.check-md.yml` configurations so silent unwired-config bugs cannot recur.

## Requirements

### Functional Requirements

- **REQ-1 (Complete Rule-Key Resolution & Config Hardening in `config.py`):**
  - Map all five ADR-002 rules in `CheckMdConfig`: `ADR-002-R1` ↔ `rule_1`, `ADR-002-R2` ↔ `rule_2`, `ADR-002-R3` ↔ `rule_3`, `ADR-002-R4` ↔ `rule_4`, and `ADR-002-R5` ↔ `rule_5`.
  - Support configuring rules using either short keys (`rule_1`..`rule_5`) or full rule IDs (`ADR-002-R1`..`ADR-002-R5`).
  - Handle empty YAML sections gracefully (e.g., `rules:` or `scoring:` with `null` value does not crash `CheckMdConfig.load()`).
  - Normalize configured `severity` values case-insensitively (`error`, `warning`, `info`). If an unrecognized severity string is encountered, emit a clear warning to stderr and fall back to `"error"` without discarding the rest of the configuration.
  - Support numeric (`int` or `float`) score thresholds in `ScoringConfig` (`minimum_project_score: float = 80.0`, `minimum_module_score: Optional[float] = None`).
- **REQ-2 (Rule Enablement Enforcement — `rules.<id>.enabled`):**
  - Extend `MarkdownChecker.__init__` to accept an optional `config: Optional[CheckMdConfig] = None` parameter while preserving backward compatibility for `MarkdownChecker()` and `MarkdownChecker(rules=...)`.
  - When `config` is provided, filter active rules using `config.is_rule_enabled(rule.rule_id)` so rules with `enabled: false` (or simple boolean `rule_N: false`) are skipped completely.
  - Ensure disabled rules produce zero violations in standard checking, report scoring (`--report`), `--fix`, `--fix --dry-run`, and `--clean-backups`.
  - Extend `FileFixer.__init__` to accept an optional `config: Optional[CheckMdConfig] = None` (or resolved rules) so aggressive multi-pass re-checking (`FileFixer._should_continue_fixing()`) uses the same enabled rule set and never re-introduces or modifies violations from disabled rules.
- **REQ-3 (Rule Severity Support & Propagation — `rules.<id>.severity`):**
  - Add `Severity.INFO = "info"` to `Severity` in `models.py` alongside `Severity.ERROR` and `Severity.WARNING`, update `Violation.__str__()` to display `ERROR`/`WARNING`/`INFO`, and add `FileResult.info_count` alongside `error_count` and `warning_count`.
  - Apply each rule's configured severity (`config.get_rule_severity(rule.rule_id)`) to all emitted `Violation` objects (supporting `Rule.severity` defaulting to `Severity.ERROR` and/or severity application in `MarkdownChecker` so all 5 rules honor configured severity without hardcoding `Severity.ERROR`).
  - Reflect violation severity accurately across all output formats:
    - **Text output:** Style `error` in red, `warning` in yellow, and `info` in cyan/blue; display the accurate tally in the summary (`N errors, M warnings`, appending `, K info` when `K > 0`).
    - **JSON output:** Emit `"severity": "error" | "warning" | "info"`.
    - **GitHub Actions output:** Emit `::error`, `::warning`, and `::notice` (for `info`).
  - **Exit Code Semantics (Standard Non-Report Mode):** Exit `1` when `total_errors > 0`, and exit `0` when `total_errors == 0` (even if `warning` or `info` violations are reported).
- **REQ-4 (Scoring Threshold Enforcement — `scoring.minimum_project_score` & `scoring.minimum_module_score`):**
  - Change the CLI `--min-score` option default from `80.0` to `None` so the CLI can distinguish an explicit flag from an omitted flag.
  - Resolve the effective minimum project score with clear precedence:
    1. Explicit CLI `--min-score` (highest precedence).
    2. `config.scoring.minimum_project_score` when `.check-md.yml` is loaded.
    3. Built-in fallback default `80.0`.
  - Enforce `config.scoring.minimum_module_score` in `--report` mode whenever configured (not `None`):
    - Evaluate every `ModuleScore` in `project.module_scores` against `minimum_module_score`.
    - Report each failing module clearly on stderr (showing module path, actual score, and required threshold).
    - Exit with code `1` if **either** the overall project score is below the effective minimum project score **or** any module score is below `minimum_module_score`.
    - Exit with code `0` and display pass confirmation when both project and all module thresholds are satisfied.
- **REQ-5 (CLI Config Wiring & Consistency):**
  - Deduplicate `cli.find_config_file()` to delegate to `CheckMdConfig.find_config(Path.cwd())` while preserving `find_config_file()` and `load_config()` signatures.
  - Pass loaded `config` into every `MarkdownChecker` and `FileFixer` instantiation in `cli.py` (including normal check, `--fix`, `--fix --dry-run`, `--fix-strategy aggressive`, `--report`, and `--clean-backups`).

### Non-Functional Requirements

- **Backward Compatibility:** With no `.check-md.yml` present (or an empty `.check-md.yml`), all 5 rules remain enabled at `Severity.ERROR`, `--min-score` defaults to `80.0`, no module score gate is enforced, and all existing Python API call signatures (`MarkdownChecker()`, `MarkdownChecker(rules=...)`, `FileFixer(strategy=...)`) continue working without modification.
- **Performance:** Config resolution occurs once per checker/CLI invocation with negligible $O(1)$ per-rule lookup overhead.
- **Maintainability:** Keep rule-ID-to-config-key mapping centralized in a single helper/constant in `config.py` (no duplicated dictionaries across `is_rule_enabled` and `get_rule_severity`).

### Testing Requirements

- **Coverage Target:** Maintain 90%+ statement and branch coverage across modified modules (`config.py`, `models.py`, `rules.py`, `checker.py`, `fixer.py`, `cli.py`).
- **Config Unit Tests (`check-md/tests/test_config.py`):**
  - Rule key mapping for all 5 rules (`rule_1`..`rule_5` and `ADR-002-R1`..`ADR-002-R5`).
  - Simple boolean rules (`rule_2: false`), dict rules, empty `rules:`/`scoring:` YAML sections, case-insensitive severities, invalid severity warning + fallback to `"error"`, and float scoring thresholds.
- **Model & Checker Unit Tests (`check-md/tests/test_models.py`, `check-md/tests/test_checker.py`):**
  - `Severity.INFO`, `Violation.__str__()` for `INFO`, and `FileResult.info_count`.
  - `MarkdownChecker(config=...)` disabling individual rules (`rule_1` through `rule_5`), applying `warning` and `info` severities, and verifying `config=None` defaults.
- **Fixer Tests (`check-md/tests/test_fixer.py`):**
  - `FileFixer` with `config` disabling a rule leaves files untouched for that rule in both `CONSERVATIVE` and `AGGRESSIVE` modes (verifying multi-pass `_should_continue_fixing` respects disabled rules).
- **End-to-End CLI Integration Tests (`check-md/tests/test_cli.py`):**
  - Exact reproduction scenario from #65: `.check-md.yml` with `rules.rule_2.enabled: false` and `scoring.minimum_project_score: 99` produces zero Rule 2 violations, does not modify the file under `--fix`, and enforces the configured score threshold under `--report`.
  - `rules.<id>.severity: warning` and `severity: info`: reflected in text output (`N errors, M warnings` / `K info`), JSON output (`"severity": "warning"` / `"info"`), GitHub output (`::warning` / `::notice`), and exit code `0` when zero errors exist (vs exit code `1` when another rule produces an error).
  - `scoring.minimum_project_score` used when `--min-score` is omitted, and overridden when `--min-score` is explicitly passed on the CLI (including explicitly passing `--min-score 80` when config sets `95`).
  - `scoring.minimum_module_score` failing when one module falls below the threshold even though the overall project score passes, and passing when all modules meet the threshold.
  - `--clean-backups` honoring disabled rules in `.check-md.yml`.
- **Full Suite Verification:** Run `pytest` (with coverage) and `scripts/run-all-checks.sh` with zero failures.

### Documentation Requirements

- Update docstrings in `config.py`, `models.py`, `checker.py`, `fixer.py`, and `cli.py` to document `config` parameters, `Severity.INFO`, exit-code behavior for non-error severities, and `--min-score` precedence.
- Update `check-md/README.md` (if needed) to ensure `.check-md.yml` examples include `rule_3` alongside rules 1, 2, 4, and 5 and accurately document `severity` and `scoring` behavior.
- Ensure all feature workflow documents (`goals.md`, `plan.md`, `completion-summary.md`) pass `check-md` with zero violations.

## Success Criteria

- [ ] `rules.<id>.enabled: false` (and simple boolean `rules.<id>: false`) suppresses violations for all 5 rules (`rule_1`..`rule_5` and `ADR-002-R1`..`ADR-002-R5`) in checking, `--report` scoring, `--fix` (`conservative` and `aggressive`), `--fix --dry-run`, and `--clean-backups`.
- [ ] `rules.<id>.severity` (`error`, `warning`, `info`) sets the reported severity on violations and is accurately reflected across text output (including the `N errors, M warnings` tally), JSON output, GitHub Actions annotations, and exit codes (`0` when no errors exist, `1` when errors exist).
- [ ] `scoring.minimum_project_score` supplies the project threshold in `--report` mode when `--min-score` is omitted, while an explicit `--min-score` flag overrides it.
- [ ] `scoring.minimum_module_score` is enforced per module in `--report` mode, failing with exit code `1` and clear diagnostics whenever any module scores below the configured threshold.
- [ ] Unrecognized severity strings and empty YAML sections are handled gracefully with clear warnings rather than crashing or silently dropping valid config settings.
- [ ] Default behavior with no `.check-md.yml` is 100% backward-compatible with existing tests and CLI workflows.
- [ ] End-to-end integration tests drive real `.check-md.yml` files through `MarkdownChecker`, `FileFixer`, and the CLI, and overall `check-md` code coverage meets or exceeds 90%.
- [ ] `scripts/run-all-checks.sh` (including `pytest` and `check-md`) passes with zero failures.

## Constraints

- **No New External Dependencies:** Implement using existing dependencies (`PyYAML`, `typer`, `pathspec`, Python standard library).
- **Backward-Compatible Public Interfaces:** Keep existing `MarkdownChecker`, `FileFixer`, `CheckMdConfig`, and CLI signatures backward-compatible via optional default parameters.
- **Conventional Commits:** Follow repository commit conventions (`chore(workflow):` / `docs(workflow):` for ephemeral `kb/feature/` drafts; `fix(check-md):` / `feat(check-md):` for application code changes).

## Assumptions

- `.check-md.yml` continues to be discovered upward starting from the current working directory (`Path.cwd()`), matching standard linter conventions.
- Enabled rules set to `severity: warning` or `severity: info` remain eligible for `--fix` (disabling a rule via `enabled: false` is the mechanism for excluding it from both checking and auto-fixing), matching standard linter conventions (e.g., ESLint, Ruff).
- Compliance scoring (`FileScore.from_file_result()`) continues counting unique lines with active violations from enabled rules without severity-weighted scoring formulas; disabled rules emit no violations and therefore do not affect scores.

## Out of Scope

- Per-directory or multi-config inheritance (loading distinct `.check-md.yml` files per target subdirectory in a single invocation).
- Adding a `--config <path>` or `--strict` (treat warnings as errors) CLI flag (can be considered in a follow-up enhancement if desired).
- Severity-weighted scoring formulas in `scorer.py` (e.g., partial line deductions for warnings vs errors).
- Modifying the rule detection logic of ADR-002 Rules 1–5 beyond honoring configured severity.
