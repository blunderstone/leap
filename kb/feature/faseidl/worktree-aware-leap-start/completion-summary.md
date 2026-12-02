# Worktree-Aware leap-start Completion Summary

**Branch:** `faseidl/worktree-aware-leap-start`<br>
**Base Branch:** `main`<br>
**Date:** 2026-12-02<br>
**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Tracking Issue:** Closes [#84](https://github.com/blunderstone/leap/issues/84)

---

## Overview

Updated the canonical `leap-start` skill (`.skills/leap-start/SKILL.md`) and companion skills guide (`kb/guide-skills.md`) to make `leap-start` linked Git worktree aware while keeping standard (primary) checkout behavior unchanged. Closes #84.

Previously, `leap-start` assumed every session ran in a primary Git checkout and unconditionally required checking out local `<base>` (`main`, `dev`, or `develop`) before creating `<username>/<feature-name>`. Inside a linked Git worktree, that caused `git checkout <base>` to fail whenever `<base>` was already checked out in the primary working tree, and prevented adopting freshly initialized `<username>/<feature-name>` worktree branches. With this enhancement, `leap-start` deterministically detects linked Git worktrees, safely adopts fresh pre-created feature branches or branches directly off `origin/<base>` without checking out local `<base>`, reports branch creation vs. adoption clearly in Output 1, and bumps the skill version to `1.2.0`.

## What Changed

### High-Level Summary

- Added deterministic linked Git worktree detection to Step 1 of `.skills/leap-start/SKILL.md` using `git rev-parse --git-dir` vs. `git rev-parse --git-common-dir`.
- Redesigned Step 2 of `.skills/leap-start/SKILL.md` into three explicit cases covering linked-worktree fresh branch adoption (Case A), linked-worktree detached `HEAD` or different branch creation off `origin/<base>` (Case B), and unchanged standard primary checkout behavior (Case C).
- Updated Output 1 in `.skills/leap-start/SKILL.md` to clearly distinguish `Branch Created` from `Branch Adopted`.
- Bumped `.skills/leap-start/SKILL.md` frontmatter `version` from `1.1.0` to `1.2.0` and clarified `feature_name` / `username` descriptions when derived from an existing fresh worktree branch.
- Updated `kb/guide-skills.md` to document linked Git worktree support for `leap-start`.

### Detailed Changes

#### `.skills/leap-start/SKILL.md`

- **YAML Frontmatter:** Bumped `version: 1.1.0` to `version: 1.2.0` and noted in `feature_name` and `username` descriptions that values may be derived from an existing fresh `<username>/<feature-name>` worktree branch if omitted, preserving `check-md`-compliant frontmatter formatting.
- **Step 1 (Detect Workspace Mode & Verify Clean State):** Checks `git status --porcelain` is empty and compares `git rev-parse --git-dir` against `git rev-parse --git-common-dir` from the repository root (or normalized paths from subdirectories) to reliably distinguish linked worktrees from both primary checkouts and Git submodules.
- **Step 2 (Prepare or Adopt Feature Branch):** Prohibits `git checkout <base>` inside linked worktrees and specifies:
  - **Case A (Linked Worktree — Fresh `<username>/<feature-name>` Branch):** Runs `git fetch origin`, identifies `origin/<base>`, verifies `0` commits ahead (`git rev-list --count origin/<base>..HEAD` equals `0`) and no existing `kb/feature/<username>/<feature-name>/` directory (halting if not fresh), fast-forwards via `git merge --ff-only origin/<base>` if behind, derives `<username>`/`<feature-name>` if omitted, and adopts the branch.
  - **Case B (Linked Worktree — Detached `HEAD` or Different Branch):** Runs `git fetch origin` and creates the new branch directly off `origin/<base>` (`git checkout -b <username>/<feature-name> origin/<base>`).
  - **Case C (Standard Primary Checkout):** Preserves prior checkout, pull, and `git checkout -b <username>/<feature-name>` workflow unchanged.
- **Output 1:** Retains `Branch Created: <username>/<feature-name>` for newly created branches and specifies replacing that line with `Branch Adopted: <username>/<feature-name> (existing fresh worktree branch)` when adopting a fresh worktree branch (Case A).
- **Preserved Safeguards:** Steps 3–7, Strict Gating & Milestones, TDD Mandate, Checklist Policy, and Output 2 remain untouched.

#### `kb/guide-skills.md`

- Added a **Worktree Support** bullet under `### 1. leap-start (Launch Phase)` documenting that `leap-start` works in both standard checkouts and linked Git worktrees.

### New Files

- `kb/feature/faseidl/worktree-aware-leap-start/goals.md` - Feature goals, requirements, and success criteria (ephemeral workflow artifact)
- `kb/feature/faseidl/worktree-aware-leap-start/plan.md` - Two-phase implementation and verification plan (ephemeral workflow artifact)
- `kb/feature/faseidl/worktree-aware-leap-start/completion-summary.md` - Final feature completion summary (ephemeral workflow artifact)

### Modified Files

- `.skills/leap-start/SKILL.md` - Added linked Git worktree detection, Case A/B/C branch handling, Output 1 adoption clarity, parameter description updates, and version bump to `1.2.0`
- `kb/guide-skills.md` - Documented linked Git worktree support in the `leap-start` inventory entry

### Deleted Files

None.

## Key Implementation Details

### Comparing `--git-dir` vs. `--git-common-dir` Instead of Testing `[ -f .git ]`

Testing whether `.git` is a regular file misclassifies Git submodules as linked worktrees. Comparing `git rev-parse --git-dir` and `git rev-parse --git-common-dir` from the repository root (or normalized paths when invoked from a subdirectory) accurately distinguishes linked worktrees (where paths differ) from both primary checkouts and Git submodules (where paths match) across Git 2.5+ on macOS, Linux, and Windows.

### Explicit Negative Constraint & Freshness Guardrails

AI coding agents often default to running `git checkout main` before evaluating branching logic. Placing worktree detection at Step 1 with an explicit prohibition against `git checkout <base>` inside linked worktrees prevents worktree lock collisions. Requiring both `git rev-list --count origin/<base>..HEAD` equal to `0` and absence of `kb/feature/<username>/<feature-name>/` prevents accidentally adopting an in-progress or previously bootstrapped feature branch.

### Architecture Changes

None. Changes follow the existing Canonical Source of Truth skill architecture (`.skills/leap-start/SKILL.md` symlinked to all projected agent directories).

## Testing

### Test Coverage

This feature consists of Markdown skill instructions and guide documentation (executed under a TDD Exception per `kb/best-practices-tdd.md`); no new application source files were added. Existing Python linter suite coverage remains unchanged:

- **check-md Python Linter Suite (`pytest`):** 84% total statement coverage (1032 statements, 165 missed; 273/273 tests passing)
- **Line / Branch Coverage for New Application Code:** N/A (Markdown-only deliverables; verified via `check-md`, existing automated suites, and empirical Git scenario testing)

### Test Strategy

- **Markdown Linting (`check-md`):** Validated `.skills/leap-start/SKILL.md`, `kb/guide-skills.md`, `kb/`, and the entire repository (106+ files) for zero violations.
- **Projected Symlink Integrity:** Verified all 6 relative symlinks (`.gemini/skills/leap-start/SKILL.md`, `.claude/commands/leap-start.md`, `.cursor/rules/leap-start.mdc`, `.windsurf/rules/leap-start.md`, `.aider/prompts/leap-start.md`, `.agents/skills/leap-start/SKILL.md`) resolve cleanly to `.skills/leap-start/SKILL.md` (`version: 1.2.0`).
- **Empirical Git Worktree Verification (`/tmp` disposable repo):** Executed the exact documented Git commands across four scenarios (and sub-cases), cleaning up temporary repos immediately afterward:
  1. **Scenario 1a & 1b (Linked worktree on fresh `<username>/<feature-name>` branch, up-to-date and behind `origin/main`):** Verified detection from repo root and `subdir/`, `git fetch origin`, `ahead=0`, clean `git merge --ff-only origin/main` fast-forward when behind, and primary checkout left untouched on `main`.
  2. **Scenario 2a & 2b (Linked worktree on detached `HEAD` and on a different branch):** Verified `git fetch origin` + `git checkout -b <username>/<feature-name> origin/main` succeeded cleanly while `main` remained checked out in the primary repo.
  3. **Scenario 3a & 3b (Linked worktree on non-fresh branch):** Verified both `ahead=1 > 0` commits and a pre-existing `kb/feature/<username>/<feature-name>/` directory (even with `ahead=0` and clean working tree) were accurately caught as non-fresh.
  4. **Scenario 4 (Standard primary checkout):** Verified detection returned primary checkout from repo root and `subdir/`, and standard `git checkout main && git pull` + `git checkout -b <username>/<feature-name>` remained unchanged.
- **Unified Workspace Suite (`scripts/run-all-checks.sh`):** Executed all 6 workspace check suites end-to-end.

### Test Results

- `check-md` (Markdown Linter): 106 files checked, 0 violations
- `pytest` (Python Linter tests): 273 passed, 0 failed
- `scripts/tests/test_install_skills.py`: 8 passed, 0 failed
- `scripts/tests/test_setup_flags.sh`: Passed, 0 failed
- `scripts/qmd/tests/qmd-config.test.sh`: 55 passed, 0 failed
- `scripts/tests/test_assert_lib.sh`: 29 passed, 0 failed
- Empirical Git worktree scenarios: 4/4 scenarios (7 sub-cases) passed, 0 failed

## Documentation

### Structured API Documentation

- N/A (no public code APIs added or modified).

### Implementation Documentation

- `.skills/leap-start/SKILL.md` - Canonical skill specification updated to `version: 1.2.0` with linked-worktree detection, branching/adoption workflows, and Output 1 format.

### Source Comments

- N/A (Markdown deliverables only).

### Usage Documentation

- `kb/guide-skills.md` - Updated `### 1. leap-start (Launch Phase)` with linked Git worktree support summary.

## Permanent Documentation Assessment

**REQUIRED:** Assessed feature documentation in `kb/feature/faseidl/worktree-aware-leap-start/` for insights requiring permanent preservation.

### Documentation Preserved

- Updated `.skills/leap-start/SKILL.md` (canonical skill specification) with linked Git worktree detection (`--git-dir` vs. `--git-common-dir`), fresh branch adoption, and safe branching off `origin/<base>`.
- Updated `kb/guide-skills.md` (permanent LEAP skills guide) to note `leap-start` linked Git worktree support.
- No additional ADRs, lessons, or tech-debt documents are required—changes are self-contained and backward-compatible.

## Breaking Changes

None. Standard (primary) checkout behavior and skill parameter schemas remain 100% backward-compatible.

## Migration Guide

No action required. Because all projected agent skill targets symlink to `.skills/leap-start/SKILL.md`, updating or pulling this branch immediately activates `leap-start` v1.2.0 across Gemini CLI, Claude Code, Cursor, Windsurf, and Aider.

## Known Limitations

- Linked-worktree instructions assume the remote tracking the base development branch is named `origin` (`origin/main`, `origin/dev`, or `origin/develop`), consistent with standard LEAP repository conventions.
- Automated `git worktree add` / `git worktree remove` lifecycle helpers remain intentionally out of scope (tracked downstream in [blunderstone/count-the-time#457](https://github.com/blunderstone/count-the-time/issues/457)).

## Future Work

- Downstream worktree lifecycle helper scripts and multi-agent worktree orchestration ([blunderstone/count-the-time#457](https://github.com/blunderstone/count-the-time/issues/457)).

## Performance Impact

- Neutral (no runtime overhead; replaces a failing `git checkout <base>` inside linked worktrees with standard `git rev-parse` and `git fetch origin`).

## Related Issues

- Closes [#84](https://github.com/blunderstone/leap/issues/84): Make `leap-start` skill aware of linked Git worktrees
- Related to [blunderstone/count-the-time#457](https://github.com/blunderstone/count-the-time/issues/457): Downstream multi-agent Git worktree workflow

## Verification Steps

1. Checkout the branch: `git checkout faseidl/worktree-aware-leap-start`
2. Inspect the canonical skill diff: `git diff main...HEAD -- .skills/leap-start/SKILL.md kb/guide-skills.md`
3. Verify projected skill symlinks resolve to `.skills/leap-start/SKILL.md` (`version: 1.2.0`)
4. Run the full repository check suite: `bash scripts/run-all-checks.sh`
5. Optionally create a linked worktree (`git worktree add -b <user>/<test-feature> ../wt-test origin/main`) and verify `leap-start` detects the linked worktree and adopts the fresh branch without running `git checkout main`
