# Check-MD Configuration Application (`rules:` & `scoring:`) Implementation Plan

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-02<br>
**Tracking Issue:** [#65](https://github.com/blunderstone/leap/issues/65)

---

## Overview

This plan wires `.check-md.yml` `rules:` and `scoring:` configuration settings end-to-end across `check-md` in three incremental phases:

1. **Phase 1** hardens `CheckMdConfig` for all five ADR-002 rules, adds `Severity.INFO` to `models.py`, and enables configurable severity on `Rule` subclasses in `rules.py`.
2. **Phase 2** wires `CheckMdConfig` into `MarkdownChecker` and `FileFixer` so rule enablement and severity apply consistently across checking and both conservative and aggressive auto-fixing.
3. **Phase 3** wires `CheckMdConfig` into `cli.py` (formatters, tallies, exit codes, `--min-score` precedence, `minimum_module_score` gating, and `--clean-backups`), updates documentation, and adds end-to-end CLI integration tests plus full repository verification.

**Development Approach:** Use Test-Driven Development (TDD) throughout — write failing unit/integration tests before implementation code in every phase (RED -> GREEN -> REFACTOR), maintaining 90%+ coverage and backward compatibility when no `.check-md.yml` is present.

### Overall Assessment

- **Complexity:** MEDIUM - Configuration must propagate cleanly across six modules (`config.py`, `models.py`, `rules.py`, `checker.py`, `fixer.py`, `cli.py`) while preserving full backward compatibility for direct Python callers and CLI invocations without `.check-md.yml`.
- **Risk:** MEDIUM - Changes affect core checking, multi-pass auto-fixing, exit codes, and report scoring thresholds; subtle edge cases (such as aggressive fixer re-checking or explicit `--min-score 80` overriding config) require targeted regression tests.

---

## Phase 1: Config Hardening, `Severity.INFO`, and Rule Severity Support

### Goals

- Complete rule-key mapping in `config.py` for all five ADR-002 rules (`rule_1`–`rule_5` and full IDs `ADR-002-R1`–`ADR-002-R5`) via a single centralized helper/constant.
- Harden `CheckMdConfig.load()` against empty YAML sections (`rules: null`, `scoring: null`), case-insensitive severities, invalid severity strings (warn to stderr and fall back to `"error"`), and numeric (`int`/`float`) score thresholds.
- Add `Severity.INFO = "info"` to `models.py`, update `Violation.__str__()` to format `ERROR`/`WARNING`/`INFO`, and add `FileResult.info_count`.
- Replace hardcoded `Severity.ERROR` in `rules.py` `Violation(...)` call sites with `self.severity` (defaulting to `Severity.ERROR` on `Rule`) so every rule respects configured severity.

### Approach

- **TDD RED — Add Failing Unit Tests:**
  - `check-md/tests/test_config.py`: Add tests for `ADR-002-R3` (`rule_3`) and `ADR-002-R5` (`rule_5`) in `is_rule_enabled()` and `get_rule_severity()`, configuring rules by full ID (`ADR-002-R2`), empty `rules:`/`scoring:` YAML sections (`null`), uppercase/mixed-case severities (`"WARNING"`, `"Info"`), unrecognized severity string warning on stderr + fallback to `"error"` without discarding sibling config fields, and float scoring thresholds (e.g., `85.5`).
  - `check-md/tests/test_models.py`: Add tests for `Severity.INFO`, `Violation.__str__()` formatting `INFO`, and `FileResult.info_count`.
  - Rule tests (or `test_models.py` / rule unit tests): Add tests confirming each of `Rule1`–`Rule5` emits violations with `rule.severity` when configured to `Severity.WARNING` or `Severity.INFO`, while defaulting to `Severity.ERROR`.
  - Run `pytest` on these test files to confirm the new assertions fail (RED).
- **TDD GREEN — Implement Foundation Changes:**
  - `check-md/src/check_md/config.py`:
    - Centralize `RULE_KEY_MAP` covering `ADR-002-R1` through `ADR-002-R5` (`rule_1` through `rule_5`) and a helper `_resolve_rule_config(self, rule_id: str) -> Optional[RuleConfig]` that checks both the mapped short key and the raw `rule_id`.
    - Add `VALID_SEVERITIES = {"error", "warning", "info"}` and validate/normalize severity in `CheckMdConfig.load()`, printing a clear warning to `sys.stderr` and falling back to `"error"` for unrecognized values.
    - Guard `if isinstance(data.get("rules"), dict):` and `if isinstance(data.get("scoring"), dict):` so `null` sections do not raise `AttributeError`.
    - Widen `ScoringConfig` types to `minimum_project_score: float = 80.0` and `minimum_module_score: Optional[float] = None`.
    - Add a helper (e.g., `get_rule_severity_enum(self, rule_id: str) -> Severity` or keep `get_rule_severity()` returning `str` and convert cleanly) so `get_rule_severity()` remains 100% backward-compatible with existing tests.
  - `check-md/src/check_md/models.py`:
    - Add `INFO = "info"` to `Severity`.
    - Update `Violation.__str__()` to use `self.severity.value.upper()`.
    - Add `@property def info_count(self) -> int` on `FileResult`.
  - `check-md/src/check_md/rules.py`:
    - Add `severity: Severity = Severity.ERROR` attribute/optional parameter on `Rule.__init__()` (preserving backward compatibility for all subclasses).
    - Replace hardcoded `severity=Severity.ERROR` at all six `Violation(...)` construction sites across `Rule1`–`Rule5` with `severity=self.severity`.
  - Run `pytest` to confirm all new and existing tests pass (GREEN).
- **TDD REFACTOR — Post-GREEN Code Quality Review:**
  - Review `config.py`, `models.py`, and `rules.py` for cohesion, clear docstrings, no duplicated rule maps, and clean edge-case handling.
  - Verify coverage on modified modules meets or exceeds 90%.

### Testing

- Run `pytest check-md/tests/test_config.py check-md/tests/test_models.py -v` (RED before implementation, GREEN after).
- Run full `pytest check-md/tests/ --cov=check_md --cov-report=term-missing` to confirm zero regressions across all rules and 90%+ coverage on `config.py`, `models.py`, and `rules.py`.

### Success Criteria

- [x] `CheckMdConfig` resolves all five rules (`rule_1`–`rule_5` and `ADR-002-R1`–`ADR-002-R5`) via a single centralized helper without duplicating `rule_key_map`.
- [x] `CheckMdConfig.load()` safely handles `rules: null`, `scoring: null`, float thresholds, case-insensitive severities, and warns + falls back to `"error"` on unrecognized severities without losing other config sections.
- [x] `Severity.INFO`, updated `Violation.__str__()`, and `FileResult.info_count` are implemented and tested.
- [x] All five rules in `rules.py` emit violations using `self.severity` (defaulting to `Severity.ERROR`) with zero regressions in existing rule tests.
- [x] Phase unit tests pass and coverage on modified modules meets or exceeds 90%.

### Explicitly Deferred

- Wiring `CheckMdConfig` into `MarkdownChecker` and `FileFixer` (Phase 2).
- Wiring `CheckMdConfig`, severity formatting/exit codes, and scoring thresholds into `cli.py` (Phase 3).

**Rationale:** Establishing complete rule-key resolution, hardened config parsing, `Severity.INFO`, and configurable rule severity first provides clean, tested building blocks for `MarkdownChecker`, `FileFixer`, and `cli.py` without circular or partial wiring.

---

## Phase 2: Config-Driven Checking and Fixing (`checker.py`, `fixer.py`)

### Goals

- Accept an optional `config: Optional[CheckMdConfig] = None` in `MarkdownChecker.__init__()` so disabled rules are excluded and enabled rules emit violations with their configured `Severity`.
- Accept an optional `config: Optional[CheckMdConfig] = None` in `FileFixer.__init__()` so both `CONSERVATIVE` and `AGGRESSIVE` fixing (including `_should_continue_fixing()` re-checks) strictly honor disabled rules.
- Preserve 100% backward compatibility for `MarkdownChecker()`, `MarkdownChecker(rules=...)`, and `FileFixer(strategy=...)`.

### Approach

- **TDD RED — Add Failing Unit Tests:**
  - `check-md/tests/test_checker.py`: Add tests verifying:
    - `MarkdownChecker(config=config)` with `rule_2: {enabled: false}` produces zero `ADR-002-R2` violations while still reporting violations from enabled rules (e.g., `rule_1`).
    - Disabling each of `rule_1` through `rule_5` (both via dict `enabled: false` and simple boolean `rule_N: false`, plus full rule IDs `ADR-002-R*`).
    - `MarkdownChecker(config=config)` with `severity: warning` and `severity: info` produces violations with `Severity.WARNING` and `Severity.INFO`, accurately reflected in `result.error_count`, `result.warning_count`, and `result.info_count`.
    - `MarkdownChecker(config=None)` preserves exact default behavior (all 5 rules at `Severity.ERROR`).
    - Explicit `rules=[...]` passed alongside `config` applies config enablement/severity cleanly (or respects documented precedence).
  - `check-md/tests/test_fixer.py`: Add tests verifying:
    - `FileFixer(strategy=FixStrategy.CONSERVATIVE, config=config)` and `preview_fixes()` do not touch violations from disabled rules.
    - `FileFixer(strategy=FixStrategy.AGGRESSIVE, config=config)` on a file containing BOTH an enabled-rule violation (e.g., cascading Rule 3 heading jump) and a disabled-rule violation (e.g., Rule 2 missing blank line) fixes only the enabled rule across multiple passes and leaves the disabled-rule lines untouched without raising `RuntimeError`.
  - Run `pytest check-md/tests/test_checker.py check-md/tests/test_fixer.py` to confirm new tests fail (RED).
- **TDD GREEN — Wire `config` into `MarkdownChecker` and `FileFixer`:**
  - `check-md/src/check_md/checker.py`:
    - Update `MarkdownChecker.__init__(self, rules: list[Rule] | None = None, config: Optional[CheckMdConfig] = None) -> None`.
    - Store `self.config = config`.
    - When resolving `self.rules`: start from `rules if rules is not None else get_all_rules()`; if `config is not None`, filter to rules where `config.is_rule_enabled(rule.rule_id)` is `True` and set each active rule's `severity` from `Severity(config.get_rule_severity(rule.rule_id))` (avoiding mutating caller-shared rule objects unexpectedly or clearly applying severity to emitted violations as well).
  - `check-md/src/check_md/fixer.py`:
    - Update `FileFixer.__init__(self, strategy: FixStrategy = FixStrategy.CONSERVATIVE, config: Optional[CheckMdConfig] = None) -> None`.
    - Store `self.config = config`.
    - Filter `self.rules` to enabled rules when `config is not None` (matching `MarkdownChecker`).
    - In `_should_continue_fixing()`, instantiate `MarkdownChecker(rules=list(self.rules.values()), config=self.config)` so multi-pass aggressive re-checks use the exact same enabled rule set and severities.
  - Run `pytest` to confirm all new and existing tests pass (GREEN).
- **TDD REFACTOR — Post-GREEN Code Quality Review:**
  - Review `checker.py` and `fixer.py` to ensure no duplicated rule-filtering logic (e.g., consider a small shared helper or clean `get_configured_rules(config)` utility if beneficial), crisp docstrings, and zero unintended side effects on shared `Rule` instances.
  - Verify coverage on `checker.py` and `fixer.py` meets or exceeds 90%.

### Dependencies

- Depends on Phase 1 completion, human review, and commit.

### Testing

- Run `pytest check-md/tests/test_checker.py check-md/tests/test_fixer.py -v` (RED before implementation, GREEN after).
- Run `pytest check-md/tests/ --cov=check_md --cov-report=term-missing` to verify cumulative coverage meets or exceeds 90%.

### Success Criteria

- [x] `MarkdownChecker(config=...)` filters disabled rules and applies configured `Severity` (`ERROR`, `WARNING`, `INFO`) across all five rules while preserving backward compatibility when `config=None`.
- [x] `FileFixer(strategy=..., config=...)` never modifies disabled-rule violations in `preview_fixes()`, `CONSERVATIVE` mode, or multi-pass `AGGRESSIVE` mode.
- [x] All unit tests in `test_checker.py`, `test_fixer.py`, and the full existing suite pass with zero regressions.
- [x] Cumulative coverage on `checker.py` and `fixer.py` meets or exceeds 90%.

### Explicitly Deferred

- CLI option precedence, formatter/exit-code updates, module score gating, README updates, and end-to-end CLI tests (Phase 3).

**Rationale:** Isolating the checker and fixer wiring in Phase 2 verifies core rule-filtering, severity propagation, and aggressive multi-pass safety at the Python API boundary before wiring the CLI surface in Phase 3.

---

## Phase 3: CLI Integration, Scoring Gates, Documentation, and Full Suite Validation

### Goals

- Wire loaded `.check-md.yml` config into all `MarkdownChecker` and `FileFixer` instantiations in `cli.py` (check, `--fix`, `--fix --dry-run`, `--fix-strategy aggressive`, `--report`, `--clean-backups`) and deduplicate `find_config_file()`.
- Support `Severity.INFO` across text, JSON, and GitHub Actions formatters and summary tallies, and exit `0` in standard check mode when `total_errors == 0`.
- Implement `--min-score` precedence over `scoring.minimum_project_score` (default `80.0`) and enforce `scoring.minimum_module_score` per module in `--report` mode.
- Add end-to-end CLI integration tests exercising real `.check-md.yml` files, update `check-md/README.md`, and verify the entire repository passes `scripts/run-all-checks.sh` with 90%+ coverage.

### Approach

- **TDD RED — Add End-to-End CLI Tests (`check-md/tests/test_cli.py`):**
  - Add formatter unit tests for `Severity.INFO` in `format_text_output()`, `format_json_output()` (`"severity": "info"`), and `format_github_output()` (`::notice`).
  - Add end-to-end CLI integration tests using `CliRunner`, `tmp_path`, and `monkeypatch.chdir(tmp_path)` writing real `.check-md.yml` + Markdown fixtures:
    - Exact issue #65 reproduction: `rule_2` disabled + `minimum_project_score: 99` -> zero violations reported, `--fix` leaves file byte-identical, `--report` enforces `99.0%` threshold (passing at `100.0%` when Rule 2 is disabled, and failing when another rule violation drops score below `99.0%`).
    - `rules.rule_2.severity: warning` and `severity: info`: reflected in text tally (`0 errors, 1 warnings` / `0 errors, 0 warnings, 1 info`), JSON `"severity"`, GitHub `::warning`/`::notice`, and exit code `0` when zero errors exist; exit code `1` when another enabled rule emits an error alongside a warning.
    - `scoring.minimum_project_score` applied when `--min-score` is omitted; explicit `--min-score` overrides config (including explicitly passing `--min-score 80` when `.check-md.yml` sets `minimum_project_score: 95`).
    - `scoring.minimum_module_score` in `--report` mode:
      - Multi-directory project where overall project score exceeds `minimum_project_score` (e.g., 90% >= 80%) but one module falls below `minimum_module_score` (e.g., 60% < 75%) -> prints clear failing-module message to stderr and exits `1`.
      - Multi-directory project where both project score and all module scores meet thresholds -> exits `0`.
    - `--fix-strategy aggressive` with a disabled rule in `.check-md.yml` -> fixes enabled rule violations only and leaves disabled rule lines untouched.
    - `--clean-backups` with a disabled rule in `.check-md.yml` -> cleans backup when only disabled-rule issues exist.
  - Run `pytest check-md/tests/test_cli.py` to confirm new tests fail (RED).
- **TDD GREEN — Wire `cli.py` and Update Documentation:**
  - `check-md/src/check_md/cli.py`:
    - Deduplicate `find_config_file()` to return `CheckMdConfig.find_config(Path.cwd())`.
    - Pass `config=config` to `MarkdownChecker(config=config)` at both call sites (`--clean-backups` and main check) and to `FileFixer(strategy=strategy, config=config)` in both `--dry-run` and `--fix` branches.
    - Update `format_text_output()` (`RED` for `error`, `YELLOW` for `warning`, `CYAN` for `info`) and `format_github_output()` (`::error`, `::warning`, `::notice`).
    - Compute `total_infos = sum(r.info_count for r in results)` and format summary tally as `({total_errors} errors, {total_warnings} warnings)` (appending `, {total_infos} info` when `total_infos > 0` so existing output format is unchanged when no info violations exist).
    - Update non-report exit code check from `if total_violations > 0:` to `if total_errors > 0:`.
    - Change `min_score: Optional[float] = typer.Option(None, "--min-score", ...)` and resolve `effective_min_score`:
      - `min_score` if `min_score is not None`
      - else `float(config.scoring.minimum_project_score)` if `config is not None`
      - else `80.0`
    - In `--report` mode, evaluate both `project.score < effective_min_score` and (when `config is not None and config.scoring.minimum_module_score is not None`) all `failing_modules = [m for m in project.module_scores if m.score < config.scoring.minimum_module_score]`:
      - Emit clear pass/fail feedback for project score and each failing module (on stderr for failures), exiting `1` if either check fails and `0` if both pass.
  - `check-md/README.md`:
    - Update the `.check-md.yml` configuration example to include `rule_3` alongside `rule_1`, `rule_2`, `rule_4`, and `rule_5`, and briefly document severity exit-code semantics and `--min-score` precedence over `scoring.minimum_project_score`.
  - Run `pytest check-md/tests/test_cli.py` and confirm all tests pass (GREEN).
- **TDD REFACTOR & Full Suite Validation:**
  - Review `cli.py` for clean helper extraction (e.g., a concise `_resolve_min_project_score()` or `_evaluate_score_thresholds()` helper so `main()` stays readable and easy to test), clear docstrings, and zero lint warnings.
  - Run `pytest check-md/tests/ --cov=check_md --cov-report=term-missing` and confirm 90%+ overall and per-file coverage.
  - Run `scripts/run-all-checks.sh` (including `check-md`, `pytest`, and shell test suites) and confirm zero failures across the entire workspace.

### Dependencies

- Depends on Phase 2 completion, human review, and commit.

### Testing

- Run `pytest check-md/tests/test_cli.py -v` (RED before implementation, GREEN after).
- Run `pytest check-md/tests/ --cov=check_md --cov-report=term-missing` to confirm 90%+ overall and module-level coverage.
- Run `check-md kb/` and `scripts/run-all-checks.sh` to verify zero failures or Markdown violations repository-wide.

### Success Criteria

- [ ] End-to-end CLI tests confirm `.check-md.yml` `rules.<id>.enabled: false` suppresses violations in checking, `--report`, `--fix`, `--fix --dry-run`, `--fix-strategy aggressive`, and `--clean-backups`.
- [ ] End-to-end CLI tests confirm `rules.<id>.severity` (`error`, `warning`, `info`) is reflected accurately in text output, tallies, JSON output, GitHub annotations, and exit codes (`0` when `total_errors == 0`, `1` when `total_errors > 0`).
- [ ] End-to-end CLI tests confirm `scoring.minimum_project_score` supplies the default threshold, explicit `--min-score` overrides it, and `scoring.minimum_module_score` fails `--report` when any module falls below threshold.
- [ ] `check-md/README.md` accurately reflects all five rules and `.check-md.yml` behavior.
- [ ] Overall `check-md` code coverage meets or exceeds 90%, and `scripts/run-all-checks.sh` passes completely with zero failures.

### Explicitly Deferred

- Per-directory/multi-config inheritance, `--config <path>` / `--strict` CLI flags, and severity-weighted scoring formulas (documented in `goals.md` Out of Scope).

**Rationale:** Finishing with full CLI wiring, real-filesystem `.check-md.yml` end-to-end tests, and workspace-wide validation directly closes the testing gap identified in #65 ("all tests exercised `CheckMdConfig` in isolation").

---

## Risk Mitigation

### Risk 1: Breaking Existing Default Behavior When No `.check-md.yml` Is Present

Changing `MarkdownChecker`, `FileFixer`, `rules.py`, or `--min-score` defaults could inadvertently alter behavior for repositories or tests that do not ship a `.check-md.yml` (or run from a workspace whose root `.check-md.yml` only contains `exclude:`).

#### Mitigation

Keep all new `config` parameters optional with `None` default, preserve `80.0` as the fallback project score threshold and `Severity.ERROR` as the default rule severity, and keep the summary format unchanged when `total_infos == 0`. Verify the entire existing test suite passes unmodified.

### Risk 2: Disabled Rules Leaking During Multi-Pass Aggressive Fixing

In `FixStrategy.AGGRESSIVE`, `FileFixer._should_continue_fixing()` re-checks the file after each pass. Instantiating an unconfigured `MarkdownChecker` there would re-enable disabled rules mid-fix and either mutate files unexpectedly or raise `RuntimeError`.

#### Mitigation

Pass `config` into `FileFixer.__init__()`, filter `self.rules` to enabled rules, and forward `config=self.config` into the re-check `MarkdownChecker`. Add dedicated unit and CLI regression tests specifically exercising `--fix-strategy aggressive` with disabled rules.

### Risk 3: Existing CLI Tests Picking Up the Repository's Root `.check-md.yml`

Running `CliRunner` tests without `monkeypatch.chdir(tmp_path)` causes `find_config_file()` to walk upward and discover the repo's `.check-md.yml`.

#### Mitigation

Isolate every new `.check-md.yml` CLI test in its own `tmp_path` via `monkeypatch.chdir(tmp_path)`, and also verify behavior when no `.check-md.yml` exists in an isolated directory tree.

---

## Decision Points

### After Phase 1

- Proceed to Phase 2 if all `config.py`, `models.py`, and `rules.py` unit tests pass with 90%+ coverage and zero regressions in existing rule tests.
- Reassess severity validation behavior if invalid severity handling conflicts with any existing config-loading expectations.

### After Phase 2

- Proceed to Phase 3 if `MarkdownChecker` and `FileFixer` (both conservative and aggressive modes) honor `config` cleanly with 90%+ coverage.
- Reassess rule-filtering helper placement if `checker.py` and `fixer.py` share non-trivial setup logic.

### After Phase 3

- Transition to `leap-finish` once all end-to-end CLI tests, coverage targets (90%+), README updates, and `scripts/run-all-checks.sh` pass with zero failures.

## Notes

- Tracking issue: [#65](https://github.com/blunderstone/leap/issues/65)
- Related issue (resolved in #89): [#64](https://github.com/blunderstone/leap/issues/64)
- Commit prefix conventions (per `GEMINI.md`):
  - Ephemeral files under `kb/feature/` must use `chore(workflow):` or `docs(workflow):` (never `feat` or `fix`).
  - Permanent `check-md` code changes committed during `leap-dev` should use `test(...)` / `fix(...)` / `refactor(...)` / `docs(...)` (e.g., `fix(config):`, `fix(checker):`, `fix(cli):`).
