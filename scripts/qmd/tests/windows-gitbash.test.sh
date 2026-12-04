#!/usr/bin/env bash
# windows-gitbash.test.sh — Live Windows Git Bash (MSYS2) integration tests.
#
# Empirically verifies the Windows-specific fixes from issue #70 against real
# Windows binaries (MSYS2 argument conversion with native node.exe, GNU mktemp,
# cygpath/bash.exe resolution, and real schtasks.exe registration, execution,
# and cleanup).
#
# On non-Windows hosts (macOS, Linux), this script prints a skip notice and
# exits 0 so it can be invoked safely in any environment.
#
# Run: bash scripts/qmd/tests/windows-gitbash.test.sh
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

case "$(uname -s)" in
  *MINGW*|*MSYS*|*CYGWIN*) ;;
  *)
    echo "Skipping Windows Git Bash integration tests on $(uname -s)."
    exit 0
    ;;
esac

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
QMD_CONFIG_SRC="$HERE/../qmd-config"
PRE_COMMIT_SRC="$HERE/../pre-commit-qmd"
WORK="$(cygpath -u "$(cygpath -w "$(mktemp -d)")")"
TEST_LABEL="local.qmd.refresh.ci.$$"

cleanup() {
  MSYS2_ARG_CONV_EXCL='*' schtasks /delete /tn "$TEST_LABEL" /f >/dev/null 2>&1 || true
  rm -rf "$WORK"
}
trap cleanup EXIT

export HOME="$WORK/fake-home"
mkdir -p "$HOME"

PASS=0
FAIL=0

source "$HERE/../../lib/assert.sh"

OLD_PATH="$PATH"

# ---- Test 1: Live MSYS2 path conversion with native Windows node.exe -------

echo "Test 1: Live MSYS2 path conversion (emit_context '/' vs collection add)"
SPY_JS="$WORK/spy-qmd.js"
SPY_LOG="$WORK/spy-qmd.log"
WIN_SPY_JS="$(cygpath -m "$SPY_JS")"
WIN_SPY_LOG="$(cygpath -m "$SPY_LOG")"

cat > "$SPY_JS" <<'JS_EOF'
const fs = require("fs");
const logFile = process.env.SPY_LOG_WIN;
const args = process.argv.slice(2);
fs.appendFileSync(logFile, JSON.stringify(args) + "\n");
process.exit(0);
JS_EOF

MOCK_NODE_BIN="$WORK/mock-node-bin"
mkdir -p "$MOCK_NODE_BIN"
cat > "$MOCK_NODE_BIN/qmd" <<MOCK_EOF
#!/usr/bin/env bash
exec node "$WIN_SPY_JS" "\$@"
MOCK_EOF
chmod +x "$MOCK_NODE_BIN/qmd"

r_msys="$WORK/win-msys-repo"
mkdir -p "$r_msys/kb/adr" "$r_msys/leap/scripts/qmd"
git -C "$r_msys" init -q
git -C "$r_msys" remote add origin "https://github.com/example-org/win-msys.git"
: > "$r_msys/kb/adr/adr-001__x.md"
cp "$QMD_CONFIG_SRC" "$r_msys/leap/scripts/qmd/qmd-config"
cp "$PRE_COMMIT_SRC" "$r_msys/leap/scripts/qmd/pre-commit-qmd"
chmod +x "$r_msys/leap/scripts/qmd/qmd-config" "$r_msys/leap/scripts/qmd/pre-commit-qmd"

set +e
out_msys=$(
  unset MSYS2_ARG_CONV_EXCL
  SPY_LOG_WIN="$WIN_SPY_LOG" \
  PATH="$MOCK_NODE_BIN:$OLD_PATH" \
  "$r_msys/leap/scripts/qmd/qmd-config" --repo-root "$r_msys" --no-schedule 2>&1
)
rc_msys=$?
set -e

spy_log_content="$(cat "$SPY_LOG" 2>/dev/null || true)"
assert_exit_code "qmd-config completes all 9 sections on Windows Git Bash" 0 "$rc_msys" "$out_msys"
assert_contains "native node.exe received literal '/' for root context" "$spy_log_content" '["context","add","/",'
assert_contains "native node.exe received qmd:// URI for collection context" "$spy_log_content" '["context","add","qmd://win-msys-adrs",'
assert_contains "Sections 6-9 ran (qmd update invoked)" "$spy_log_content" '["update"]'
assert_contains "Sections 6-9 ran (qmd embed invoked)" "$spy_log_content" '["embed"]'
assert_exists "pre-commit hook wired on Windows Git Bash" "$r_msys/.git/hooks/pre-commit"

# Confirm MSYS2 still converted --repo-root to a Windows drive path for collection add
col_has_win_path="false"
if printf '%s\n' "$spy_log_content" | grep -Eq '\["collection","add","[A-Za-z]:[/\\]'; then
  col_has_win_path="true"
fi
assert_true "qmd collection add received Windows-converted path from MSYS2" "$col_has_win_path"

# ---- Test 2: Live pre-commit-qmd under real Windows GNU mktemp -------------

echo "Test 2: Live pre-commit-qmd execution under Windows Git Bash GNU mktemp"
MOCK_HOOK_BIN="$WORK/mock-hook-bin"
MARKER_HOOK="$WORK/pre-commit.marker"
mkdir -p "$MOCK_HOOK_BIN"
cat > "$MOCK_HOOK_BIN/qmd" <<MOCK_EOF
#!/usr/bin/env bash
printf '%s\n' "\$*" >> "$MARKER_HOOK"
exit 0
MOCK_EOF
chmod +x "$MOCK_HOOK_BIN/qmd"

r_hook="$WORK/win-hook-repo"
mkdir -p "$r_hook"
git -C "$r_hook" init -q
printf '# windows test\n' > "$r_hook/README.md"
git -C "$r_hook" add README.md

set +e
out_hook=$(cd "$r_hook" && PATH="$MOCK_HOOK_BIN:$OLD_PATH" bash "$PRE_COMMIT_SRC" 2>&1)
rc_hook=$?
set -e

assert_exit_code "pre-commit-qmd exits 0 on Windows Git Bash" 0 "$rc_hook" "$out_hook"
assert_exists "pre-commit-qmd created marker via qmd update" "$MARKER_HOOK"
assert_contains "pre-commit-qmd invoked qmd update" "$(cat "$MARKER_HOOK" 2>/dev/null || true)" "update"
assert_contains "pre-commit-qmd reports index updated" "$out_hook" "qmd: index updated."

# ---- Test 3: Live schtasks registration, execution, and cleanup ------------

echo "Test 3: Live schtasks registration, execution, and removal (with spaces in path)"
MOCK_SCHED_BIN="$WORK/mock sched bin"
SCHED_MARKER="$WORK/schtasks-ran.marker"
mkdir -p "$MOCK_SCHED_BIN"
cat > "$MOCK_SCHED_BIN/qmd" <<MOCK_EOF
#!/usr/bin/env bash
if [ "\${1:-}" = "embed" ]; then
  printf 'RAN:%s\n' "\$*" > "$SCHED_MARKER"
fi
exit 0
MOCK_EOF
chmod +x "$MOCK_SCHED_BIN/qmd"

r_sched="$WORK/win repo with spaces"
mkdir -p "$r_sched/kb/adr" "$r_sched/utils/qmd"
git -C "$r_sched" init -q
git -C "$r_sched" remote add origin "https://github.com/example-org/win-sched.git"
: > "$r_sched/kb/adr/adr-001__x.md"
cp "$QMD_CONFIG_SRC" "$r_sched/utils/qmd/qmd-config"
chmod +x "$r_sched/utils/qmd/qmd-config"

set +e
out_sched=$(
  unset MSYS2_ARG_CONV_EXCL
  PATH="$MOCK_SCHED_BIN:$OLD_PATH" \
  QMD_SCHEDULE_LABEL="$TEST_LABEL" \
  "$r_sched/utils/qmd/qmd-config" 2>&1
)
rc_sched=$?
set -e

assert_exit_code "qmd-config installs Windows scheduled task cleanly" 0 "$rc_sched" "$out_sched"
assert_contains "reports Windows Task Scheduler installation" "$out_sched" "daily refresh installed (06:00) in Windows Task Scheduler"

set +e
query_out="$(MSYS2_ARG_CONV_EXCL='*' schtasks /query /tn "$TEST_LABEL" /fo LIST /v 2>&1)"
query_rc=$?
set -e

assert_exit_code "schtasks /query finds registered task" 0 "$query_rc" "$query_out"
task_to_run="$(printf '%s\n' "$query_out" | sed -n 's/^Task To Run:[[:space:]]*//p' | head -n 1 | tr -d '\r')"
assert_contains "registered Task To Run invokes bash.exe" "$task_to_run" "bash.exe"
assert_contains "registered Task To Run uses -l login flag" "$task_to_run" " -l "
assert_contains "registered Task To Run invokes qmd embed" "$task_to_run" 'qmd" embed'
assert_absent "registered Task To Run does not invoke qmd-refresh" "$task_to_run" "qmd-refresh"
assert_absent "registered Task To Run does not use powershell.exe" "$task_to_run" "powershell.exe"

# Clear any marker written by Section 9's interactive qmd embed before running via Task Scheduler
rm -f "$SCHED_MARKER"

# Run the registered task via Task Scheduler and wait for the marker file
set +e
run_out="$(MSYS2_ARG_CONV_EXCL='*' schtasks /run /tn "$TEST_LABEL" 2>&1)"
run_rc=$?
set -e
assert_exit_code "schtasks /run triggers registered task" 0 "$run_rc" "$run_out"

waited=0
while [ ! -f "$SCHED_MARKER" ] && [ "$waited" -lt 30 ]; do
  sleep 0.5
  waited=$((waited + 1))
done

if [ ! -f "$SCHED_MARKER" ]; then
  echo "  [diag] Task Scheduler status after wait:"
  MSYS2_ARG_CONV_EXCL='*' schtasks /query /tn "$TEST_LABEL" /fo LIST /v 2>&1 || true
fi

assert_exists "scheduled task execution created marker file" "$SCHED_MARKER"
assert_equals "scheduled task passed embed to spaced qmd binary" "RAN:embed" "$(cat "$SCHED_MARKER" 2>/dev/null || true)"

# Remove scheduled task via qmd-config --remove-schedule
set +e
out_rm=$(
  unset MSYS2_ARG_CONV_EXCL
  PATH="$MOCK_SCHED_BIN:$OLD_PATH" \
  QMD_SCHEDULE_LABEL="$TEST_LABEL" \
  "$r_sched/utils/qmd/qmd-config" --remove-schedule 2>&1
)
rc_rm=$?
set -e

assert_exit_code "qmd-config --remove-schedule exits 0" 0 "$rc_rm" "$out_rm"
assert_contains "reports Windows Task Scheduler removal" "$out_rm" "daily refresh removed from Windows Task Scheduler"

set +e
MSYS2_ARG_CONV_EXCL='*' schtasks /query /tn "$TEST_LABEL" >/dev/null 2>&1
post_rm_rc=$?
set -e
task_deleted="false"
if [ "$post_rm_rc" -ne 0 ]; then
  task_deleted="true"
fi
assert_true "scheduled task no longer exists after --remove-schedule" "$task_deleted"

# ---- summary ---------------------------------------------------------------

echo ""
echo "PASS=$PASS FAIL=$FAIL"
[ "$FAIL" -eq 0 ]
