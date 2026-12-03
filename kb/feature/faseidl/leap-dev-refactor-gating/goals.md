# Leap-Dev Deliberate REFACTOR Review and Gating Goals

**Author:** [F. Andy Seidl](https://www.linkedin.com/in/faseidl/)<br>
**Date:** 2026-12-02<br>
**Tracking Issue:** [#76](https://github.com/blunderstone/leap/issues/76)

---

## Quick Summary

Enhance the `leap-dev` skill (`.skills/leap-dev/SKILL.md`) to incorporate a mandatory post-GREEN refactoring review, a standardized REFACTOR commit and human review gate, and an explicit no-refactor decision rationale so AI coding agents consistently execute the full RED-GREEN-REFACTOR TDD loop.

## Executive Summary

In Test-Driven Development (TDD), the canonical cycle consists of three discrete stages: **RED -> GREEN -> REFACTOR**. Today, `.skills/leap-dev/SKILL.md` rigorously enforces the first two stages—writing failing tests with an atomic commit (`TDD RED`) and writing minimal implementation code to pass with an atomic commit (`TDD GREEN`)—while leaving Step 5 (`Refactor Phase`) as a brief, optional-feeling guideline ("Commit refactoring changes separately if they are substantial").

In practice, AI coding agents routinely jump directly from a passing GREEN commit to phase completion or the next phase, bypassing the REFACTOR step altogether. Because GREEN implementations deliberately prioritize passing tests with minimal code, high-value design improvements—such as Single Responsibility Principle (SRP) decomposition, internal helper modularization, naming and readability improvements, refactoring and documenting magic values, eliminating duplication, and reducing memory/heap allocation churn—are frequently missed and accumulate as technical debt. This enhancement upgrades `.skills/leap-dev/SKILL.md` (and aligns `kb/guide-skills.md`) so agents treat REFACTOR as a deliberate, gated review step with either a reviewed atomic `refactor(<module>): ...` commit or a brief documented justification when the minimal GREEN implementation is already clean and optimal.

## Objectives

1. Enforce a mandatory post-GREEN code quality review inside `.skills/leap-dev/SKILL.md` backed by a concise, language-neutral refactoring checklist (cohesion/SRP, clarity/naming/magic values, duplication, resource hygiene, error boundaries, and dead code/test hygiene) plus a scope guardrail.
2. Establish a standardized, human-gated REFACTOR milestone commit (`refactor(<module>): ...`) that preserves passing tests, coverage thresholds, and linter compliance under the Zero-Failure Rule.
3. Require an explicit decision gate when no refactoring is needed so agents briefly document why the minimal GREEN implementation is already clean and optimal rather than silently skipping REFACTOR.
4. Keep `leap-dev` constraints, output guidance, frontmatter versioning, and `kb/guide-skills.md` fully consistent with the full RED-GREEN-REFACTOR loop across all projected agent targets.

## Requirements

### Functional Requirements

- **REQ-1 (Mandatory Post-GREEN Refactoring Review & Language-Neutral Checklist):** Update Step 5 of `.skills/leap-dev/SKILL.md` to explicitly instruct agents that immediately after reaching GREEN (with passing tests and high coverage), they must pause and audit the phase's touched code against a compact, language-neutral review checklist:
  - **Cohesion & Decomposition (SRP):** Split long or multi-purpose functions/modules into focused internal helpers; flatten deep conditional nesting (e.g., via guard clauses or early returns).
  - **Clarity, Naming & Magic Values:** Improve unclear identifiers, extract unexplained literal constants ("magic" numbers/strings) into named constants, and add concise *why*-focused inline comments for non-obvious invariants or edge cases.
  - **Duplication Elimination:** Consolidate repeated logic, transformations, or boilerplate introduced while making tests pass, without introducing premature abstractions.
  - **Resource & Performance Hygiene:** Remove avoidable overhead in loops or hot paths (such as unnecessary allocations/heap churn, repeated recomputation or lookups, redundant copies, or unclosed resources).
  - **Error Handling & Boundaries:** Ensure input validation, edge-case handling, and failure paths are explicit, consistent with project conventions, and free of leaky abstractions.
  - **Dead Code & Test Hygiene:** Remove unused variables, imports, or temporary scaffolding, and clean up noisy test duplication while preserving explicit, behavior-focused assertions.
  - **Scope Guardrail:** Keep refactoring strictly behavior-preserving and scoped to code introduced or modified in the current phase (no speculative rewrites of unrelated modules).
- **REQ-2 (Standardized REFACTOR Milestone & Review Gate):** When refactoring opportunities are identified, require the agent to:
  - Execute the refactorings while keeping behavior strictly unchanged.
  - Re-run tests, coverage checks, and linters to verify all tests remain green, coverage thresholds are preserved, and zero failures exist (per the Zero-Failure Rule).
  - Present the refactored diff and verification results for explicit human review and approval before committing.
  - Commit refactorings separately using a standardized conventional commit message: `refactor(<module>): <description> (TDD REFACTOR)` (or `refactor(<module>): ...`).
- **REQ-3 (Explicit No-Refactor Decision Gate):** When the post-GREEN checklist review identifies no beneficial refactorings, require the agent to explicitly verify against the checklist dimensions and present a brief justification explaining why the minimal GREEN implementation is already clean, modular, and optimal before proceeding to phase completion (preventing silent or rubber-stamp omission of the REFACTOR step).
- **REQ-4 (Consistent Context, Constraints, and Output Schema):** Update `.skills/leap-dev/SKILL.md` across its supporting sections so there are no internal contradictions:
  - Update **Context & Purpose** to reflect atomic commits and gating across RED, GREEN, and REFACTOR (not only RED and GREEN).
  - Update **Constraints & Rules** (including **Atomic Commits**) so REFACTOR changes must never be bundled into GREEN commits, while keeping **TDD Exceptions** clear that code-level RED-GREEN-REFACTOR gating applies to source-code phases and documentation/config-only phases follow manual verification.
  - Update **Output Schema / Format** (or add a concise REFACTOR review/gate output template) so agents report REFACTOR findings and the refactor/no-refactor decision consistently.
- **REQ-5 (Frontmatter Version Bump):** Bump the `version` field in `.skills/leap-dev/SKILL.md` YAML frontmatter from `1.0.0` to `1.1.0` to reflect the backward-compatible workflow enhancement.
- **REQ-6 (Skills Guide Alignment):** Update `kb/guide-skills.md` (specifically the `leap-dev` inventory summary) so the documented workflow reflects the gated RED-GREEN-REFACTOR loop (including the post-GREEN review, standardized `refactor(<module>): ...` commit gate, and explicit no-refactor rationale) rather than referring only to a "RED/GREEN Gating Loop".
- **REQ-7 (Skill Projection Integrity):** Verify all projected agent skill targets (`.gemini/skills/`, `.agents/skills/`, `.claude/commands/`, `.cursor/rules/`, `.windsurf/rules/`, `.aider/prompts/`) resolve cleanly to `.skills/leap-dev/SKILL.md`.

### Non-Functional Requirements

- **Agent Portability & Clarity:** Skill instructions must remain concise, actionable, and unambiguous across all supported AI coding agents (Gemini CLI, Antigravity CLI, Cursor, Windsurf, Claude Code, Aider) without adding unnecessary verbosity or token bloat.
- **Linter Compliance:** All created and modified Markdown files must pass `check-md` with zero violations, including YAML frontmatter blank-line formatting rules.
- **Zero Workflow Regression:** All existing `leap-dev` safeguards—Strict Sequential Phase Gating, Zero-Failure Rule, TDD Mandatory & TDD Exceptions, Verification Requirement for Checkboxes, No Feature Finalization, and Transition Gate to `leap-finish`—must remain intact and unweakened.

### Testing Requirements

- **Markdown Validation:** Run `check-md` on `.skills/leap-dev/SKILL.md`, `kb/guide-skills.md`, and all feature documentation under `kb/feature/faseidl/leap-dev-refactor-gating/` to confirm zero violations.
- **Unified Check Suite:** Run `scripts/run-all-checks.sh` (including `check-md`, `pytest`, `scripts/tests/test_install_skills.py`, and shell test suites) and confirm all checks pass with zero failures.
- **Skill Projection Verification:** Confirm via `scripts/install-skills.py` / symlink inspection that every supported agent projection resolves to the updated `.skills/leap-dev/SKILL.md` with version `1.1.0`.
- **Manual Walkthrough Verification (TDD Exception):** Because this change modifies Markdown skill instructions and documentation rather than runtime application code, perform a structured manual review verifying that an agent following `.skills/leap-dev/SKILL.md` step-by-step has clear, unambiguous instructions for both the refactor-needed and no-refactor-needed paths without conflicting rules.

### Documentation Requirements

- Update `.skills/leap-dev/SKILL.md` as the canonical source of truth for the `leap-dev` skill.
- Update `kb/guide-skills.md` to accurately summarize the enhanced RED-GREEN-REFACTOR review and gating flow in `leap-dev`.

## Success Criteria

- [x] `.skills/leap-dev/SKILL.md` includes a mandatory post-GREEN refactoring review backed by a compact, language-neutral 6-dimension checklist (cohesion/SRP, clarity/naming/magic values, duplication, resource hygiene, error boundaries, and dead code/test hygiene) and a behavior-preserving scope guardrail.
- [x] `.skills/leap-dev/SKILL.md` defines a standardized human-gated REFACTOR commit (`refactor(<module>): ...`) that verifies green tests, preserved coverage, and zero linter/check failures before committing.
- [x] `.skills/leap-dev/SKILL.md` includes an explicit no-refactor decision gate requiring checklist verification and a brief documented rationale before proceeding to phase completion when no refactoring is needed.
- [x] Context, Constraints & Rules (including Atomic Commits), and Output Schema in `.skills/leap-dev/SKILL.md` are internally consistent with the full RED-GREEN-REFACTOR loop and preserve all existing safeguards.
- [x] Skill `version` in `.skills/leap-dev/SKILL.md` YAML frontmatter is bumped from `1.0.0` to `1.1.0`.
- [x] `kb/guide-skills.md` is updated to reflect the deliberate RED-GREEN-REFACTOR review and gating workflow in `leap-dev`.
- [x] All projected agent skill targets (`.gemini/skills/`, `.agents/skills/`, `.claude/commands/`, `.cursor/rules/`, `.windsurf/rules/`, `.aider/prompts/`) remain properly linked to `.skills/leap-dev/SKILL.md`.
- [x] `scripts/run-all-checks.sh` (including `check-md` and all existing test suites) passes with zero failures.

## Constraints

- **Canonical Source of Truth:** All skill edits must be authored strictly in `.skills/leap-dev/SKILL.md`; never edit projected agent files directly.
- **Preserve Existing Commit & Gating Conventions:** Follow repository Conventional Commit rules (`refactor(<module>): ...` for refactoring commits; `chore(workflow):` or `docs(workflow):` for ephemeral `kb/feature/` drafts; `feat(skills):` for the permanent `.skills/leap-dev/SKILL.md` deliverable).
- **Language-Agnostic Guidance:** Refactoring review criteria in `.skills/leap-dev/SKILL.md` must remain broadly applicable across languages and runtimes (e.g., Python, TypeScript/JS, Kotlin, Rust, Go, shell) rather than coupled to a single ecosystem.

## Assumptions

- Developers and AI agents using `leap-dev` already have an automated test suite and linter/check command established for code phases, providing the safety net required for refactoring.
- Existing skill projection symlinks created by `scripts/install-skills.py` automatically surface edits made to `.skills/leap-dev/SKILL.md` across all supported agent targets.
- `kb/best-practices-tdd.md` already describes the conceptual Red-Green-Refactor cycle and does not require structural rewrites for this issue unless minor alignment is warranted.

## Out of Scope

- Modifying other LEAP skills (`leap-start`, `leap-handoff`, `leap-resume`, `leap-finish`, `leap-pr`).
- Adding new automated static-analysis, complexity-scoring, or LLM-evaluation tooling to enforce refactoring programmatically.
- Rewriting `kb/best-practices-tdd.md` or `kb/guide-methodology.md` beyond verifying alignment with `leap-dev`.
