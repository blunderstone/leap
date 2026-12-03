# Windows/Git Bash QMD & Subdirectory Setup Fixes Goals

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-03<br>
**Tracking Issue:** [#70](https://github.com/blunderstone/leap/issues/70)

---

## Quick Summary

Fix four empirically verified defects affecting LEAP's QMD and setup scripts on Windows (Git Bash / MSYS2) and monorepo subdirectory layouts, while adding a `windows-latest` Git Bash CI job to verify Windows behavior end-to-end without regressing macOS or Linux.

## Executive Summary

Setting up LEAP with QMD on Windows under Git Bash (MSYS2) in a monorepo subdirectory layout exposed four defects in `scripts/qmd/qmd-config`, `scripts/qmd/pre-commit-qmd`, and `scripts/setup-leap.sh`. Three of them fail silently—reporting success while performing no work—and the first aborts `qmd-config` midway through execution so MCP server registration, pre-commit hook wiring, scheduled refresh setup, and initial indexing/embedding never run at all.

Specifically:

1. **MSYS2 path mangling in `emit_context "/"`:** Under Git Bash, passing a bare `"/"` argument to the native Windows `qmd` binary causes MSYS2 to rewrite it to `C:/Program Files/Git/`, making `qmd context add` exit non-zero and abort `qmd-config` (under `set -euo pipefail`) at Section 5 before Sections 6–9 run.
2. **GNU `mktemp` rejection in `pre-commit-qmd`:** `mktemp -t qmd-precommit` omits the required `XXXXXX` template placeholder, which GNU `mktemp` (used in both Git Bash and Linux) rejects; the `|| exit 0` guard then turns the entire pre-commit hook into a silent no-op.
3. **Broken Windows Task Scheduler command (`schtasks`):** `install_schedule` registers PowerShell to invoke the extensionless `#!/usr/bin/env bash` script `qmd-refresh`, causing Windows ShellExecute to trigger an interactive app picker that cannot appear in a hidden task while returning exit code 0. Additionally, `schtasks` slash-prefixed flags (`/create`, `/query`, `/delete`, `/tn`, `/tr`, `/sc`, `/st`, `/f`) are themselves exposed to MSYS2 path conversion when invoked from Git Bash.
4. **Missing monorepo subdirectory support for hooks and `.gitmodules`:** Both `qmd-config` (Section 7 hook wiring and `--uninstall` cleanup) and `setup-leap.sh` (submodule recursion check) assume `.git` and `.gitmodules` live directly inside `REPO_ROOT` / `$PWD`, missing repositories where LEAP is adopted inside a subdirectory (e.g., `<subdir>/leap`).

Because development happens on macOS without a local Windows workstation, we will also add a `windows-latest` Git Bash job to `.github/workflows/ci.yml` so every Windows-specific fix—including real MSYS2 argument conversion, `mktemp`, `cygpath` / `bash.exe` resolution, and `schtasks` task registration/execution—is verified empirically on Windows in CI alongside existing macOS and Linux test suites.

## Risk and Complexity Assessment

**Overall Risk:** MEDIUM

Although the individual root causes are clearly documented and well isolated, Windows Task Scheduler (`schtasks`) command-line quoting, dynamic `bash.exe` path resolution (including paths with spaces), and MSYS2 path-conversion rules cannot be exercised locally on macOS. Additionally, changes to Git repository and hook resolution touch shared code paths used on macOS and Linux. Adding a `windows-latest` Git Bash CI job plus comprehensive cross-platform behavioral tests mitigates both Windows uncertainty and non-Windows regression risk.

**Overall Complexity:** MEDIUM

Fixes span three Bash scripts (`scripts/qmd/qmd-config`, `scripts/qmd/pre-commit-qmd`, `scripts/setup-leap.sh`), shell test suites, and GitHub Actions CI configuration (`.github/workflows/ci.yml`), while preserving macOS Bash 3.2 compatibility and zero regression across `launchd`, `cron`, and `schtasks` code paths.

## Objectives

1. Prevent MSYS2 path conversion from corrupting bare `/` context URIs and `schtasks` flags without interfering with legitimate POSIX-to-Windows path conversion (such as `--repo-root`).
2. Make `scripts/qmd/pre-commit-qmd` create temporary log files portably across BSD `mktemp` (macOS) and GNU `mktemp` (Linux and Git Bash), and report failures instead of silently no-oping.
3. Fix Windows scheduled refresh registration in `scripts/qmd/qmd-config` so `schtasks` invokes `qmd-refresh --quiet` through Git Bash (`bash.exe -lc`) and reliably updates collections and embeddings.
4. Resolve Git hooks directories and `.gitmodules` entries via `git rev-parse` so standard repos, submodules, worktrees, and monorepo subdirectory layouts all work consistently across setup, hook wiring, and `--uninstall`.
5. Add automated behavioral tests (locally and on a `windows-latest` Git Bash CI runner) verifying all four fixes while guaranteeing zero breakage on macOS and Linux.

## Requirements

### Functional Requirements

- **REQ-1 (Scoped MSYS2 Path-Conversion Guard for `emit_context`):**
  - In `scripts/qmd/qmd-config`, prefix only the `qmd context add` command inside `emit_context` with `MSYS2_ARG_CONV_EXCL='*'` so `"/"` (and `qmd://...` URIs) are passed verbatim to `qmd` on Git Bash / MSYS2.
  - Do not set `MSYS2_ARG_CONV_EXCL` globally, preserving normal MSYS2 POSIX-to-Windows path conversion for filesystem paths such as `--repo-root` passed to `qmd collection add` and `node`.
  - Confirm `qmd-config` completes all nine sections on Windows/Git Bash without aborting at Section 5.
- **REQ-2 (Portable `mktemp` and Non-Silent Error Handling in `pre-commit-qmd`):**
  - In `scripts/qmd/pre-commit-qmd`, replace `mktemp -t qmd-precommit` with a portable template containing `XXXXXX` (e.g., `mktemp "${TMPDIR%/:-/tmp}/qmd-precommit.XXXXXX"` with a `/tmp` fallback) that succeeds on macOS (BSD `mktemp`), Linux (GNU `mktemp`), and Windows Git Bash (GNU `mktemp`).
  - If temporary log file creation still fails, print a diagnostic warning to stderr before returning `0` so the hook remains non-blocking for commits without failing silently.
- **REQ-3 (Working Windows Scheduled Refresh via Git Bash & MSYS2-Safe `schtasks`):**
  - In `scripts/qmd/qmd-config`, scope `MSYS2_ARG_CONV_EXCL='*'` to all `schtasks` calls (`schedule_installed`, `install_schedule`, and `remove_schedule`) so MSYS2 does not rewrite Windows slash flags (`/query`, `/create`, `/delete`, `/tn`, `/tr`, `/sc`, `/st`, `/f`) into Git installation paths.
  - In `install_schedule` (`schtasks)` branch), replace the broken PowerShell invocation of the extensionless `qmd-refresh` script with a Git Bash invocation (`"<win_bash_exe>" -lc "'<posix_refresh_script>' --quiet"`) so Task Scheduler actually executes `qmd-refresh --quiet`.
  - Dynamically locate the Windows path to Git Bash (`bash.exe`) from the active Git Bash environment (rather than hardcoding `C:\Program Files\Git\bin\bash.exe`), safely handling spaces in both the `bash.exe` path and `qmd-refresh` path.
  - Ensure `install_schedule` and `remove_schedule` surface actionable warnings on stderr if `schtasks` fails rather than silently ignoring errors, while leaving the `launchd` (macOS) and `cron` (Linux/BSD) branches completely unchanged.
- **REQ-4 (Git Top-Level Hook Resolution & Subdirectory `.gitmodules` Detection):**
  - In `scripts/qmd/qmd-config` Section 7 (hook wiring) and `--uninstall` (hook cleanup), resolve the Git top-level (`git -C "$REPO_ROOT" rev-parse --show-toplevel`) and hooks directory (`git -C "$REPO_ROOT" rev-parse --git-path hooks`) so standard repositories, submodule checkouts, worktrees, and ordinary subdirectories inside a monorepo are all supported.
  - Preserve existing submodule redirect behavior when `REPO_ROOT` itself is a submodule (its own `.git` file points into a parent repository's `.git/modules/...`), while supporting monorepo subdirectories where `REPO_ROOT` has no `.git` file or directory of its own.
  - Locate `pre-commit-qmd` relative to the resolved Git top-level (`HOOKS_REPO_ROOT`), including when LEAP is nested inside a subdirectory (e.g., `<subdir>/leap/scripts/qmd/pre-commit-qmd` or arbitrary depth under `$REPO_ROOT`).
  - In `scripts/setup-leap.sh`, locate `.gitmodules` at the Git top-level (`git rev-parse --show-toplevel`) and check for the `leap` submodule path relative to that top-level (e.g., `leap` or `<subdir>/leap`) rather than assuming `.gitmodules` is in `$PWD` with a hardcoded `path = leap` entry.
- **REQ-5 (Windows Git Bash CI Verification):**
  - Add a dedicated Windows job (`runs-on: windows-latest`, using `shell: bash`) to `.github/workflows/ci.yml` that executes the QMD and setup shell test suites plus Windows-specific verification tests under real Git Bash / MSYS2.
  - Verify empirically on `windows-latest` that: (a) `emit_context "/"` passes literal `"/"` to a native Windows binary (`node`) while `--repo-root` still converts; (b) `pre-commit-qmd` creates a log file and invokes `qmd update`; (c) `install_schedule` / `schedule_installed` / `remove_schedule` work end-to-end against real `schtasks` (creating, running a marker-based refresh, verifying execution, and deleting the test task).

### Non-Functional Requirements

- **Bash 3.2 Portability:** All modifications to `scripts/qmd/qmd-config`, `scripts/qmd/pre-commit-qmd`, and `scripts/setup-leap.sh` must remain fully compatible with Bash 3.2 (macOS default) as well as Bash 4+/5+ (Linux and Git Bash).
- **Non-Windows Isolation:** Windows-specific behavior (`MSYS2_ARG_CONV_EXCL`, `cygpath`, `schtasks`) must be strictly isolated so macOS (`launchd`) and Linux (`cron`) behavior is preserved without regressions.
- **No New Runtime Dependencies:** Use only tools already required by LEAP/QMD (`bash`, `git`, `node`, `mktemp`, and standard Windows/Git Bash utilities like `cygpath` and `schtasks` on Windows).
- **CI Hygiene:** Any scheduled task created during Windows CI tests must use a test-specific label (or clean up reliably via `trap`) so runners are never left in a dirty state.

### Testing Requirements

- **Unit & Behavioral Shell Tests (`scripts/qmd/tests/qmd-config.test.sh`):**
  - Verify `emit_context "/"` sets `MSYS2_ARG_CONV_EXCL='*'` for `qmd context add` while leaving `qmd collection add` free of `MSYS2_ARG_CONV_EXCL`.
  - Verify `QMD_PLATFORM=MINGW64_NT-10.0` (and mocked `schtasks` / `cygpath`) generates a valid `bash.exe -lc` command string, handles spaces in paths, passes `MSYS2_ARG_CONV_EXCL='*'` to `schtasks`, and warns on `schtasks` failure.
  - Verify hook wiring and `--uninstall` across all four repository layouts: (1) standard git repo, (2) submodule checkout (`REPO_ROOT/.git` file), (3) monorepo subdirectory with LEAP at `<subdir>/leap`, and (4) non-git directory (graceful warning).
  - Verify `launchd` (macOS) and `cron` (Linux) scheduling plans remain completely unchanged.
- **Pre-Commit Hook Tests (new or extended shell test suite):**
  - Verify `scripts/qmd/pre-commit-qmd` runs `qmd update` when a `.md` file is staged, removes its temp log on success, preserves and reports the temp log on failure, skips cleanly when no `.md` file is staged, and warns (rather than silently exiting) if `mktemp` fails.
- **Setup Script Subdirectory Tests (`scripts/tests/test_setup_flags.sh`):**
  - Verify `scripts/setup-leap.sh` detects a `leap` submodule located at `<subdir>/leap` when `.gitmodules` lives at the parent monorepo top-level, and configures `submodule.recurse = true`.
- **Cross-Platform CI Verification:**
  - Local macOS execution of `scripts/run-all-checks.sh` passes with zero failures.
  - GitHub Actions `ubuntu-latest` job passes with zero failures.
  - GitHub Actions `windows-latest` (Git Bash) job passes with zero failures, including real MSYS2 conversion and `schtasks` end-to-end verification.

### Documentation Requirements

- Add concise inline comments in `scripts/qmd/qmd-config`, `scripts/qmd/pre-commit-qmd`, and `scripts/setup-leap.sh` explaining the MSYS2 `MSYS2_ARG_CONV_EXCL` scoping, portable `mktemp` template, Git Bash `schtasks` invocation, and `git rev-parse` monorepo/submodule resolution.
- Update `scripts/qmd/README.md` if any Windows setup or troubleshooting notes need alignment with the new Git Bash scheduled-task behavior.
- Ensure all feature workflow documents (`goals.md`, `plan.md`, `completion-summary.md`) pass `check-md` cleanly.

## Success Criteria

- [x] `emit_context "/"` passes literal `"/"` to `qmd context add` under Git Bash / MSYS2 without disabling POSIX path conversion for `--repo-root` or `qmd collection add`, allowing `qmd-config` to complete all nine sections.
- [x] `scripts/qmd/pre-commit-qmd` uses a portable `XXXXXX` `mktemp` template that succeeds on macOS, Linux, and Windows Git Bash, and emits a stderr warning instead of silently no-oping if `mktemp` fails.
- [x] `scripts/qmd/qmd-config` guards all `schtasks` calls with `MSYS2_ARG_CONV_EXCL='*'` and schedules `qmd-refresh --quiet` via dynamically located Git `bash.exe -lc`, verified end-to-end on `windows-latest`.
- [x] `scripts/qmd/qmd-config` (hook wiring and `--uninstall`) and `scripts/setup-leap.sh` (`.gitmodules` / `submodule.recurse` detection) work across standard repos, submodules, and monorepo subdirectories (`<subdir>/leap`).
- [x] All non-Windows code paths (`launchd` on macOS, `cron` on Linux) remain unaffected and pass existing + new tests on macOS and `ubuntu-latest`.
- [x] `.github/workflows/ci.yml` includes a `windows-latest` Git Bash test job that passes alongside the existing `ubuntu-latest` job, and `scripts/run-all-checks.sh` passes with zero failures.

## Constraints

- **Bash 3.2 Compatibility:** Must avoid Bash 4+ features (associative arrays, `mapfile`, `${var,,}`, etc.) across all modified scripts.
- **No Unintended Release Triggers on Workflow Docs:** Ephemeral files under `kb/feature/` must use `chore(workflow):` or `docs(workflow):` commit prefixes; permanent script fixes use `fix(qmd):` / `fix(setup):`, and CI workflow additions use `chore(ci):` or `test(ci):`.
- **Non-Blocking Pre-Commit Hook:** `scripts/qmd/pre-commit-qmd` must always exit `0` so documentation indexing failures never block a developer's commit.

## Assumptions

- On Windows, LEAP's Bash scripts (`setup-leap.sh`, `qmd-config`, `qmd-refresh`, `pre-commit-qmd`) are run under Git for Windows (Git Bash / MSYS2), where `cygpath` and `bash.exe` are available.
- GitHub Actions `windows-latest` runners have Git Bash (MSYS2), Node.js, and `schtasks.exe` available for shell-level integration testing.
- Testing `schtasks` execution in Windows CI can use a temporary test task name (e.g., via an overridable `QMD_SCHEDULE_LABEL` environment variable, matching the existing `QMD_PLATFORM` testability pattern) and clean it up via `trap`.

## Out of Scope

- Native PowerShell-only or `cmd.exe`-only rewrites of `setup-leap.sh`, `qmd-config`, `qmd-refresh`, or `pre-commit-qmd` (Git Bash / MSYS2 remains the supported Windows shell).
- Changes to the upstream `@tobilu/qmd` Node.js package itself.
- Adding Windows Python (`check-md` / `pytest`) CI matrix builds beyond verifying the shell scripts affected by issue #70 (unless trivially needed).
