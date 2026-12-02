# Leap-Dev Deliberate REFACTOR Review and Gating Implementation Plan

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-02<br>
**Tracking Issue:** [#76](https://github.com/blunderstone/leap/issues/76)

---

## Overview

This plan enhances the canonical `leap-dev` skill (`.skills/leap-dev/SKILL.md`) to enforce a deliberate, language-neutral post-GREEN refactoring review with a human-gated `refactor(<module>): ...` commit milestone and an explicit no-refactor decision gate, then aligns companion documentation (`kb/guide-skills.md`) and validates all skill projections and repository checks.

**Development Approach:** Because the deliverables are Markdown agent skill instructions (`.skills/leap-dev/SKILL.md`) and guide documentation (`kb/guide-skills.md`) rather than executable application source code, implementation phases operate under **TDD Exceptions** (per `kb/best-practices-tdd.md`), verified through `check-md` linting, structured prompt walkthroughs, symlink projection checks, and the full repository check suite (`scripts/run-all-checks.sh`).

### Overall Assessment

- **Complexity:** LOW - Changes are localized to `.skills/leap-dev/SKILL.md` (projected via symlinks to all 6 supported agent targets) and a concise summary alignment in `kb/guide-skills.md`.

---

## Phase 1: Enhance `.skills/leap-dev/SKILL.md` with Deliberate REFACTOR Review and Gating

### Goals

- Redesign Step 5 of `.skills/leap-dev/SKILL.md` to require a mandatory post-GREEN review against a compact, language-neutral 6-dimension refactoring checklist with a behavior-preserving, phase-scoped guardrail.
- Specify both explicit exit paths from the REFACTOR gate: a reviewed, atomic `refactor(<module>): ...` commit when improvements are found, or a brief checklist-backed rationale when no refactoring is needed.
- Align YAML frontmatter (`version: 1.1.0`), Context & Purpose, Constraints & Rules, and Output Schema / Format so the entire skill is internally consistent with the full RED-GREEN-REFACTOR loop.
- Verify all 6 projected agent skill targets resolve cleanly to `.skills/leap-dev/SKILL.md`.

### Approach

- **YAML Frontmatter Update:**
  - Bump `version` from `1.0.0` to `1.1.0`.
  - Preserve `check-md`-compliant blank lines around frontmatter list items and before the closing `---`.
- **Context & Purpose Alignment:**
  - Update the summary sentence so it guarantees separate, atomic, human-gated milestones across **RED, GREEN, and REFACTOR** (not only RED and GREEN).
- **Step 5 Redesign (`TDD REFACTOR Phase — Deliberate Quality Review & Gating`):**
  - **Mandatory Post-GREEN Audit:** Immediately after GREEN is approved and committed (with passing tests and high coverage as a safety net), require the agent to pause and inspect all code introduced or modified in the current phase against a compact, language-neutral checklist:
    1. **Cohesion & Decomposition (SRP):** Split long or multi-purpose functions/modules into focused internal helpers; flatten deep conditional nesting (e.g., via guard clauses or early returns).
    2. **Clarity, Naming & Magic Values:** Improve unclear identifiers, extract unexplained literal constants ("magic" numbers/strings) into named constants, and add concise *why*-focused inline comments for non-obvious invariants or edge cases.
    3. **Duplication Elimination:** Consolidate repeated logic, transformations, or boilerplate introduced while making tests pass, without introducing premature abstractions.
    4. **Resource & Performance Hygiene:** Remove avoidable overhead in loops or hot paths (e.g., unnecessary allocations/heap churn, repeated recomputation or lookups, redundant copies, or unclosed resources).
    5. **Error Handling & Boundaries:** Ensure input validation, edge-case handling, and failure paths are explicit, consistent with project conventions, and free of leaky abstractions.
    6. **Dead Code & Test Hygiene:** Remove unused variables, imports, or temporary scaffolding, and clean up noisy test duplication while preserving explicit, behavior-focused assertions.
  - **Scope & Behavior Guardrail:** Require refactorings to stay strictly behavior-preserving and scoped to code touched in the current phase (no speculative rewrites of unrelated modules).
  - **Path A — Refactorings Identified (Standardized REFACTOR Milestone):**
    - Execute the identified refactorings while preserving externally tested behavior.
    - Re-run tests, coverage checks, and linters/static checks to verify all tests remain green, coverage thresholds are preserved, and zero failures exist (per the Zero-Failure Rule).
    - Present the refactored diff and verification results to the user, **stop and wait for explicit review and approval**, and commit separately:
      - Commit message: `refactor(<module>): <summary-of-improvement> (TDD REFACTOR)`
  - **Path B — No Refactoring Needed (Explicit Decision Gate):**
    - Prohibit silently skipping Step 5.
    - Require the agent to confirm the code was reviewed against the checklist dimensions and briefly document why the minimal GREEN implementation is already clean, modular, and optimal before proceeding to phase completion.
- **Constraints & Rules Alignment:**
  - Update **Atomic Commits** to prohibit combining RED, GREEN, and REFACTOR changes into a single commit; each stage with changes must be reviewed and committed separately.
  - Clarify in **TDD Exceptions** that documentation/config-only phases exempt from test-first TDD follow manual verification rather than the code-level RED-GREEN-REFACTOR loop, while code phases must always execute the post-GREEN REFACTOR review gate.
  - Preserve all existing safeguards intact (Strict Sequential Phase Gating, Zero-Failure Rule, TDD Mandatory, Verification Requirement for Checkboxes, No Feature Finalization, Phase Documents Authorization, and Transition Gate to `leap-finish`).
- **Output Schema / Format Update:**
  - Keep the existing phase-start banner and add a concise `[leap-dev] REFACTOR Review Gate (Phase <phase_name>)` output template showing the checklist review outcome (`Refactoring Proposed` vs. `No Refactoring Needed`) and rationale/verification summary.
- **Symlink Projection Check:**
  - Verify `.gemini/skills/leap-dev/SKILL.md`, `.agents/skills/leap-dev/SKILL.md`, `.claude/commands/leap-dev.md`, `.cursor/rules/leap-dev.mdc`, `.windsurf/rules/leap-dev.md`, and `.aider/prompts/leap-dev.md` remain valid relative symlinks resolving to `.skills/leap-dev/SKILL.md` (re-running `python3 scripts/install-skills.py all` only if any link is missing or broken).

### Testing

- Run `check-md .skills/leap-dev/SKILL.md` and confirm 0 violations.
- Run `python3 -m unittest discover -s scripts/tests` to verify `test_install_skills.py` passes cleanly.
- Inspect all 6 projected agent targets to confirm symlink integrity and `version: 1.1.0`.
- Perform a structured manual walkthrough tracing an agent's execution through:
  1. A code phase where post-GREEN refactoring is needed (Path A).
  2. A code phase where the GREEN implementation is already clean (Path B).
  3. A documentation/config phase under TDD Exceptions.

### Success Criteria

- [ ] `.skills/leap-dev/SKILL.md` frontmatter is bumped to `version: 1.1.0` with `check-md`-compliant formatting.
- [ ] Step 5 specifies the mandatory post-GREEN review, the 6-dimension language-neutral checklist, the behavior-preserving/phase-scoped guardrail, the human-gated `refactor(<module>): ...` commit path, and the explicit no-refactor rationale gate.
- [ ] Context & Purpose, Constraints & Rules (including Atomic Commits and TDD Exceptions), and Output Schema / Format are internally consistent and preserve all existing safeguards.
- [ ] All 6 projected agent targets resolve cleanly to `.skills/leap-dev/SKILL.md`.
- [ ] `check-md .skills/leap-dev/SKILL.md` reports 0 violations and `scripts/tests/test_install_skills.py` passes.

### Explicitly Deferred

- Companion documentation alignment (`kb/guide-skills.md`) and full workspace check suite verification (addressed in Phase 2).

**Rationale:** `.skills/leap-dev/SKILL.md` is the canonical source of truth projected to all AI coding agents. Finalizing and reviewing its exact workflow, checklist, gating rules, and output schema first ensures companion documentation accurately mirrors the finalized skill.

---

## Phase 2: Align Companion Documentation and Run Full Verification Suite

### Goals

- Update `kb/guide-skills.md` so the `leap-dev` inventory description accurately reflects the deliberate RED-GREEN-REFACTOR review and gating workflow.
- Cross-check related LEAP documentation (`kb/best-practices-tdd.md`, `kb/guide-methodology.md`) to confirm alignment and zero contradictions.
- Execute the full repository validation suite (`scripts/run-all-checks.sh`) to verify zero regressions workspace-wide.

### Approach

- **Update `kb/guide-skills.md`:**
  - In `### 2. leap-dev (Build Phase)`, update "The RED/GREEN Gating Loop" heading to "The RED-GREEN-REFACTOR Gating Loop".
  - Update item 3 (`REFACTOR state`) to reflect the mandatory post-GREEN quality review (language-neutral checklist), the human-gated `refactor(<module>): ...` commit when improvements are found, and the explicit no-refactor decision rationale when the GREEN implementation is already clean.
- **Cross-Document Consistency Check:**
  - Review references to `leap-dev` and the TDD Refactor step in `kb/best-practices-tdd.md` and `kb/guide-methodology.md` to ensure no conflicting guidance exists (keeping those guides untouched unless a direct contradiction is discovered).
- **Full Workspace Validation:**
  - Run `check-md kb/guide-skills.md` and `check-md kb/`.
  - Run `scripts/run-all-checks.sh` to validate `check-md`, `pytest`, `unittest`, and shell test suites across the entire repository.

### Dependencies

- Depends on Phase 1 completion, human review, and commit.

### Testing

- Run `check-md kb/guide-skills.md` and `check-md kb/` (0 violations).
- Run `scripts/run-all-checks.sh` and confirm 0 failures across all linters and test suites.

### Success Criteria

- [ ] `kb/guide-skills.md` accurately documents the RED-GREEN-REFACTOR review and gating workflow in `leap-dev` and passes `check-md` with 0 violations.
- [ ] Related LEAP guides are verified free of contradictions with the updated `leap-dev` skill.
- [ ] `scripts/run-all-checks.sh` passes completely with 0 failures or violations.

### Explicitly Deferred

- Future items listed in `goals.md` Out of Scope (modifications to other LEAP skills, automated refactoring/complexity analysis tooling, structural rewrites of `kb/best-practices-tdd.md` or `kb/guide-methodology.md`).

### Rationale

Keeping `kb/guide-skills.md` synchronized with `.skills/leap-dev/SKILL.md` prevents documentation drift for human developers onboarding to LEAP, and running `scripts/run-all-checks.sh` guarantees full repository health before transitioning to `leap-finish`.

---

## Risk Mitigation

### Risk 1: Agents Rubber-Stamping the No-Refactor Decision Gate

Even with a mandatory Step 5, agents may reflexively state "no refactoring needed" without genuinely auditing the GREEN implementation.

#### Mitigation

Pair the no-refactor gate directly with the 6-dimension language-neutral checklist and a concise REFACTOR Review Gate output format so the agent must explicitly confirm checklist evaluation and state a concrete rationale before proceeding to phase completion.

### Risk 2: Refactoring Scope Creep or Unintended Behavior Changes

A stronger REFACTOR mandate could tempt agents to rewrite unrelated modules or alter behavior beyond the phase's tested scope.

#### Mitigation

Include an explicit behavior-preserving, phase-scoped guardrail inside Step 5, enforce the Zero-Failure Rule (requiring tests, coverage, and linters to remain green), and require human review before committing `refactor(<module>): ...`.

---

## Decision Points

### After Phase 1

- Proceed to Phase 2 if `.skills/leap-dev/SKILL.md` is concise, unambiguous, language-neutral, passes `check-md` with 0 violations, and preserves all 6 symlink projections.
- Reassess phrasing or checklist granularity if review reveals excessive token overhead or ambiguity between GREEN approval and REFACTOR review timing.

### After Phase 2

- Transition to `leap-finish` once `kb/guide-skills.md` is aligned, cross-document consistency is verified, and `scripts/run-all-checks.sh` reports 0 failures.

## Notes

- Tracking issue: [#76](https://github.com/blunderstone/leap/issues/76)
- Commit prefix conventions (per `GEMINI.md`):
  - Ephemeral files under `kb/feature/` must use `chore(workflow):` or `docs(workflow):` (never `feat` or `fix`).
  - Permanent framework deliverables committed during `leap-dev` should use `feat(skills):` for `.skills/leap-dev/SKILL.md` and `feat(kb):` (or `docs(kb):`) for `kb/guide-skills.md`.
