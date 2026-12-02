# Worktree-Aware leap-start Goals

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-02<br>
**Tracking Issue:** [#84](https://github.com/blunderstone/leap/issues/84)

---

## Quick Summary

Update the `leap-start` skill (`.skills/leap-start/SKILL.md`) to detect linked Git worktrees and safely adopt pre-created feature branches or branch directly off `origin/<base>` without running `git checkout <base>`, while keeping standard checkout behavior unchanged.

## Executive Summary

In `.skills/leap-start/SKILL.md`, Steps 1–2 currently require checking out the local base development branch (`main`, `dev`, or `develop`), pulling updates, and then creating `<username>/<feature-name>`. When developers or AI agents work concurrently on independent LEAP features using `git worktree` (e.g., via `git worktree add -b <user>/<feature> ../wt origin/main`, worktree helper scripts, or multi-agent worktree sessions such as downstream [blunderstone/count-the-time#457](https://github.com/blunderstone/count-the-time/issues/457)), two failures occur:

1. `git checkout <base>` fails whenever `<base>` is already checked out in the primary working tree (`fatal: 'main' is already used by worktree at ...`).
2. Pre-created worktree branches (`<username>/<feature-name>`) branched off `origin/<base>` are not recognized, causing `leap-start` to attempt switching away from them or creating a second branch.

All other LEAP skills (`leap-dev`, `leap-handoff`, `leap-resume`, `leap-finish`, `leap-pr`) already operate cleanly inside linked worktrees—`leap-start` is the only skill with an assumption that conflicts with `git worktree`. This enhancement updates `.skills/leap-start/SKILL.md` so it detects linked worktrees, adopts fresh pre-created feature branches or branches directly off `origin/<base>` without checking out local `<base>`, reports branch creation vs. adoption clearly in Output 1, and bumps the skill version appropriately, while preserving primary-checkout behavior unchanged.

## Objectives

1. Enable `leap-start` to reliably detect whether it is running inside a linked Git worktree versus a standard (primary) checkout.
2. Support adopting a freshly initialized `<username>/<feature-name>` branch inside a linked worktree without running `git checkout <base>` (fast-forwarding if behind `origin/<base>` and deriving `<username>`/`<feature-name>` from the branch name when not explicitly provided).
3. Support creating a new `<username>/<feature-name>` branch directly off `origin/<base>` when a linked worktree is on a detached `HEAD` or a different branch.
4. Preserve identical existing workflow behavior for standard (non-worktree) checkouts.
5. Clarify Output 1 to distinguish between newly created branches and adopted worktree branches, and bump the skill version in YAML frontmatter.

## Requirements

### Functional Requirements

- **REQ-1 (Linked Worktree Detection):** Update `.skills/leap-start/SKILL.md` Steps 1–2 to detect whether the current workspace is a linked Git worktree (e.g., `git rev-parse --git-dir` differs from `git rev-parse --git-common-dir`, or `.git` is a regular file rather than a directory).
- **REQ-2 (Linked Worktree — Fresh Feature Branch Adoption):** When running inside a linked worktree already positioned on a `<username>/<feature-name>` branch:
  - Verify the working directory is clean.
  - Run `git fetch origin` (never `git checkout <base>`).
  - Confirm the branch is freshly initialized: 0 commits ahead of `origin/<base>` and no existing `kb/feature/<username>/<feature-name>/` directory.
  - If behind `origin/<base>`, fast-forward via `git merge --ff-only origin/<base>`.
  - If the branch is not fresh (already has commits ahead of `origin/<base>` or an existing `kb/feature/<username>/<feature-name>/` directory), halt and alert the user rather than silently overwriting or duplicating work.
  - Reuse (adopt) the current branch—deriving `<username>` and `<feature-name>` from it if not explicitly provided—and proceed directly to Step 3 (`kb/feature/<username>/<feature-name>/` initialization and `goals.md` drafting).
- **REQ-3 (Linked Worktree — Detached HEAD or Different Branch):** When running inside a linked worktree on a detached `HEAD` or a different branch:
  - Verify the working directory is clean.
  - Run `git fetch origin` (never `git checkout <base>`).
  - Create and switch to the new feature branch directly off the remote base ref (`git checkout -b <username>/<feature-name> origin/<base>`) without checking out local `<base>`.
- **REQ-4 (Standard Checkout Preservation):** When running in a standard (primary, non-worktree) checkout, preserve existing behavior unchanged: verify a clean working directory, check out the latest base development branch (`main`, `dev`, or `develop`), pull updates, and create `<username>/<feature-name>` via `git checkout -b <username>/<feature-name>`.
- **REQ-5 (Output 1 Clarity):** Update Output 1 in `.skills/leap-start/SKILL.md` to clearly indicate whether the feature branch was newly created (e.g., `Branch Created: <username>/<feature-name>`) or adopted from an existing fresh worktree branch (e.g., `Branch Adopted: <username>/<feature-name>`).
- **REQ-6 (Frontmatter Version Bump & Parameters):** Bump the `version` field in `.skills/leap-start/SKILL.md` YAML frontmatter from `1.1.0` to `1.2.0` (backward-compatible enhancement), and ensure parameter descriptions remain accurate when `<username>` and `<feature-name>` are derived from an existing worktree branch.
- **REQ-7 (Skill Projection Integrity):** Verify all projected agent skill targets (`.gemini/skills/`, `.claude/commands/`, `.cursor/rules/`, `.windsurf/rules/`, `.aider/prompts/`) remain properly linked to `.skills/leap-start/SKILL.md`.

### Non-Functional Requirements

- **Agent Portability & Clarity:** Skill instructions must be concise, deterministic, and unambiguous across all supported AI coding agents (Gemini CLI, Claude Code, Cursor, Windsurf, Aider) so agents never attempt `git checkout <base>` inside a linked worktree.
- **Linter Compliance:** All modified and created Markdown files must pass `check-md` with zero violations, including YAML frontmatter blank-line formatting rules.
- **Zero Workflow Regression:** All existing `leap-start` safeguards—including Goals Milestone and Plan Milestone gating pauses, No Early Coding, TDD Mandate, and Checklist Policy—must remain intact.

### Testing Requirements

- **Markdown Validation:** Run `check-md` on `.skills/leap-start/SKILL.md` and all modified documentation to verify zero violations.
- **Unified Check Suite:** Run `scripts/run-all-checks.sh` (including `check-md`, `pytest`, `scripts/tests/test_install_skills.py`, and shell test suites) and confirm all checks pass.
- **Worktree Git Scenario Verification:** Empirically validate the documented git detection and branching command sequences in a temporary repository with a linked worktree covering:
  1. Linked worktree on a fresh `<username>/<feature-name>` branch (both up-to-date and behind `origin/main` while `main` is checked out in the primary repo).
  2. Linked worktree on a detached `HEAD` or different branch (while `main` is checked out in the primary repo).
  3. Linked worktree on a non-fresh branch (commits ahead of `origin/main` or existing `kb/feature/` directory) to confirm the freshness check catches it.
  4. Standard primary checkout to confirm unchanged behavior.

### Documentation Requirements

- Update `.skills/leap-start/SKILL.md` with clear linked-worktree workflow steps and Output 1 format.
- Review `kb/guide-skills.md` and update the `leap-start` summary if needed to note linked-worktree awareness.

## Success Criteria

- [x] `.skills/leap-start/SKILL.md` documents linked-worktree detection and safe branching off `origin/<base>` without running `git checkout <base>`.
- [x] `.skills/leap-start/SKILL.md` cleanly handles adopting a fresh pre-created `<username>/<feature-name>` worktree branch (including `git fetch origin`, freshness check, fast-forward if behind, and deriving `<username>`/`<feature-name>` if omitted).
- [x] Standard (non-worktree) checkout behavior in `.skills/leap-start/SKILL.md` remains 100% unchanged.
- [x] Output 1 clearly distinguishes whether the branch was newly created or adopted from an existing fresh worktree branch.
- [x] Skill `version` in `.skills/leap-start/SKILL.md` YAML frontmatter is bumped appropriately (`1.2.0`).
- [x] All projected agent skill symlinks remain valid and resolve to `.skills/leap-start/SKILL.md`.
- [x] Documented git command sequences are verified in linked-worktree and primary-checkout test scenarios.
- [x] `scripts/run-all-checks.sh` (including `check-md` and all existing test suites) passes with zero failures.

## Constraints

- **Canonical Source of Truth:** All skill edits must be made in `.skills/leap-start/SKILL.md`; never edit projected agent files directly.
- **Standard Git Only:** Detection and branching instructions must rely strictly on standard Git CLI commands available on macOS, Linux, and Windows Git environments without external dependencies.
- **No Scope Creep into Implementation Gating:** Existing `leap-start` gating boundaries (no early coding, mandatory transition to `leap-dev`) must not be weakened.

## Assumptions

- Repositories using `leap-start` in linked worktrees use `origin` as the remote tracking the base development branch (`origin/main`, `origin/dev`, or `origin/develop`).
- Local Git installations support `git worktree` and `git rev-parse --git-common-dir` (Git 2.5+).
- Other LEAP skills (`leap-dev`, `leap-handoff`, `leap-resume`, `leap-finish`, `leap-pr`) already operate cleanly inside linked worktrees and do not need changes.

## Out of Scope

- Automating `git worktree add` or `git worktree remove` lifecycle commands (tracked downstream in [blunderstone/count-the-time#457](https://github.com/blunderstone/count-the-time/issues/457)).
- Modifying other LEAP skills (`leap-dev`, `leap-handoff`, `leap-resume`, `leap-finish`, `leap-pr`).
- Adding automated CI or shell scripts to execute LLM prompts end-to-end.
