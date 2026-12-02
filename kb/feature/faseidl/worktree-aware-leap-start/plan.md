# Worktree-Aware leap-start Implementation Plan

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-02<br>
**Tracking Issue:** [#84](https://github.com/blunderstone/leap/issues/84)

---

## Overview

This plan updates `.skills/leap-start/SKILL.md` to make `leap-start` linked Git worktree aware while preserving standard (primary) checkout behavior unchanged, then reviews companion skill documentation and empirically verifies all documented Git command sequences across linked worktree and primary checkout scenarios.

**Development Approach:** Because the deliverables are Markdown agent instructions (`.skills/leap-start/SKILL.md`) and guide documentation (`kb/guide-skills.md`) rather than executable application source code, implementation phases operate under **TDD Exceptions** (per `kb/best-practices-tdd.md`), reinforced by `check-md` linting, existing automated test suites (`scripts/run-all-checks.sh`), and empirical verification of every documented Git command sequence in a temporary worktree test repository.

### Overall Assessment

- **Complexity:** LOW - Changes are localized to `.skills/leap-start/SKILL.md` (symlinked across all agent targets) and an optional brief note in `kb/guide-skills.md`.

---

## Phase 1: Update `.skills/leap-start/SKILL.md` for Linked Worktree Awareness

### Goals

- Add deterministic linked Git worktree detection and safe branching/adoption workflow to Steps 1–2 of `.skills/leap-start/SKILL.md`.
- Preserve identical workflow behavior for standard (non-worktree) checkouts.
- Update Output 1 to clearly distinguish newly created branches from adopted fresh worktree branches.
- Bump the skill `version` in YAML frontmatter from `1.1.0` to `1.2.0` and verify all projected agent symlinks remain valid.

### Approach

- **YAML Frontmatter Update:**
  - Bump `version` from `1.1.0` to `1.2.0`.
  - Keep `check-md`-compliant blank lines around frontmatter list items and before the closing `---`.
  - Clarify in `feature_name` and `username` parameter descriptions that they may be derived from an existing fresh `<username>/<feature-name>` worktree branch if not explicitly supplied.
- **Steps 1–2 Workflow Redesign (`.skills/leap-start/SKILL.md`):**
  - **Step 1 — Detect Workspace Mode & Verify Clean State:**
    - Verify the working directory is clean (`git status --porcelain` is empty).
    - Determine whether the current checkout is a linked Git worktree by comparing the resolved paths of `git rev-parse --git-dir` and `git rev-parse --git-common-dir` (from repo root, or normalized paths). Note that comparing `--git-dir` vs. `--git-common-dir` reliably distinguishes linked worktrees from both primary checkouts and Git submodules (where `.git` is also a regular file, but `--git-dir` equals `--git-common-dir`).
  - **Step 2 — Prepare or Adopt Feature Branch:**
    - **Case A: Linked Worktree — Already on a Fresh Feature Branch (`<username>/<feature-name>`):**
      - Run `git fetch origin` (never `git checkout <base>`).
      - Identify the remote base ref (`origin/<base>`, e.g., `origin/main`, `origin/dev`, or `origin/develop`).
      - Verify the current branch is freshly initialized: `0` commits ahead of `origin/<base>` (`git rev-list --count origin/<base>..HEAD` equals `0`) and no existing `kb/feature/<username>/<feature-name>/` directory.
      - If behind `origin/<base>`, fast-forward via `git merge --ff-only origin/<base>`.
      - If the branch is not fresh (commits ahead of `origin/<base>` or `kb/feature/<username>/<feature-name>/` already exists), halt and alert the user instead of overwriting or duplicating work.
      - Adopt the current branch (deriving `<username>` and `<feature-name>` from it if not explicitly provided) and proceed directly to Step 3.
    - **Case B: Linked Worktree — Detached `HEAD` or Different Branch:**
      - Run `git fetch origin` (never `git checkout <base>`).
      - Create and switch to the new feature branch directly off the remote base ref: `git checkout -b <username>/<feature-name> origin/<base>`.
    - **Case C: Standard (Primary) Checkout:**
      - Preserve existing behavior 100% unchanged: check out the latest base development branch (`main`, `dev`, or `develop`), pull updates, and create `<username>/<feature-name>` via `git checkout -b <username>/<feature-name>`.
- **Output 1 Schema Update:**
  - Show `Branch Created: <username>/<feature-name>` when a new branch was created, or `Branch Adopted: <username>/<feature-name> (existing fresh worktree branch)` when an existing fresh worktree branch was reused.
- **Constraints & Gating Preservation:**
  - Leave Steps 3–7, Strict Gating & Milestones, TDD Mandate, Checklist Policy, and Output 2 intact.
- **Symlink Projection Check:**
  - Confirm `.gemini/skills/leap-start/SKILL.md`, `.claude/commands/leap-start.md`, `.cursor/rules/leap-start.mdc`, `.windsurf/rules/leap-start.md`, and `.aider/prompts/leap-start.md` remain valid relative symlinks to `.skills/leap-start/SKILL.md` (re-running `python3 scripts/install-skills.py all` only if any link is missing or broken).

### Testing

- Run `check-md .skills/leap-start/SKILL.md` to confirm zero formatting or frontmatter violations.
- Run `python3 -m unittest discover -s scripts/tests` to verify `test_install_skills.py` passes cleanly.
- Verify all projected symlink targets resolve to `.skills/leap-start/SKILL.md`.

### Success Criteria

- [x] `.skills/leap-start/SKILL.md` frontmatter updated to `version: 1.2.0` with `check-md`-compliant formatting.
- [x] Steps 1–2 clearly and unambiguously specify linked-worktree detection, fresh branch adoption, detached-HEAD/other-branch creation off `origin/<base>`, and unchanged standard checkout behavior.
- [x] Output 1 clearly distinguishes between a newly created branch and an adopted fresh worktree branch.
- [x] All projected agent skill symlinks remain valid and resolve to `.skills/leap-start/SKILL.md`.
- [x] `check-md .skills/leap-start/SKILL.md` reports 0 violations and `scripts/tests/test_install_skills.py` passes.

### Explicitly Deferred

- Companion guide review (`kb/guide-skills.md`) and empirical Git worktree command verification (addressed in Phase 2).

**Rationale:** `.skills/leap-start/SKILL.md` is the canonical source of truth for all agent integrations; locking down its exact detection, branching, and output specification first provides the exact command sequences to verify in Phase 2.

---

## Phase 2: Documentation Review, Empirical Worktree Verification & Full Check Suite

### Goals

- Ensure `kb/guide-skills.md` accurately reflects linked-worktree awareness for `leap-start`.
- Empirically verify every Git command sequence documented in `.skills/leap-start/SKILL.md` in an isolated temporary Git repository with a linked worktree.
- Run the full repository check suite (`scripts/run-all-checks.sh`) to verify zero regressions workspace-wide.

### Approach

- **Documentation Review:**
  - Review the `leap-start` section in `kb/guide-skills.md` and add a concise note that `leap-start` supports both standard checkouts and linked Git worktrees.
- **Empirical Git Worktree Verification (Temporary Repo in `/tmp`):**
  - Create a disposable bare remote repository, a primary clone with `main` checked out, and linked worktrees under `/tmp`, then execute the exact command sequences from `.skills/leap-start/SKILL.md` across four scenarios:
    1. **Linked worktree on fresh `<username>/<feature-name>` branch (up-to-date and behind `origin/main`):** Confirm detection identifies a linked worktree, `git fetch origin` + `git rev-list --count origin/main..HEAD` confirms `0` commits ahead, `git merge --ff-only origin/main` fast-forwards cleanly when behind, and `main` remains untouched in the primary checkout.
    2. **Linked worktree on detached `HEAD` and on another branch:** Confirm `git fetch origin` + `git checkout -b <username>/<feature-name> origin/main` creates and switches to the new branch cleanly while `main` is checked out in the primary repo.
    3. **Linked worktree on a non-fresh branch:** Confirm a branch with commits ahead of `origin/main` (or an existing `kb/feature/<username>/<feature-name>/` directory) is accurately detected as non-fresh.
    4. **Standard primary checkout:** Confirm detection identifies a non-worktree checkout and standard `git checkout main && git pull` + `git checkout -b <username>/<feature-name>` behaves identically to prior behavior.
  - Delete the temporary `/tmp` test repositories immediately after verification.
- **Full Workspace Validation:**
  - Execute `scripts/run-all-checks.sh` to validate `check-md`, `pytest`, `unittest`, and shell test suites across the entire repository.

### Dependencies

- Depends on Phase 1 completion and user review/approval.

### Testing

- Run `check-md kb/guide-skills.md` and `check-md kb/`.
- Run all 4 empirical Git worktree / primary-checkout command verification scenarios and inspect exit codes and branch states.
- Run `scripts/run-all-checks.sh` and confirm 0 failures.

### Success Criteria

- [ ] `kb/guide-skills.md` reviewed and updated cleanly, passing `check-md` with 0 violations.
- [ ] All 4 empirical Git worktree and primary-checkout verification scenarios succeed with expected outcomes using the exact documented commands.
- [ ] `scripts/run-all-checks.sh` passes completely with 0 errors or violations.

### Explicitly Deferred

- Future items listed in `goals.md` Out of Scope (downstream worktree lifecycle CLI automation in [blunderstone/count-the-time#457](https://github.com/blunderstone/count-the-time/issues/457), changes to other LEAP skills).

### Rationale

Empirically executing the exact Git commands against real primary and linked worktree repositories catches subtle Git behavior edge cases (such as relative vs. absolute `--git-dir` paths or fast-forward behavior) before merging, and running `scripts/run-all-checks.sh` guarantees repo-wide compliance.

---

## Risk Mitigation

### Risk 1: Subdirectory Invocation or Submodule Misclassification in Worktree Detection

Comparing raw `git rev-parse --git-dir` and `git rev-parse --git-common-dir` from a subdirectory can yield different path representations on older Git versions, and checking only `[ -f .git ]` would misclassify a Git submodule as a linked worktree.

#### Mitigation

Document worktree detection in `.skills/leap-start/SKILL.md` so it compares the resolved `--git-dir` and `--git-common-dir` values (evaluated from the repository root or normalized), ensuring accurate classification across primary checkouts, subdirectories, linked worktrees, and Git submodules.

### Risk 2: Agents Falling Back to `git checkout <base>` Inside Linked Worktrees

AI agents accustomed to standard Git workflows may reflexively run `git checkout main` before reading or applying the worktree branch logic.

#### Mitigation

Place linked-worktree detection at the very start of Step 1 and include an explicit negative constraint ("never run `git checkout <base>` inside a linked worktree") so agents branch directly off `origin/<base>` or adopt the existing fresh worktree branch.

---

## Decision Points

### After Phase 1

- Proceed to Phase 2 if `.skills/leap-start/SKILL.md` is clear, unambiguous, passes `check-md` with 0 violations, and preserves all symlink projections.
- Reassess wording or edge-case handling if review reveals additional worktree states (e.g., custom remote names or base-branch resolution).

### After Phase 2

- Transition to `leap-finish` once documentation is aligned, all 4 empirical Git verification scenarios pass cleanly, and `scripts/run-all-checks.sh` reports 0 failures.

## Notes

- Tracking issue: [#84](https://github.com/blunderstone/leap/issues/84)
- Downstream consumer context: [blunderstone/count-the-time#457](https://github.com/blunderstone/count-the-time/issues/457)
- Commit prefixes for ephemeral files in `kb/feature/` must use `chore(workflow):` or `docs(workflow):` (never `feat` or `fix`), while permanent deliverable commits for `.skills/leap-start/SKILL.md` will use `feat(skills):` during `leap-dev`.
