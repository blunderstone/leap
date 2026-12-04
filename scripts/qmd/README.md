# QMD Indexing (Shared LEAP Tooling)

[QMD](https://github.com/tobi/qmd) is a third-party, on-device semantic search engine for
markdown (the `@tobilu/qmd` npm package) that also backs AI-agent knowledge retrieval via MCP.
Using it is optional, but it gives fast local search over a repository's LEAP `kb/`
documentation and lets AI agents retrieve that knowledge directly.

This tooling is maintained once here and shared by every repository that includes the LEAP
submodule, so there is a single source of truth rather than per-repo copies that drift apart.

User-facing documentation lives in [`kb/guide-qmd-config.md`](../../kb/guide-qmd-config.md),
covering what QMD is, the `<project>-<collection>` naming convention, setup, embeddings,
migration from unprefixed collections, and troubleshooting. This file covers the tooling
itself.

## Files

| File | Role |
|------|------|
| `qmd-config` | Canonical setup script. Derives the project prefix, registers collections, configures MCP clients, wires the pre-commit hook, installs/verifies/repairs the embed-only refresh job, indexes content, and highlights pending embeddings. |
| `pre-commit-qmd` | Canonical pre-commit hook. Refreshes the full-text index when markdown is staged and surfaces any non-zero pending embedding count from `qmd status`. Bounded and fail-safe: never blocks a commit, and never runs `qmd embed`. |
| `qmd-refresh` | Interactive helper that brings the full-text index and embeddings up to date (`qmd update` + `qmd embed`). |
| `qmd-config.wrapper` | Template installed into a consuming repo as `utils/qmd/qmd-config`. |
| `pre-commit-qmd.wrapper` | Template installed into a consuming repo as `.githooks/pre-commit-qmd`. |
| `tests/qmd-config.test.sh` | Behavioral verification for `qmd-config` (collection prefixes, wrappers, collisions, scheduling, and repository layouts). Needs no qmd install and has no side effects. |
| `tests/pre-commit-qmd.test.sh` | Behavioral verification for `pre-commit-qmd` (portable GNU/BSD `mktemp`, index refresh, failure logging, and non-silent warnings). |
| `tests/windows-gitbash.test.sh` | Live Windows Git Bash (MSYS2) integration verification (real `node.exe` argument conversion, GNU `mktemp`, and end-to-end `schtasks.exe` execution). Skips cleanly on non-Windows hosts. |

## The project prefix

Collections are named `<project>-<collection>`, where `<project>` is the **project prefix**: a
short identifier for the repository the documents came from, derived from its git remote name.

The prefix exists because collection names are global to a QMD index, with one path per name
and a second registration under an existing name rejected. Every repository on a machine shares
one index, so an unprefixed name like `adrs` would be claimed by whichever repository ran setup
first, leaving every other repository unindexed. Prefixing also lets a search target a single
project: `qmd query "..." -c <project>-adrs`.

The full collection table, the derivation rules, and the shared-collection exception are in
[the guide](../../kb/guide-qmd-config.md).

## How a repository consumes this

A repository carries a three-file kit derived from the wrapper templates:
`utils/qmd/qmd-config`, `utils/qmd/README.md`, and `.githooks/pre-commit-qmd`. None of them
contain logic.

The wrappers locate the canonical script by searching for any directory matching `leap*` at the
repository root or one level below it, so no particular submodule name is assumed. They pass the
consuming repository's root explicitly via `--repo-root`, because this script may run from
inside a submodule whose own git toplevel differs from the repository being configured.

## Design notes

**Embedding is excluded from the pre-commit hook, but lag is surfaced.** Embedding needs model
weights that QMD downloads separately, takes minutes on a large index, and stalls when those
weights are absent, so running it per commit would hold every markdown commit open. The hook
refreshes only the full-text index and then runs a fast, strictly bounded (5-second), fail-safe
`qmd status` check to print a non-blocking notice whenever pending embeddings are greater than
zero.

**The scheduled job runs `<resolved-qmd-binary> embed` directly and sets `PATH` explicitly.** Scheduling
the resolved `qmd` binary directly rather than a repository-local `qmd-refresh` script keeps the
machine-global schedule independent of any single repository checkout and avoids macOS TCC
protected-folder failures (`Operation not permitted` / exit `126`) because `qmd embed` only reads
`~/.cache/qmd`. Scheduled jobs do not read a shell profile, so `PATH` is set explicitly so `qmd`
and `node` are always found.

**Install-time verification and observed-health auto-repair.** On macOS, `qmd-config` warns if the
resolved `qmd` binary itself resides in a TCC-protected folder and verifies execution after
`launchctl load` via `launchctl kickstart` + `launchctl list` before reporting success. Re-running
`qmd-config` separates schedule existence (`schedule_exists`) from observed health
(`schedule_healthy`): broken schedules (missing/non-executable target or non-zero exit status) are
repaired automatically and remain removable via `--remove-schedule` / `--uninstall`, while working
hand-edited user schedules are preserved untouched.

**Shared collections are registered once.** `leap` and `leap-*` are unprefixed and belong to a
single owner repository, because every participating repository contains a copy of the same
submodule content.

## Tests

```bash
bash scripts/qmd/tests/qmd-config.test.sh       # expects PASS=N FAIL=0
bash scripts/qmd/tests/pre-commit-qmd.test.sh   # expects PASS=N FAIL=0
bash scripts/qmd/tests/windows-gitbash.test.sh  # runs on Windows Git Bash; skips on macOS/Linux
```

The suites build throwaway git repositories with synthetic remotes and `kb/` layouts to exercise
`qmd-config`, `pre-commit-qmd`, wrappers, and repository layouts (standard repos, submodules,
worktrees, and monorepo subdirectories). `QMD_PLATFORM` and `QMD_SCHEDULE_LABEL` are overridable,
so `launchd` (macOS), `cron` (Linux/BSD), and `schtasks` (Windows) paths are covered safely on
every machine.

## Portability

The scripts target bash 3.2 (the default on macOS) and avoid bash 4+ features. On Windows, they
run under Git for Windows (Git Bash / MSYS2):

- `MSYS2_ARG_CONV_EXCL='*'` is scoped strictly to `qmd context add` and `schtasks` invocations so
  bare `/` URIs and Windows slash flags pass verbatim without disabling POSIX-to-Windows path
  conversion for filesystem paths.
- Windows scheduled refresh invokes `<resolved-qmd-binary> embed` via dynamically located Git `bash.exe -l`
  rather than PowerShell, avoiding Windows ShellExecute prompts on extensionless shims and
  `schtasks` quote mangling on paths containing spaces.
