#!/usr/bin/env bash
# qmd-config.test.sh — Behavioral verification for the canonical qmd-config script.
#
# Builds throwaway git repositories with fake remotes and kb/ layouts, runs
# qmd-config --dry-run against each, and asserts the emitted plan. Requires no
# qmd installation and performs no machine-level side effects. Also verifies the
# per-repo wrapper template resolves and targets the outer repository.
#
# Run: bash scripts/qmd/tests/qmd-config.test.sh   (expects PASS=N FAIL=0)
#
# Author: F. Andy Seidl (https://www.linkedin.com/in/faseidl/)
#
# Copyright 2026 Blunderstone LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT="$HERE/../qmd-config"
WRAPPER="$HERE/../qmd-config.wrapper"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

# Isolate HOME to prevent host-machine environment state (e.g., existing launch agents) from leaking into tests
export HOME="$WORK/fake-home"
mkdir -p "$HOME/Library/LaunchAgents"

PASS=0
FAIL=0

# Sourcing assertion helpers
source "$(dirname "${BASH_SOURCE[0]}")/../../lib/assert.sh"

# ---- repo builders ----------------------------------------------------------

# make_repo <dirname> [remote-url]
make_repo() {
  local name="$1" remote="${2:-}"
  local repo="$WORK/$name"
  mkdir -p "$repo"
  git -C "$repo" init -q
  [ -n "$remote" ] && git -C "$repo" remote add origin "$remote"
  mkdir -p "$repo/kb/adr" "$repo/kb/feature/u/f" "$repo/kb/meta" "$repo/server/kb/adr"
  : > "$repo/kb/adr/adr-001__x.md"
  : > "$repo/kb/guide-x.md"
  : > "$repo/kb/meta/lessons-x.md"
  : > "$repo/server/kb/adr/adr-001__y.md"
  mkdir -p "$repo/utils/qmd"
  cp "$SCRIPT" "$repo/utils/qmd/qmd-config"
  chmod +x "$repo/utils/qmd/qmd-config"
  printf '%s' "$repo"
}

add_leap_dirs() { # repo
  local repo="$1"
  mkdir -p "$repo/leap/kb" "$repo/leap-extensions/kb"
  : > "$repo/leap/kb/guide-methodology.md"
  : > "$repo/leap-extensions/kb/guide-x.md"
}

# make_shared_repo <dirname> <remote-url>
# Simulates the shared-submodule model: the canonical script lives in a NESTED git
# repo at leap/scripts (reproducing a submodule's detached-HEAD toplevel), and the
# repo carries the thin wrapper template at utils/qmd/qmd-config.
make_shared_repo() {
  local name="$1" remote="$2"
  local repo="$WORK/$name"
  mkdir -p "$repo"
  git -C "$repo" init -q
  git -C "$repo" remote add origin "$remote"
  mkdir -p "$repo/kb/adr"
  : > "$repo/kb/adr/adr-001__x.md"
  : > "$repo/kb/guide-x.md"
  mkdir -p "$repo/leap/scripts/qmd" "$repo/leap/kb"
  git -C "$repo/leap" init -q
  : > "$repo/leap/kb/guide-methodology.md"
  cp "$SCRIPT" "$repo/leap/scripts/qmd/qmd-config"
  chmod +x "$repo/leap/scripts/qmd/qmd-config"
  mkdir -p "$repo/utils/qmd"
  cp "$WRAPPER" "$repo/utils/qmd/qmd-config"
  chmod +x "$repo/utils/qmd/qmd-config"
  printf '%s' "$repo"
}

run() { # repo [args...]
  local repo="$1"; shift
  "$repo/utils/qmd/qmd-config" --dry-run "$@"
}

# ---- Test 1: prefix from https remote --------------------------------------

echo "Test 1: prefix from https remote"
r=$(make_repo webapp-checkout "https://github.com/example-org/webapp.git")
out=$(run "$r")
assert_contains "prefix resolves to webapp" "$out" "PREFIX=webapp"
assert_contains "source is remote" "$out" "PREFIX_SOURCE=remote"
assert_contains "adrs collection prefixed" "$out" "COLLECTION webapp-adrs PATH"
assert_contains "readmes collection prefixed" "$out" "COLLECTION webapp-readmes PATH"
assert_contains "kb mask includes both kb dirs" "$out" "MASK {kb,server/kb}/adr/*.md"

# ---- Test 2: prefix from ssh remote, case-folded ---------------------------

echo "Test 2: prefix from ssh remote (case-folded)"
r=$(make_repo sample-checkout "git@github.com:example-org/Sample-Service.git")
out=$(run "$r")
assert_contains "ssh remote parsed and lowercased" "$out" "PREFIX=sample-service"
assert_contains "source is remote" "$out" "PREFIX_SOURCE=remote"

# ---- Test 3: directory fallback (no remote) --------------------------------

echo "Test 3: directory fallback when no remote"
r=$(make_repo myproject)
out=$(run "$r")
assert_contains "prefix from directory" "$out" "PREFIX=myproject"
assert_contains "source is directory" "$out" "PREFIX_SOURCE=directory"

# ---- Test 4: explicit override + slugify -----------------------------------

echo "Test 4: explicit --prefix override with slugify"
r=$(make_repo whatever "https://github.com/example-org/whatever.git")
out=$(run "$r" --prefix "Foo_Bar Baz")
assert_contains "override slugified" "$out" "PREFIX=foo-bar-baz"
assert_contains "source is override" "$out" "PREFIX_SOURCE=override"

# ---- Test 5: shared-collection ownership (auto) ----------------------------

echo "Test 5a: non-owner skips shared collections (auto)"
r=$(make_repo webapp-shared "https://github.com/example-org/webapp.git")
add_leap_dirs "$r"
out=$(run "$r")
assert_contains "index shared false for non-owner" "$out" "INDEX_SHARED=false"
assert_absent  "no leap collection registered" "$out" "COLLECTION leap PATH"
assert_absent  "leap kb excluded from project mask" "$out" "leap/kb"

echo "Test 5b: owner (commons) registers shared collections (auto)"
r=$(make_repo commons-checkout "https://github.com/example-org/commons.git")
add_leap_dirs "$r"
out=$(run "$r")
assert_contains "index shared true for owner" "$out" "INDEX_SHARED=true"
assert_contains "leap collection registered unprefixed" "$out" "COLLECTION leap PATH"
assert_contains "leap-extensions collection registered" "$out" "COLLECTION leap-extensions PATH"
assert_contains "shared context hint" "$out" "CONTEXT qmd://leap"

# ---- Test 6: shared-collection overrides -----------------------------------

echo "Test 6a: --with-shared forces on for non-owner"
r=$(make_repo webapp-force "https://github.com/example-org/webapp.git")
add_leap_dirs "$r"
out=$(run "$r" --with-shared)
assert_contains "forced index shared true" "$out" "INDEX_SHARED=true"
assert_contains "leap collection registered" "$out" "COLLECTION leap PATH"

echo "Test 6b: --no-shared forces off for owner"
r=$(make_repo commons-force "https://github.com/example-org/commons.git")
add_leap_dirs "$r"
out=$(run "$r" --no-shared)
assert_contains "forced index shared false" "$out" "INDEX_SHARED=false"
assert_absent  "no leap collection" "$out" "COLLECTION leap PATH"

# ---- Test 7: --clean emits removals ----------------------------------------

echo "Test 7: --clean removes project collections first"
r=$(make_repo webapp-clean "https://github.com/example-org/webapp.git")
out=$(run "$r" --clean)
assert_contains "removes prefixed adrs" "$out" "REMOVE webapp-adrs"
assert_contains "removes prefixed readmes" "$out" "REMOVE webapp-readmes"

# ---- Test 7b: --remove-legacy removes unprefixed collections ---------------

echo "Test 7b: --remove-legacy removes unprefixed project collections"
r=$(make_repo legacy-repo "https://github.com/example-org/sample-app.git")
add_leap_dirs "$r"
out=$(run "$r" --remove-legacy)
assert_contains "removes bare adrs" "$out" "REMOVE adrs"
assert_contains "removes bare features" "$out" "REMOVE features"
assert_contains "removes bare readmes" "$out" "REMOVE readmes"
assert_absent  "does NOT remove shared leap" "$out" "REMOVE leap"
assert_contains "still registers prefixed collections" "$out" "COLLECTION sample-app-adrs PATH"

echo "Test 7c: legacy removal is opt-in"
r=$(make_repo legacy-optin "https://github.com/example-org/sample-app.git")
out=$(run "$r")
assert_absent "no legacy removal without the flag" "$out" "REMOVE adrs"

echo "Test 7d: --remove-legacy combines with --clean"
r=$(make_repo legacy-both "https://github.com/example-org/sample-app.git")
out=$(run "$r" --remove-legacy --clean)
assert_contains "removes bare legacy name" "$out" "REMOVE adrs"
assert_contains "removes prefixed name too" "$out" "REMOVE sample-app-adrs"

# ---- Test 8: dry-run performs no side effects ------------------------------

echo "Test 8: dry-run marker present"
r=$(make_repo webapp-dry "https://github.com/example-org/webapp.git")
out=$(run "$r")
assert_contains "dry-run notice" "$out" "(dry-run: no install"

# ---- Test 8b: scheduled refresh decisions ----------------------------------

echo "Test 8b: scheduled refresh defaults on and is platform aware"
r=$(make_repo sched-repo "https://github.com/example-org/sample-app.git")

out=$(QMD_PLATFORM=Darwin run "$r")
assert_contains "macOS resolves to launchd" "$out" "SCHEDULE mechanism=launchd"
assert_contains "installed by default" "$out" "action=install"

out=$(QMD_PLATFORM=Darwin run "$r" --no-schedule)
assert_contains "--no-schedule opts out" "$out" "action=skip"

out=$(QMD_PLATFORM=Darwin run "$r" --remove-schedule)
assert_contains "--remove-schedule removes" "$out" "action=remove"

out=$(QMD_PLATFORM=Linux "$r/utils/qmd/qmd-config" --dry-run)
assert_contains "Linux resolves to cron" "$out" "SCHEDULE mechanism=cron"

out=$(QMD_PLATFORM=Plan9 "$r/utils/qmd/qmd-config" --dry-run)
assert_contains "unknown platform is unsupported" "$out" "mechanism=none action=unsupported"

assert_absent "dry-run installs no launch agent" "$(ls "$HOME/Library/LaunchAgents" 2>/dev/null)" "local.qmd.refresh"

# ---- Test 9: --repo-root targets the given repo ----------------------------

echo "Test 9: --repo-root targets the specified repository"
r=$(make_repo target-repo "https://github.com/example-org/target-repo.git")
out=$("$SCRIPT" --repo-root "$r" --dry-run)
assert_contains "prefix from --repo-root's remote" "$out" "PREFIX=target-repo"
assert_contains "source is remote" "$out" "PREFIX_SOURCE=remote"

# ---- Test 10: shared-model wrapper resolves and targets the outer repo -------

echo "Test 10: wrapper runs shared canonical script against the outer repo"
r=$(make_shared_repo myservice "https://github.com/example-org/myservice.git")
out=$("$r/utils/qmd/qmd-config" --dry-run)
rp="$(git -C "$r" rev-parse --show-toplevel)"
assert_contains "wrapper yields outer repo prefix" "$out" "PREFIX=myservice"
assert_contains "source is remote (not submodule)" "$out" "PREFIX_SOURCE=remote"
assert_absent  "prefix is NOT the leap submodule" "$out" "PREFIX=leap"
assert_contains "collections target outer repo root" "$out" "COLLECTION myservice-adrs PATH $rp "

# ---- Test 11: wrapper is fail-safe when canonical is missing ----------------

echo "Test 11: wrapper errors clearly when shared script is absent"
r=$(make_repo no-leap "https://github.com/example-org/no-leap.git")
cp "$WRAPPER" "$r/utils/qmd/qmd-config"; chmod +x "$r/utils/qmd/qmd-config"
set +e
out=$("$r/utils/qmd/qmd-config" --dry-run 2>&1); rc=$?
set -e
assert_contains "nonzero exit when canonical missing" "rc=$rc" "rc=1"
assert_contains "clear not-found message" "$out" "shared qmd-config not found"

# ---- Test 12: qmd-config collision behavior --------------------------------

echo "Test 12: qmd-config collision and idempotent behavior"
MOCK_BIN="$WORK/mock-bin"
mkdir -p "$MOCK_BIN"
MOCK_QMD="$MOCK_BIN/qmd"

cat > "$MOCK_QMD" <<'MOCK_EOF'
#!/usr/bin/env bash
cmd="$1"
shift

if [ "$cmd" = "status" ]; then
  exit 0
elif [ "$cmd" = "update" ] || [ "$cmd" = "embed" ]; then
  exit 0
elif [ "$cmd" = "collection" ]; then
  subcmd="$1"
  shift
  if [ "$subcmd" = "add" ]; then
    # Parse arguments
    name_val=""
    while [ $# -gt 0 ]; do
      if [ "$1" = "--name" ]; then
        name_val="$2"
        break
      fi
      shift
    done

    case "$name_val" in
      *collision*)
        echo "A collection already exists for this path and pattern: other-collection" >&2
        exit 1
        ;;
      *already-exists*)
        echo "Collection '$name_val' already exists." >&2
        exit 1
        ;;
      *)
        exit 0
        ;;
    esac
  elif [ "$subcmd" = "show" ]; then
    col_name="$1"
    case "$col_name" in
      *missing-context*)
        exit 1
        ;;
      *)
        exit 0
        ;;
    esac
  else
    exit 0
  fi
elif [ "$cmd" = "context" ]; then
  subcmd="$1"
  shift
  if [ "$subcmd" = "add" ]; then
    echo "MOCK_CONTEXT_ADD: uri=$1 text=$2"
  fi
  exit 0
else
  exit 0
fi
MOCK_EOF
chmod +x "$MOCK_QMD"

OLD_PATH="$PATH"
export PATH="$MOCK_BIN:$PATH"

echo "Test 12a: path/pattern collision triggers exit 1 with suggestion"
r_col=$(make_repo collision-repo "https://github.com/example-org/collision-repo.git")
set +e
out_col=$("$r_col/utils/qmd/qmd-config" --no-schedule 2>&1); rc_col=$?
set -e
assert_contains "nonzero exit on collision" "rc=$rc_col" "rc=1"
assert_contains "suggests --remove-legacy" "$out_col" "--remove-legacy"

echo "Test 12b: idempotent skip for actual name match succeeds"
r_idem=$(make_repo already-exists-repo "https://github.com/example-org/already-exists-repo.git")
set +e
out_idem=$("$r_idem/utils/qmd/qmd-config" --no-schedule 2>&1); rc_idem=$?
set -e
assert_contains "zero exit on idempotent skip" "rc=$rc_idem" "rc=0"
assert_contains "skipped message" "$out_idem" "already exists (skipped)"
assert_contains "generic workstation-safe context is registered" "$out_idem" "MOCK_CONTEXT_ADD: uri=/ text=This index may hold knowledge bases"

echo "Test 12c: context addition warns and skips on missing collection"
r_ctx=$(make_repo missing-context-repo "https://github.com/example-org/missing-context-repo.git")
set +e
out_ctx=$("$r_ctx/utils/qmd/qmd-config" --no-schedule 2>&1); rc_ctx=$?
set -e
assert_contains "zero exit on missing context target" "rc=$rc_ctx" "rc=0"
assert_contains "warning message printed" "$out_ctx" "Warning: target collection"

# ---- Test 13: MSYS2_ARG_CONV_EXCL scoping (REQ-1) --------------------------

echo "Test 13: MSYS2_ARG_CONV_EXCL scoped strictly to qmd context add"
MSYS_SPY_LOG="$WORK/msys-spy.log"
MOCK_MSYS_BIN="$WORK/mock-msys-bin"
mkdir -p "$MOCK_MSYS_BIN"

cat > "$MOCK_MSYS_BIN/qmd" <<MOCK_EOF
#!/usr/bin/env bash
cmd="\${1:-}"
sub="\${2:-}"
printf 'CMD=%s SUB=%s ARG3=%s MSYS2_ARG_CONV_EXCL=%s\n' \
  "\$cmd" "\$sub" "\${3:-}" "\${MSYS2_ARG_CONV_EXCL:-<unset>}" >> "$MSYS_SPY_LOG"
exit 0
MOCK_EOF
chmod +x "$MOCK_MSYS_BIN/qmd"

r_msys=$(make_repo msys-scope-repo "https://github.com/example-org/msys-scope.git")
r_msys_real="$(git -C "$r_msys" rev-parse --show-toplevel)"
set +e
out_msys=$(
  unset MSYS2_ARG_CONV_EXCL
  PATH="$MOCK_MSYS_BIN:$OLD_PATH" "$r_msys/utils/qmd/qmd-config" --no-schedule 2>&1
)
rc_msys=$?
set -e
msys_log="$(cat "$MSYS_SPY_LOG")"
assert_exit_code "qmd-config exits 0 with spy qmd" 0 "$rc_msys" "$out_msys"
assert_contains "root context add sets MSYS2_ARG_CONV_EXCL=*" "$msys_log" "CMD=context SUB=add ARG3=/ MSYS2_ARG_CONV_EXCL=*"
assert_contains "collection context add sets MSYS2_ARG_CONV_EXCL=*" "$msys_log" "CMD=context SUB=add ARG3=qmd://msys-scope-adrs MSYS2_ARG_CONV_EXCL=*"
assert_contains "collection add leaves MSYS2_ARG_CONV_EXCL unset" "$msys_log" "CMD=collection SUB=add ARG3=$r_msys_real MSYS2_ARG_CONV_EXCL=<unset>"
assert_absent "collection add never receives MSYS2_ARG_CONV_EXCL=*" "$msys_log" "CMD=collection SUB=add ARG3=$r_msys_real MSYS2_ARG_CONV_EXCL=*"

# ---- Test 14: Windows schtasks scheduling (REQ-3) --------------------------

echo "Test 14: Windows schtasks invocation via Git bash.exe and MSYS2 guard"
MOCK_WIN_BIN="$WORK/mock win bin"
SCHTASKS_LOG="$WORK/schtasks.log"
FAKE_GIT_ROOT="$WORK/fake-git"
mkdir -p "$MOCK_WIN_BIN" "$FAKE_GIT_ROOT/bin"
: > "$FAKE_GIT_ROOT/bin/bash.exe"
chmod +x "$FAKE_GIT_ROOT/bin/bash.exe"

cp "$MOCK_QMD" "$MOCK_WIN_BIN/qmd"
chmod +x "$MOCK_WIN_BIN/qmd"

cat > "$MOCK_WIN_BIN/cygpath" <<'MOCK_EOF'
#!/usr/bin/env bash
mode="${1:-}"
target="${2:-}"
if [ "$mode" = "-w" ] && [ "$target" = "/" ]; then
  printf '%s\n' 'C:\Program Files\Git'
elif [ "$mode" = "-u" ] && [ "$target" = 'C:\Program Files\Git\bin\bash.exe' ]; then
  printf '%s\n' "${MOCK_FAKE_GIT_ROOT}/bin/bash.exe"
elif [ "$mode" = "-w" ]; then
  printf '%s\n' 'C:\Program Files\Git\usr\bin\bash.exe'
else
  printf '%s\n' "$target"
fi
MOCK_EOF
chmod +x "$MOCK_WIN_BIN/cygpath"

cat > "$MOCK_WIN_BIN/schtasks" <<'MOCK_EOF'
#!/usr/bin/env bash
printf 'MSYS2_ARG_CONV_EXCL=%s ARGS=%s\n' "${MSYS2_ARG_CONV_EXCL:-<unset>}" "$*" >> "$MOCK_SCHTASKS_LOG"
sub="${1:-}"
case "$sub" in
  /query)
    exit "${MOCK_SCHTASKS_QUERY_RC:-1}"
    ;;
  /create)
    if [ "${MOCK_SCHTASKS_CREATE_RC:-0}" -ne 0 ]; then
      echo "ERROR: Access is denied." >&2
    fi
    exit "${MOCK_SCHTASKS_CREATE_RC:-0}"
    ;;
  /delete)
    if [ "${MOCK_SCHTASKS_DELETE_RC:-0}" -ne 0 ]; then
      echo "ERROR: The specified task name does not exist." >&2
    fi
    exit "${MOCK_SCHTASKS_DELETE_RC:-0}"
    ;;
  *)
    exit 0
    ;;
esac
MOCK_EOF
chmod +x "$MOCK_WIN_BIN/schtasks"

# Repo path with spaces to verify quoting in /tr command
r_win="$WORK/win repo with spaces"
mkdir -p "$r_win/kb/adr" "$r_win/utils/qmd"
git -C "$r_win" init -q
git -C "$r_win" remote add origin "https://github.com/example-org/win-app.git"
: > "$r_win/kb/adr/adr-001__x.md"
cp "$SCRIPT" "$r_win/utils/qmd/qmd-config"
chmod +x "$r_win/utils/qmd/qmd-config"

run_win_config() { # query_rc create_rc delete_rc [qmd-config args...]
  local q_rc="$1" c_rc="$2" d_rc="$3"
  shift 3
  : > "$SCHTASKS_LOG"
  (
    unset MSYS2_ARG_CONV_EXCL
    PATH="$MOCK_WIN_BIN:$OLD_PATH" \
    MOCK_FAKE_GIT_ROOT="$FAKE_GIT_ROOT" \
    MOCK_SCHTASKS_LOG="$SCHTASKS_LOG" \
    QMD_PLATFORM="MINGW64_NT-10.0" \
    QMD_SCHEDULE_LABEL="local.qmd.refresh.test" \
    MOCK_SCHTASKS_QUERY_RC="$q_rc" \
    MOCK_SCHTASKS_CREATE_RC="$c_rc" \
    MOCK_SCHTASKS_DELETE_RC="$d_rc" \
    "$r_win/utils/qmd/qmd-config" "$@" 2>&1
  )
}

echo "Test 14a: install_schedule uses Git bash.exe -l and MSYS2_ARG_CONV_EXCL=*"
set +e
out_win_install=$(run_win_config 1 0 0)
rc_win_install=$?
set -e
sch_log_install="$(cat "$SCHTASKS_LOG")"
assert_exit_code "Windows install_schedule exits 0" 0 "$rc_win_install" "$out_win_install"
assert_contains "schtasks /query receives MSYS2_ARG_CONV_EXCL=*" "$sch_log_install" "MSYS2_ARG_CONV_EXCL=* ARGS=/query /tn local.qmd.refresh.test"
assert_contains "schtasks /create receives MSYS2_ARG_CONV_EXCL=*" "$sch_log_install" "MSYS2_ARG_CONV_EXCL=* ARGS=/create /tn local.qmd.refresh.test"
assert_contains "schtasks /tr invokes Git bash.exe -l" "$sch_log_install" '"C:\Program Files\Git\bin\bash.exe" -l'
assert_contains "schtasks /tr quotes spaced qmd binary for embed" "$sch_log_install" "\"$MOCK_WIN_BIN/qmd\" embed"
assert_absent "schtasks /tr no longer references qmd-refresh" "$sch_log_install" "qmd-refresh"
assert_absent "schtasks /tr no longer uses powershell.exe" "$sch_log_install" "powershell.exe"
assert_contains "reports Windows Task Scheduler installation" "$out_win_install" "daily refresh installed (06:00) in Windows Task Scheduler"

echo "Test 14b: --remove-schedule guards schtasks /delete with MSYS2_ARG_CONV_EXCL=*"
set +e
out_win_remove=$(run_win_config 0 0 0 --remove-schedule)
rc_win_remove=$?
set -e
sch_log_remove="$(cat "$SCHTASKS_LOG")"
assert_exit_code "Windows --remove-schedule exits 0" 0 "$rc_win_remove" "$out_win_remove"
assert_contains "schtasks /delete receives MSYS2_ARG_CONV_EXCL=*" "$sch_log_remove" "MSYS2_ARG_CONV_EXCL=* ARGS=/delete /tn local.qmd.refresh.test /f"
assert_contains "reports Windows Task Scheduler removal" "$out_win_remove" "daily refresh removed from Windows Task Scheduler"

echo "Test 14c: schtasks failure surfaces stderr warning on install and remove"
set +e
out_win_fail_install=$(run_win_config 1 1 0)
rc_win_fail_install=$?
set -e
assert_exit_code "install_schedule failure does not abort qmd-config" 0 "$rc_win_fail_install" "$out_win_fail_install"
assert_contains "install_schedule warns on schtasks failure" "$out_win_fail_install" "Warning: failed to install Windows scheduled task"
assert_contains "install_schedule includes schtasks error detail" "$out_win_fail_install" "Access is denied"

set +e
out_win_fail_remove=$(run_win_config 0 0 1 --remove-schedule)
rc_win_fail_remove=$?
set -e
assert_exit_code "remove_schedule failure does not abort qmd-config" 0 "$rc_win_fail_remove" "$out_win_fail_remove"
assert_contains "remove_schedule warns on schtasks failure" "$out_win_fail_remove" "Warning: failed to remove Windows scheduled task"

echo "Test 14d: Windows --dry-run reports schtasks mechanism and guards /query"
out_win_dry=$(run_win_config 1 0 0 --dry-run)
sch_log_dry="$(cat "$SCHTASKS_LOG")"
assert_contains "Windows dry-run resolves to schtasks" "$out_win_dry" "SCHEDULE mechanism=schtasks action=install"
assert_contains "Windows dry-run /query uses MSYS2_ARG_CONV_EXCL=*" "$sch_log_dry" "MSYS2_ARG_CONV_EXCL=* ARGS=/query /tn local.qmd.refresh.test"

# ---- Test 15: Repository layout hook wiring & --uninstall (REQ-4) -----------

echo "Test 15: Git hook wiring and --uninstall across repository layouts"
PRE_COMMIT_SRC="$HERE/../pre-commit-qmd"

# seed_qmd_layout <proj_dir> <qmd_rel_dir>
seed_qmd_layout() {
  local proj_dir="$1" qmd_rel="$2"
  mkdir -p "$proj_dir/kb/adr" "$proj_dir/$qmd_rel"
  : > "$proj_dir/kb/adr/adr-001__x.md"
  cp "$SCRIPT" "$proj_dir/$qmd_rel/qmd-config"
  cp "$PRE_COMMIT_SRC" "$proj_dir/$qmd_rel/pre-commit-qmd"
  chmod +x "$proj_dir/$qmd_rel/qmd-config" "$proj_dir/$qmd_rel/pre-commit-qmd"
}

echo "Test 15a: monorepo subdirectory layout (<outer>/apps/balldata/leap)"
r_mono="$WORK/monorepo"
r_mono_proj="$r_mono/apps/balldata"
seed_qmd_layout "$r_mono_proj" "leap/scripts/qmd"
git -C "$r_mono" init -q
git -C "$r_mono" remote add origin "https://github.com/example-org/monorepo.git"

set +e
out_mono=$(PATH="$MOCK_BIN:$OLD_PATH" "$r_mono_proj/leap/scripts/qmd/qmd-config" --repo-root "$r_mono_proj" --no-schedule 2>&1)
rc_mono=$?
set -e
assert_exit_code "monorepo subdir install exits 0" 0 "$rc_mono" "$out_mono"
assert_exists "monorepo top-level pre-commit hook created" "$r_mono/.git/hooks/pre-commit"
assert_contains "monorepo hook invokes nested pre-commit-qmd path" "$(cat "$r_mono/.git/hooks/pre-commit" 2>/dev/null || true)" '$(git rev-parse --show-toplevel)/apps/balldata/leap/scripts/qmd/pre-commit-qmd'
assert_absent "monorepo install does not warn about missing .git/hooks" "$out_mono" "Could not locate a valid .git/hooks"

set +e
out_mono_un=$(PATH="$MOCK_BIN:$OLD_PATH" "$r_mono_proj/leap/scripts/qmd/qmd-config" --repo-root "$r_mono_proj" --uninstall 2>&1)
rc_mono_un=$?
set -e
assert_exit_code "monorepo subdir --uninstall exits 0" 0 "$rc_mono_un" "$out_mono_un"
assert_absent "monorepo top-level pre-commit hook removed on --uninstall" "$r_mono/.git/hooks/pre-commit"

echo "Test 15b: standard repository layout install and --uninstall"
r_std="$WORK/std-hook-repo"
seed_qmd_layout "$r_std" "scripts/qmd"
git -C "$r_std" init -q
git -C "$r_std" remote add origin "https://github.com/example-org/std-hook.git"

set +e
out_std=$(PATH="$MOCK_BIN:$OLD_PATH" "$r_std/scripts/qmd/qmd-config" --no-schedule 2>&1)
rc_std=$?
set -e
assert_exit_code "standard repo install exits 0" 0 "$rc_std" "$out_std"
assert_exists "standard repo pre-commit hook created" "$r_std/.git/hooks/pre-commit"
assert_contains "standard repo hook invokes scripts/qmd/pre-commit-qmd" "$(cat "$r_std/.git/hooks/pre-commit" 2>/dev/null || true)" 'scripts/qmd/pre-commit-qmd'

set +e
out_std_un=$(PATH="$MOCK_BIN:$OLD_PATH" "$r_std/scripts/qmd/qmd-config" --uninstall 2>&1)
rc_std_un=$?
set -e
assert_exit_code "standard repo --uninstall exits 0" 0 "$rc_std_un" "$out_std_un"
assert_absent "standard repo pre-commit hook removed on --uninstall" "$r_std/.git/hooks/pre-commit"

echo "Test 15c: submodule checkout layout redirects hook to parent repository"
r_parent="$WORK/submod-parent"
r_sub="$r_parent/child-sub"
mkdir -p "$r_parent"
git -C "$r_parent" init -q
git -C "$r_parent" remote add origin "https://github.com/example-org/parent-repo.git"
mkdir -p "$r_parent/.git/modules"
git init -q --separate-git-dir "$r_parent/.git/modules/child-sub" "$r_sub"
seed_qmd_layout "$r_sub" "leap/scripts/qmd"

set +e
out_sub=$(PATH="$MOCK_BIN:$OLD_PATH" "$r_sub/leap/scripts/qmd/qmd-config" --repo-root "$r_sub" --no-schedule 2>&1)
rc_sub=$?
set -e
assert_exit_code "submodule install exits 0" 0 "$rc_sub" "$out_sub"
assert_exists "parent repo pre-commit hook created for submodule" "$r_parent/.git/hooks/pre-commit"
assert_contains "parent hook invokes child-sub/leap/scripts/qmd/pre-commit-qmd" "$(cat "$r_parent/.git/hooks/pre-commit" 2>/dev/null || true)" 'child-sub/leap/scripts/qmd/pre-commit-qmd'

set +e
out_sub_un=$(PATH="$MOCK_BIN:$OLD_PATH" "$r_sub/leap/scripts/qmd/qmd-config" --repo-root "$r_sub" --uninstall 2>&1)
rc_sub_un=$?
set -e
assert_exit_code "submodule --uninstall exits 0" 0 "$rc_sub_un" "$out_sub_un"
assert_absent "parent repo pre-commit hook removed on submodule --uninstall" "$r_parent/.git/hooks/pre-commit"

echo "Test 15d: git worktree layout installs and uninstalls hook cleanly"
r_wt_main="$WORK/wt-main"
r_wt_linked="$WORK/wt-linked"
seed_qmd_layout "$r_wt_main" "leap/scripts/qmd"
git -C "$r_wt_main" init -q
git -C "$r_wt_main" config user.name "Test User"
git -C "$r_wt_main" config user.email "test@example.com"
git -C "$r_wt_main" remote add origin "https://github.com/example-org/wt-app.git"
git -C "$r_wt_main" add .
git -C "$r_wt_main" commit -q -m "init"
git -C "$r_wt_main" worktree add -q "$r_wt_linked" -b wt-branch

set +e
out_wt=$(PATH="$MOCK_BIN:$OLD_PATH" "$r_wt_linked/leap/scripts/qmd/qmd-config" --repo-root "$r_wt_linked" --no-schedule 2>&1)
rc_wt=$?
set -e
assert_exit_code "worktree install exits 0" 0 "$rc_wt" "$out_wt"
assert_exists "worktree shared pre-commit hook created" "$r_wt_main/.git/hooks/pre-commit"
assert_contains "worktree hook invokes leap/scripts/qmd/pre-commit-qmd" "$(cat "$r_wt_main/.git/hooks/pre-commit" 2>/dev/null || true)" 'leap/scripts/qmd/pre-commit-qmd'

set +e
out_wt_un=$(PATH="$MOCK_BIN:$OLD_PATH" "$r_wt_linked/leap/scripts/qmd/qmd-config" --repo-root "$r_wt_linked" --uninstall 2>&1)
rc_wt_un=$?
set -e
assert_exit_code "worktree --uninstall exits 0" 0 "$rc_wt_un" "$out_wt_un"
assert_absent "worktree shared pre-commit hook removed on --uninstall" "$r_wt_main/.git/hooks/pre-commit"

echo "Test 15e: non-git directory skips hook wiring with graceful warning"
r_nongit="$WORK/plain-nongit-dir"
seed_qmd_layout "$r_nongit" "leap/scripts/qmd"

set +e
out_nongit=$(PATH="$MOCK_BIN:$OLD_PATH" "$r_nongit/leap/scripts/qmd/qmd-config" --repo-root "$r_nongit" --no-schedule 2>&1)
rc_nongit=$?
set -e
assert_exit_code "non-git directory exits 0" 0 "$rc_nongit" "$out_nongit"
assert_contains "non-git directory prints graceful warning" "$out_nongit" "Could not locate a valid .git/hooks directory"

export PATH="$OLD_PATH"

# ---- Test 16: macOS launchd embed-only scheduling, TCC warning & verification ----

echo "Test 16: macOS launchd embed-only scheduling, TCC warning, and verification"
MOCK_LAUNCHD_TOOLS="$WORK/mock-launchd-tools"
MOCK_LAUNCHD_QMD_BIN="$WORK/mock-launchd-qmd-bin"
LAUNCHCTL_LOG="$WORK/launchctl.log"
mkdir -p "$MOCK_LAUNCHD_TOOLS" "$MOCK_LAUNCHD_QMD_BIN"

cp "$MOCK_QMD" "$MOCK_LAUNCHD_QMD_BIN/qmd"
chmod +x "$MOCK_LAUNCHD_QMD_BIN/qmd"

cat > "$MOCK_LAUNCHD_TOOLS/launchctl" <<'MOCK_EOF'
#!/usr/bin/env bash
printf 'launchctl:%s\n' "$*" >> "$MOCK_LAUNCHCTL_LOG"
sub="${1:-}"
case "$sub" in
  unload)
    exit 0
    ;;
  load)
    exit "${MOCK_LAUNCHCTL_LOAD_RC:-0}"
    ;;
  kickstart)
    if [ -n "${MOCK_LAUNCHCTL_WRITE_LOG:-}" ] && [ -n "${QMD_REFRESH_LOG:-}" ]; then
      printf '%s\n' "$MOCK_LAUNCHCTL_WRITE_LOG" > "$QMD_REFRESH_LOG"
    fi
    if [ -n "${MOCK_LAUNCHCTL_KICKSTART_FLAG:-}" ]; then
      : > "$MOCK_LAUNCHCTL_KICKSTART_FLAG"
    fi
    exit "${MOCK_LAUNCHCTL_KICKSTART_RC:-0}"
    ;;
  list)
    if [ -n "${MOCK_LAUNCHCTL_KICKSTART_FLAG:-}" ] && [ -f "${MOCK_LAUNCHCTL_KICKSTART_FLAG}" ] && [ -n "${MOCK_LAUNCHCTL_LIST_AFTER_KICKSTART:-}" ]; then
      printf '%b' "$MOCK_LAUNCHCTL_LIST_AFTER_KICKSTART"
    else
      printf '%b' "${MOCK_LAUNCHCTL_LIST_OUTPUT:-PID\tStatus\tLabel\n}"
    fi
    exit 0
    ;;
  *)
    exit 0
    ;;
esac
MOCK_EOF
chmod +x "$MOCK_LAUNCHD_TOOLS/launchctl"

r_launchd=$(make_repo launchd-sched-repo "https://github.com/example-org/launchd-app.git")
TEST_UID="$(id -u)"

run_launchd_config() { # qmd_bin_dir list_output load_rc kickstart_rc write_log log_file [args...]
  local qmd_dir="$1" list_out="$2" load_rc="$3" ks_rc="$4" write_log="$5" log_file="$6"
  shift 6
  : > "$LAUNCHCTL_LOG"
  rm -f "$HOME/Library/LaunchAgents/local.qmd.refresh.test.plist" "$log_file"
  (
    PATH="$qmd_dir:$MOCK_LAUNCHD_TOOLS:$OLD_PATH" \
    QMD_PLATFORM="Darwin" \
    QMD_SCHEDULE_LABEL="local.qmd.refresh.test" \
    QMD_REFRESH_LOG="$log_file" \
    MOCK_LAUNCHCTL_LOG="$LAUNCHCTL_LOG" \
    MOCK_LAUNCHCTL_LOAD_RC="$load_rc" \
    MOCK_LAUNCHCTL_KICKSTART_RC="$ks_rc" \
    MOCK_LAUNCHCTL_LIST_OUTPUT="$list_out" \
    MOCK_LAUNCHCTL_WRITE_LOG="$write_log" \
    "$r_launchd/utils/qmd/qmd-config" "$@" 2>&1
  )
}

echo "Test 16a: launchd schedules <resolved-qmd-binary> embed and verifies exit 0"
LAUNCHD_LOG_A="$WORK/launchd-a.log"
set +e
out_ld_a=$(run_launchd_config "$MOCK_LAUNCHD_QMD_BIN" "PID\tStatus\tLabel\n-\t0\tlocal.qmd.refresh.test\n" 0 0 "" "$LAUNCHD_LOG_A")
rc_ld_a=$?
set -e
plist_a="$HOME/Library/LaunchAgents/local.qmd.refresh.test.plist"
plist_a_content="$(cat "$plist_a" 2>/dev/null || true)"
lctl_log_a="$(cat "$LAUNCHCTL_LOG")"
assert_exit_code "launchd install exits 0" 0 "$rc_ld_a" "$out_ld_a"
assert_exists "launchd plist created" "$plist_a"
assert_contains "plist ProgramArguments[0] is resolved qmd binary" "$plist_a_content" "<string>$MOCK_LAUNCHD_QMD_BIN/qmd</string>"
assert_contains "plist ProgramArguments[1] is embed" "$plist_a_content" "<string>embed</string>"
assert_absent "plist does not reference qmd-refresh" "$plist_a_content" "qmd-refresh"
assert_contains "plist sets EnvironmentVariables PATH with qmd dir" "$plist_a_content" "$MOCK_LAUNCHD_QMD_BIN"
assert_contains "launchctl load called" "$lctl_log_a" "launchctl:load $plist_a"
assert_contains "launchctl kickstart called for gui/<uid>/<label>" "$lctl_log_a" "launchctl:kickstart -k gui/${TEST_UID}/local.qmd.refresh.test"
assert_contains "launchctl list called to inspect exit status" "$lctl_log_a" "launchctl:list"
assert_contains "prints verified success checkmark on exit 0" "$out_ld_a" "✓ daily refresh installed"
assert_absent "no TCC warning for unprotected qmd path" "$out_ld_a" "TCC"

echo "Test 16b: launchd warns when resolved qmd binary resides in macOS TCC-protected folders"
for tcc_rel in "Documents/bin" "Desktop/bin" "Downloads/bin" "Library/Mobile Documents/bin"; do
  tcc_dir="$HOME/$tcc_rel"
  mkdir -p "$tcc_dir"
  cp "$MOCK_QMD" "$tcc_dir/qmd"
  chmod +x "$tcc_dir/qmd"
  tcc_log="$WORK/launchd-tcc.log"
  set +e
  out_tcc=$(run_launchd_config "$tcc_dir" "PID\tStatus\tLabel\n-\t0\tlocal.qmd.refresh.test\n" 0 0 "" "$tcc_log")
  rc_tcc=$?
  set -e
  assert_exit_code "TCC path ($tcc_rel) does not abort qmd-config" 0 "$rc_tcc" "$out_tcc"
  assert_contains "TCC warning emitted for $tcc_rel" "$out_tcc" "TCC"
  assert_contains "TCC warning advises unprotected location for $tcc_rel" "$out_tcc" "Warning:"
done

SYM_TCC_BIN="$WORK/symlink-to-tcc-bin"
mkdir -p "$SYM_TCC_BIN"
ln -sf "$HOME/Documents/bin/qmd" "$SYM_TCC_BIN/qmd"
# Windows Git Bash (MSYS2) defaults to copying files on `ln -s` when native symlinks
# are unavailable; run the symlink-target assertion only when a real symlink was created.
if [ -L "$SYM_TCC_BIN/qmd" ]; then
  set +e
  out_sym_tcc=$(run_launchd_config "$SYM_TCC_BIN" "PID\tStatus\tLabel\n-\t0\tlocal.qmd.refresh.test\n" 0 0 "" "$WORK/launchd-sym.log")
  rc_sym_tcc=$?
  set -e
  assert_exit_code "symlink to TCC path does not abort qmd-config" 0 "$rc_sym_tcc" "$out_sym_tcc"
  assert_contains "TCC warning emitted for symlink pointing into ~/Documents" "$out_sym_tcc" "TCC"
else
  echo "  skip symlink TCC check (host filesystem did not create a POSIX symlink)"
fi

echo "Test 16c: launchd verification warns on exit 126 (TCC) and omits checkmark"
LAUNCHD_LOG_C="$WORK/launchd-c.log"
set +e
out_ld_c=$(run_launchd_config "$MOCK_LAUNCHD_QMD_BIN" "PID\tStatus\tLabel\n-\t126\tlocal.qmd.refresh.test\n" 0 0 "/bin/bash: Operation not permitted" "$LAUNCHD_LOG_C")
rc_ld_c=$?
set -e
assert_exit_code "exit 126 verification failure does not abort qmd-config" 0 "$rc_ld_c" "$out_ld_c"
assert_absent "omits success checkmark on exit 126" "$out_ld_c" "✓ daily refresh installed"
assert_contains "warns with exit code 126" "$out_ld_c" "126"
assert_contains "identifies macOS TCC protected-folder cause" "$out_ld_c" "TCC"
assert_contains "references refresh log path" "$out_ld_c" "$LAUNCHD_LOG_C"

echo "Test 16d: launchd verification warns on exit 1 without misdiagnosing TCC"
LAUNCHD_LOG_D="$WORK/launchd-d.log"
set +e
out_ld_d=$(run_launchd_config "$MOCK_LAUNCHD_QMD_BIN" "PID\tStatus\tLabel\n-\t1\tlocal.qmd.refresh.test\n" 0 0 "Error: embedding model weights not downloaded" "$LAUNCHD_LOG_D")
rc_ld_d=$?
set -e
assert_exit_code "exit 1 verification failure does not abort qmd-config" 0 "$rc_ld_d" "$out_ld_d"
assert_absent "omits success checkmark on exit 1" "$out_ld_d" "✓ daily refresh installed"
assert_contains "warns with exit code 1" "$out_ld_d" "exit 1"
assert_contains "suggests qmd pull for missing model weights" "$out_ld_d" "qmd pull"
assert_contains "references refresh log path on exit 1" "$out_ld_d" "$LAUNCHD_LOG_D"
assert_absent "does not misdiagnose exit 1 as TCC error" "$out_ld_d" "TCC"

echo "Test 16e: launchd load failure warns and skips kickstart"
LAUNCHD_LOG_E="$WORK/launchd-e.log"
set +e
out_ld_e=$(run_launchd_config "$MOCK_LAUNCHD_QMD_BIN" "PID\tStatus\tLabel\n" 1 0 "" "$LAUNCHD_LOG_E")
rc_ld_e=$?
set -e
lctl_log_e="$(cat "$LAUNCHCTL_LOG")"
assert_exit_code "launchctl load failure does not abort qmd-config" 0 "$rc_ld_e" "$out_ld_e"
assert_absent "omits success checkmark on load failure" "$out_ld_e" "✓ daily refresh installed"
assert_contains "warns that launchctl load failed" "$out_ld_e" "launchctl load failed"
assert_absent "does not kickstart when load failed" "$lctl_log_e" "launchctl:kickstart"

# ---- Test 17: Linux/BSD cron embed-only scheduling & deduplication ----------

echo "Test 17: Linux/BSD cron embed-only scheduling, deduplication, and removal"
MOCK_CRON_BIN="$WORK/mock-cron-bin"
CRONTAB_STATE="$WORK/mock-crontab.state"
CRONTAB_LIST_COUNTER="$WORK/mock-crontab.count"
mkdir -p "$MOCK_CRON_BIN"

cp "$MOCK_QMD" "$MOCK_CRON_BIN/qmd"
chmod +x "$MOCK_CRON_BIN/qmd"

cat > "$MOCK_CRON_BIN/crontab" <<'MOCK_EOF'
#!/usr/bin/env bash
if [ "${1:-}" = "-l" ]; then
  if [ -n "${MOCK_CRONTAB_SKIP_FIRST_LIST:-}" ] && [ ! -f "$MOCK_CRONTAB_LIST_COUNTER" ]; then
    : > "$MOCK_CRONTAB_LIST_COUNTER"
    echo "no crontab for user" >&2
    exit 1
  fi
  if [ -s "$MOCK_CRONTAB_STATE" ]; then
    cat "$MOCK_CRONTAB_STATE"
    exit 0
  else
    echo "no crontab for user" >&2
    exit 1
  fi
elif [ "${1:-}" = "-" ]; then
  if [ "${MOCK_CRONTAB_WRITE_RC:-0}" -ne 0 ]; then
    cat >/dev/null
    echo "crontab: permission denied" >&2
    exit "${MOCK_CRONTAB_WRITE_RC}"
  fi
  tmp_cron="$(mktemp "${MOCK_CRONTAB_STATE}.XXXXXX")"
  cat > "$tmp_cron"
  mv -f "$tmp_cron" "$MOCK_CRONTAB_STATE"
  exit 0
fi
exit 0
MOCK_EOF
chmod +x "$MOCK_CRON_BIN/crontab"

r_cron=$(make_repo cron-sched-repo "https://github.com/example-org/cron-app.git")

run_cron_config() { # skip_first write_rc [args...]
  local skip_first="$1" write_rc="$2"
  shift 2
  rm -f "$CRONTAB_LIST_COUNTER"
  (
    PATH="$MOCK_CRON_BIN:$OLD_PATH" \
    QMD_PLATFORM="Linux" \
    QMD_SCHEDULE_LABEL="local.qmd.refresh.test" \
    MOCK_CRONTAB_STATE="$CRONTAB_STATE" \
    MOCK_CRONTAB_LIST_COUNTER="$CRONTAB_LIST_COUNTER" \
    MOCK_CRONTAB_SKIP_FIRST_LIST="$skip_first" \
    MOCK_CRONTAB_WRITE_RC="$write_rc" \
    "$r_cron/utils/qmd/qmd-config" "$@" 2>&1
  )
}

echo "Test 17a: cron installs <resolved-qmd-binary> embed and preserves unrelated entries"
printf '%s\n' "0 3 * * * /usr/local/bin/unrelated-backup.sh" > "$CRONTAB_STATE"
set +e
out_cron_a=$(run_cron_config "" 0)
rc_cron_a=$?
set -e
cron_a="$(cat "$CRONTAB_STATE")"
assert_exit_code "cron install exits 0" 0 "$rc_cron_a" "$out_cron_a"
assert_contains "cron entry invokes resolved qmd embed with label" "$cron_a" "0 6 * * * PATH="
assert_contains "cron entry includes resolved qmd binary and embed" "$cron_a" "$MOCK_CRON_BIN/qmd embed # local.qmd.refresh.test"
assert_absent "cron entry does not reference qmd-refresh" "$cron_a" "qmd-refresh"
assert_contains "cron preserves unrelated entries" "$cron_a" "0 3 * * * /usr/local/bin/unrelated-backup.sh"
assert_contains "reports cron installation success" "$out_cron_a" "✓ daily refresh installed (06:00) in your crontab"

echo "Test 17b: cron install deduplicates legacy qmd-refresh and prior qmd embed lines"
cat > "$CRONTAB_STATE" <<'CRON_EOF'
0 3 * * * /usr/local/bin/unrelated-backup.sh
0 6 * * * PATH=/usr/bin /old/repo/scripts/qmd/qmd-refresh --quiet
0 6 * * * PATH=/usr/bin /old/bin/qmd embed # local.qmd.refresh.test
CRON_EOF
set +e
out_cron_b=$(run_cron_config "1" 0)
rc_cron_b=$?
set -e
cron_b="$(cat "$CRONTAB_STATE")"
qmd_line_count="$(printf '%s\n' "$cron_b" | grep -c 'qmd' || true)"
assert_exit_code "cron upgrade install exits 0" 0 "$rc_cron_b" "$out_cron_b"
assert_equals "cron upgrade leaves exactly one qmd entry" "1" "$qmd_line_count"
assert_contains "cron upgrade installs new embed line" "$cron_b" "$MOCK_CRON_BIN/qmd embed # local.qmd.refresh.test"
assert_absent "cron upgrade strips legacy qmd-refresh line" "$cron_b" "qmd-refresh"
assert_contains "cron upgrade preserves unrelated entry" "$cron_b" "0 3 * * * /usr/local/bin/unrelated-backup.sh"

echo "Test 17c: cron --remove-schedule removes new embed entry cleanly even when only entry"
printf '%s\n' "0 6 * * * PATH=/usr/bin $MOCK_CRON_BIN/qmd embed # local.qmd.refresh.test" > "$CRONTAB_STATE"
set +e
out_cron_c=$(run_cron_config "" 0 --remove-schedule)
rc_cron_c=$?
set -e
cron_c="$(cat "$CRONTAB_STATE")"
assert_exit_code "cron --remove-schedule exits 0 on sole entry" 0 "$rc_cron_c" "$out_cron_c"
assert_contains "reports cron removal" "$out_cron_c" "✓ daily refresh removed from your crontab"
assert_absent "new embed entry removed from crontab" "$cron_c" "local.qmd.refresh.test"

echo "Test 17d: cron --remove-schedule removes legacy qmd-refresh entry and preserves unrelated lines"
cat > "$CRONTAB_STATE" <<'CRON_EOF'
0 3 * * * /usr/local/bin/unrelated-backup.sh
0 6 * * * PATH=/usr/bin /old/repo/scripts/qmd/qmd-refresh --quiet
CRON_EOF
set +e
out_cron_d=$(run_cron_config "" 0 --remove-schedule)
rc_cron_d=$?
set -e
cron_d="$(cat "$CRONTAB_STATE")"
assert_exit_code "cron legacy --remove-schedule exits 0" 0 "$rc_cron_d" "$out_cron_d"
assert_absent "legacy qmd-refresh entry removed" "$cron_d" "qmd-refresh"
assert_contains "unrelated cron entry preserved" "$cron_d" "0 3 * * * /usr/local/bin/unrelated-backup.sh"

echo "Test 17e: cron write failure emits warning without printing checkmark"
: > "$CRONTAB_STATE"
set +e
out_cron_e=$(run_cron_config "" 1)
rc_cron_e=$?
set -e
assert_exit_code "crontab write failure does not abort qmd-config" 0 "$rc_cron_e" "$out_cron_e"
assert_absent "omits success checkmark on crontab failure" "$out_cron_e" "✓ daily refresh installed"
assert_contains "warns on crontab write failure" "$out_cron_e" "Warning:"

# ---- Test 18: launchd observed-health checks, repair, custom preservation & removal ----

echo "Test 18: launchd observed-health checks, repair, custom preservation, and removal"
PLIST_TEST="$HOME/Library/LaunchAgents/local.qmd.refresh.test.plist"
LAUNCHCTL_KS_FLAG="$WORK/launchctl-kickstarted.flag"

write_test_plist() { # program_arg0 [program_arg1] [extra_comment]
  local prog="$1" arg1="${2:-embed}" comment="${3:-}"
  mkdir -p "$(dirname "$PLIST_TEST")"
  cat > "$PLIST_TEST" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<!-- ${comment} -->
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>local.qmd.refresh.test</string>
  <key>ProgramArguments</key>
  <array>
    <string>${prog}</string>
    <string>${arg1}</string>
  </array>
</dict>
</plist>
PLIST
}

run_launchd_existing() { # list_before list_after plist_buddy_override [args...]
  local list_before="$1" list_after="$2" pb_override="$3"
  shift 3
  : > "$LAUNCHCTL_LOG"
  rm -f "$LAUNCHCTL_KS_FLAG"
  (
    PATH="$MOCK_LAUNCHD_QMD_BIN:$MOCK_LAUNCHD_TOOLS:$OLD_PATH" \
    QMD_PLATFORM="Darwin" \
    QMD_SCHEDULE_LABEL="local.qmd.refresh.test" \
    QMD_REFRESH_LOG="$WORK/launchd-p2.log" \
    QMD_PLIST_BUDDY="$pb_override" \
    MOCK_LAUNCHCTL_LOG="$LAUNCHCTL_LOG" \
    MOCK_LAUNCHCTL_LOAD_RC=0 \
    MOCK_LAUNCHCTL_KICKSTART_RC=0 \
    MOCK_LAUNCHCTL_LIST_OUTPUT="$list_before" \
    MOCK_LAUNCHCTL_KICKSTART_FLAG="$LAUNCHCTL_KS_FLAG" \
    MOCK_LAUNCHCTL_LIST_AFTER_KICKSTART="$list_after" \
    "$r_launchd/utils/qmd/qmd-config" "$@" 2>&1
  )
}

echo "Test 18a: missing launchd plist reports action=install in --dry-run"
rm -f "$PLIST_TEST"
out_18a=$(run_launchd_existing "PID\tStatus\tLabel\n" "" "" --dry-run)
assert_contains "missing plist dry-run reports action=install" "$out_18a" "SCHEDULE mechanism=launchd action=install"

echo "Test 18b: launchd plist with exit 126 triggers action=repair and reinstalls qmd embed"
write_test_plist "$MOCK_LAUNCHD_QMD_BIN/qmd" "--quiet" "broken-126"
out_18b_dry=$(run_launchd_existing "PID\tStatus\tLabel\n-\t126\tlocal.qmd.refresh.test\n" "" "" --dry-run)
assert_contains "exit 126 dry-run reports action=repair" "$out_18b_dry" "SCHEDULE mechanism=launchd action=repair"

set +e
out_18b=$(run_launchd_existing "PID\tStatus\tLabel\n-\t126\tlocal.qmd.refresh.test\n" "PID\tStatus\tLabel\n-\t0\tlocal.qmd.refresh.test\n" "")
rc_18b=$?
set -e
plist_18b="$(cat "$PLIST_TEST")"
assert_exit_code "launchd exit 126 repair exits 0" 0 "$rc_18b" "$out_18b"
assert_contains "launchd exit 126 prints repair notice" "$out_18b" "repairing"
assert_contains "launchd exit 126 repair verifies successfully" "$out_18b" "✓ daily refresh installed"
assert_contains "repaired plist schedules qmd embed" "$plist_18b" "<string>embed</string>"
assert_absent "repaired plist replaced broken-126 plist" "$plist_18b" "broken-126"

echo "Test 18c: launchd plist with missing or non-executable target triggers repair (PlistBuddy and awk)"
write_test_plist "/nonexistent/deleted/qmd-refresh" "--quiet" "missing-target"
out_18c_dry=$(run_launchd_existing "PID\tStatus\tLabel\n-\t-\tlocal.qmd.refresh.test\n" "" "" --dry-run)
assert_contains "missing target dry-run reports action=repair" "$out_18c_dry" "SCHEDULE mechanism=launchd action=repair"

out_18c_awk_dry=$(run_launchd_existing "PID\tStatus\tLabel\n-\t-\tlocal.qmd.refresh.test\n" "" "/nonexistent/PlistBuddy" --dry-run)
assert_contains "missing target dry-run with awk fallback reports action=repair" "$out_18c_awk_dry" "SCHEDULE mechanism=launchd action=repair"

# Avoid a `#!` shebang here: MSYS2 on Windows treats any file starting with `#!`
# as executable (`-x`) on NTFS even after `chmod -x`.
NONEXEC_BIN="$WORK/nonexec-qmd"
printf 'not an executable binary\n' > "$NONEXEC_BIN"
chmod -x "$NONEXEC_BIN"
write_test_plist "$NONEXEC_BIN" "embed" "nonexec-target"
set +e
out_18c_run=$(run_launchd_existing "PID\tStatus\tLabel\n" "PID\tStatus\tLabel\n-\t0\tlocal.qmd.refresh.test\n" "/nonexistent/PlistBuddy")
rc_18c_run=$?
set -e
assert_exit_code "non-executable target repair exits 0" 0 "$rc_18c_run" "$out_18c_run"
assert_contains "non-executable target triggers repair notice" "$out_18c_run" "repairing"
assert_contains "repaired plist points to resolved qmd binary" "$(cat "$PLIST_TEST")" "<string>$MOCK_LAUNCHD_QMD_BIN/qmd</string>"

echo "Test 18d: working custom launchd plist (with spaces in path) is preserved untouched"
CUSTOM_LD_DIR="$WORK/custom launchd bin"
mkdir -p "$CUSTOM_LD_DIR"
CUSTOM_LD_BIN="$CUSTOM_LD_DIR/my-custom-qmd"
printf '#!/usr/bin/env bash\nexit 0\n' > "$CUSTOM_LD_BIN"
chmod +x "$CUSTOM_LD_BIN"
write_test_plist "$CUSTOM_LD_BIN" "--my-custom-flag" "CUSTOM-USER-MARKER"

out_18d_dry_pb=$(run_launchd_existing "PID\tStatus\tLabel\n-\t0\tlocal.qmd.refresh.test\n" "" "" --dry-run)
assert_contains "working custom plist dry-run (PlistBuddy) reports already-installed" "$out_18d_dry_pb" "SCHEDULE mechanism=launchd action=already-installed"

out_18d_dry_awk=$(run_launchd_existing "PID\tStatus\tLabel\n-\t-\tlocal.qmd.refresh.test\n" "" "/nonexistent/PlistBuddy" --dry-run)
assert_contains "working custom plist dry-run (awk fallback, status -) reports already-installed" "$out_18d_dry_awk" "SCHEDULE mechanism=launchd action=already-installed"

set +e
out_18d_run=$(run_launchd_existing "PID\tStatus\tLabel\n-\t0\tlocal.qmd.refresh.test\n" "" "/nonexistent/PlistBuddy")
rc_18d_run=$?
set -e
plist_18d_after="$(cat "$PLIST_TEST")"
assert_exit_code "working custom plist run exits 0" 0 "$rc_18d_run" "$out_18d_run"
assert_contains "working custom plist prints already installed (unchanged)" "$out_18d_run" "✓ already installed (unchanged)"
assert_contains "working custom plist retains CUSTOM-USER-MARKER" "$plist_18d_after" "CUSTOM-USER-MARKER"
assert_contains "working custom plist retains custom executable path" "$plist_18d_after" "<string>$CUSTOM_LD_BIN</string>"

echo "Test 18e: --remove-schedule and --uninstall remove broken launchd plist"
write_test_plist "/nonexistent/deleted/qmd-refresh" "--quiet" "broken-remove"
set +e
out_18e_rm=$(run_launchd_existing "PID\tStatus\tLabel\n-\t126\tlocal.qmd.refresh.test\n" "" "" --remove-schedule)
rc_18e_rm=$?
set -e
assert_exit_code "broken launchd --remove-schedule exits 0" 0 "$rc_18e_rm" "$out_18e_rm"
assert_contains "broken launchd --remove-schedule removes schedule" "$out_18e_rm" "✓ daily refresh removed"
assert_absent "broken launchd --remove-schedule does not claim none installed" "$out_18e_rm" "none installed"
assert_absent "broken launchd plist deleted by --remove-schedule" "$PLIST_TEST"

write_test_plist "/nonexistent/deleted/qmd-refresh" "--quiet" "broken-uninstall"
set +e
out_18e_un=$(run_launchd_existing "PID\tStatus\tLabel\n-\t126\tlocal.qmd.refresh.test\n" "" "" --uninstall)
rc_18e_un=$?
set -e
assert_exit_code "broken launchd --uninstall exits 0" 0 "$rc_18e_un" "$out_18e_un"
assert_contains "broken launchd --uninstall removes schedule" "$out_18e_un" "✓ daily refresh removed"
assert_absent "broken launchd --uninstall does not claim none installed" "$out_18e_un" "none installed"
assert_absent "broken launchd plist deleted by --uninstall" "$PLIST_TEST"

# ---- Test 19: cron observed-health checks, repair, custom preservation & removal ----

echo "Test 19: cron observed-health checks, repair, custom preservation, and removal"

echo "Test 19a: broken cron entry pointing at deleted qmd-refresh triggers repair without duplicates"
cat > "$CRONTAB_STATE" <<'CRON_EOF'
0 3 * * * /usr/local/bin/unrelated-backup.sh
0 6 * * * PATH=/usr/bin /nonexistent/deleted-repo/scripts/qmd/qmd-refresh --quiet
CRON_EOF
out_19a_dry=$(run_cron_config "" 0 --dry-run)
assert_contains "broken cron dry-run reports action=repair" "$out_19a_dry" "SCHEDULE mechanism=cron action=repair"

set +e
out_19a=$(run_cron_config "" 0)
rc_19a=$?
set -e
cron_19a="$(cat "$CRONTAB_STATE")"
cron_19a_qmd_count="$(printf '%s\n' "$cron_19a" | grep -c 'qmd' || true)"
assert_exit_code "broken cron repair exits 0" 0 "$rc_19a" "$out_19a"
assert_contains "broken cron prints repair notice" "$out_19a" "repairing"
assert_equals "broken cron repair leaves exactly one qmd entry" "1" "$cron_19a_qmd_count"
assert_contains "broken cron repaired to resolved qmd embed" "$cron_19a" "$MOCK_CRON_BIN/qmd embed # local.qmd.refresh.test"
assert_absent "broken cron removed deleted qmd-refresh path" "$cron_19a" "deleted-repo"
assert_contains "broken cron preserved unrelated entry" "$cron_19a" "unrelated-backup.sh"

echo "Test 19b: working custom cron entry (including quoted path with spaces) is preserved untouched"
CUSTOM_CRON_DIR="$WORK/custom cron dir"
mkdir -p "$CUSTOM_CRON_DIR"
CUSTOM_CRON_BIN="$CUSTOM_CRON_DIR/my-qmd-refresh"
printf '#!/usr/bin/env bash\nexit 0\n' > "$CUSTOM_CRON_BIN"
chmod +x "$CUSTOM_CRON_BIN"
CUSTOM_CRON_LINE="0 6 * * * PATH=\"/usr/local/bin:/usr/bin\" \"${CUSTOM_CRON_BIN}\" --quiet # local.qmd.refresh.test"
printf '%s\n%s\n' "0 3 * * * /usr/local/bin/unrelated-backup.sh" "$CUSTOM_CRON_LINE" > "$CRONTAB_STATE"

out_19b_dry=$(run_cron_config "" 0 --dry-run)
assert_contains "working custom cron dry-run reports already-installed" "$out_19b_dry" "SCHEDULE mechanism=cron action=already-installed"

set +e
out_19b=$(run_cron_config "" 0)
rc_19b=$?
set -e
cron_19b="$(cat "$CRONTAB_STATE")"
assert_exit_code "working custom cron run exits 0" 0 "$rc_19b" "$out_19b"
assert_contains "working custom cron prints already installed (unchanged)" "$out_19b" "✓ already installed (unchanged)"
assert_contains "working custom cron entry untouched" "$cron_19b" "$CUSTOM_CRON_LINE"

echo "Test 19c: --remove-schedule and --uninstall remove broken cron entry"
cat > "$CRONTAB_STATE" <<'CRON_EOF'
0 3 * * * /usr/local/bin/unrelated-backup.sh
0 6 * * * PATH=/usr/bin /nonexistent/deleted-repo/scripts/qmd/qmd-refresh --quiet
CRON_EOF
set +e
out_19c_rm=$(run_cron_config "" 0 --remove-schedule)
rc_19c_rm=$?
set -e
cron_19c_rm="$(cat "$CRONTAB_STATE")"
assert_exit_code "broken cron --remove-schedule exits 0" 0 "$rc_19c_rm" "$out_19c_rm"
assert_contains "broken cron --remove-schedule reports removal" "$out_19c_rm" "✓ daily refresh removed from your crontab"
assert_absent "broken cron --remove-schedule does not claim none installed" "$out_19c_rm" "none installed"
assert_absent "broken cron entry removed by --remove-schedule" "$cron_19c_rm" "deleted-repo"
assert_contains "unrelated cron entry preserved by --remove-schedule" "$cron_19c_rm" "unrelated-backup.sh"

cat > "$CRONTAB_STATE" <<'CRON_EOF'
0 3 * * * /usr/local/bin/unrelated-backup.sh
0 6 * * * PATH=/usr/bin /nonexistent/deleted-repo/scripts/qmd/qmd-refresh --quiet
CRON_EOF
set +e
out_19c_un=$(run_cron_config "" 0 --uninstall)
rc_19c_un=$?
set -e
cron_19c_un="$(cat "$CRONTAB_STATE")"
assert_exit_code "broken cron --uninstall exits 0" 0 "$rc_19c_un" "$out_19c_un"
assert_contains "broken cron --uninstall reports removal" "$out_19c_un" "✓ daily refresh removed from your crontab"
assert_absent "broken cron --uninstall does not claim none installed" "$out_19c_un" "none installed"
assert_absent "broken cron entry removed by --uninstall" "$cron_19c_un" "deleted-repo"

# ---- Test 20: schtasks observed-health checks, repair & broken removal ------

echo "Test 20: Windows schtasks observed-health checks, repair, and broken removal"
cat > "$MOCK_WIN_BIN/schtasks" <<'MOCK_EOF'
#!/usr/bin/env bash
printf 'MSYS2_ARG_CONV_EXCL=%s ARGS=%s\n' "${MSYS2_ARG_CONV_EXCL:-<unset>}" "$*" >> "$MOCK_SCHTASKS_LOG"
sub="${1:-}"
case "$sub" in
  /query)
    rc="${MOCK_SCHTASKS_QUERY_RC:-1}"
    if [ "$rc" -eq 0 ] && [ -n "${MOCK_SCHTASKS_LAST_RESULT:-}" ]; then
      printf 'TaskName:      \\%s\r\n' "local.qmd.refresh.test"
      printf 'Last Result:   %s\r\n' "$MOCK_SCHTASKS_LAST_RESULT"
    fi
    exit "$rc"
    ;;
  /create)
    if [ "${MOCK_SCHTASKS_CREATE_RC:-0}" -ne 0 ]; then
      echo "ERROR: Access is denied." >&2
    fi
    exit "${MOCK_SCHTASKS_CREATE_RC:-0}"
    ;;
  /delete)
    if [ "${MOCK_SCHTASKS_DELETE_RC:-0}" -ne 0 ]; then
      echo "ERROR: The specified task name does not exist." >&2
    fi
    exit "${MOCK_SCHTASKS_DELETE_RC:-0}"
    ;;
  *)
    exit 0
    ;;
esac
MOCK_EOF
chmod +x "$MOCK_WIN_BIN/schtasks"

run_win_health_config() { # query_rc last_result [args...]
  local q_rc="$1" last_res="$2"
  shift 2
  : > "$SCHTASKS_LOG"
  (
    unset MSYS2_ARG_CONV_EXCL
    PATH="$MOCK_WIN_BIN:$OLD_PATH" \
    MOCK_FAKE_GIT_ROOT="$FAKE_GIT_ROOT" \
    MOCK_SCHTASKS_LOG="$SCHTASKS_LOG" \
    QMD_PLATFORM="MINGW64_NT-10.0" \
    QMD_SCHEDULE_LABEL="local.qmd.refresh.test" \
    MOCK_SCHTASKS_QUERY_RC="$q_rc" \
    MOCK_SCHTASKS_LAST_RESULT="$last_res" \
    MOCK_SCHTASKS_CREATE_RC=0 \
    MOCK_SCHTASKS_DELETE_RC=0 \
    "$r_win/utils/qmd/qmd-config" "$@" 2>&1
  )
}

echo "Test 20a: healthy schtasks (Last Result 0 and 267011 never-run) stay unchanged"
out_20a_zero=$(run_win_health_config 0 0 --dry-run)
assert_contains "schtasks Last Result 0 reports already-installed" "$out_20a_zero" "SCHEDULE mechanism=schtasks action=already-installed"

out_20a_never=$(run_win_health_config 0 267011 --dry-run)
assert_contains "schtasks Last Result 267011 (never run) reports already-installed" "$out_20a_never" "SCHEDULE mechanism=schtasks action=already-installed"

set +e
out_20a_run=$(run_win_health_config 0 0)
rc_20a_run=$?
set -e
sch_log_20a="$(cat "$SCHTASKS_LOG")"
assert_exit_code "healthy schtasks run exits 0" 0 "$rc_20a_run" "$out_20a_run"
assert_contains "healthy schtasks prints already installed (unchanged)" "$out_20a_run" "✓ already installed (unchanged)"
assert_absent "healthy schtasks does not invoke /create" "$sch_log_20a" "ARGS=/create"

echo "Test 20b: failing schtasks (Last Result 1) triggers action=repair and reinstalls"
out_20b_dry=$(run_win_health_config 0 1 --dry-run)
assert_contains "failing schtasks dry-run reports action=repair" "$out_20b_dry" "SCHEDULE mechanism=schtasks action=repair"

set +e
out_20b_run=$(run_win_health_config 0 1)
rc_20b_run=$?
set -e
sch_log_20b="$(cat "$SCHTASKS_LOG")"
assert_exit_code "failing schtasks repair exits 0" 0 "$rc_20b_run" "$out_20b_run"
assert_contains "failing schtasks prints repair notice" "$out_20b_run" "repairing"
assert_contains "failing schtasks repair invokes /create" "$sch_log_20b" "ARGS=/create /tn local.qmd.refresh.test"

echo "Test 20c: --remove-schedule and --uninstall remove failing schtasks task"
set +e
out_20c_rm=$(run_win_health_config 0 1 --remove-schedule)
rc_20c_rm=$?
set -e
sch_log_20c_rm="$(cat "$SCHTASKS_LOG")"
assert_exit_code "failing schtasks --remove-schedule exits 0" 0 "$rc_20c_rm" "$out_20c_rm"
assert_contains "failing schtasks --remove-schedule invokes /delete" "$sch_log_20c_rm" "ARGS=/delete /tn local.qmd.refresh.test /f"
assert_absent "failing schtasks --remove-schedule does not claim none installed" "$out_20c_rm" "none installed"

set +e
out_20c_un=$(run_win_health_config 0 1 --uninstall)
rc_20c_un=$?
set -e
sch_log_20c_un="$(cat "$SCHTASKS_LOG")"
assert_exit_code "failing schtasks --uninstall exits 0" 0 "$rc_20c_un" "$out_20c_un"
assert_contains "failing schtasks --uninstall invokes /delete" "$sch_log_20c_un" "ARGS=/delete /tn local.qmd.refresh.test /f"
assert_absent "failing schtasks --uninstall does not claim none installed" "$out_20c_un" "none installed"

# ---- Test 21: qmd-config surfaces pending embedding counts from qmd status --

echo "Test 21: qmd-config surfaces pending embedding counts from qmd status"
MOCK_STATUS_BIN="$WORK/mock-status-bin"
mkdir -p "$MOCK_STATUS_BIN"
cat > "$MOCK_STATUS_BIN/qmd" <<'MOCK_EOF'
#!/usr/bin/env bash
if [ "${1:-}" = "status" ]; then
  printf '%b\n' "${MOCK_QMD_STATUS_OUTPUT:-}"
  exit 0
fi
exit 0
MOCK_EOF
chmod +x "$MOCK_STATUS_BIN/qmd"

r_stat=$(make_repo status-pending-repo "https://github.com/example-org/status-app.git")

echo "Test 21a: warns clearly when qmd status reports pending embeddings"
set +e
out_21a=$(
  PATH="$MOCK_STATUS_BIN:$OLD_PATH" \
  QMD_REFRESH_LOG="$WORK/status-pending.log" \
  MOCK_QMD_STATUS_OUTPUT='QMD Status\nDocuments\n  Total: 25 files indexed\n  \033[33mPending:  9 need embedding\033[0m (run '\''qmd embed'\'')' \
  "$r_stat/utils/qmd/qmd-config" --no-schedule 2>&1
)
rc_21a=$?
set -e
assert_exit_code "qmd-config exits 0 with pending embeddings" 0 "$rc_21a" "$out_21a"
assert_contains "displays qmd status output verbatim" "$out_21a" "Total: 25 files indexed"
assert_contains "warns with pending embedding count 9" "$out_21a" "9 document(s) still pending embedding"
assert_contains "suggests qmd embed in pending warning" "$out_21a" "qmd embed"
assert_contains "references refresh log in pending warning" "$out_21a" "$WORK/status-pending.log"

echo "Test 21b: no pending warning when qmd status shows zero pending embeddings"
set +e
out_21b=$(
  PATH="$MOCK_STATUS_BIN:$OLD_PATH" \
  MOCK_QMD_STATUS_OUTPUT='QMD Status\nDocuments\n  Total: 25 files indexed\n  Vectors: 120 embedded' \
  "$r_stat/utils/qmd/qmd-config" --no-schedule 2>&1
)
rc_21b=$?
set -e
assert_exit_code "qmd-config exits 0 with zero pending embeddings" 0 "$rc_21b" "$out_21b"
assert_contains "displays qmd status output when zero pending" "$out_21b" "Vectors: 120 embedded"
assert_absent "no pending embedding warning when zero pending" "$out_21b" "still pending embedding"

# ---- summary ----------------------------------------------------------------

echo ""
echo "PASS=$PASS FAIL=$FAIL"
[ "$FAIL" -eq 0 ]
