# Antigravity CLI (agy) Skill Projection Goals

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-02<br>
**Tracking Issue:** [#75](https://github.com/blunderstone/leap/issues/75)

---

## Quick Summary

Add first-class Google Antigravity CLI (`agy`) support to `scripts/install-skills.py` and `scripts/setup-leap.sh` by projecting canonical LEAP skills into `.agents/skills/<skill-name>/SKILL.md` and aligning `.gitignore`, `.check-md.yml`, documentation, and tests.

## Executive Summary

Google Antigravity CLI (`agy`) is the next-generation CLI replacing the legacy Gemini CLI. While `scripts/setup-leap.sh` already references Antigravity in its prompt (`Configure Gemini & Antigravity Guide (GEMINI.md)?`) and generates `GEMINI.md`, the underlying skill projection mechanism (`scripts/install-skills.py`) only maps `gemini` to `.gemini/skills/`. Because Antigravity CLI discovers project workspace customizations under `.agents/skills/<skill-name>/SKILL.md` per the Antigravity Customization System specification—and does not scan `.gemini/skills/`—users transitioning to `agy` do not automatically discover `/leap-*` workspace skills or slash-command completions without creating manual symlinks.

This feature closes that gap with first-class `agy` skill projection support. It updates `scripts/install-skills.py` to support `agy` (and `antigravity` as a deduplicated alias) targeting `.agents/skills/`, updates `scripts/setup-leap.sh` to support an `--agy` flag, wire `agy` into `INSTALLED_AGENTS` when Gemini & Antigravity is configured, and ignore `/.agents/` in `configure_gitignore()`. It also adds `.agents/` to the LEAP repository's root `.gitignore` and `.check-md.yml`, updates `kb/guide-skills.md`, and expands unit and shell test suites to lock in behavior.

## Objectives

1. Enable `scripts/install-skills.py` to project canonical `.skills/<skill-name>/SKILL.md` skills into `.agents/skills/<skill-name>/SKILL.md` for Antigravity CLI (`agy`, with `antigravity` accepted as an alias).
2. Update `scripts/setup-leap.sh` so selecting Gemini & Antigravity (interactively, via `--gemini`, or via `--agy`) provisions `GEMINI.md`, projects skills for both `gemini` and `agy`, and ignores `/.agents/` in `.gitignore`.
3. Align LEAP repository configuration files (`.gitignore` and `.check-md.yml`) to exclude `.agents/` consistently with existing projected agent directories.
4. Update `kb/guide-skills.md` and add automated test coverage in `scripts/tests/test_install_skills.py` and `scripts/tests/test_setup_flags.sh`.

## Requirements

### Functional Requirements

- **REQ-1 (`install-skills.py` Antigravity Target & Alias):**
  - Add `"agy"` to `agent_configs` in `scripts/install-skills.py` mapping to `repo_root / ".agents" / "skills"` with `"nested": True` (projecting `.agents/skills/<skill-name>/SKILL.md`).
  - Accept `"antigravity"` as an alias resolving to `"agy"` (`.agents/skills/`).
  - Deduplicate resolved target agents so that running `all` or comma-separated aliases (such as `agy,antigravity`) projects each skill into `.agents/skills/` only once without duplicate writes or inflated counts.
  - Update the script docstring and unknown-agent error output to reflect `agy` (and `antigravity`).
- **REQ-2 (`setup-leap.sh` `--agy` Flag & Agent Selection):**
  - Add an `--agy` CLI option to `scripts/setup-leap.sh` and document it in `show_help`.
  - When the Gemini & Antigravity guide is selected (interactively, via `-y`/`--yes`, `--gemini`, or `--agy`), generate `GEMINI.md` and include both `gemini` and `agy` in `INSTALLED_AGENTS` (i.e., `INSTALLED_AGENTS="${INSTALLED_AGENTS:+$INSTALLED_AGENTS,}gemini,agy"`), matching the existing `cursor,windsurf` convention.
- **REQ-3 (`setup-leap.sh` `.gitignore` Pattern):**
  - Update `configure_gitignore()` in `scripts/setup-leap.sh` to append `"/.agents/"` alongside `"/.gemini/"`, `"/.cursor/"`, `"/.windsurf/"`, `"/.claude/"`, and `"/.aider/"`, maintaining root-anchoring and idempotency.
  - Update the `.gitignore` step message in `scripts/setup-leap.sh` to mention `.agents/` alongside existing agent directories.
- **REQ-4 (Repository Configuration Alignment):**
  - Add `.agents/` under `# AI Agent projected rules directories` in the LEAP repository root `.gitignore`.
  - Add `".agents/"` to the `exclude:` list in `.check-md.yml` so projected symlinks under `.agents/skills/` are excluded from redundant Markdown linting, consistent with `.gemini/`, `.claude/`, `.cursor/`, `.aider/`, and `.windsurf/`.
- **REQ-5 (Documentation Accuracy):**
  - Update `kb/guide-skills.md` (including the **Supported Agent Directories** table and overview/usage examples) to list **Gemini CLI** (`.gemini/skills/`) and **Antigravity CLI (`agy`)** (`.agents/skills/`) distinctly, noting both `agy` and `antigravity` target names.
- **REQ-6 (Backward Compatibility):**
  - Preserve all existing agent targets (`gemini`, `cursor`, `windsurf`, `claude`, `aider`), existing `setup-leap.sh` flags, symlink and `--copy` modes, and submodule `--repo-root`/`--skills-dir` behavior without regression.

### Non-Functional Requirements

- **Portability & Zero New Dependencies:** `scripts/install-skills.py` must use only the Python 3 standard library, create portable relative symlinks by default, and `scripts/setup-leap.sh` must remain compatible with standard macOS/Linux Bash.
- **Idempotency:** Repeated runs of `install-skills.py` and `setup-leap.sh` (including `configure_gitignore()`) must overwrite existing projections cleanly and never duplicate `.gitignore` entries.
- **Linter Compliance:** All created and modified Markdown files must pass `check-md` with zero violations.

### Testing Requirements

- **Python Unit Tests (`scripts/tests/test_install_skills.py`):**
  - Verify `target_agent="all"` creates relative symlinks and `--copy` physical files under `.agents/skills/<skill-name>/SKILL.md` without double-projecting the alias.
  - Verify selective `target_agent="agy"` and `target_agent="antigravity"` project only into `.agents/skills/` and do not create unrelated agent directories.
  - Verify comma-separated lists (e.g., `"gemini, agy"`, `"agy, antigravity"`) project cleanly and deduplicate aliases.
  - Verify repeated installation / overwrite (symlink to copy) works cleanly for `agy`.
- **Shell Behavioral Tests (`scripts/tests/test_setup_flags.sh`):**
  - Verify `--help` output includes `--agy`.
  - Verify `--no --gemini --skills` creates `GEMINI.md` and projects skills into both `.gemini/skills/` and `.agents/skills/`.
  - Verify `--no --agy --skills` creates `GEMINI.md` and projects skills into `.agents/skills/` (and `.gemini/skills/`).
  - Verify `--no --gitignore` appends `/.agents/` to `.gitignore` and stays idempotent on subsequent runs.
- **Full Regression Suite:** Run `scripts/run-all-checks.sh` (including `check-md`, `pytest`, `test_install_skills.py`, `test_setup_flags.sh`, `qmd-config.test.sh`, and `test_assert_lib.sh`) and confirm all checks pass.

### Documentation Requirements

- Update `scripts/install-skills.py` top-level docstring to list `agy` (and `antigravity`).
- Update `scripts/setup-leap.sh` `show_help` output to document `--agy`.
- Update `kb/guide-skills.md` to document Antigravity CLI (`agy`) skill projection into `.agents/skills/`.

## Success Criteria

- [ ] `scripts/install-skills.py` projects skills to `.agents/skills/<skill-name>/SKILL.md` for `agy`, `antigravity`, and `all` in both symlink and `--copy` modes without duplicate projections.
- [ ] `scripts/setup-leap.sh` supports `--agy`, includes `agy` alongside `gemini` in `INSTALLED_AGENTS` when Gemini & Antigravity is enabled, and appends `"/.agents/"` in `configure_gitignore()`.
- [ ] Root `.gitignore` and `.check-md.yml` include `.agents/` consistently with other projected agent directories.
- [ ] `kb/guide-skills.md` clearly documents `.agents/skills/` for Antigravity CLI (`agy`) alongside `.gemini/skills/` for Gemini CLI.
- [ ] Unit tests in `scripts/tests/test_install_skills.py` and shell tests in `scripts/tests/test_setup_flags.sh` thoroughly verify the new behavior.
- [ ] `scripts/run-all-checks.sh` passes with zero failures, including `check-md` validation across all modified and created Markdown files.

## Constraints

- **Canonical Source of Truth:** All LEAP skills remain authored strictly in `.skills/<skill-name>/SKILL.md`; `.agents/skills/` holds only generated projections.
- **No External Dependencies:** Keep `scripts/install-skills.py` dependency-free (Python standard library only) and `scripts/setup-leap.sh` standard Bash.
- **Legacy Gemini CLI Preservation:** Existing `.gemini/skills/` projection and `--gemini` flag behavior must remain intact for Gemini CLI users.

## Assumptions

- Antigravity CLI (`agy`) discovers project workspace skills under `.agents/skills/<skill-name>/SKILL.md` per the Antigravity Customization System specification.
- Antigravity CLI (`agy`) continues to load `GEMINI.md` at the repository root, matching the existing `write_gemini` helper in `scripts/setup-leap.sh`.
- Pairing `gemini,agy` when selecting the Gemini & Antigravity option in `setup-leap.sh` aligns with how `cursor,windsurf` are already paired under `.cursorrules`.

## Out of Scope

- Projecting skills into alternative Antigravity fallback directories (`.agent/`, `_agents/`, `_agent/`); `.agents/skills/` is the single canonical projection directory.
- Adding Antigravity MCP registration to `scripts/qmd/qmd-config`.
- Deprecating or removing legacy `.gemini/skills/` support.
- Automatically migrating existing consumer repositories without re-running `setup-leap.sh` or `install-skills.py`.
