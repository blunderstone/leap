# Windows/Git Bash QMD & Subdirectory Setup Fixes Implementation Plan

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-03<br>
**Tracking Issue:** [#70](https://github.com/blunderstone/leap/issues/70)

---

## Overview

This plan delivers all four bug fixes from [#70](https://github.com/blunderstone/leap/issues/70) plus a `windows-latest` Git Bash CI verification job across three incremental phases. Each phase isolates a cohesive layer of change so non-Windows (`macOS` / `Linux`) regressions are prevented at every step and Windows-specific behavior (`MSYS2_ARG_CONV_EXCL`, GNU `mktemp`, `cygpath`/`bash.exe`, and `schtasks`) is empirically validated on real Windows runners before merge.

**Development Approach:** Use Test-Driven Development (TDD) throughout — write failing behavioral shell tests before modifying production scripts, following the Red-Green-Refactor cycle.

### Overall Assessment

- **Complexity:** MEDIUM — Touches three Bash 3.2-compatible scripts (`scripts/qmd/qmd-config`, `scripts/qmd/pre-commit-qmd`, `scripts/setup-leap.sh`), shell test suites, and `.github/workflows/ci.yml`.
- **Risk:** MEDIUM — Windows Task Scheduler (`schtasks`) quoting, `bash.exe` resolution, and MSYS2 argument conversion cannot be executed locally on macOS; adding a `windows-latest` Git Bash CI job in Phase 3 directly retires this risk.

---

## Phase 1: Core QMD MSYS2 Guards, Portable `mktemp`, and Windows `schtasks` Invocation

### Goals

- Prevent MSYS2 from rewriting bare `"/"` context URIs in `emit_context` (`REQ-1`) without disabling POSIX path conversion for `--repo-root` or `qmd collection add`.
- Replace the BSD-only `mktemp -t qmd-precommit` call in `scripts/qmd/pre-commit-qmd` with a portable `XXXXXX` template and non-silent failure warning (`REQ-2`).
- Fix Windows scheduled refresh (`schtasks`) in `scripts/qmd/qmd-config` to guard `schtasks` flags with `MSYS2_ARG_CONV_EXCL='*'` and invoke `qmd-refresh --quiet` via dynamically resolved Git `bash.exe -lc` (`REQ-3`).

### Approach

- **TDD RED:**
  - Extend `scripts/qmd/tests/qmd-config.test.sh` with spy/mock tests asserting:
    1. `emit_context "/"` runs `qmd context add` with `MSYS2_ARG_CONV_EXCL='*'` in its environment, while `qmd collection add` does **not** have `MSYS2_ARG_CONV_EXCL` set.
    2. Under `QMD_PLATFORM=MINGW64_NT-10.0` (with mock `schtasks`, mock `cygpath`, and optional `QMD_SCHEDULE_LABEL`), `install_schedule` invokes `schtasks /create` with `MSYS2_ARG_CONV_EXCL='*'` and a `/tr` command calling `bash.exe -lc` (not `powershell.exe`), handling spaces in paths safely; `schedule_installed` and `remove_schedule` also pass `MSYS2_ARG_CONV_EXCL='*'` to `schtasks`; and `schtasks` failures print a clear warning on stderr.
    3. Existing `Darwin` (`launchd`) and `Linux` (`cron`) test assertions remain untouched and passing.
  - Create `scripts/qmd/tests/pre-commit-qmd.test.sh` (using `scripts/lib/assert.sh`) and register it in `scripts/run-all-checks.sh` to verify `pre-commit-qmd`:
    1. Runs `qmd update` when a `.md` file is staged and cleans up its temp log on success.
    2. Reports the preserved log path when `qmd update` fails, still exiting `0`.
    3. Skips immediately when no `.md` file is staged.
    4. Emits a stderr warning (instead of silently no-oping) while exiting `0` if `mktemp` fails.
- **TDD GREEN:**
  - In `scripts/qmd/qmd-config`:
    - Update `emit_context` to invoke `MSYS2_ARG_CONV_EXCL='*' qmd context add "$uri" "$text"`.
    - Support `SCHEDULE_LABEL="${QMD_SCHEDULE_LABEL:-local.qmd.refresh}"` for isolated testing (mirroring `QMD_PLATFORM`).
    - Add a small helper (e.g., `resolve_windows_bash`) that resolves the Windows path to Git `bash.exe` dynamically via `cygpath -w` (preferring Git's `bin/bash.exe` when available, falling back to `cygpath -w "$(command -v bash)"`).
    - Update `schedule_installed`, `install_schedule`, and `remove_schedule` `schtasks)` branches to prefix `schtasks` with `MSYS2_ARG_CONV_EXCL='*'`, construct the `/tr` value as `"\"${win_bash}\" -lc \"'${escaped_refresh}' --quiet\""` (safely escaping any single quotes in `REFRESH_SCRIPT`), and surface stderr warnings when `schtasks` returns non-zero.
  - In `scripts/qmd/pre-commit-qmd`:
    - Replace `LOG="$(mktemp -t qmd-precommit 2>/dev/null)" || exit 0` with a portable template using `${TMPDIR:-/tmp}` (stripping any trailing slash via `${TMPDIR%/}`) and `qmd-precommit.XXXXXX`, with a fallback to `/tmp/qmd-precommit.XXXXXX`.
    - If `mktemp` still fails, log a clear warning to stderr (`qmd: failed to create temporary log file; skipping index update.`) before exiting `0`.
- **TDD REFACTOR:**
  - Verify Bash 3.2 compatibility across all modified lines and ensure inline comments clearly explain why `MSYS2_ARG_CONV_EXCL` is scoped per-command rather than globally.

### Testing

- Run `bash scripts/qmd/tests/qmd-config.test.sh` and `bash scripts/qmd/tests/pre-commit-qmd.test.sh` locally on macOS (Bash 3.2, BSD `mktemp`).
- Run full `scripts/run-all-checks.sh` to confirm zero regressions across all existing suites.
- Verify error paths: `mktemp` failure warning, `schtasks` failure warning, and non-Windows platform isolation (`Darwin`, `Linux`, unknown platform).

### Success Criteria

- [ ] `emit_context` scopes `MSYS2_ARG_CONV_EXCL='*'` strictly to `qmd context add`, and tests verify `qmd collection add` does not inherit it.
- [ ] `scripts/qmd/pre-commit-qmd` uses a portable `XXXXXX` `mktemp` template and warns on stderr if `mktemp` fails, covered by `scripts/qmd/tests/pre-commit-qmd.test.sh`.
- [ ] `scripts/qmd/qmd-config` guards all `schtasks` invocations with `MSYS2_ARG_CONV_EXCL='*'` and schedules `qmd-refresh --quiet` via dynamically resolved Git `bash.exe -lc`, covered by mocked Windows tests in `scripts/qmd/tests/qmd-config.test.sh`.
- [ ] All macOS/Linux (`launchd`/`cron`) tests and `scripts/run-all-checks.sh` pass with zero failures.
- [ ] Inline comments document MSYS2 scoping, portable `mktemp`, and Git Bash `schtasks` invocation.

### Explicitly Deferred

- Monorepo subdirectory Git hook and `.gitmodules` resolution (addressed in Phase 2).
- Real `windows-latest` GitHub Actions execution against live MSYS2 and `schtasks.exe` (addressed in Phase 3).

**Rationale:** Fixing the three self-contained QMD script defects first with local TDD mocks validates exact command shapes and preserves Bash 3.2 / macOS compatibility before refactoring repository layout resolution.

---

## Phase 2: Monorepo Subdirectory Hook Wiring & `.gitmodules` Detection

### Goals

- Refactor Git repository top-level and hooks directory resolution in `scripts/qmd/qmd-config` (both Section 7 hook wiring and `--uninstall` cleanup) to use `git rev-parse` (`REQ-4`).
- Support all repository layouts seamlessly: standard git repo, submodule checkout, worktree, and monorepo subdirectory (`<subdir>/leap`).
- Fix `scripts/setup-leap.sh` `.gitmodules` detection so `submodule.recurse` is prompted and configured when LEAP is a submodule inside a monorepo subdirectory (`REQ-4`).

### Approach

- **TDD RED:**
  - Add behavioral tests in `scripts/qmd/tests/qmd-config.test.sh` covering:
    1. **Monorepo subdirectory layout:** Outer git repo with `.git/hooks/` at top-level and a project subdirectory `<outer>/apps/balldata/` containing `kb/` and `<outer>/apps/balldata/leap/scripts/qmd/pre-commit-qmd`. Running `qmd-config --repo-root <outer>/apps/balldata --no-schedule` wires `<outer>/.git/hooks/pre-commit` pointing to `$(git rev-parse --show-toplevel)/apps/balldata/leap/scripts/qmd/pre-commit-qmd`, and running `--uninstall` cleanly removes it.
    2. **Standard repository layout:** Hook installs into `<repo>/.git/hooks/pre-commit` and `--uninstall` removes it.
    3. **Submodule layout (`REPO_ROOT/.git` file):** Existing parent-repo hook redirect behavior continues to work for both install and `--uninstall`.
    4. **Non-git directory:** Prints the graceful warning and skips hook wiring without aborting.
  - Add behavioral tests in `scripts/tests/test_setup_flags.sh` covering:
    1. **Monorepo subdirectory submodule:** Outer git repo with `.gitmodules` at top-level declaring `[submodule "apps/balldata/leap"]` with `path = apps/balldata/leap`. Running `setup-leap.sh --no --submodule-recurse` from `<outer>/apps/balldata` detects `IS_SUBMODULE=true` and sets `git config submodule.recurse true`.
    2. **Root-level submodule:** `.gitmodules` at repo root with `path = leap` continues to detect `IS_SUBMODULE=true`.
    3. **Non-submodule directory:** Without a matching `.gitmodules` entry, `submodule.recurse` is not prompted/set.
- **TDD GREEN:**
  - In `scripts/qmd/qmd-config`:
    - Extract a reusable `resolve_git_hooks_location` helper used by both Section 7 and `--uninstall`:
      - If `$REPO_ROOT/.git` is a regular file (submodule pointer) and its parent directory (`cd "$REPO_ROOT/.."`) is inside a parent git repo with a valid hooks directory, preserve the existing parent-repository redirect (`HOOKS_REPO_ROOT` = parent toplevel, `HOOKS_DIR` = parent hooks dir).
      - Otherwise, query `git -C "$REPO_ROOT" rev-parse --show-toplevel` and `git -C "$REPO_ROOT" rev-parse --git-path hooks` (resolving relative paths against `$REPO_ROOT`) so standard repos, worktrees, and monorepo subdirectories all resolve cleanly.
    - When resolving `QMD_HOOK_PATH` in Section 7:
      - Check `$HOOKS_REPO_ROOT/.githooks/pre-commit-qmd`, then `$HOOKS_REPO_ROOT/scripts/qmd/pre-commit-qmd`, then check whether the canonical `$SCRIPT_DIR/pre-commit-qmd` itself resides inside `$HOOKS_REPO_ROOT` (computing its exact relative path regardless of nesting depth), and finally fall back to the `*leap*` glob search.
  - In `scripts/setup-leap.sh`:
    - Resolve `GIT_TOPLEVEL="$(git rev-parse --show-toplevel 2>/dev/null || true)"`.
    - Compute the canonical relative path of `$LEAP_DIR` from `$GIT_TOPLEVEL` (using `pwd -P`) and query `git config --file "$GIT_TOPLEVEL/.gitmodules" --get-regexp '^submodule\..*\.path$'` for an exact path match (`leap`, `<subdir>/leap`, or deeper).
- **TDD REFACTOR:**
  - Deduplicate hook-location resolution between install (Section 7) and `--uninstall`, ensuring clean Bash 3.2 syntax and informative inline comments.

### Dependencies

- Depends on Phase 1 completion.

### Testing

- Run `bash scripts/qmd/tests/qmd-config.test.sh`, `bash scripts/tests/test_setup_flags.sh`, and full `scripts/run-all-checks.sh` on macOS.
- Verify no regressions in existing `make_shared_repo` and wrapper tests.

### Success Criteria

- [ ] `scripts/qmd/qmd-config` installs and uninstalls the pre-commit hook cleanly across standard repos, submodules, worktrees, and monorepo subdirectories (`<subdir>/leap`).
- [ ] `scripts/setup-leap.sh` detects `leap` submodules declared in top-level `.gitmodules` at both `path = leap` and `path = <subdir>/leap`, setting `submodule.recurse = true`.
- [ ] New behavioral tests in `scripts/qmd/tests/qmd-config.test.sh` and `scripts/tests/test_setup_flags.sh` pass locally, and `scripts/run-all-checks.sh` passes with zero failures.
- [ ] Non-git directory edge case continues to skip gracefully with a warning.

### Explicitly Deferred

- Real `windows-latest` CI verification and documentation polish (addressed in Phase 3).

### Rationale

Isolating the Git layout refactoring in its own phase keeps diffs focused and makes it easy to review hook install/uninstall symmetry and `.gitmodules` parsing independently of the Windows-specific fixes.

---

## Phase 3: Windows Git Bash CI Verification & Documentation Polish

### Goals

- Empirically verify all four fixes on a real Windows environment using GitHub Actions `windows-latest` under Git Bash (`REQ-5`).
- Add a Windows-specific integration test script exercising live MSYS2 path conversion, GNU `mktemp`, `cygpath` / `bash.exe`, and end-to-end `schtasks` registration, execution, and cleanup.
- Review and update `scripts/qmd/README.md` (if warranted) and confirm all CI jobs (`ubuntu-latest` and `windows-latest`) pass cleanly.

### Approach

- **TDD RED / Integration Test Authoring:**
  - Create `scripts/qmd/tests/windows-gitbash.test.sh` (exiting `0` with a clear skip message on non-Windows hosts so it is safe anywhere, and running full assertions on `MINGW*`/`MSYS*`/`CYGWIN*`):
    1. **Live MSYS2 path-conversion test:** Run `qmd-config --no-schedule` with a mock `qmd` backed by real Windows `node` that logs received `process.argv` values; assert `qmd context add` receives literal `"/"` while `qmd collection add` receives a converted Windows path (e.g., `C:/...` or `D:/...`), and that `qmd-config` runs through all nine sections to exit `0`.
    2. **Live `pre-commit-qmd` test:** Stage a `.md` file in a throwaway git repo on Windows Git Bash, run `scripts/qmd/pre-commit-qmd` with a mock `qmd` writing a marker file, and assert the marker file is created (proving `mktemp` and `run_bounded` actually ran `qmd update`).
    3. **Live `schtasks` end-to-end test:** Invoke `qmd-config` with an isolated `QMD_SCHEDULE_LABEL="local.qmd.refresh.ci.$$"` and a temporary refresh script (or spy `qmd` on PATH) that writes a marker file when executed; assert:
       - `schtasks /query /tn "$LABEL"` succeeds (`schedule_installed` returns 0).
       - Running the registered task (or executing the exact `/tr` command registered in `schtasks /query /fo LIST /v` and/or `schtasks /run /tn "$LABEL"` with a short poll for the marker file) actually executes `qmd-refresh` and creates the marker file.
       - Running `qmd-config --remove-schedule` deletes the task cleanly (plus a `trap` guaranteeing `MSYS2_ARG_CONV_EXCL='*' schtasks /delete /tn "$LABEL" /f` on exit).
- **CI Integration:**
  - Update `.github/workflows/ci.yml` to add a `validate-windows` job (`runs-on: windows-latest`, `defaults.run.shell: bash`) that checks out the repository and executes:
    - `bash scripts/tests/test_assert_lib.sh`
    - `bash scripts/tests/test_setup_flags.sh`
    - `bash scripts/qmd/tests/pre-commit-qmd.test.sh`
    - `bash scripts/qmd/tests/qmd-config.test.sh`
    - `bash scripts/qmd/tests/windows-gitbash.test.sh`
- **Documentation & Verification:**
  - Review `scripts/qmd/README.md` and update any Windows scheduling or troubleshooting details if needed.
  - Run `scripts/run-all-checks.sh` (including `check-md` across the whole workspace) locally on macOS.
  - Push branch / trigger GitHub Actions and verify both `validate` (`ubuntu-latest`) and `validate-windows` (`windows-latest`) pass green; iterate immediately if `windows-latest` surfaces any subtle MSYS2, `cygpath`, `PATH`, or `schtasks` quoting edge case.

### Dependencies

- Depends on Phase 1 and Phase 2 completion.

### Testing

- Local macOS verification: `scripts/run-all-checks.sh` and `check-md` across the entire repository.
- Remote Linux CI verification: `.github/workflows/ci.yml` `validate` job on `ubuntu-latest`.
- Remote Windows CI verification: `.github/workflows/ci.yml` `validate-windows` job on `windows-latest` (real Git Bash / MSYS2, Node, and `schtasks.exe`).

### Success Criteria

- [ ] `scripts/qmd/tests/windows-gitbash.test.sh` verifies live MSYS2 argument handling, `pre-commit-qmd` execution, and end-to-end `schtasks` registration, execution, and cleanup on Windows Git Bash.
- [ ] `.github/workflows/ci.yml` includes `validate-windows` (`windows-latest`, Git Bash) and both `ubuntu-latest` and `windows-latest` CI jobs pass green.
- [ ] `scripts/qmd/README.md` accurately reflects Windows Git Bash behavior (if updates are needed) and all Markdown files pass `check-md`.
- [ ] Full `scripts/run-all-checks.sh` passes on macOS with zero failures and all `goals.md` requirements are satisfied.

### Explicitly Deferred

- Native PowerShell-only or `cmd.exe`-only rewrites of LEAP shell scripts.
- Windows Python (`check-md` / `pytest`) CI matrix builds (out of scope for issue #70).

### Rationale

Without a local Windows workstation, executing real Git Bash / MSYS2 and `schtasks.exe` tests on GitHub Actions' `windows-latest` runner is the only way to turn Defect #3 from a best-effort fix into an empirically proven fix—and keeps Windows regressions from returning in future PRs.

### Risk

MEDIUM — GitHub Actions `windows-latest` runners occasionally have nuances around `schtasks /run` permissions, non-interactive sessions, or `PATH` inheritance in Task Scheduler.

### Complexity

MEDIUM — Writing deterministic, leak-free `schtasks` integration assertions that clean up reliably and handle runner timing differences.

---

## Risk Mitigation

### Risk 1: `schtasks /tr` Quoting or `bash.exe` Resolution Edge Cases on Real Windows

Spaces in `C:\Program Files\Git\bin\bash.exe` or user workspace paths, nested quotes in `/tr`, or `PATH` availability when `bash.exe -lc` launches under Task Scheduler can behave differently from Unix mocks.

#### Mitigation

Phase 3 runs `windows-gitbash.test.sh` directly on GitHub Actions `windows-latest` (real MSYS2 + `schtasks.exe`), testing paths with spaces and asserting real marker-file creation rather than trusting `schtasks` exit code `0`.

### Risk 2: `schtasks /run` Restrictions on GitHub-Hosted Windows Runners

If a GitHub-hosted runner's Task Scheduler service restricts interactive or immediate `schtasks /run` execution, a test could flake even when the registered task command is valid.

#### Mitigation

Verify task registration via `schtasks /query /tn ... /fo LIST /v` (asserting the exact `Task To Run` command), attempt `schtasks /run` with a bounded wait for the marker file, and confirm the exact registered `Task To Run` command executes cleanly via `cmd.exe /c` as well.

### Risk 3: Regressing macOS Bash 3.2 or Linux GNU Tooling

Refactoring Git hook resolution and `mktemp` touches shared cross-platform paths.

#### Mitigation

Keep all Windows-specific logic inside `schtasks)` branches or per-command `MSYS2_ARG_CONV_EXCL` prefixes, avoid Bash 4+ constructs, run full `scripts/run-all-checks.sh` locally on macOS (Bash 3.2 / BSD `mktemp`), and gate on the `ubuntu-latest` CI job (GNU `mktemp` / `cron`).

## Decision Points

### After Phase 1

- Continue to Phase 2 if all new `emit_context`, `pre-commit-qmd`, and mocked `schtasks` tests pass on macOS alongside `scripts/run-all-checks.sh`.
- Reassess `bash.exe` resolution or quoting helpers if Bash 3.2 compatibility issues appear.

### After Phase 2

- Continue to Phase 3 if standard, submodule, worktree, and monorepo subdirectory tests all pass for both `qmd-config` (install + `--uninstall`) and `setup-leap.sh`.
- Reassess submodule vs. monorepo precedence if any edge case conflicts with existing wrapper tests (`make_shared_repo`).

### After Phase 3

- Proceed to `/leap-finish` and `/leap-pr` once both `ubuntu-latest` and `windows-latest` CI jobs pass green (and optionally invite the issue #70 reporter to smoke-test the PR on Windows 11).
- Iterate on Phase 1/3 fixes if `windows-latest` reveals any real MSYS2 or `schtasks` discrepancy.

## Notes

- Issue [#70](https://github.com/blunderstone/leap/issues/70) reporter (`tlockperform3d`) empirically verified `MSYS2_ARG_CONV_EXCL='*'`, `mktemp -t qmd-precommit.XXXXXX`, and `"C:\Program Files\Git\bin\bash.exe" -lc "'<posix path>/qmd-refresh' --quiet"` on Windows 11 with Git Bash.
- In addition to the four defects reported in #70, Phase 1 proactively guards `schtasks` slash flags (`/query`, `/create`, `/delete`, `/tn`, `/tr`, `/sc`, `/st`, `/f`) with `MSYS2_ARG_CONV_EXCL='*'` so MSYS2 cannot rewrite them into Git installation paths when `qmd-config` runs on Git Bash.
