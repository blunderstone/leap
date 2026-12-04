# QMD Scheduled Refresh TCC Fix & Health Checks Completion Summary

**Branch:** `faseidl/qmd-schedule-tcc-fix`<br>
**Base Branch:** `main`<br>
**Date:** 2026-12-04<br>
**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Related Issue:** Closes #73

---

## Overview

This feature resolves [#73](https://github.com/blunderstone/leap/issues/73) across macOS (`launchd`), Linux/BSD (`cron`), and Windows Git Bash (`schtasks`). Previously, `scripts/qmd/qmd-config` scheduled a repository-local `scripts/qmd/qmd-refresh` script, reported installation success solely on registration, treated jobs as permanently installed based on file or entry existence, and left silent embedding failures buried in `/tmp/qmd-refresh.log`. On macOS, any repository stored under a TCC-protected directory (`~/Documents`, `~/Desktop`, `~/Downloads`, or iCloud Drive) caused `launchd` to fail on every run with exit code `126` (`Operation not permitted`) while re-running `qmd-config` printed `✓ already installed (unchanged)`.

Across three TDD-gated phases, we re-architected scheduled refreshes to execute `<resolved-qmd-binary> embed` directly (outside any repository checkout), added macOS TCC binary warnings and post-install `launchctl kickstart` exit-status verification, separated schedule existence from observed health so broken schedules are repaired automatically without clobbering working custom user configurations, surfaced pending embedding counts from `qmd status` in both `pre-commit-qmd` and `qmd-config`, and updated permanent user and tooling documentation.

## What Changed

### High-Level Summary

- Re-architected `install_schedule()` in `scripts/qmd/qmd-config` to schedule `<resolved-qmd-binary> embed` directly across `launchd`, `cron`, and `schtasks`, keeping `scripts/qmd/qmd-refresh` intact for interactive runs.
- Added macOS TCC protected-folder detection (`is_tcc_protected_path()` with symlink resolution) and bounded post-install `launchctl kickstart` + `launchctl list` verification (`verify_launchd_schedule()`).
- Separated `schedule_exists()` from observed-health `schedule_healthy()` (`launchd` `ProgramArguments[0]` + `launchctl list` status, `cron` parsed executable target, `schtasks` `Last Result`), enabling automatic self-healing repair on re-run, accurate `--dry-run` `action=repair` reporting, preservation of working custom schedules, and reliable removal of broken schedules via `--remove-schedule` / `--uninstall`.
- Added ANSI-tolerant pending embedding surfacing from `qmd status` in `scripts/qmd/pre-commit-qmd` (5-second bounded, fail-safe, always exiting `0`) and `scripts/qmd/qmd-config` Section 9.
- Added comprehensive cross-platform shell tests (+150 new assertions across `qmd-config.test.sh` and `pre-commit-qmd.test.sh`, plus live `windows-gitbash.test.sh` alignment) and updated `kb/guide-qmd-config.md` and `scripts/qmd/README.md`.

### Detailed Changes

#### Scheduled Refresh & Health Checks (`scripts/qmd/qmd-config`)

- Added `resolve_qmd_binary()`, `resolve_physical_path()` (Bash 3.2 portable symlink resolution), and `is_tcc_protected_path()` checking logical and physical paths against `~/Documents`, `~/Desktop`, `~/Downloads`, and `~/Library/Mobile Documents`.
- Added `launchd_job_state()`, `launchd_last_exit_status()`, `launchd_plist_program()` (`PlistBuddy` with portable POSIX `awk` fallback), and `verify_launchd_schedule()` (distinguishing exit `0`, TCC exit `126` / `Operation not permitted`, and other non-zero exit codes such as missing model weights).
- Added unified `cron_awk_qmd()` (`filter`, `match`, `has` modes, ignoring commented-out lines), `cron_parse_line()` (handling 5-field schedules, `@macro` schedules, quoted `VAR=VAL` assignments, and quoted paths with spaces), and `cron_schedule_healthy()`.
- Split `schedule_exists()` from `schedule_healthy()` (with `schedule_installed()` delegating to `schedule_healthy()`), updated `--uninstall`, `--remove-schedule`, `--dry-run` (`action=repair`), and Section 8 auto-repair flow, and documented Windows Task Scheduler non-error codes (`267009` / `267011`).
- Added `parse_pending_embeddings()` and updated Section 9 to capture `qmd status`, display it verbatim, and emit a clear stderr warning when pending embeddings remain greater than zero.

#### Non-Blocking Pre-Commit Hook (`scripts/qmd/pre-commit-qmd`)

- Added ANSI-stripping `parse_pending_embeddings()` supporting `Pending: N need embedding`, `Pending embeddings: N`, `Needs embedding: N`, and `N documents need embedding`.
- After `qmd update` succeeds, executes `run_bounded "${QMD_STATUS_TIMEOUT:-5}" "$STATUS_LOG" qmd status`, emits a single concise non-blocking notice if pending count is greater than zero, unconditionally deletes `$STATUS_LOG`, and always exits `0`.

#### Test Suites & Documentation

- Extended `scripts/qmd/tests/qmd-config.test.sh` (Tests 14, 16–21) with isolated `launchd`, `cron`, `schtasks`, and `qmd status` harnesses (including MSYS2-compatible fixtures verified on `windows-latest`).
- Extended `scripts/qmd/tests/pre-commit-qmd.test.sh` (Tests 7–9) covering ANSI-colored pending output, alternate wording, zero/absent pending silence, `qmd status` errors, and bounded timeout cleanup.
- Updated `scripts/qmd/tests/windows-gitbash.test.sh` Tests 2 and 3 for appended `qmd` invocations and live spaced-path `"<qmd_bin>" embed` `schtasks.exe` execution.
- Updated `kb/guide-qmd-config.md` and `scripts/qmd/README.md` with embed-only scheduling details, macOS TCC troubleshooting, self-healing re-run behavior, and pending-embedding notices.

### New Files

- `kb/feature/faseidl/qmd-schedule-tcc-fix/goals.md` - Feature goals and requirements for [#73](https://github.com/blunderstone/leap/issues/73)
- `kb/feature/faseidl/qmd-schedule-tcc-fix/plan.md` - Three-phase TDD implementation plan
- `kb/feature/faseidl/qmd-schedule-tcc-fix/completion-summary.md` - This completion summary

### Modified Files

- `scripts/qmd/qmd-config` - Embed-only scheduling, macOS TCC checks, post-install verification, observed-health checks, auto-repair, and pending-embedding surfacing
- `scripts/qmd/pre-commit-qmd` - Bounded, fail-safe pending-embedding notice after `qmd update`
- `scripts/qmd/tests/qmd-config.test.sh` - 130 new behavioral assertions covering Phases 1–3 across `launchd`, `cron`, `schtasks`, and `qmd status`
- `scripts/qmd/tests/pre-commit-qmd.test.sh` - 20 new assertions covering ANSI pending parsing, zero/omitted silence, failures, and timeouts
- `scripts/qmd/tests/windows-gitbash.test.sh` - Aligned Test 2 marker appending and Test 3 live spaced-path `qmd embed` Task Scheduler verification
- `kb/guide-qmd-config.md` - Updated "Keeping embeddings current" and added macOS TCC troubleshooting section
- `scripts/qmd/README.md` - Updated file roles, design notes, and Windows portability notes

### Deleted Files

None.

## Key Implementation Details

### Embed-Only Scheduled Job Architecture

Dropping `qmd update` from the scheduled path (leaving interactive updates to `pre-commit-qmd` and `scripts/qmd/qmd-refresh`) and scheduling `<resolved-qmd-binary> embed` directly solves both halves of the macOS TCC problem: the LaunchAgent executes a binary outside protected user directories and only accesses `~/.cache/qmd`, requiring no repository filesystem access and no Full Disk Access grants. It also decouples the machine-global daily job from any single repository checkout.

### Observed-Failure Health Checks vs. Path Equality

Separating `schedule_exists()` from `schedule_healthy()` ensures `--remove-schedule` and `--uninstall` can always remove broken or legacy schedules, while re-running `qmd-config` repairs jobs strictly on observed failure (missing/non-executable target or non-zero exit status). Working hand-edited user plists and crontabs pointing at custom executables are preserved untouched.

### Portable Bash 3.2 & Cross-Platform Parsing

All new helpers avoid Bash 4+ features (`mapfile`, associative arrays, `${var,,}`) and use POSIX `awk` for XML plist fallback (`QMD_PLIST_BUDDY` overrideable for testing both `PlistBuddy` and `awk`), quoted crontab tokenization, and ANSI-stripping pending-count extraction. Test fixtures avoid host-specific assumptions discovered empirically on `windows-latest` (MSYS2 `ln -s` copying without native symlink privileges and MSYS2 treating `#!` files as executable on NTFS after `chmod -x`).

### Architecture Changes

- `scripts/qmd/qmd-config` now distinguishes existence (`schedule_exists`) from observed health (`schedule_healthy`) across all three scheduling backends (`launchd`, `cron`, `schtasks`), introducing a `repair` state in `--dry-run` and Section 8.
- Both `scripts/qmd/pre-commit-qmd` and `scripts/qmd/qmd-config` retain small, self-contained `parse_pending_embeddings()` helpers so each script can continue to be copied and invoked standalone across consuming repositories.

## Testing

### Test Coverage

- **Shell Behavioral Test Coverage:** All new code paths across `launchd`, `cron`, `schtasks`, `pre-commit-qmd`, and `qmd status` parsing (success, TCC warnings, symlinks, exit `126`, exit `1`, load/write failures, missing/non-executable targets, custom schedule preservation, broken removal, ANSI output, errors, and timeouts) are covered by automated shell tests.
- **Python Linter Suite (`check-md` via `pytest`):** 94% total statement coverage (660/660 passed; target: 90%+).

### Test Strategy

- **Unit & Behavioral Shell Tests (`qmd-config.test.sh`):** Isolated `HOME`, `PATH`, `QMD_PLATFORM`, `QMD_SCHEDULE_LABEL`, `QMD_REFRESH_LOG`, and `QMD_PLIST_BUDDY` mock harnesses exercising macOS (`launchd`), Linux/BSD (`cron`), and Windows (`schtasks`) without touching host machine schedules.
- **Pre-Commit Hook Behavioral Tests (`pre-commit-qmd.test.sh`):** Mocked `qmd` and `mktemp` verifying ANSI-colored pending counts, alternate formats, zero/omitted silence, non-zero errors, bounded timeouts (`QMD_STATUS_TIMEOUT=1`), and temp log cleanup.
- **Cross-Platform CI Verification (Draft PR [#95](https://github.com/blunderstone/leap/pull/95)):** Verified on macOS (Bash 3.2.57), GitHub Actions `ubuntu-latest` (`scripts/run-all-checks.sh`), and GitHub Actions `windows-latest` (all shell suites plus live `windows-gitbash.test.sh` `schtasks.exe` registration, execution, and deletion).

### Test Results

- `scripts/qmd/tests/qmd-config.test.sh`: **230 passed, 0 failed** (130 new assertions added; previously 100)
- `scripts/qmd/tests/pre-commit-qmd.test.sh`: **41 passed, 0 failed** (20 new assertions added; previously 21)
- `scripts/tests/test_assert_lib.sh`: **29 passed, 0 failed**
- `check-md` pytest suite: **660 passed, 0 failed** (94% coverage)
- `scripts/tests/test_install_skills.py` & `scripts/tests/test_setup_flags.sh`: **all passed**
- `check-md` Markdown linter: **0 errors** across 125 files (0 violations on all created/modified Markdown files)
- GitHub Actions CI (`87753d1` on PR [#95](https://github.com/blunderstone/leap/pull/95)):
  - `validate` (`ubuntu-latest`): **PASSED (36s)**
  - `validate-windows` (`windows-latest`, including live `windows-gitbash.test.sh`): **PASSED (2m43s)**

## Documentation

### Implementation Documentation

- Updated `scripts/qmd/README.md` with embed-only scheduling rationale, observed-health auto-repair design notes, bounded pending-embedding surfacing, and Windows `bash.exe -l` portability notes.

### Source Comments

- Added concise *why*-focused inline comments in `scripts/qmd/qmd-config` (macOS TCC constraints, `kickstart` error fallback, `cron_awk_qmd` comment filtering, Windows Task Scheduler HRESULT codes `267009`/`267011`, and observed-health preservation guarantees) and `scripts/qmd/pre-commit-qmd` (bounded 5-second `qmd status` timeout and ANSI-tolerant parsing).

### Usage Documentation

- Updated `kb/guide-qmd-config.md` ("Keeping embeddings current" and new "Troubleshooting: macOS TCC protected folders" subsection).

## Permanent Documentation Assessment

Evaluated feature artifacts under `kb/feature/faseidl/qmd-schedule-tcc-fix/` for permanent insights before closing this branch:

- **MacOS TCC behavior & troubleshooting:** Migrated permanently into `kb/guide-qmd-config.md` (updated "Keeping embeddings current" and added the dedicated macOS TCC troubleshooting section).
- **Tooling architecture & cross-platform scheduling design:** Migrated permanently into `scripts/qmd/README.md`.
- **No separate ADR required:** Changes are localized refinements to the shared QMD helper scripts and do not alter LEAP's core methodology or document taxonomy.

### Documentation Preserved

- Updated `kb/guide-qmd-config.md` with embed-only scheduling documentation, self-healing re-run behavior, pending-embedding notices, and macOS TCC (`Operation not permitted` / exit `126`) troubleshooting.
- Updated `scripts/qmd/README.md` with updated file descriptions, design notes, and Windows portability notes.

## Breaking Changes

None. Existing working custom LaunchAgents and crontabs are preserved untouched, legacy `qmd-refresh` crontab entries are deduplicated cleanly on repair/upgrade and removed cleanly on `--remove-schedule` / `--uninstall`, and `scripts/qmd/qmd-refresh` remains unchanged for interactive use.

## Migration Guide

### For Users

- **Users hitting macOS TCC exit `126` or broken schedules:** Re-run `./utils/qmd/qmd-config` (or `./scripts/qmd/qmd-config`). Setup automatically detects the unhealthy schedule, replaces it with `<resolved-qmd-binary> embed`, and verifies execution via `launchctl kickstart`.
- **Users with working hand-edited schedules:** No action required; `qmd-config` leaves healthy custom schedules untouched.

### For Developers

- No action required. Run `bash scripts/run-all-checks.sh` to verify all QMD and repository checks locally.

## Known Limitations

- Post-install verification via `launchctl kickstart` requires a macOS GUI session (`gui/<uid>`); in headless SSH sessions without a GUI domain, `qmd-config` emits a non-fatal warning and advises inspecting `/tmp/qmd-refresh.log` after the next run.
- `qmd-config` does not attempt to automate macOS Full Disk Access grants; if a developer explicitly installs the `qmd` binary itself inside a TCC-protected folder (`~/Documents`, etc.), `qmd-config` warns and directs them to install `qmd` in an unprotected location.

## Future Work

- None required for [#73](https://github.com/blunderstone/leap/issues/73). Any future upstream changes to `qmd status` output formatting can be added cleanly to `parse_pending_embeddings()`.

## Performance Impact

- **Scheduled job:** Faster and lighter than before (runs only `qmd embed` instead of scanning repository files with `qmd update` + `qmd embed`).
- **Pre-commit hook (`pre-commit-qmd`):** Adds a fast SQLite-backed `qmd status` check strictly bounded to 5 seconds after `qmd update` succeeds; typical overhead is under 200 ms, and failures/timeouts never block commits.
- **Impact:** Positive (faster scheduled refresh, immediate observability of embedding lag, negligible commit overhead).

## Related Issues

- Closes #73: Scheduled QMD refresh fails on macOS TCC-protected directories, reports false install success, never repairs broken schedules, and hides pending embeddings.
- Draft PR: [#95](https://github.com/blunderstone/leap/pull/95)

## Verification Steps

1. Checkout the branch: `git checkout faseidl/qmd-schedule-tcc-fix`
2. Run the unified check suite: `bash scripts/run-all-checks.sh`
3. Verify Markdown compliance: `check-md`
4. Confirm CI checks on PR [#95](https://github.com/blunderstone/leap/pull/95) (`validate` on `ubuntu-latest` and `validate-windows` on `windows-latest`) are green.
5. Optionally test on macOS in a repo under `~/Documents`: run `./scripts/qmd/qmd-config`, confirm `~/Library/LaunchAgents/local.qmd.refresh.plist` invokes `<qmd-bin> embed`, and confirm `launchctl list | grep local.qmd.refresh` reports status `0`.
