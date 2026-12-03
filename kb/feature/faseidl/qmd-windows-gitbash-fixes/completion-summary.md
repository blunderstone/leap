# Windows/Git Bash QMD & Subdirectory Setup Fixes Completion Summary

**Branch:** `faseidl/qmd-windows-gitbash-fixes`<br>
**Base Branch:** `main`<br>
**Date:** 2026-12-03<br>
**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Tracking Issue:** Fixes [#70](https://github.com/blunderstone/leap/issues/70)

---

## Overview

This feature resolves all four defects reported in [#70](https://github.com/blunderstone/leap/issues/70) affecting LEAP's QMD and setup scripts under Windows Git Bash (MSYS2) and monorepo subdirectory layouts, and adds a live `windows-latest` Git Bash CI job to prevent Windows regressions alongside the existing macOS and Linux suites.

Without a local Windows workstation, running the new `validate-windows` GitHub Actions job empirically verified all fixes against real Windows binaries (`node.exe`, GNU `mktemp`, `cygpath.exe`, and `schtasks.exe`) and caught two additional real-world bugs during Phase 3 CI verification: Windows `schtasks.exe` converting single quotes inside `/tr` into double quotes (which broke nested `-lc` quotes on paths with spaces) and an unguarded `crontab -l | grep -v` pipeline inside `qmd-config --uninstall` on Linux when no crontab existed.

## What Changed

### High-Level Summary

- Scoped `MSYS2_ARG_CONV_EXCL='*'` strictly to `qmd context add` and `schtasks` invocations in `scripts/qmd/qmd-config` so `/` URIs and Windows slash flags pass verbatim without breaking POSIX-to-Windows path conversion for filesystem paths.
- Replaced BSD-only `mktemp -t qmd-precommit` in `scripts/qmd/pre-commit-qmd` with a portable `XXXXXX` template and added a stderr diagnostic warning on failure instead of silently no-oping.
- Fixed Windows Task Scheduler registration in `scripts/qmd/qmd-config` to dynamically locate Git `bash.exe` via `cygpath` and invoke `qmd-refresh --quiet` via `bash.exe -l "<refresh_script>" --quiet` instead of PowerShell, with error reporting on `schtasks` failures and `QMD_SCHEDULE_LABEL` override support.
- Refactored Git hooks directory and top-level resolution in `scripts/qmd/qmd-config` (both Section 7 wiring and `--uninstall` cleanup) to use `git rev-parse`, supporting standard repos, submodules, linked worktrees, and monorepo subdirectories.
- Fixed `.gitmodules` detection in `scripts/setup-leap.sh` to resolve the Git top-level via `git rev-parse --show-toplevel` and match the exact relative LEAP path (`leap`, `<subdir>/leap`, or deeper).
- Guarded `qmd-config --uninstall` schedule removal with `if schedule_installed` and hardened Linux `cron)` removal against empty crontabs under `set -euo pipefail`.
- Added `scripts/qmd/tests/pre-commit-qmd.test.sh` (registered in `scripts/run-all-checks.sh`), `scripts/qmd/tests/windows-gitbash.test.sh` (live Windows Git Bash integration suite), and a `validate-windows` (`windows-latest`, Git Bash) job in `.github/workflows/ci.yml`.
- Updated `scripts/qmd/README.md` with documentation for the new test suites and Windows Git Bash portability details.

### Detailed Changes

#### QMD Setup & Scheduling (`scripts/qmd/qmd-config`)

- **Scoped MSYS2 guard (`emit_context`):** Prefixed `qmd context add "$uri" "$text"` with `MSYS2_ARG_CONV_EXCL='*'` so bare `"/"` is never rewritten to `C:/Program Files/Git/`, while keeping `qmd collection add` and `node` free of `MSYS2_ARG_CONV_EXCL`.
- **Dynamic Git Bash resolution (`resolve_windows_bash`):** Prefers `<GitRoot>\bin\bash.exe` via `cygpath -w /` + `cygpath -u`, falling back to `cygpath -w "$(command -v bash)"` with `.exe` normalization.
- **MSYS2-safe `schtasks` invocation:** Guarded `schtasks /query`, `schtasks /create`, and `schtasks /delete` with `MSYS2_ARG_CONV_EXCL='*'`, switched `/tr` from PowerShell to `"${win_bash}" -l "${REFRESH_SCRIPT}" --quiet`, surfaced `schtasks` error output on stderr for install/remove failures, and added `QMD_SCHEDULE_LABEL` override support.
- **Unified Git hooks resolution (`resolve_git_hooks_location`):** Shared between Section 7 and `--uninstall`; preserves parent-repo redirect for submodule `.git` files (excluding worktree pointers matching `[/\\]worktrees[/\\]`), resolves `--show-toplevel` and `--git-path hooks` (both relative and absolute paths), and resolves nested `pre-commit-qmd` paths via canonical `pwd -P` comparison against `$SCRIPT_DIR`.
- **Safe `--uninstall` scheduling cleanup:** Checked `if schedule_installed` before calling `remove_schedule` and guarded `cron)` `crontab -l | grep -v` against empty crontabs under `pipefail`.

#### Pre-Commit Hook (`scripts/qmd/pre-commit-qmd`)

- Replaced `mktemp -t qmd-precommit` with a portable template normalizing `${TMPDIR:-/tmp}` (`${tmp_dir%/}/qmd-precommit.XXXXXX`) plus a `/tmp/qmd-precommit.XXXXXX` fallback.
- Emits `qmd: failed to create temporary log file; skipping index update.` to stderr before returning `0` if temporary log creation fails, keeping the hook non-blocking without failing silently.

#### Workspace Bootstrapper (`scripts/setup-leap.sh`)

- Replaced `$PWD/.gitmodules` substring matching (`grep -q "path = leap"`) with top-level `.gitmodules` inspection via `git rev-parse --show-toplevel`, canonical `pwd -P` relative path computation, and exact entry matching via `git config --file "$GIT_TOPLEVEL/.gitmodules" --get-regexp '^submodule\..*\.path$'`.

#### CI & Verification Infrastructure

- Added `validate-windows` job (`runs-on: windows-latest`, `defaults.run.shell: bash`) to `.github/workflows/ci.yml` running `test_assert_lib.sh`, `test_setup_flags.sh`, `pre-commit-qmd.test.sh`, `qmd-config.test.sh`, and `windows-gitbash.test.sh`.
- Registered `scripts/qmd/tests/pre-commit-qmd.test.sh` (`PRE_COMMIT_QMD_TEST`) in `scripts/run-all-checks.sh` and added Scenario 8 coverage in `scripts/tests/test_run_all_checks.sh`.
- Added a hermetic `check-md` stub in `scripts/tests/test_setup_flags.sh` so setup flag tests do not attempt `pip install` on runners without `check-md` preinstalled.

### New Files

- `scripts/qmd/tests/pre-commit-qmd.test.sh` - Behavioral test suite for `pre-commit-qmd` including a GNU-strict `mktemp` wrapper enforcing `XXXXXX` templates, log cleanup/preservation, skip behavior, and `mktemp` failure warning verification.
- `scripts/qmd/tests/windows-gitbash.test.sh` - Live Windows Git Bash (MSYS2) integration suite testing real `node.exe` argument conversion, GNU `mktemp`, and end-to-end `schtasks.exe` registration, execution, and removal (skips cleanly on macOS/Linux).
- `kb/feature/faseidl/qmd-windows-gitbash-fixes/goals.md` - Feature goals and requirements.
- `kb/feature/faseidl/qmd-windows-gitbash-fixes/plan.md` - Three-phase TDD implementation plan.
- `kb/feature/faseidl/qmd-windows-gitbash-fixes/completion-summary.md` - This completion summary.

### Modified Files

- `scripts/qmd/qmd-config` - Scoped `MSYS2_ARG_CONV_EXCL`, `resolve_windows_bash`, `bash.exe -l` `schtasks` command, `QMD_SCHEDULE_LABEL`, `resolve_git_hooks_location`, nested `QMD_HOOK_PATH` resolution, and safe `--uninstall` schedule removal.
- `scripts/qmd/pre-commit-qmd` - Portable `XXXXXX` `mktemp` template and non-silent stderr failure warning.
- `scripts/setup-leap.sh` - Top-level `.gitmodules` exact relative-path matching for root and monorepo subdirectory submodules.
- `scripts/qmd/tests/qmd-config.test.sh` - Added Tests 13 (MSYS2 scoping), 14a–14d (Windows `schtasks` mocking with spaced paths and error warnings), and 15a–15e (monorepo, standard, submodule, worktree, and non-git hook install/`--uninstall`).
- `scripts/tests/test_setup_flags.sh` - Added Tests 12–14 (monorepo subdirectory, root-level, and non-matching `.gitmodules` detection) and hermetic `check-md` test stub.
- `scripts/run-all-checks.sh` - Registered `pre-commit-qmd.test.sh` (`PRE_COMMIT_QMD_TEST`).
- `scripts/tests/test_run_all_checks.sh` - Added `PRE_COMMIT_QMD_TEST` override and Scenario 8.
- `.github/workflows/ci.yml` - Added `validate-windows` (`windows-latest`, Git Bash) CI job.
- `scripts/qmd/README.md` - Documented new test suites, `QMD_SCHEDULE_LABEL`, and Windows Git Bash portability behavior.

### Deleted Files

None.

## Key Implementation Details

### Technical Decision 1: `bash.exe -l "<script>" --quiet` Over `bash.exe -lc`

The original plan proposed `"<win_bash>" -lc "'<refresh_script>' --quiet"`. When executed against real `schtasks.exe` in GitHub Actions `windows-latest`, `schtasks.exe` automatically rewrote single quotes inside `/tr` into double quotes (`-lc ""/c/.../win repo with spaces/.../qmd-refresh" --quiet"`), splitting the spaced path and causing `bash.exe` to fail with exit code `127`. Switching to `"<win_bash>" -l "<refresh_script>" --quiet` starts a login shell (loading `/etc/profile` and user `PATH`) and executes the script directly with zero nested quotes, eliminating `schtasks.exe` quote mangling and shell-evaluation injection risks.

### Technical Decision 2: Per-Command `MSYS2_ARG_CONV_EXCL='*'` Scoping

Setting `MSYS2_ARG_CONV_EXCL` globally breaks legitimate POSIX-to-Windows conversion for filesystem paths passed to `qmd collection add` and `node`. Scoping `MSYS2_ARG_CONV_EXCL='*'` strictly to `qmd context add` and `schtasks` calls preserves filesystem path conversion while preventing `/` context URIs and `/create`/`/query`/`/delete` flags from being rewritten into Git installation paths.

### Technical Decision 3: Canonical `pwd -P` Relative-Path Matching

Both `qmd-config` (locating nested `pre-commit-qmd` inside `HOOKS_REPO_ROOT`) and `setup-leap.sh` (matching `$LEAP_DIR` against top-level `.gitmodules` entries) normalize both paths through `cd ... && pwd -P`. This guarantees identical path formats across macOS (`/var` vs `/private/var` symlinks), Linux symlinks, and Windows Git Bash (`C:/...` from `git rev-parse` vs `/c/...` from MSYS2).

### Architecture Changes

- Consolidated Git hooks directory resolution in `scripts/qmd/qmd-config` into a single `resolve_git_hooks_location` helper shared symmetrically by Section 7 (install) and `--uninstall`.
- Added `QMD_SCHEDULE_LABEL` override (mirroring `QMD_PLATFORM`) so live Windows Task Scheduler integration tests run in complete isolation without colliding with a developer's real `local.qmd.refresh` task.

## Testing

### Test Coverage

- **Shell Suites (Behavioral Coverage):** All four defects, all five repository layouts (standard, submodule, worktree, monorepo subdirectory, non-git), error boundaries (`mktemp` failure, `schtasks` create/delete failures, empty Linux crontab), and live Windows MSYS2 / `schtasks.exe` execution are covered by automated shell tests.
- **Python `check-md` Suite (Regression Baseline):** 94% statement coverage (`1660` statements, `98` missed; unchanged from baseline).

### Test Strategy

- **Unit & Mocked Behavioral Tests (macOS Bash 3.2, Linux Bash 5, Windows Git Bash):** Spy `qmd`, mock `schtasks`/`cygpath`, and a GNU-strict `mktemp` wrapper enforce cross-platform contracts on every host OS.
- **Live Windows Git Bash Integration Tests (`windows-gitbash.test.sh`):** Executes on `windows-latest` against real native Windows `node.exe`, Windows GNU `mktemp`, `cygpath.exe`, and `schtasks.exe` (registering, triggering via `/run`, asserting marker-file creation, and deleting the isolated test task via `trap`).
- **Cross-Platform CI Gating:** Verified simultaneously across local macOS (Bash 3.2.57), GitHub Actions `ubuntu-latest` (`validate`), and GitHub Actions `windows-latest` (`validate-windows`).

### Test Results

- **Local macOS (`PATH="$PWD/check-md/.venv/bin:$PATH" bash scripts/run-all-checks.sh`):** All 7 checks passed with zero failures:
  - `check-md`: 121 files checked, 0 errors (2 pre-existing `MD-MATH-001` warnings in unrelated historical feature docs)
  - `pytest` (`check-md/tests/`): 660 passed (94% coverage)
  - `install-skills` (`test_install_skills.py`): 14 passed
  - `setup-leap flags` (`test_setup_flags.sh`): 51 passed, 0 failed (+6 new assertions)
  - `QMD config` (`qmd-config.test.sh`): 100 passed, 0 failed (+40 new assertions)
  - `pre-commit-qmd` (`pre-commit-qmd.test.sh`): 21 passed, 0 failed (new suite)
  - `assert-lib` (`test_assert_lib.sh`): 29 passed, 0 failed
  - `test_run_all_checks.sh`: 8 passed, 0 failed (+1 new scenario)
- **GitHub Actions `validate` (`ubuntu-latest`, Draft PR [#94](https://github.com/blunderstone/leap/pull/94)):** PASSED (`19s`).
- **GitHub Actions `validate-windows` (`windows-latest` Git Bash, Draft PR [#94](https://github.com/blunderstone/leap/pull/94)):** PASSED (`1m33s`), including `windows-gitbash.test.sh` (24 passed, 0 failed).

## Documentation

### Structured API Documentation

- Not applicable (Bash scripts). All new helper functions (`resolve_windows_bash`, `resolve_git_hooks_location`) include structured header comments describing inputs, outputs, and side effects.

### Implementation Documentation

- Updated `scripts/qmd/README.md` with descriptions of `tests/pre-commit-qmd.test.sh`, `tests/windows-gitbash.test.sh`, `QMD_SCHEDULE_LABEL`, and Windows Git Bash portability details.

### Source Comments

- Added concise *why*-focused inline comments explaining per-command `MSYS2_ARG_CONV_EXCL` scoping, portable `XXXXXX` `mktemp` template requirements, `bash.exe -l` vs `schtasks` quote handling, submodule vs. worktree `.git` file discrimination, and top-level `.gitmodules` lookup.

### Usage Documentation

- Updated `scripts/qmd/README.md` test invocation commands and portability section.

## Permanent Documentation Assessment

### Assessment Questions

- **Did we learn something valuable about the technology or domain?** Yes — Windows `schtasks.exe` silently rewrites single quotes in `/tr` to double quotes, breaking `bash -lc "'<path with spaces>'"`, whereas `bash.exe -l "<path>" --quiet` avoids nested quoting entirely; and MSYS2 path conversion must be scoped per-command rather than globally.
- **Did we make an architectural decision that should be recorded?** No new repository-wide ADR is needed; the existing QMD tooling architecture and Bash 3.2 portability policy remain unchanged.
- **Did we discover a best practice worth sharing?** Documented directly alongside the tooling in `scripts/qmd/README.md` and inline comments in `scripts/qmd/qmd-config`.
- **Is there technical debt that needs tracking?** None introduced.
- **Did we create implementation documentation that applies beyond this feature?** Updated permanent tooling documentation in `scripts/qmd/README.md`.

### Documentation Preserved

- Updated `scripts/qmd/README.md` (permanent tooling guide) with Windows Git Bash `MSYS2_ARG_CONV_EXCL` scoping, `bash.exe -l` scheduling behavior, and test runner documentation.

## Breaking Changes

None.

## Migration Guide

No action required for macOS or Linux users. Windows Git Bash users who previously ran `qmd-config` and hit the incomplete setup or broken PowerShell scheduled task can re-run `qmd-config` (or `qmd-config --remove-schedule && qmd-config`) to replace the old PowerShell scheduled task with the working Git Bash task and wire the pre-commit hook.

## Known Limitations

- Windows support continues to assume Git for Windows (Git Bash / MSYS2) with `cygpath` and `bash.exe` available; native PowerShell-only or `cmd.exe`-only rewrites remain out of scope.
- `check-md` Python matrix testing on Windows was out of scope for [#70](https://github.com/blunderstone/leap/issues/70); `validate-windows` covers the LEAP shell scripts and integration suite.

## Future Work

- Optionally add a Windows Python matrix leg for `check-md` in a separate issue if full Windows Python CI coverage is desired.

## Performance Impact

- **Baseline performance:** No measurable runtime change on macOS or Linux.
- **After changes:** Replacing `sed` single-quote escaping with direct `bash.exe -l` invocation removes an extra subshell/fork on Windows schedule creation, and `resolve_git_hooks_location` adds at most two fast local `git rev-parse` calls during setup/uninstall.
- **Impact:** Neutral.

## Related Issues

- Fixes [#70](https://github.com/blunderstone/leap/issues/70): Windows/Git Bash QMD and monorepo subdirectory setup defects.
- Draft PR [#94](https://github.com/blunderstone/leap/pull/94): CI verification PR for this branch.

## Verification Steps

1. Checkout the branch: `git checkout faseidl/qmd-windows-gitbash-fixes`
2. Run the unified local check suite: `PATH="$PWD/check-md/.venv/bin:$PATH" bash scripts/run-all-checks.sh`
3. Run the runner meta-test suite: `bash scripts/tests/test_run_all_checks.sh`
4. Verify non-Windows skip safety: `bash scripts/qmd/tests/windows-gitbash.test.sh`
5. Confirm both GitHub Actions jobs (`validate` on `ubuntu-latest` and `validate-windows` on `windows-latest`) are green on PR [#94](https://github.com/blunderstone/leap/pull/94).

## Acknowledgments

Thank you to `tlockperform3d` for the detailed empirical Windows 11 / Git Bash bug report and root-cause analysis in [#70](https://github.com/blunderstone/leap/issues/70).
