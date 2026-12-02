# Antigravity CLI (agy) Skill Projection Implementation Plan

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-02<br>
**Tracking Issue:** [#75](https://github.com/blunderstone/leap/issues/75)

---

## Overview

This plan implements first-class Google Antigravity CLI (`agy`) skill projection into `.agents/skills/<skill-name>/SKILL.md` across three incremental phases: first adding the `agy` target (and deduplicated `antigravity` alias) to `scripts/install-skills.py`, next wiring `--agy`, `gemini,agy` installation, and `/.agents/` `.gitignore` rules into `scripts/setup-leap.sh`, and finally aligning LEAP repository configuration files (`.gitignore`, `.check-md.yml`), updating `kb/guide-skills.md`, and running the full workspace check suite.

**Development Approach:** Use Test-Driven Development (TDD) throughout Phases 1 and 2—write failing unit/shell tests first (RED), implement the minimal change to satisfy them (GREEN), and refine (REFACTOR). Phase 3 covers repository configuration alignment, Markdown documentation updates (validated by `check-md`), and end-to-end verification via `scripts/run-all-checks.sh`.

### Overall Assessment

- **Complexity:** LOW - Changes are localized to two existing scripts (`scripts/install-skills.py`, `scripts/setup-leap.sh`), two config files (`.gitignore`, `.check-md.yml`), one guide (`kb/guide-skills.md`), and two existing test files (`scripts/tests/test_install_skills.py`, `scripts/tests/test_setup_flags.sh`).

---

## Phase 1: Add `agy` Target and `antigravity` Alias to `scripts/install-skills.py`

### Goals

- Add `"agy"` to `agent_configs` in `scripts/install-skills.py` mapping to `.agents/skills/<skill-name>/SKILL.md` (`nested: True`).
- Support `"antigravity"` as an alias resolving to `"agy"` with target deduplication so `all` and comma-separated alias combinations never double-project.
- Update the script docstring and unknown-agent error messaging to reflect `agy` and `antigravity`.
- Verify all new and existing behaviors with Python unit tests in `scripts/tests/test_install_skills.py`.

### Approach

- **TDD RED (`scripts/tests/test_install_skills.py`):**
  - Update `test_install_skills_symlink` and `test_install_skills_copy` to assert `.agents/skills/leap-test/SKILL.md` is projected when `target_agent="all"`.
  - Add unit tests for:
    - Selective `target_agent="agy"` projecting relative symlinks into `.agents/skills/leap-test/SKILL.md` without creating `.gemini/` or `.cursor/`.
    - Selective `target_agent="antigravity"` resolving cleanly to `.agents/skills/leap-test/SKILL.md`.
    - Comma-separated combinations (`"gemini, agy"` and `"agy, antigravity"`), verifying deduplication so `.agents/skills/leap-test/SKILL.md` is projected cleanly once (e.g., inspecting captured stdout projection count).
    - Overwrite behavior for `agy` (symlink overwritten cleanly by `--copy` mode).
  - Run `python3 scripts/tests/test_install_skills.py` and verify the new tests fail before modifying `scripts/install-skills.py`.
- **TDD GREEN (`scripts/install-skills.py`):**
  - Add `"agy": {"dir": repo_root / ".agents" / "skills", "nested": True}` to `agent_configs`.
  - Define an alias mapping (`agent_aliases = {"antigravity": "agy"}`) applied when normalizing parsed target tokens, deduplicating resolved targets while preserving order (e.g., `list(dict.fromkeys(...))`).
  - Keep `all` resolving to `list(agent_configs.keys())` so `.agents/skills/` is projected exactly once under `all`.
  - Update unknown-agent validation error output and module header docstring to list `agy` (and `antigravity`).
  - Run `python3 scripts/tests/test_install_skills.py` and confirm all unit tests pass.
- **TDD REFACTOR:**
  - Review normalization and alias handling in `scripts/install-skills.py` for clarity and clean structure, re-running `python3 scripts/tests/test_install_skills.py` after any cleanup.

### Testing

- Run `python3 scripts/tests/test_install_skills.py` covering `all` (symlink & copy), selective `agy`, selective `antigravity`, comma-separated deduplication, overwrite behavior, and existing agent regression checks.
- Verify invalid agent names still exit with non-zero status and list supported targets.

### Success Criteria

- [x] `scripts/install-skills.py` projects skills to `.agents/skills/<skill-name>/SKILL.md` for `agy`, `antigravity`, and `all` in both symlink and `--copy` modes.
- [x] Running `all` or `agy,antigravity` projects each skill into `.agents/skills/` exactly once without duplicate writes or inflated projection counts.
- [x] Module docstring and unknown-agent error output in `scripts/install-skills.py` list `agy` (and `antigravity`).
- [x] All unit tests in `scripts/tests/test_install_skills.py` pass with zero regressions.

### Explicitly Deferred

- `scripts/setup-leap.sh` CLI flags, `INSTALLED_AGENTS` wiring, and `.gitignore` updates (addressed in Phase 2).
- Root `.gitignore`, `.check-md.yml`, and `kb/guide-skills.md` updates (addressed in Phase 3).

**Rationale:** `scripts/setup-leap.sh` delegates skill projection directly to `scripts/install-skills.py`; completing and unit-testing the installer target first establishes a verified foundation before wiring the shell configurator.

---

## Phase 2: Wire `--agy`, `INSTALLED_AGENTS`, and `/.agents/` in `scripts/setup-leap.sh`

### Goals

- Add `--agy` CLI option support and help text to `scripts/setup-leap.sh`.
- Ensure selecting Gemini & Antigravity (interactively, via `-y`/`--yes`, `--gemini`, or `--agy`) provisions `GEMINI.md` and installs skills for both `gemini` and `agy`.
- Add `"/.agents/"` to `configure_gitignore()` in `scripts/setup-leap.sh` and update the `.gitignore` status message.
- Lock in behavior with shell behavioral tests in `scripts/tests/test_setup_flags.sh`.

### Approach

- **TDD RED (`scripts/tests/test_setup_flags.sh`):**
  - Extend `test_setup_flags.sh` with assertions verifying:
    - `--help` output documents `--agy`.
    - `--no --gemini --skills` generates `GEMINI.md` and creates relative symlinks in both `.gemini/skills/leap-start/SKILL.md` and `.agents/skills/leap-start/SKILL.md`.
    - `--no --agy --skills` generates `GEMINI.md` and creates `.agents/skills/leap-start/SKILL.md` (and `.gemini/skills/leap-start/SKILL.md`) while leaving `CLAUDE.md` and `.cursorrules` absent.
    - `--no --gitignore` appends `/.agents/` to `.gitignore` and a second run of `--no --gitignore` preserves exactly one `/.agents/` entry (idempotency).
  - Run `bash scripts/tests/test_setup_flags.sh` and confirm the new tests fail before editing `scripts/setup-leap.sh`.
- **TDD GREEN (`scripts/setup-leap.sh`):**
  - Add `--agy` to `show_help` alongside `--gemini`.
  - Add `--agy` to the argument parser (`--gemini|--agy` or dedicated `--agy)` branch setting `OVERRIDE_GEMINI="y"`).
  - Update the Gemini & Antigravity configuration block to set `INSTALLED_AGENTS="${INSTALLED_AGENTS:+$INSTALLED_AGENTS,}gemini,agy"` (mirroring `cursor,windsurf`).
  - Add `"/.agents/"` to the `patterns` array in `configure_gitignore()` alongside `"/.gemini/"`, `"/.cursor/"`, `"/.windsurf/"`, `"/.claude/"`, and `"/.aider/"`, and mention `.agents/` in the step 4c informational message.
  - Run `bash scripts/tests/test_setup_flags.sh` and confirm all tests pass.
- **TDD REFACTOR:**
  - Review `scripts/setup-leap.sh` diffs for clean Bash quoting, help text alignment, and consistency with existing options, re-running `bash scripts/tests/test_setup_flags.sh`.

### Dependencies

- Depends on Phase 1 completion (`scripts/install-skills.py` must support `agy`).

### Testing

- Run `bash scripts/tests/test_setup_flags.sh` verifying `--help`, `--no`, `--gemini --skills`, `--agy --skills`, `--gitignore` idempotency, interactive defaults, and username tests.

### Success Criteria

- [ ] `scripts/setup-leap.sh --help` documents `--agy`.
- [ ] Running `setup-leap.sh` with Gemini & Antigravity enabled (`--gemini`, `--agy`, `--yes`, or interactive default) writes `GEMINI.md` and projects skills into both `.gemini/skills/` and `.agents/skills/`.
- [ ] `configure_gitignore()` in `scripts/setup-leap.sh` appends root-anchored `"/.agents/"` idempotently.
- [ ] All shell tests in `scripts/tests/test_setup_flags.sh` pass with zero regressions.

### Explicitly Deferred

- LEAP repository root `.gitignore`, `.check-md.yml`, and `kb/guide-skills.md` updates (addressed in Phase 3).

### Rationale

Keeping `setup-leap.sh` changes isolated in Phase 2 allows focused shell-level TDD verification against the already-verified Phase 1 Python installer before updating repository configuration and documentation.

---

## Phase 3: Repository Config Alignment, Documentation & Full Regression Verification

### Goals

- Align LEAP repository root `.gitignore` and `.check-md.yml` to exclude `.agents/` consistently with existing projected agent directories.
- Update `kb/guide-skills.md` so Antigravity CLI (`agy`) and `.agents/skills/` are clearly documented separately from Gemini CLI (`.gemini/skills/`).
- Re-project local workspace skills via `scripts/install-skills.py all` and verify the entire workspace passes `scripts/run-all-checks.sh`.

### Approach

- **Repository Configuration Alignment:**
  - Add `.agents/` under `# AI Agent projected rules directories` in `.gitignore`.
  - Add `".agents/"` to the `exclude:` list in `.check-md.yml`.
- **Documentation Updates (`kb/guide-skills.md`):**
  - Update the **Supported Agent Directories** table to separate **Gemini CLI** (`.gemini/skills/`) and **Antigravity CLI (`agy`)** (`.agents/skills/`), both using `SKILL.md` in Nested Package mode.
  - Update the Overview and Installation examples to mention Antigravity CLI (`agy`) and the `agy` / `antigravity` installer targets.
- **Workspace Skill Projection & End-to-End Verification:**
  - Run `python3 scripts/install-skills.py all` in the repository root and verify all `.agents/skills/<skill>/SKILL.md` relative symlinks resolve cleanly to `.skills/<skill>/SKILL.md`.
  - Run `check-md` across modified Markdown files and execute the full `scripts/run-all-checks.sh` suite (`check-md`, `pytest`, `test_install_skills.py`, `test_setup_flags.sh`, `qmd-config.test.sh`, `test_assert_lib.sh`).

### Dependencies

- Depends on Phase 1 and Phase 2 completion and review.

### Testing

- Verify `check-md kb/guide-skills.md` and `check-md` (repo-wide, confirming `.agents/` symlinks are excluded cleanly via `.check-md.yml`).
- Verify `python3 scripts/install-skills.py all` produces valid relative symlinks under `.agents/skills/` and `git status` shows `.agents/` is ignored.
- Run `scripts/run-all-checks.sh` and confirm 100% pass rate with zero failures.

### Success Criteria

- [ ] Root `.gitignore` and `.check-md.yml` include `.agents/` alongside existing projected agent directories.
- [ ] `kb/guide-skills.md` clearly documents `.agents/skills/` for Antigravity CLI (`agy`) separately from `.gemini/skills/` for Gemini CLI and passes `check-md` with 0 violations.
- [ ] Local `.agents/skills/` symlinks resolve cleanly to `.skills/<skill>/SKILL.md` and remain untracked/ignored in `git status`.
- [ ] `scripts/run-all-checks.sh` passes completely with 0 failures.

### Explicitly Deferred

- Future enhancements listed in `goals.md` Out of Scope (alternative Antigravity fallback folder names, QMD MCP registration for Antigravity, legacy Gemini deprecation).

### Rationale

Separating repository configuration, documentation, and full-suite regression verification into Phase 3 ensures `check-md` exclusions, `.gitignore` rules, and user-facing docs are validated together against the completed scripts.

---

## Risk Mitigation

### Risk 1: Duplicate Projections When Supporting Both `agy` and `antigravity`

Adding both `"agy"` and `"antigravity"` directly as separate keys in `agent_configs` would cause `install-skills.py all` to unlink and re-link `.agents/skills/<skill>/SKILL.md` twice and double-count projected skills.

#### Mitigation

Keep `"agy"` as the sole canonical key in `agent_configs` and resolve `"antigravity"` via an alias dictionary with ordered deduplication (`dict.fromkeys`), ensuring `all` and `agy,antigravity` each project `.agents/skills/` exactly once.

### Risk 2: Redundant Markdown Linting of Projected Symlinks in `.agents/`

Without adding `".agents/"` to `.check-md.yml`, `check-md` could scan symlinked `SKILL.md` files under `.agents/skills/` redundantly or behave inconsistently with `.gemini/`.

#### Mitigation

Add `".agents/"` to `.check-md.yml` in Phase 3 and verify repo-wide `check-md` execution via `scripts/run-all-checks.sh`.

---

## Decision Points

### After Phase 1

- Proceed to Phase 2 once `scripts/install-skills.py` passes all new and existing unit tests in `scripts/tests/test_install_skills.py` with clean alias deduplication.
- Reassess alias or output formatting if review indicates different CLI messaging is preferred.

### After Phase 2

- Proceed to Phase 3 once `scripts/setup-leap.sh` passes all shell tests in `scripts/tests/test_setup_flags.sh` for `--agy`, `--gemini`, `--skills`, and `--gitignore`.
- Reassess `--agy` flag semantics if review prefers `--agy` to project only `agy` rather than `gemini,agy`.

### After Phase 3

- Transition to `leap-finish` once `.gitignore`, `.check-md.yml`, and `kb/guide-skills.md` are updated and `scripts/run-all-checks.sh` passes with zero errors.

## Notes

- Tracking issue: [#75](https://github.com/blunderstone/leap/issues/75)
- Commit prefixes for ephemeral files in `kb/feature/` must use `chore(workflow):` or `docs(workflow):` (never `feat` or `fix`), while permanent deliverable commits during `leap-dev` will use release-triggering prefixes such as `feat(skills):` / `feat(scripts):` and `docs(kb):` or `feat(kb):` per `GEMINI.md`.
