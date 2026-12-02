# Antigravity CLI (agy) Skill Projection Completion Summary

**Branch:** `faseidl/agy-skill-projection`<br>
**Base Branch:** `main`<br>
**Date:** 2026-12-02<br>
**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Tracking Issue:** Closes [#75](https://github.com/blunderstone/leap/issues/75)

---

## Overview

Added first-class Google Antigravity CLI (`agy`) skill projection support across `scripts/install-skills.py`, `scripts/setup-leap.sh`, repository configuration files (`.gitignore`, `.check-md.yml`), documentation (`kb/guide-skills.md`), and automated Python and Bash test suites. Closes #75.

Previously, `scripts/setup-leap.sh` referenced Antigravity in its prompt and generated `GEMINI.md`, while `scripts/install-skills.py` only projected skills for `gemini` into `.gemini/skills/`. Because Antigravity CLI discovers project workspace skills under `.agents/skills/<skill-name>/SKILL.md`—and does not scan `.gemini/skills/`—users adopting `agy` did not automatically discover `/leap-*` workspace skills without manual symlinks. With this feature, `install-skills.py` supports `agy` (and deduplicated alias `antigravity`) targeting `.agents/skills/`, `setup-leap.sh` accepts `--agy`, wires `gemini,agy` when Gemini & Antigravity is configured, and ignores `/.agents/` idempotently, and the LEAP repository itself excludes `.agents/` from Git and redundant `check-md` linting.

## What Changed

### High-Level Summary

- Added the `"agy"` target (`.agents/skills/<skill-name>/SKILL.md`) and deduplicated `"antigravity"` alias to `scripts/install-skills.py`, updating its docstring and unknown-agent error messaging.
- Added `--agy` CLI option support to `scripts/setup-leap.sh`, wired `gemini,agy` into `INSTALLED_AGENTS` when Gemini & Antigravity is selected, and added root-anchored `"/.agents/"` to `configure_gitignore()` and the step 4c status message.
- Aligned root `.gitignore` and `.check-md.yml` to ignore/exclude `.agents/` consistently with existing projected agent directories.
- Updated `kb/guide-skills.md` to document **Gemini CLI** (`.gemini/skills/`) and **Antigravity CLI (`agy`)** (`.agents/skills/`) distinctly, including `agy` and `antigravity` CLI target names.
- Expanded unit tests in `scripts/tests/test_install_skills.py` and shell behavioral tests in `scripts/tests/test_setup_flags.sh` using strict RED-GREEN TDD.

### Detailed Changes

#### `scripts/install-skills.py`

- Added `"agy": {"dir": repo_root / ".agents" / "skills", "nested": True}` to `agent_configs`.
- Added `agent_aliases = {"antigravity": "agy"}` and normalized/deduplicated parsed comma-separated targets via `list(dict.fromkeys(agent_aliases.get(t, t) for t in raw_targets))`, while keeping `all` resolving to `list(agent_configs.keys())` so `.agents/skills/` is projected once under both `all` and `agy,antigravity`.
- Updated the top-level docstring (`Supports: gemini, agy (alias: antigravity), cursor, windsurf, claude, aider, all`) and unknown-agent error output (`Supported: ..., all (aliases: antigravity)`).

#### `scripts/setup-leap.sh`

- Updated `show_help` to document `--gemini, --agy`.
- Updated the argument parser (`--gemini|--agy)`) to set `OVERRIDE_GEMINI="y"`.
- Updated the Gemini & Antigravity configuration block to set `INSTALLED_AGENTS="${INSTALLED_AGENTS:+$INSTALLED_AGENTS,}gemini,agy"`, mirroring the existing `cursor,windsurf` pairing.
- Added `"/.agents/"` to `configure_gitignore()` alongside `"/.gemini/"`, `"/.cursor/"`, `"/.windsurf/"`, `"/.claude/"`, and `"/.aider/"`, and updated the step 4c informational message to mention `.agents/`.

#### Repository Configuration & Documentation

- `.gitignore`: Added `.agents/` under `# AI Agent projected rules directories`.
- `.check-md.yml`: Added `".agents/"` to `exclude:` so symlinked projections under `.agents/skills/` are excluded from redundant Markdown linting.
- `kb/guide-skills.md`: Updated Overview, installation examples, and the **Supported Agent Directories** table (splitting Gemini CLI and Antigravity CLI (`agy`) and adding a `CLI Target Name(s)` column), and normalized metadata date formatting to ISO 8601 (`2026-08-23` / `Last Updated: 2026-12-02`).

#### Automated Tests

- `scripts/tests/test_install_skills.py`: Updated `test_install_skills_symlink` and `test_install_skills_copy` to verify `.agents/skills/leap-test/SKILL.md` and exact `6` projection count under `all`; added 6 new unit tests covering selective `agy`, selective `antigravity` alias, comma-separated `gemini, agy`, deduplication of `agy, antigravity`, symlink-to-copy overwrite for `agy`, and unknown-agent error messaging.
- `scripts/tests/test_setup_flags.sh`: Added `--agy` assertion to `--help` (Test 1) and added Tests 9–11 covering `--no --gemini --skills`, `--no --agy --skills`, and `--no --gitignore` idempotency for `/.agents/`.

### New Files

- `kb/feature/faseidl/agy-skill-projection/goals.md` - Feature goals, requirements, and success criteria (ephemeral workflow artifact)
- `kb/feature/faseidl/agy-skill-projection/plan.md` - Three-phase TDD implementation plan (ephemeral workflow artifact)
- `kb/feature/faseidl/agy-skill-projection/completion-summary.md` - Final feature completion summary (ephemeral workflow artifact)

### Modified Files

- `scripts/install-skills.py` - Added `agy` target, `antigravity` alias with ordered deduplication, updated docstring and error message
- `scripts/setup-leap.sh` - Added `--agy` flag, wired `gemini,agy` into `INSTALLED_AGENTS`, added `/.agents/` to `configure_gitignore()` and step 4c output
- `.gitignore` - Added `.agents/` under projected AI agent rule directories
- `.check-md.yml` - Added `".agents/"` to `exclude:` list
- `kb/guide-skills.md` - Documented Antigravity CLI (`agy`) and `.agents/skills/` distinctly from Gemini CLI (`.gemini/skills/`)
- `scripts/tests/test_install_skills.py` - Added 6 new unit tests and updated 2 existing `all` tests for `agy` and `antigravity`
- `scripts/tests/test_setup_flags.sh` - Added `--help` check and Tests 9–11 for `--gemini --skills`, `--agy --skills`, and `--gitignore` idempotency

### Deleted Files

None.

## Key Implementation Details

### Canonical `agy` Key with Deduplicated `antigravity` Alias

Keeping `"agy"` as the sole canonical key in `agent_configs` and resolving `"antigravity"` through `agent_aliases` with ordered deduplication (`dict.fromkeys`) prevents `install-skills.py all` and comma-separated combinations like `agy,antigravity` from unlinking and relinking `.agents/skills/<skill>/SKILL.md` twice or inflating the reported projection count.

### Pairing `gemini,agy` in `setup-leap.sh`

Because both Gemini CLI and Antigravity CLI (`agy`) consume root `GEMINI.md` and share the existing `Configure Gemini & Antigravity Guide (GEMINI.md)?` prompt, wiring `INSTALLED_AGENTS` to `gemini,agy` (matching how `.cursorrules` wires `cursor,windsurf`) ensures both interactive and flag-driven (`--gemini`, `--agy`, `--yes`) setups work seamlessly across both CLIs without breaking existing `--gemini` users.

### Architecture Changes

None. All LEAP skills remain authored strictly in canonical `.skills/<skill-name>/SKILL.md`, with `.agents/skills/` holding generated relative symlink (or `--copy`) projections.

## Testing

### Test Coverage

- **Python Installer (`scripts/install-skills.py`):** All new code paths (canonical `agy` target, `antigravity` alias resolution, comma-separated deduplication, symlink & `--copy` modes, overwrite, and unknown-agent error handling) are directly exercised by `scripts/tests/test_install_skills.py` (stdlib `unittest`; no separate coverage tool configured for `scripts/`).
- **Shell Configurator (`scripts/setup-leap.sh`):** All new flags and code paths (`--help`, `--agy`, `--gemini --skills`, `--agy --skills`, `configure_gitignore()` `/.agents/` idempotency) are directly exercised by `scripts/tests/test_setup_flags.sh`.
- **check-md Python Linter Suite (`pytest`):** 84% total statement coverage (1032 statements, 165 missed; 273/273 tests passing).

### Test Strategy

- Strict TDD RED-GREEN workflow for Phase 1 (`scripts/tests/test_install_skills.py`) and Phase 2 (`scripts/tests/test_setup_flags.sh`), with separate atomic RED and GREEN commits reviewed individually.
- Manual workspace verification in Phase 3: ran `python3 scripts/install-skills.py all` (36 projections), verified all 6 `.agents/skills/<skill>/SKILL.md` relative symlinks resolve cleanly to `.skills/<skill>/SKILL.md`, confirmed `git status` ignores `.agents/`, and confirmed `check-md` excludes `.agents/` (file count dropped from 109 to 103).
- End-to-end regression verification via `bash scripts/run-all-checks.sh`.

### Test Results

- `check-md` (Markdown Linter): 104 files checked, 0 violations
- `pytest` (Python Linter tests): 273 passed, 0 failed
- `scripts/tests/test_install_skills.py`: 14 passed, 0 failed (6 new unit tests added, 2 updated)
- `scripts/tests/test_setup_flags.sh`: 45 passed, 0 failed (10 new assertions across Test 1 and Tests 9–11)
- `scripts/qmd/tests/qmd-config.test.sh`: 55 passed, 0 failed
- `scripts/tests/test_assert_lib.sh`: 29 passed, 0 failed

## Documentation

### Structured API Documentation

- `scripts/install-skills.py` - Updated module docstring to document `agy` and `antigravity` alias support.
- `scripts/setup-leap.sh` - Updated `show_help` CLI usage text to document `--gemini, --agy`.

### Implementation Documentation

- `kb/feature/faseidl/agy-skill-projection/goals.md` and `plan.md` - Complete requirements, design rationale, and phase tracking.

### Source Comments

- Clear inline comments maintained in `scripts/install-skills.py` and `scripts/setup-leap.sh` for target normalization, alias deduplication, and `.gitignore` patterns.

### Usage Documentation

- `kb/guide-skills.md` - Updated Overview, Installation & Setup examples, and Supported Agent Directories table for Antigravity CLI (`agy`) and `.agents/skills/`.

## Permanent Documentation Assessment

**REQUIRED:** Assessed feature documentation in `kb/feature/faseidl/agy-skill-projection/` for insights requiring permanent preservation.

### Documentation Preserved

- Updated `kb/guide-skills.md` (permanent LEAP skills guide) to document Antigravity CLI (`agy`), its `.agents/skills/` projection directory, and both `agy` and `antigravity` target names distinctly from Gemini CLI (`.gemini/skills/`).
- No additional ADRs, lessons, or tech-debt documents are required—changes extend existing canonical skill projection and setup conventions cleanly.

## Breaking Changes

None. All existing agent targets (`gemini`, `cursor`, `windsurf`, `claude`, `aider`), `setup-leap.sh` flags, symlink/`--copy` modes, and submodule `--repo-root`/`--skills-dir` behavior remain fully backward-compatible.

## Migration Guide

### For Users

1. Existing consumer repositories transitioning to Antigravity CLI (`agy`) can re-run `bash leap/scripts/setup-leap.sh --no --agy --skills --gitignore` (or `python3 leap/scripts/install-skills.py agy --repo-root . --skills-dir leap/.skills`) to project skills into `.agents/skills/` and add `/.agents/` to `.gitignore`.

### For Developers

1. Run `python3 scripts/install-skills.py all` in the LEAP repository root to refresh all 36 local skill projections (including `.agents/skills/`).

## Known Limitations

- Existing consumer repositories are not migrated automatically until they re-run `setup-leap.sh` or `install-skills.py`.
- Alternative Antigravity fallback folder names (`.agent/`, `_agents/`, `_agent/`) and QMD MCP registration for Antigravity remain intentionally out of scope.

## Future Work

- Consider adding Antigravity MCP registration support in `scripts/qmd/qmd-config` if needed in a future feature.

## Performance Impact

- Neutral (adds one lightweight symlink directory projection per skill under `all` and `gemini,agy`; all operations remain instantaneous stdlib filesystem calls).

## Related Issues

- Closes [#75](https://github.com/blunderstone/leap/issues/75): Add first-class Antigravity CLI (`agy`) skill projection support (`.agents/skills/`)

## Verification Steps

1. Checkout the branch: `git checkout faseidl/agy-skill-projection`
2. Run Python installer unit tests: `python3 scripts/tests/test_install_skills.py -v`
3. Run setup-leap shell behavioral tests: `bash scripts/tests/test_setup_flags.sh`
4. Project workspace skills and confirm `.agents/skills/*/SKILL.md` symlinks resolve cleanly while `git status` ignores `.agents/`: `python3 scripts/install-skills.py all && ls -la .agents/skills/*/SKILL.md && git status`
5. Run the unified workspace check suite: `bash scripts/run-all-checks.sh`
