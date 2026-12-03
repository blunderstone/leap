---
name: leap-dev
description: Guides agents through executing a plan phase using TDD (RED-GREEN-REFACTOR) and strict commit/review gating.
version: 1.1.0
parameters:

  - name: phase_name
    type: string
    description: The name or number of the plan phase to implement
    required: true

---

# Skill: LEAP Phase Implementer (TDD Loop)

## Context & Purpose

This skill guides AI coding agents in implementing code changes in a highly disciplined, test-driven manner under the **[Literate (Extended-by-Agent) Programming (LEAP) Methodology](../../kb/guide-methodology.md)**. It enforces the mandatory use of Test-Driven Development (TDD) as defined in **[TDD Best Practices](../../kb/best-practices-tdd.md)**, guarantees separate, atomic, human-gated milestones across RED, GREEN, and REFACTOR stages, and requires verification against project-specific testing standards if available.

## Trigger Conditions

- Explicit user invocation to begin development or implement a plan phase (e.g., "let's start implementing Phase 1", "run leap-dev for Phase 2", or `/leap-dev`).

## Operational Workflow

1. **Pre-Flight Check:** Verify that `goals.md` and `plan.md` have been approved and committed. Ensure the working directory is clean.
2. **Optionally Draft Phase Document:** For large, complex, or multi-step phases, you are highly encouraged to create a dedicated Phase Document inside the active feature directory: `kb/feature/<username>/<feature-name>/phase-<phase_name>.md` by populating the canonical template `[Phase Template](../../kb/template-phase.md)`. This document serves as a granular sub-plan, tracks sub-milestones, keeps you on track during long implementation phases, and acts as a precise state tracker during session pause/handoff transitions. (Note: Most standard phases do not require a separate phase document, but use them freely if a phase is highly complex).
3. **TDD RED Phase (Failing Tests First):**
   - **Draft Tests:** Analyze the requirements for the phase and write failing automated tests under the appropriate `tests/` directory following standard project patterns.
   - **Verify Failure (RED):** Run the test suite and confirm that the new tests fail as expected (and for the correct, verifiable reasons).
   - **Milestone Halt & Commit:** Present the failing tests and test failures to the user, **stop and wait for their review and approval**, and commit:
     - Commit message: `test(<module>): add failing test cases for <feature-or-fix> (TDD RED)`
4. **TDD GREEN Phase (Minimal Elegant Implementation):**
   - **Implement Minimal Code:** Write the absolute minimal implementation code required to satisfy the failing tests. Do not add speculative "just-in-case" functionality or diverge from established project architecture.
   - **Verify Success (GREEN):** Run the test suite and confirm that all tests pass cleanly.
   - **Milestone Halt & Commit:** Present the implementation code to the user, **stop and wait for their review and approval**, and commit:
     - Commit message: `fix(<module>): implement <feature-or-fix> to pass tests (TDD GREEN)`
5. **TDD REFACTOR Phase (Deliberate Quality Review & Gating):**
   - **Mandatory Post-GREEN Audit:** Immediately after GREEN is approved and committed (with passing tests and high coverage serving as a safety net), pause and inspect all code introduced or modified in the current phase against this language-neutral checklist:
     - **Cohesion & Decomposition (SRP):** Split long or multi-purpose functions/modules into focused internal helpers; flatten deep conditional nesting (e.g., via guard clauses or early returns).
     - **Clarity, Naming & Magic Values:** Improve unclear identifiers, extract unexplained literal constants ("magic" numbers/strings) into named constants, and add concise *why*-focused inline comments for non-obvious invariants or edge cases.
     - **Duplication Elimination:** Consolidate repeated logic, transformations, or boilerplate introduced while making tests pass, without introducing premature abstractions.
     - **Resource & Performance Hygiene:** Remove avoidable overhead in loops or hot paths (e.g., unnecessary allocations/heap churn, repeated recomputation or lookups, redundant copies, or unclosed resources).
     - **Error Handling & Boundaries:** Ensure input validation, edge-case handling, and failure paths are explicit, consistent with project conventions, and free of leaky abstractions.
     - **Dead Code & Test Hygiene:** Remove unused variables, imports, or temporary scaffolding, and clean up noisy test duplication while preserving explicit, behavior-focused assertions.
   - **Scope & Behavior Guardrail:** Keep all refactorings strictly behavior-preserving and scoped to code introduced or modified in the current phase. Do not rewrite unrelated modules or add speculative functionality.
   - **Path A — Refactorings Identified (Standardized REFACTOR Milestone):**
     - Execute the identified refactorings while preserving externally tested behavior.
     - Re-run tests, coverage checks, and linters/static checks to confirm all tests remain green, coverage thresholds are preserved, and zero failures exist (per the Zero-Failure Rule).
     - Present the refactored diff, checklist findings, and verification results to the user using the REFACTOR Review Gate format below, **stop and wait for explicit review and approval**, and commit separately:
       - Commit message: `refactor(<module>): <summary-of-improvement> (TDD REFACTOR)`
   - **Path B — No Refactoring Needed (Explicit Decision Gate):**
     - You must **NEVER** silently skip Step 5.
     - Explicitly confirm the phase's touched code was reviewed against the checklist dimensions, present a brief documented rationale explaining why the minimal GREEN implementation is already clean, modular, and optimal using the REFACTOR Review Gate format below, and wait for human confirmation before proceeding to phase completion.

## Constraints & Rules

- **Strict Sequential Phase Gating (No Jumping Ahead):**
  - **One Phase Per Turn:** You must NEVER implement, write code for, or execute more than one planned Phase in a single conversation turn. Your scope is strictly limited to the Phase specified by the `phase_name` parameter.
  - **Mandatory Pause for Approval:** At the end of EVERY phase (including those executed under a TDD Exception, such as documentation, config, styling, or asset updates), you MUST present your completed work (e.g., code, tests, or docs) and manual validation/test results, and **stop and wait for explicit human review, verification, and approval** before performing any work on a subsequent phase.
  - **No Pre-emptive Checkboxes:** You must never check off a success criteria box in `goals.md` or `plan.md` on your own. Marking a checkbox as complete requires explicit human review and authorization. Once the developer has reviewed the implemented behavior and confirmed agreement, you are authorized (and expected) to update the checkboxes to checked (`[x]`) on their behalf.
  - **Separate Commits:** Each Phase must have its own distinct, dedicated commit. You are strictly prohibited from staging or committing changes from multiple phases together.
- **Zero-Failure Rule (Strict Automated Gating):**
  - You are strictly and programmatically prohibited from declaring any development phases complete, updating progress checklists in `goals.md` or `plan.md`, or proposing/proceeding with any skill transitions (such as `leap-finish` or `leap-handoff`) if there are any active linter, compiler, or test suite failures.
  - Explanation, rationalization, or "bypassing" of check/linter/test failures is strictly disallowed. If any check fails, you must treat it as an absolute block, diagnose it, and resolve it completely before presenting work for review or proceeding.
- **TDD is Mandatory:** Do NOT write or modify application source code before writing failing tests, as per `[TDD Best Practices](../../kb/best-practices-tdd.md)`.
- **TDD Exceptions:** You are granted explicit permission to bypass the code-level RED-GREEN-REFACTOR loop for tasks that do not involve creating or modifying application source code (such as updating documentation, editing static markdown/content, tweaking configurations, or reorganizing assets). In these cases, verify your changes manually and document your manual validation steps clearly. All phases that create or modify application source code must execute the full RED-GREEN-REFACTOR loop, including the mandatory post-GREEN REFACTOR review gate.
- **Atomic Commits:** You must **NEVER** combine RED (failing tests), GREEN (implementation), or REFACTOR (quality improvements) changes into a single commit. Each stage with changes must be separate, sequential, and reviewed individually by the human developer before committing.
- **Verification Rule:** Always run project-specific build and linter commands (e.g., `check-md kb/`, `ruff check`, etc.) before presenting work for review.
- **Verification Requirement for Checkboxes:** You must never ask for or update a success criteria box to checked (`[x]`) without first presenting the specific test coverage or linter verification results associated with that item.
- **No Feature Finalization:** You are strictly forbidden from writing `completion-summary.md` or attempting to close/finalize the branch under this skill.
- **Phase Documents Authorization:** You are fully authorized and encouraged by the LEAP Methodology to create and use `phase-*.md` documents to decompose complex phase execution into granular, manageable sub-milestones.
- **Transition Gate:** Once all phases of your implementation plan are complete, green, and committed, your work under `leap-dev` is done. You must explicitly direct the user to trigger the **`leap-finish`** skill (e.g., via `/leap-finish`) to compile the completion summary and conduct the final gating review.

## Output Schema / Format

Upon initiating a phase, print a summary of the approach:

```
[leap-dev] Starting implementation of Phase <phase_name>...

- TDD Target: [Briefly describe the test scope]
- Next Step: Writing failing unit tests under tests/ (TDD RED Phase)
```

After committing GREEN on a code phase, report the mandatory Step 5 review gate:

```
[leap-dev] REFACTOR Review Gate (Phase <phase_name>)

- Checklist Audited: Cohesion/SRP, Clarity/Naming/Magic Values, Duplication, Resource Hygiene, Error Boundaries, Dead Code/Test Hygiene
- Decision: [Refactoring Proposed | No Refactoring Needed]
- Rationale / Changes: [Brief explanation of why GREEN is already optimal, or summary of behavior-preserving refactorings]
- Verification: [Test, coverage, and linter results if refactored, or confirmation of GREEN baseline]
- Next Step: [Awaiting review/approval for `refactor(<module>): ... (TDD REFACTOR)` commit | Awaiting confirmation to conclude phase]
```
