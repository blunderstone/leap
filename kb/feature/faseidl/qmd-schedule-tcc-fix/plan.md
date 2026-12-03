# QMD Scheduled Refresh TCC Fix & Health Checks Implementation Plan

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-03<br>
**Tracking Issue:** [#73](https://github.com/blunderstone/leap/issues/73)

---

## Overview

This plan delivers the macOS TCC fix, embed-only scheduled job architecture, post-install execution verification, observed-failure health checks with automatic repair, and pending-embedding visibility from [#73](https://github.com/blunderstone/leap/issues/73) across three incremental phases. Each phase isolates a cohesive layer of functionality so `launchd`, `cron`, `schtasks`, and `pre-commit-qmd` changes are verified independently under TDD with zero regressions across platforms.

**Development Approach:** Use Test-Driven Development (TDD) throughout — write failing behavioral shell tests before modifying production scripts, following the Red-Green-Refactor cycle.

### Overall Assessment

- **Complexity:** MEDIUM — Modifies `scripts/qmd/qmd-config`, `scripts/qmd/pre-commit-qmd`, cross-platform shell test suites, and permanent user/tooling documentation while maintaining strict macOS Bash 3.2 compatibility.
- **Risk:** MEDIUM — Touches OS-specific scheduling paths (`launchd`, `cron`, `schtasks`) and the git pre-commit hook; care is needed to avoid overwriting working hand-edited user schedules, ensure broken schedules remain removable, keep `pre-commit-qmd` strictly fast and non-blocking, and keep `windows-latest` CI green.

---

## Phase 1: Embed-Only Scheduling, TCC Binary Warning, and Post-Install Verification

### Goals

- Switch `install_schedule()` in `scripts/qmd/qmd-config` from scheduling repository-local `scripts/qmd/qmd-refresh --quiet` to scheduling `<resolved-qmd-binary> embed` directly, eliminating repository/TCC filesystem access from the scheduled path while leaving `scripts/qmd/qmd-refresh` intact for interactive use (`REQ-1`).
- Warn at install time on macOS if the resolved `qmd` binary itself resides inside a macOS TCC-protected folder (`~/Documents`, `~/Desktop`, `~/Downloads`, `~/Library/Mobile Documents`) (`REQ-1`).
- Replace registration-only success reporting in `install_schedule()` with post-install execution verification (`launchctl kickstart` + exit-status inspection on macOS; executable verification on `cron` and `schtasks`) so failures emit actionable warnings rather than an unearned `✓` (`REQ-2`).

### Approach

- **TDD RED:**
  - Extend `scripts/qmd/tests/qmd-config.test.sh` with isolated `launchd` and `cron` mock harnesses (overriding `HOME`, `PATH`, `QMD_PLATFORM`, and `QMD_SCHEDULE_LABEL` with mock `launchctl`, mock `crontab`, and mock `qmd`) asserting:
    1. `launchd` `install_schedule()` writes `ProgramArguments` with `[<resolved-qmd-binary>, "embed"]` (never referencing `qmd-refresh`) and sets `EnvironmentVariables.PATH`.
    2. When the resolved `qmd` binary sits under `$HOME/Documents`, `$HOME/Desktop`, `$HOME/Downloads`, or `$HOME/Library/Mobile Documents` (directly or via symlink), `install_schedule()` emits a TCC protected-folder warning; unprotected paths (e.g., `/opt/homebrew/bin/qmd` or temp mock bin) emit no TCC warning.
    3. After `launchctl load`, `install_schedule()` runs `launchctl kickstart -k "gui/$(id -u)/${SCHEDULE_LABEL}"` and checks exit status via `launchctl list`:
       - Exit `0` prints `✓` success confirmation.
       - Exit `126` (or `Operation not permitted` in log) prints a stderr warning naming the macOS TCC protected-folder cause, log path (`/tmp/qmd-refresh.log`), and remedy, and does **not** print `✓`.
       - Other non-zero exit codes (e.g., `1` when model weights are missing) print a stderr warning with the observed exit code and diagnostic hints (`qmd pull` / `qmd doctor` / log path) without printing `✓` and without aborting `qmd-config`.
    4. `cron` `install_schedule()` installs `0 6 * * * PATH=<path_value> <resolved-qmd-binary> embed # ${SCHEDULE_LABEL}`, verifies `<resolved-qmd-binary>` is executable, and strips both prior `# ${SCHEDULE_LABEL}` / `qmd embed` lines and legacy `qmd-refresh` lines so upgrades never accumulate duplicates.
    5. `cron` `remove_schedule()` strips both new (`# ${SCHEDULE_LABEL}` / `qmd embed`) and legacy (`qmd-refresh`) lines cleanly.
    6. Windows `schtasks` tests in `qmd-config.test.sh` verify `MSYS2_ARG_CONV_EXCL='*'`, executable resolution, and embed-only `bash.exe -l "<qmd_bin>" embed` (or verified equivalent) with space-safe quoting and zero `powershell.exe` regression.
- **TDD GREEN:**
  - In `scripts/qmd/qmd-config`:
    - Add `resolve_qmd_binary()` to resolve the absolute executable path of `qmd` via `command -v qmd` (verifying `[ -x "$qmd_bin" ]` and returning non-zero with a clear warning if unavailable).
    - Add `is_tcc_protected_path()` checking both the logical path and resolved physical directory (`pwd -P`) against `$HOME/Documents`, `$HOME/Desktop`, `$HOME/Downloads`, and `$HOME/Library/Mobile Documents`.
    - Add `launchd_last_exit_status()` parsing `launchctl list` for the exact `${SCHEDULE_LABEL}` label and returning its status field (`0`, `-`, `126`, etc.), and `verify_launchd_schedule()` invoking `launchctl kickstart -k "gui/$(id -u)/${SCHEDULE_LABEL}"` with bounded polling while the job is running (`PID != -`) and interpreting exit codes (`0`, `126` / `Operation not permitted`, or other non-zero).
    - Update `install_schedule()` across `launchd`, `cron`, and `schtasks` to schedule `<qmd_bin> embed`, warn on TCC-protected binary paths on macOS, and verify execution / target executability before printing `✓`.
    - Update `remove_schedule()` `cron)` branch to remove both new `# ${SCHEDULE_LABEL}` / `qmd embed` entries and legacy `qmd-refresh` entries cleanly.
    - Update `scripts/qmd/tests/windows-gitbash.test.sh` Test 3 so the live Windows `schtasks` test aligns with the embed-only scheduled command while continuing to verify spaced paths, real `schtasks /run`, marker creation, and clean deletion.
- **TDD REFACTOR:**
  - Keep all helper functions Bash 3.2-compatible (no `mapfile`, no associative arrays, safe `set +e` / `set -e` around external command captures) and add clear *why*-focused comments documenting macOS TCC constraints and post-install verification.

### Testing

- Run `bash scripts/qmd/tests/qmd-config.test.sh` locally on macOS (Bash 3.2) verifying all new `launchd`, `cron`, and `schtasks` tests alongside existing suites.
- Run `bash scripts/run-all-checks.sh` locally to ensure zero regressions across the repository.
- Verify error and edge paths: missing `qmd` binary, symlinked `qmd` inside `~/Documents`, `launchctl load` failure, `launchctl kickstart` failure, exit `126` vs exit `1`, and empty crontab removal under `pipefail`.

### Success Criteria

- [ ] `install_schedule()` schedules `<resolved-qmd-binary> embed` directly on `launchd` and `cron` (and aligns `schtasks` without quoting regressions), while `scripts/qmd/qmd-refresh` remains unchanged for interactive use.
- [ ] On macOS, `install_schedule()` warns when the resolved `qmd` binary resides under a TCC-protected directory (`~/Documents`, `~/Desktop`, `~/Downloads`, or `~/Library/Mobile Documents`).
- [ ] On macOS, `install_schedule()` verifies execution after `launchctl load` via `launchctl kickstart` and exit-status inspection, emitting an actionable stderr warning instead of `✓` when execution fails.
- [ ] Legacy `qmd-refresh` crontab entries are deduplicated on upgrade and removed cleanly by `remove_schedule()`.
- [ ] Phase 1 unit/behavioral tests pass locally and `scripts/run-all-checks.sh` passes with zero failures.

### Explicitly Deferred

- Upgrading `schedule_installed()` from existence-only to an observed-failure health check and repair flow (addressed in Phase 2).
- Surfacing pending embedding counts from `qmd status` and updating permanent documentation (addressed in Phase 3).

**Rationale:** Fixing what `install_schedule()` installs and verifying execution at install time first establishes the target schedule format (`<qmd_bin> embed`) and reusable `launchctl` inspection helpers that Phase 2's health checks build upon.

**Risk:** MEDIUM — `launchctl kickstart` timing and output formats vary across macOS setups and mocked test environments; keeping verification bounded and non-fatal prevents hangs or aborted setups.

**Complexity:** MEDIUM — Requires clean Bash 3.2 parsing of `launchctl list` output, symlink-aware TCC path matching, and cross-platform mock coverage for `launchd`, `cron`, and `schtasks`.

---

## Phase 2: Observed-Health `schedule_installed()`, Automatic Repair, and Safe Removal

### Goals

- Separate schedule existence (`schedule_exists()`) from observed schedule health (`schedule_healthy()` / `schedule_installed()`) (`REQ-3`).
- Enable re-running `qmd-config` to automatically detect and repair broken `launchd` and `cron` schedules (missing/non-executable target or non-zero last exit status) (`REQ-3`).
- Preserve working hand-edited user schedules strictly: never reinstall solely because a working schedule points to a different executable path than `qmd-config` would write (`REQ-3`).
- Ensure `--remove-schedule` and `--uninstall` remove broken or legacy schedules cleanly, and `--dry-run` reports `install`, `repair`, and `already-installed` accurately (`REQ-3`).

### Approach

- **TDD RED:**
  - Extend `scripts/qmd/tests/qmd-config.test.sh` with behavioral tests covering:
    1. **`launchd` health & repair:**
       - Missing plist -> `--dry-run` reports `action=install`; normal run installs.
       - Existing plist with `launchctl list` reporting last exit status `126` (or `1`) -> `--dry-run` reports `action=repair`; normal run prints a repair notice and reinstalls `<qmd_bin> embed`.
       - Existing plist whose `ProgramArguments[0]` points to a deleted or non-executable path (even if `launchctl list` shows `-` or is absent) -> detected as unhealthy and repaired on re-run.
       - Existing custom/hand-edited plist pointing at a different, valid executable (e.g., `$WORK/custom-bin/my-qmd-job`) with last exit status `0` or `-` -> treated as healthy (`action=already-installed`, prints `✓ already installed (unchanged)`), plist contents remain untouched.
    2. **`cron` health & repair:**
       - Crontab entry pointing at a deleted or non-executable `qmd-refresh` or `qmd` path -> detected as unhealthy (`action=repair`) and replaced on re-run without duplicates.
       - Existing working crontab entry (either legacy `qmd-refresh` or custom executable) whose target exists and is executable -> treated as healthy (`action=already-installed`) and left untouched.
    3. **Removal of broken & legacy schedules:**
       - Running `--remove-schedule` or `--uninstall` when a `launchd` plist is broken (exit `126` or missing `ProgramArguments[0]`) still unloads and deletes the plist instead of printing `none installed (nothing to remove)`.
       - Running `--remove-schedule` or `--uninstall` when a `cron` entry points at a deleted `qmd-refresh` still removes that crontab entry.
    4. **`schtasks` health & dry-run:**
       - Missing task -> `action=install`; existing healthy task -> `action=already-installed`; `--remove-schedule` / `--uninstall` removes existing tasks cleanly.
- **TDD GREEN:**
  - In `scripts/qmd/qmd-config`:
    - Implement `schedule_exists()` checking existence across `launchd` (`[ -f "$LAUNCH_AGENT" ]`), `cron` (matching `# ${SCHEDULE_LABEL}`, `qmd-refresh`, or `qmd embed` in `crontab -l`), and `schtasks` (`MSYS2_ARG_CONV_EXCL='*' schtasks /query /tn "$SCHEDULE_LABEL"`).
    - Implement `launchd_plist_program()` to read `ProgramArguments[0]` from `$LAUNCH_AGENT`, using `/usr/libexec/PlistBuddy -c "Print :ProgramArguments:0" "$LAUNCH_AGENT"` when available and falling back to a portable POSIX `awk` parser of `<key>ProgramArguments</key>` -> first `<string>...</string>` so `QMD_PLATFORM=Darwin` tests work identically on Linux and Windows CI runners.
    - Implement `cron_schedule_program()` to extract the executable token from the matching QMD crontab line (skipping the 5 cron schedule fields and any leading `KEY=VALUE` environment assignments like `PATH=...`, and stripping surrounding quotes) and check `[ -x "$prog" ]` (or resolving bare command names against the line's `PATH` / current `PATH`).
    - Implement `schedule_healthy()` (and keep `schedule_installed()` aligned or clearly documented):
      - `launchd`: plist exists AND `ProgramArguments[0]` is non-empty and executable (`[ -x "$prog" ]`) AND `launchd_last_exit_status` is empty, `-`, or `0`.
      - `cron`: matching crontab line exists AND its resolved executable exists and is executable.
      - `schtasks`: task exists via `schtasks /query` (and if `/fo LIST /v` reports a `Last Result:` that is a non-zero error distinct from `0`, `267009` [running], and `267011` [never run], treat as unhealthy).
    - Update Section 8 (`Scheduled refresh...`), `--dry-run`, `--remove-schedule`, and `--uninstall`:
      - Use `schedule_exists` for `--remove-schedule` and `--uninstall`.
      - Use `schedule_healthy` + `schedule_exists` for Section 8 and `--dry-run` so broken existing jobs report `action=repair` (dry-run) and print an explicit repair notice before calling `install_schedule`.
- **TDD REFACTOR:**
  - Consolidate duplicated cron-matching regexes into a single helper/constant so `schedule_exists()`, `schedule_healthy()`, `install_schedule()`, and `remove_schedule()` stay strictly synchronized.

### Dependencies

- Depends on Phase 1 completion (`launchd_last_exit_status()`, new embed-only crontab format, and mock harnesses).

### Testing

- Run `bash scripts/qmd/tests/qmd-config.test.sh` and `bash scripts/run-all-checks.sh` on macOS.
- Explicitly verify both `PlistBuddy` and portable `awk` plist parsing (including paths containing spaces) so Linux and Windows CI runners execute identical `QMD_PLATFORM=Darwin` assertions reliably.

### Success Criteria

- [ ] `schedule_healthy()` / `schedule_installed()` detects missing/non-executable targets and non-zero `launchd` last exit statuses, triggering automatic repair when `qmd-config` is re-run.
- [ ] Working hand-edited `launchd` plists and `cron` entries pointing at valid custom executables with healthy status are preserved untouched.
- [ ] `--remove-schedule` and `--uninstall` reliably remove broken and legacy scheduled jobs (never falsely reporting "none installed").
- [ ] `--dry-run` accurately distinguishes `action=install`, `action=repair`, and `action=already-installed`.
- [ ] All Phase 1 and Phase 2 tests and `scripts/run-all-checks.sh` pass with zero failures.

### Explicitly Deferred

- Surfacing pending embedding counts from `qmd status` in `pre-commit-qmd` and `qmd-config` (addressed in Phase 3).
- Permanent documentation updates and full cross-platform CI verification (addressed in Phase 3).

### Rationale

Separating `schedule_exists()` from `schedule_healthy()` cleanly solves both the self-healing re-run defect and the subtle removal edge case, while observed-failure criteria honor Issue #73's non-regression guarantee for users who already applied manual workarounds.

### Risk

MEDIUM — Over-eager health checks could accidentally overwrite working custom user configurations or misparse custom crontab syntax (such as quoted paths or env vars).

### Complexity

MEDIUM — Requires careful portable parsing of both XML plists (on macOS and non-macOS test hosts) and crontab lines.

---

## Phase 3: Pending Embedding Surfacing, Documentation, & Cross-Platform Verification

### Goals

- Surface pending embedding counts from `qmd status` in `scripts/qmd/pre-commit-qmd` (fast, bounded, strictly non-blocking) and `scripts/qmd/qmd-config` so stalled embedding schedules never go unnoticed (`REQ-4`).
- Update `kb/guide-qmd-config.md` and `scripts/qmd/README.md` to document embed-only scheduling, macOS TCC behavior and troubleshooting, automatic health check & repair, and pending-embedding notices (`REQ-5`).
- Verify all checks pass locally (`scripts/run-all-checks.sh`, `check-md`) and on GitHub Actions CI (`ubuntu-latest` and `windows-latest`).

### Approach

- **TDD RED:**
  - Verify the exact `qmd status` output format empirically (against installed `qmd` if present, plus defensive format coverage for common patterns such as `Pending: N`, `Pending embeddings: N`, or `N documents need embedding`, with or without ANSI escape codes).
  - Extend `scripts/qmd/tests/pre-commit-qmd.test.sh` with tests asserting:
    1. When `qmd status` reports `N > 0` pending embeddings (including ANSI-colored output), `pre-commit-qmd` prints a concise non-blocking notice mentioning the pending count and `qmd embed`, and exits `0`.
    2. When `qmd status` reports `0` pending embeddings or omits any pending line, `pre-commit-qmd` prints no pending warning and exits `0`.
    3. When `qmd status` fails or times out, `pre-commit-qmd` prints no spurious warning and still exits `0`.
  - Extend `scripts/qmd/tests/qmd-config.test.sh` asserting that when `qmd status` reports `N > 0` pending embeddings at the end of setup, `qmd-config` surfaces a clear pending-embedding summary warning alongside `qmd status`, and stays clean when pending is `0`.
- **TDD GREEN:**
  - Implement a small, resilient, ANSI-stripping pending-count parser in both `scripts/qmd/pre-commit-qmd` and `scripts/qmd/qmd-config` (extracting a positive integer count only when matched unambiguously).
  - In `scripts/qmd/pre-commit-qmd`:
    - After `qmd update` succeeds, run `run_bounded 5 "$STATUS_LOG" qmd status` (always cleaning up the temp log) and print a single concise notice if pending count `> 0`.
  - In `scripts/qmd/qmd-config`:
    - Capture `qmd status` output at the end of Section 9, display it verbatim, and emit a clear warning callout if pending embeddings remain `> 0`.
  - Update permanent documentation:
    - `kb/guide-qmd-config.md`: update "Keeping embeddings current" (embed-only scheduled job, updated cron/launchd examples, self-healing re-run behavior, pending-embedding notices) and add a **Troubleshooting** subsection for macOS TCC protected folders (`~/Documents`, `~/Desktop`, `~/Downloads`, iCloud Drive) and exit code `126`.
    - `scripts/qmd/README.md`: update design notes and file/test descriptions for embed-only scheduling, health checks, and pending-embedding visibility.
- **TDD REFACTOR & Verification:**
  - Run `check-md` across all modified and newly created Markdown files.
  - Run `scripts/run-all-checks.sh` locally on macOS.
  - Push branch / verify GitHub Actions `validate` (`ubuntu-latest`) and `validate-windows` (`windows-latest`) pass green (especially confirming `windows-gitbash.test.sh` Test 3 passes empirically on real `windows-latest` `schtasks.exe`).

### Dependencies

- Depends on Phase 1 and Phase 2 completion.

### Testing

- Run `bash scripts/qmd/tests/pre-commit-qmd.test.sh`, `bash scripts/qmd/tests/qmd-config.test.sh`, and `bash scripts/run-all-checks.sh` on macOS.
- Run `check-md` on `kb/guide-qmd-config.md`, `scripts/qmd/README.md`, and `kb/feature/faseidl/qmd-schedule-tcc-fix/*.md`.
- Verify GitHub Actions CI passes on both `ubuntu-latest` and `windows-latest`.

### Success Criteria

- [ ] `scripts/qmd/pre-commit-qmd` surfaces non-zero pending embedding counts from `qmd status` under a short bounded timeout while always exiting `0` and staying silent on `0` pending or errors.
- [ ] `scripts/qmd/qmd-config` highlights non-zero pending embedding counts clearly at the end of setup.
- [ ] `kb/guide-qmd-config.md` and `scripts/qmd/README.md` accurately document embed-only scheduling, macOS TCC considerations, automatic schedule repair, and pending-embedding notices, passing `check-md`.
- [ ] Full `scripts/run-all-checks.sh` passes locally on macOS, and both `ubuntu-latest` and `windows-latest` CI jobs pass green.
- [ ] All requirements and success criteria in `goals.md` are met.

### Explicitly Deferred

- Future enhancements listed in `goals.md` Out of Scope section (automating macOS Full Disk Access, modifying interactive `qmd-refresh`, running `qmd embed` in the pre-commit hook, or modifying upstream `@tobilu/qmd`).

### Rationale

Surfacing pending embedding counts during everyday markdown commits and setup runs closes the observability gap highlighted in Issue #73, and updating permanent documentation ensures contributors understand why scheduled jobs run `qmd embed` directly and how to interpret TCC or pending-embedding notices.

### Risk

LOW — `qmd status` checks are strictly bounded, fail-safe, and non-blocking, and documentation updates carry no runtime risk.

### Complexity

LOW — Focused ANSI-tolerant text parsing, bounded invocation, targeted tests, and documentation updates.

---

## Risk Mitigation

### Risk 1: Overwriting Working Hand-Edited User Schedules

Users who already worked around [#73](https://github.com/blunderstone/leap/issues/73) manually edited their LaunchAgent plist or crontab to a working custom setup. Reinstalling simply because `ProgramArguments[0]` differs from the expected path would regress those users.

#### Mitigation

Phase 2 health checks trigger repair strictly on *observed failure* or *unhealthy target* (missing/non-executable binary or non-zero last exit status), never on path inequality. Dedicated unit tests in `scripts/qmd/tests/qmd-config.test.sh` verify that a working custom plist and a working custom crontab entry remain untouched.

### Risk 2: `launchctl kickstart` Behavior Across macOS Environments & Headless Sessions

`launchctl kickstart -k gui/$UID/<label>` may take a short moment to complete, may fail in headless/SSH sessions without a GUI domain, or may fail with exit `1` when model weights have not been pulled yet (a different cause from TCC exit `126`).

#### Mitigation

Bound the post-kickstart status poll to a short timeout, distinguish exit `126` / `Operation not permitted` (TCC) from other non-zero exit codes (such as missing weights) in warning text, keep all schedule verification warnings non-fatal so `qmd-config` still finishes indexing, and test all paths via mocked `launchctl`.

### Risk 3: Regressing Windows Git Bash (`schtasks`) CI Verification

PR #94 recently fixed Windows `schtasks` quoting using `bash.exe -l "<script>"` and added live `windows-latest` verification in `scripts/qmd/tests/windows-gitbash.test.sh`. Changing the Windows scheduled command carelessly could reintroduce quote mangling.

#### Mitigation

Preserve the quote-safe `bash.exe -l "<path>" <arg>` command structure (avoiding `-lc` and nested single quotes) and verify empirically on GitHub Actions `windows-latest` via `windows-gitbash.test.sh` before finishing.

### Risk 4: Pre-Commit Hook Latency or Commit Blocking

Adding a `qmd status` check to `scripts/qmd/pre-commit-qmd` could slow down or break commits if `qmd status` hangs or changes output format.

#### Mitigation

Run `qmd status` through `run_bounded` with a strict 5-second ceiling, clean up temp logs unconditionally, parse pending counts defensively (silently ignoring unrecognized output), and guarantee exit `0` on every path.

## Decision Points

### After Phase 1

- Continue to Phase 2 if embed-only `launchd` and `cron` installation, TCC path warnings, post-install `launchctl kickstart` verification, and Windows `schtasks` tests all pass cleanly.
- Reassess Windows `schtasks` command shape if npm's `qmd` shim on Windows requires any adjustment when invoked via `bash.exe -l`.

### After Phase 2

- Continue to Phase 3 if all health-check, automatic repair, custom-schedule preservation, `--dry-run`, and broken-schedule removal tests pass on macOS alongside `scripts/run-all-checks.sh`.
- Reassess `PlistBuddy` vs. `awk` plist parsing if any edge cases appear with spaces or XML formatting in `ProgramArguments`.

### After Phase 3

- Proceed to `/leap-finish` and `/leap-pr` once `scripts/run-all-checks.sh`, `check-md`, and both `ubuntu-latest` and `windows-latest` CI jobs pass green.

## Notes

- All permanent script changes target Bash 3.2 portability (macOS default) and avoid Bash 4+ constructs.
- Follow repository Conventional Commit rules strictly: ephemeral files under `kb/feature/` use `chore(workflow):` or `docs(workflow):`; permanent QMD script fixes use `fix(qmd):` / `feat(qmd):`; permanent guide updates use `fix(kb):` / `feat(kb):` (or `docs:` for minor tooling README tweaks).
