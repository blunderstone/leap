# QMD Scheduled Refresh TCC Fix & Health Checks Goals

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-03<br>
**Tracking Issue:** [#73](https://github.com/blunderstone/leap/issues/73)

---

## Quick Summary

Fix `qmd-config` so the scheduled QMD job runs `qmd embed` directly from outside protected repository storage, verifies execution at install time, repairs broken schedules on re-run without clobbering working user customizations, and surfaces pending embedding counts before silent failures accumulate.

## Executive Summary

Currently, `scripts/qmd/qmd-config` installs a daily scheduled job pointing at the repository-local `scripts/qmd/qmd-refresh` script (which runs both `qmd update` and `qmd embed`), reports success as soon as the job is registered, and treats the job as permanently installed based solely on file or entry existence. On macOS, any repository stored under a TCC-protected directory (`~/Documents`, `~/Desktop`, `~/Downloads`, or iCloud Drive) produces a LaunchAgent that fails on every single run with exit code `126` (`Operation not permitted`) because `launchd` user agents do not inherit interactive terminal TCC permissions. Because the pre-commit hook intentionally skips `qmd embed`, semantic search quietly falls out of date indefinitely while `qmd-config` re-runs report `✓ already installed (unchanged)` and never repair the broken job.

Even outside macOS TCC, pointing a machine-global scheduled job into a specific repository checkout causes silent breakage whenever that checkout is moved, re-pinned, or deleted, and lets whichever repository ran `qmd-config` first claim the global schedule. Dropping `qmd update` from the *scheduled* path (leaving it to the interactive pre-commit hook and `qmd-refresh`) and scheduling `<resolved-qmd-binary> embed` directly dissolves both halves of the macOS TCC problem: the agent executes a binary outside protected storage and only accesses `~/.cache/qmd`, requiring no repository filesystem access and no Full Disk Access grants.

Complementing this architectural fix, we will: (1) verify scheduled job execution at install time rather than awarding an unearned checkmark on registration alone, (2) upgrade `schedule_installed()` into an observed-health check (while preserving separate existence checks for removal/uninstall and never reverting working hand-edited user schedules), and (3) surface pending embedding counts from `qmd status` during routine workflows so embedding lag cannot accumulate silently.

## Risk and Complexity Assessment

**Overall Risk:** MEDIUM

Changes modify machine-level scheduling behavior across macOS (`launchd`), Linux/BSD (`cron`), and Windows (`schtasks`), as well as the non-blocking `pre-commit-qmd` hook. Care is required to avoid regressing working hand-edited user plists/crontabs, to keep `--remove-schedule` and `--uninstall` capable of cleaning up broken or legacy schedules, to avoid hanging or blocking git commits when surfacing pending embedding counts, and to preserve the recently verified Windows Git Bash `schtasks` integration.

**Overall Complexity:** MEDIUM

Implementation spans `scripts/qmd/qmd-config`, `scripts/qmd/pre-commit-qmd`, comprehensive mocked and dry-run shell test suites, and user/tooling documentation (`kb/guide-qmd-config.md`, `scripts/qmd/README.md`), all while maintaining strict Bash 3.2 portability on macOS and zero new external dependencies.

## Objectives

1. Eliminate macOS TCC failures and repository-checkout fragility by scheduling `qmd embed` directly via the resolved `qmd` binary rather than a repository-local `qmd-refresh` script, while preserving `qmd-refresh` for interactive use.
2. Verify scheduled job health at install time and warn clearly (with TCC cause and remediation) instead of reporting false success when execution fails.
3. Turn schedule detection into an observed-failure health check so re-running `qmd-config` automatically repairs broken jobs without overwriting working custom user configurations, while keeping `--remove-schedule` and `--uninstall` able to remove broken or legacy jobs.
4. Surface pending embedding counts from `qmd status` during everyday commits and setup runs so stalled embedding jobs become visible immediately rather than hiding in `/tmp/qmd-refresh.log`.
5. Back every behavior with automated cross-platform shell tests and updated documentation.

## Requirements

### Functional Requirements

- **REQ-1 (Schedule `qmd embed` Directly Outside Protected Storage):**
  - Resolve the absolute path of the `qmd` binary at install time and configure the scheduled job to execute `<qmd-binary> embed` directly rather than invoking the repository-local `scripts/qmd/qmd-refresh` script.
  - **macOS (`launchd`):** Write `ProgramArguments` in `~/Library/LaunchAgents/${SCHEDULE_LABEL}.plist` as `[<resolved-qmd-binary>, "embed"]` with explicit `PATH` in `EnvironmentVariables` and log output to `/tmp/qmd-refresh.log`.
  - **macOS TCC Binary Check:** Inspect the resolved `qmd` binary path at install time; if it resides under a known macOS TCC-protected location (`$HOME/Documents`, `$HOME/Desktop`, `$HOME/Downloads`, or `$HOME/Library/Mobile Documents`), emit a warning explaining that `launchd` agents cannot execute binaries inside TCC-protected folders and recommending an unprotected install location (such as Homebrew or a standard global npm prefix).
  - **Linux/BSD (`cron`):** Schedule `0 6 * * * PATH=<path_value> <resolved-qmd-binary> embed` (with a stable identifier so entries are reliably matched) and filter both new entries and legacy `qmd-refresh` entries when installing or removing so upgrades never leave duplicate crontab lines.
  - **Windows (`schtasks`):** Preserve reliable, MSYS2-safe Windows Task Scheduler support (`MSYS2_ARG_CONV_EXCL='*'`, space-safe quoting, and `windows-gitbash.test.sh` CI verification) with zero regressions, aligning scheduled execution to `qmd embed` cleanly where supported without reintroducing `schtasks` quoting issues.
  - **Preserve Interactive `qmd-refresh`:** Keep `scripts/qmd/qmd-refresh` intact and unchanged in purpose for interactive human execution (running both `qmd update` and `qmd embed`, plus `--pull` and `--quiet`).
- **REQ-2 (Verify Execution at Install Time):**
  - Do not print `✓ daily refresh installed` based solely on `launchctl load` registration succeeding.
  - **macOS (`launchd`):** After loading the LaunchAgent, run a post-install verification (e.g., `launchctl kickstart -k "gui/$(id -u)/${SCHEDULE_LABEL}"` followed by checking the job's exit status from `launchctl list`, or equivalent bounded verification).
  - If verification reports a non-zero exit status (such as `126` / `Operation not permitted`), emit an actionable stderr warning naming the likely TCC protected-folder cause (when applicable), referencing `/tmp/qmd-refresh.log`, and providing remediation guidance rather than printing a `✓` success line.
  - Ensure post-install verification does not abort `qmd-config` (embedding/schedule warnings remain non-fatal) and gracefully handles the case where model weights have not been pulled yet (clearly reporting why verification failed rather than misdiagnosing missing weights as a TCC error).
  - **Linux/BSD (`cron`) & Windows (`schtasks`):** Verify the resolved target executable exists and is executable before reporting installation success, and emit clear stderr warnings on failure.
- **REQ-3 (Health-Checking `schedule_installed()` & Safe Repair on Re-Run):**
  - Upgrade `schedule_installed()` (or split into `schedule_exists()` for removal/uninstall and `schedule_healthy()` for install/repair decisions) so re-running `qmd-config` detects broken scheduled jobs and automatically reinstalls/repairs them instead of printing `✓ already installed (unchanged)`.
  - **macOS (`launchd`) Health Criteria:** Treat a LaunchAgent as healthy only when:
    1. The plist file exists at `$LAUNCH_AGENT`.
    2. Its `ProgramArguments[0]` path can be extracted, exists on disk, and is executable (`[ -x ... ]`).
    3. Its last observed exit status in `launchctl list` is healthy (`0` or `-` / not yet run), not a non-zero error code (such as `126`).
  - **Linux/BSD (`cron`) Health Criteria:** Treat a crontab job as healthy only when a matching QMD schedule entry exists (either new `qmd embed` or legacy `qmd-refresh`) AND the target executable referenced by that entry exists on disk and is executable (so entries pointing at deleted checkouts are repaired).
  - **Windows (`schtasks`) Health Criteria:** Maintain `MSYS2_ARG_CONV_EXCL='*'`-guarded query checks and detect missing tasks (and failing status / missing target where reliably inspectable without false positives).
  - **Preserve Working User Customizations:** Reinstall strictly on the basis of *observed failure* or *unhealthy target* (missing/non-executable binary or non-zero last exit status) — **never** solely because the configured program path differs from what `qmd-config` would have written. A user's working hand-edited plist or crontab (executable target, exit status `0` or `-`) must remain untouched.
  - **Removal & Dry-Run Clarity:** `--remove-schedule` and `--uninstall` must still remove an existing schedule even when it is broken/unhealthy (using existence rather than health). `--dry-run` should accurately report whether the schedule will be installed, repaired, or left unchanged (`already-installed`).
- **REQ-4 (Surface Pending Embedding Count):**
  - Detect pending embeddings from `qmd status` output in a resilient, format-tolerant way (handling zero pending, non-zero pending, or unrecognized output cleanly without failing).
  - **In `scripts/qmd/pre-commit-qmd`:** After `qmd update` succeeds, run a fast, bounded, fail-safe `qmd status` check. If pending embeddings are greater than zero, emit a concise non-blocking notice (e.g., showing the pending count and suggesting `qmd embed` or checking the daily schedule/log). Never block a commit and always exit `0`.
  - **In `scripts/qmd/qmd-config`:** Surface pending embedding status clearly in setup output when embeddings remain pending after setup (e.g., alongside `qmd status` or when schedule repair/warning occurs).
- **REQ-5 (Documentation Updates):**
  - Update `kb/guide-qmd-config.md` and `scripts/qmd/README.md` to explain that the scheduled job runs `qmd embed` directly (outside the repository), document macOS TCC behavior and troubleshooting, describe automatic repair on re-running `qmd-config`, and note that pending embedding counts are surfaced during commits and setup.

### Non-Functional Requirements

- **Bash 3.2 Portability:** All modifications to `scripts/qmd/qmd-config` and `scripts/qmd/pre-commit-qmd` must remain strictly compatible with Bash 3.2 (macOS default) as well as Bash 4+/5+ (Linux and Windows Git Bash). Avoid Bash 4+ features (`mapfile`, associative arrays, `${var,,}`, etc.).
- **Zero New Runtime Dependencies:** Rely only on standard OS utilities already present on each platform (`PlistBuddy` or POSIX/Python/XML parsing on macOS, `launchctl`, `crontab`, `schtasks`, `bash`, `awk`/`sed`/`grep`) with safe fallbacks.
- **Non-Blocking Pre-Commit Hook:** Any pending-embedding check in `scripts/qmd/pre-commit-qmd` must be bounded by a short timeout and strictly fail-safe (always exiting `0`, adding minimal latency to markdown commits).
- **Test Isolation & Safety:** Automated tests must never modify the developer's real `~/Library/LaunchAgents`, real user `crontab`, or real Windows Task Scheduler tasks (relying on isolated `HOME`, mocked binaries in `PATH`, `QMD_PLATFORM`, and `QMD_SCHEDULE_LABEL`).

### Testing Requirements

- **Unit & Behavioral Tests (`scripts/qmd/tests/qmd-config.test.sh`):**
  - Verify `launchd` `install_schedule` writes `ProgramArguments` invoking `<resolved-qmd-binary>` and `embed` (not `qmd-refresh`) and sets `PATH`.
  - Verify macOS TCC-protected path detection emits a warning when the resolved `qmd` binary lies inside `$HOME/Documents`, `$HOME/Desktop`, `$HOME/Downloads`, or `$HOME/Library/Mobile Documents`, and stays silent for unprotected paths (e.g., `/opt/homebrew/bin/qmd`).
  - Verify post-install `launchctl kickstart` verification reports `✓` on exit `0` and warns (without `✓`, naming TCC/log remediation) on exit `126` or non-zero failure.
  - Verify `schedule_installed()` / health checks on `launchd`:
    - Missing plist -> installs.
    - Existing plist with non-zero last exit status (e.g., `126` from `launchctl list`) -> detected as unhealthy and repaired on re-run.
    - Existing plist pointing at a missing or non-executable `ProgramArguments[0]` -> detected as unhealthy and repaired on re-run.
    - Existing custom/hand-edited plist pointing at a valid executable path with exit status `0` (or `-`) -> treated as healthy and left untouched (`already installed (unchanged)`).
  - Verify `schedule_installed()` / health checks and migration on `cron`:
    - Installs `<resolved-qmd-binary> embed` and strips any prior `qmd-refresh` or `qmd embed` line without duplicating entries.
    - Crontab line pointing at a deleted/non-executable script -> detected as unhealthy and repaired on re-run.
    - Working custom crontab line pointing at an existing executable -> treated as healthy and left untouched.
  - Verify `--remove-schedule` and `--uninstall` remove an existing *broken* schedule rather than reporting "none installed".
  - Verify `--dry-run` accurately reports `action=install`, `action=already-installed`, and repair scenarios across `launchd`, `cron`, and `schtasks`.
  - Verify all existing tests (collections, wrappers, collisions, MSYS2 scoping, Windows `schtasks`, repository layouts) continue to pass.
- **Pre-Commit Hook Tests (`scripts/qmd/tests/pre-commit-qmd.test.sh`):**
  - Verify pending embedding count from `qmd status` is surfaced as a non-blocking notice when pending > 0.
  - Verify no spurious warning is printed when pending count is 0, when `qmd status` has no pending line, or when `qmd status` fails/times out.
  - Verify hook always exits `0`.
- **Cross-Platform Verification:**
  - `scripts/run-all-checks.sh` passes locally on macOS with zero failures.
  - `check-md` passes cleanly on all modified and newly created Markdown files.
  - CI jobs (`validate` on `ubuntu-latest` and `validate-windows` on `windows-latest`) pass with zero regressions.

### Documentation Requirements

- Add concise inline comments in `scripts/qmd/qmd-config` and `scripts/qmd/pre-commit-qmd` explaining why scheduled jobs run `qmd embed` directly (TCC and checkout-independence), how observed-failure health checks preserve custom user schedules, and how pending embeddings are parsed safely.
- Update `kb/guide-qmd-config.md` and `scripts/qmd/README.md` to reflect the embed-only scheduled job, macOS TCC guidance, self-healing re-run behavior, and pending-embedding notices.
- Ensure all workflow documents (`goals.md`, `plan.md`, `completion-summary.md`) follow ISO 8601 date formatting and pass `check-md`.

## Success Criteria

- [ ] `install_schedule()` schedules `<resolved-qmd-binary> embed` directly on macOS (`launchd`) and Linux/BSD (`cron`) without referencing repository-local `qmd-refresh`, while `scripts/qmd/qmd-refresh` remains intact for interactive use.
- [ ] On macOS, `install_schedule()` warns if the resolved `qmd` binary resides in a TCC-protected folder and verifies execution after `launchctl load` (via `launchctl kickstart` / exit-status check), emitting an actionable warning instead of `✓` if execution fails.
- [ ] `schedule_installed()` performs an observed-health check (executable target exists and last exit status is healthy) so re-running `qmd-config` repairs broken `launchd` and `cron` jobs automatically while leaving working hand-edited schedules untouched.
- [ ] `--remove-schedule` and `--uninstall` cleanly remove both healthy and broken/legacy scheduled jobs without falsely reporting "none installed".
- [ ] Pending embedding counts from `qmd status` are surfaced cleanly (non-blocking) in `scripts/qmd/pre-commit-qmd` and `scripts/qmd/qmd-config`.
- [ ] Windows Git Bash (`schtasks`) scheduling and `windows-gitbash.test.sh` continue to work cleanly with zero regressions.
- [ ] All unit, behavioral, and documentation checks (`scripts/run-all-checks.sh`, `check-md`) pass with zero failures, and `kb/guide-qmd-config.md` and `scripts/qmd/README.md` are updated.

## Constraints

- **Bash 3.2 Compatibility:** Must avoid Bash 4+ constructs in all shared QMD shell scripts.
- **No Unintended Release Triggers on Ephemeral Docs:** Commits modifying files under `kb/feature/` must use `chore(workflow):` or `docs(workflow):` prefixes; permanent script fixes use `fix(qmd):` / `feat(qmd):` and guide updates use `fix(kb):` / `feat(kb):` or `docs:` per repository guidelines.
- **Non-Breaking Upgrade Path:** Existing users with legacy `qmd-refresh` LaunchAgents or crontabs must upgrade or repair cleanly without duplicate scheduled jobs or overwritten working custom configurations.
- **Non-Blocking Pre-Commit Hook:** `scripts/qmd/pre-commit-qmd` must always exit `0` regardless of `qmd status` output, errors, or timeouts.

## Assumptions

- On macOS, `/usr/libexec/PlistBuddy` is available at its standard system path (with a portable `sed`/`awk` fallback if absent in non-macOS test environments simulating `QMD_PLATFORM=Darwin`).
- `qmd embed` reads only the shared QMD index and model cache under `~/.cache/qmd` (not repository files), and therefore runs cleanly under a `launchd` user agent without Full Disk Access grants.
- `qmd status` outputs a parseable pending embedding count (for example, `Pending: N` or `N documents need embedding`) and executes quickly against the local SQLite database.
- Because `launchctl kickstart` requires a live macOS GUI session and cannot be called on Linux or against fake plists in unit tests, post-install verification will be structured cleanly so tests can exercise both success and failure paths via mocked `launchctl`.

## Out of Scope

- Requesting or automating macOS Full Disk Access / TCC permissions for `/bin/bash` or `launchd` (scheduling `qmd embed` from outside protected storage eliminates the need for TCC grants altogether).
- Removing or changing the interactive behavior of `scripts/qmd/qmd-refresh` (it continues to run both `qmd update` and `qmd embed` when invoked manually).
- Running `qmd embed` inside the git pre-commit hook (embedding remains intentionally out of band to keep commits fast).
- Changes to the upstream `@tobilu/qmd` npm package itself.
