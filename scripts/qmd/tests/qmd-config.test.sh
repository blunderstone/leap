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
rp="$(cd "$r" && pwd -P)"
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
r_msys_real="$(cd "$r_msys" && pwd -P)"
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
MOCK_WIN_BIN="$WORK/mock-win-bin"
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
r_win_script_dir="$(cd "$r_win/utils/qmd" && pwd)"

echo "Test 14a: install_schedule uses Git bash.exe -lc and MSYS2_ARG_CONV_EXCL=*"
: > "$SCHTASKS_LOG"
set +e
out_win_install=$(
  unset MSYS2_ARG_CONV_EXCL
  PATH="$MOCK_WIN_BIN:$OLD_PATH" \
  MOCK_FAKE_GIT_ROOT="$FAKE_GIT_ROOT" \
  MOCK_SCHTASKS_LOG="$SCHTASKS_LOG" \
  QMD_PLATFORM="MINGW64_NT-10.0" \
  QMD_SCHEDULE_LABEL="local.qmd.refresh.test" \
  MOCK_SCHTASKS_QUERY_RC=1 \
  MOCK_SCHTASKS_CREATE_RC=0 \
  "$r_win/utils/qmd/qmd-config" 2>&1
)
rc_win_install=$?
set -e
sch_log_install="$(cat "$SCHTASKS_LOG")"
assert_exit_code "Windows install_schedule exits 0" 0 "$rc_win_install" "$out_win_install"
assert_contains "schtasks /query receives MSYS2_ARG_CONV_EXCL=*" "$sch_log_install" "MSYS2_ARG_CONV_EXCL=* ARGS=/query /tn local.qmd.refresh.test"
assert_contains "schtasks /create receives MSYS2_ARG_CONV_EXCL=*" "$sch_log_install" "MSYS2_ARG_CONV_EXCL=* ARGS=/create /tn local.qmd.refresh.test"
assert_contains "schtasks /tr invokes Git bash.exe -lc" "$sch_log_install" '"C:\Program Files\Git\bin\bash.exe" -lc'
assert_contains "schtasks /tr single-quotes spaced qmd-refresh path" "$sch_log_install" "'$r_win_script_dir/qmd-refresh' --quiet"
assert_absent "schtasks /tr no longer uses powershell.exe" "$sch_log_install" "powershell.exe"
assert_contains "reports Windows Task Scheduler installation" "$out_win_install" "daily refresh installed (06:00) in Windows Task Scheduler"

echo "Test 14b: --remove-schedule guards schtasks /delete with MSYS2_ARG_CONV_EXCL=*"
: > "$SCHTASKS_LOG"
set +e
out_win_remove=$(
  unset MSYS2_ARG_CONV_EXCL
  PATH="$MOCK_WIN_BIN:$OLD_PATH" \
  MOCK_FAKE_GIT_ROOT="$FAKE_GIT_ROOT" \
  MOCK_SCHTASKS_LOG="$SCHTASKS_LOG" \
  QMD_PLATFORM="MINGW64_NT-10.0" \
  QMD_SCHEDULE_LABEL="local.qmd.refresh.test" \
  MOCK_SCHTASKS_QUERY_RC=0 \
  MOCK_SCHTASKS_DELETE_RC=0 \
  "$r_win/utils/qmd/qmd-config" --remove-schedule 2>&1
)
rc_win_remove=$?
set -e
sch_log_remove="$(cat "$SCHTASKS_LOG")"
assert_exit_code "Windows --remove-schedule exits 0" 0 "$rc_win_remove" "$out_win_remove"
assert_contains "schtasks /delete receives MSYS2_ARG_CONV_EXCL=*" "$sch_log_remove" "MSYS2_ARG_CONV_EXCL=* ARGS=/delete /tn local.qmd.refresh.test /f"
assert_contains "reports Windows Task Scheduler removal" "$out_win_remove" "daily refresh removed from Windows Task Scheduler"

echo "Test 14c: schtasks failure surfaces stderr warning on install and remove"
: > "$SCHTASKS_LOG"
set +e
out_win_fail_install=$(
  unset MSYS2_ARG_CONV_EXCL
  PATH="$MOCK_WIN_BIN:$OLD_PATH" \
  MOCK_FAKE_GIT_ROOT="$FAKE_GIT_ROOT" \
  MOCK_SCHTASKS_LOG="$SCHTASKS_LOG" \
  QMD_PLATFORM="MINGW64_NT-10.0" \
  QMD_SCHEDULE_LABEL="local.qmd.refresh.test" \
  MOCK_SCHTASKS_QUERY_RC=1 \
  MOCK_SCHTASKS_CREATE_RC=1 \
  "$r_win/utils/qmd/qmd-config" 2>&1
)
rc_win_fail_install=$?
set -e
assert_exit_code "install_schedule failure does not abort qmd-config" 0 "$rc_win_fail_install" "$out_win_fail_install"
assert_contains "install_schedule warns on schtasks failure" "$out_win_fail_install" "Warning: failed to install Windows scheduled task"
assert_contains "install_schedule includes schtasks error detail" "$out_win_fail_install" "Access is denied"

: > "$SCHTASKS_LOG"
set +e
out_win_fail_remove=$(
  unset MSYS2_ARG_CONV_EXCL
  PATH="$MOCK_WIN_BIN:$OLD_PATH" \
  MOCK_FAKE_GIT_ROOT="$FAKE_GIT_ROOT" \
  MOCK_SCHTASKS_LOG="$SCHTASKS_LOG" \
  QMD_PLATFORM="MINGW64_NT-10.0" \
  QMD_SCHEDULE_LABEL="local.qmd.refresh.test" \
  MOCK_SCHTASKS_QUERY_RC=0 \
  MOCK_SCHTASKS_DELETE_RC=1 \
  "$r_win/utils/qmd/qmd-config" --remove-schedule 2>&1
)
rc_win_fail_remove=$?
set -e
assert_exit_code "remove_schedule failure does not abort qmd-config" 0 "$rc_win_fail_remove" "$out_win_fail_remove"
assert_contains "remove_schedule warns on schtasks failure" "$out_win_fail_remove" "Warning: failed to remove Windows scheduled task"

echo "Test 14d: Windows --dry-run reports schtasks mechanism and guards /query"
: > "$SCHTASKS_LOG"
out_win_dry=$(
  unset MSYS2_ARG_CONV_EXCL
  PATH="$MOCK_WIN_BIN:$OLD_PATH" \
  MOCK_FAKE_GIT_ROOT="$FAKE_GIT_ROOT" \
  MOCK_SCHTASKS_LOG="$SCHTASKS_LOG" \
  QMD_PLATFORM="MINGW64_NT-10.0" \
  QMD_SCHEDULE_LABEL="local.qmd.refresh.test" \
  MOCK_SCHTASKS_QUERY_RC=1 \
  "$r_win/utils/qmd/qmd-config" --dry-run 2>&1
)
sch_log_dry="$(cat "$SCHTASKS_LOG")"
assert_contains "Windows dry-run resolves to schtasks" "$out_win_dry" "SCHEDULE mechanism=schtasks action=install"
assert_contains "Windows dry-run /query uses MSYS2_ARG_CONV_EXCL=*" "$sch_log_dry" "MSYS2_ARG_CONV_EXCL=* ARGS=/query /tn local.qmd.refresh.test"

export PATH="$OLD_PATH"

# ---- summary ----------------------------------------------------------------

echo ""
echo "PASS=$PASS FAIL=$FAIL"
[ "$FAIL" -eq 0 ]
