#!/usr/bin/env bash
# pre-commit-qmd.test.sh — Behavioral verification for scripts/qmd/pre-commit-qmd.
#
# Verifies portable mktemp usage (including GNU mktemp strictness where XXXXXX
# is mandatory), index refresh execution when markdown files are staged,
# temporary log cleanup on success, preserved diagnostic log reporting on
# failure, skipping when no markdown is staged, and non-silent stderr warnings
# when mktemp fails.
#
# Run: bash scripts/qmd/tests/pre-commit-qmd.test.sh   (expects PASS=N FAIL=0)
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
HOOK_SCRIPT="$HERE/../pre-commit-qmd"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

PASS=0
FAIL=0

source "$HERE/../../lib/assert.sh"

OLD_PATH="$PATH"
REAL_MKTEMP="$(command -v mktemp)"

# make_staged_repo <name> <filename>
make_staged_repo() {
  local name="$1" file="$2"
  local repo="$WORK/$name"
  mkdir -p "$repo"
  git -C "$repo" init -q
  printf '# test\n' > "$repo/$file"
  git -C "$repo" add "$file"
  printf '%s' "$repo"
}

# ---- Test 1: staged .md runs qmd update and cleans up temp log -------------

echo "Test 1: staged .md file invokes qmd update and removes temp log on success"
MOCK_OK_BIN="$WORK/mock-ok-bin"
mkdir -p "$MOCK_OK_BIN"
MARKER_OK="$WORK/qmd-ok.marker"
cat > "$MOCK_OK_BIN/qmd" <<MOCK_EOF
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$MARKER_OK"
echo "updated ok"
exit 0
MOCK_EOF
chmod +x "$MOCK_OK_BIN/qmd"

TMP_OK="$WORK/tmp-ok"
mkdir -p "$TMP_OK"
r1="$(make_staged_repo repo-ok "README.md")"

set +e
out1=$(cd "$r1" && TMPDIR="${TMP_OK}/" PATH="$MOCK_OK_BIN:$OLD_PATH" bash "$HOOK_SCRIPT" 2>&1)
rc1=$?
set -e

assert_exit_code "hook exits 0 on success" 0 "$rc1" "$out1"
assert_exists "qmd update marker created" "$MARKER_OK"
assert_equals "qmd called with update" "update" "$(cat "$MARKER_OK" 2>/dev/null || true)"
assert_contains "prints index updated" "$out1" "qmd: index updated."
leftover_ok="$(ls -A "$TMP_OK" 2>/dev/null || true)"
assert_equals "temp log cleaned up on success" "" "$leftover_ok"

# ---- Test 2: GNU-strict mktemp template compatibility ----------------------

echo "Test 2: mktemp call satisfies GNU mktemp (requires XXXXXX, no bare -t)"
MOCK_GNU_BIN="$WORK/mock-gnu-bin"
mkdir -p "$MOCK_GNU_BIN"
MARKER_GNU="$WORK/qmd-gnu.marker"
MKTEMP_ARGS_LOG="$WORK/mktemp-args.log"

cat > "$MOCK_GNU_BIN/qmd" <<MOCK_EOF
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$MARKER_GNU"
exit 0
MOCK_EOF
chmod +x "$MOCK_GNU_BIN/qmd"

# Enforce GNU mktemp semantics on all platforms (including macOS BSD mktemp):
# GNU mktemp rejects 'mktemp -t prefix' when no template contains XXXXXX.
cat > "$MOCK_GNU_BIN/mktemp" <<MOCK_EOF
#!/usr/bin/env bash
printf '%s\n' "\$*" >> "$MKTEMP_ARGS_LOG"
has_template=false
for arg in "\$@"; do
  case "\$arg" in
    *XXXXXX*) has_template=true ;;
  esac
done
if [ "\$has_template" != true ]; then
  echo "mktemp: too few X's in template" >&2
  exit 1
fi
exec "$REAL_MKTEMP" "\$@"
MOCK_EOF
chmod +x "$MOCK_GNU_BIN/mktemp"

TMP_GNU="$WORK/tmp-gnu"
mkdir -p "$TMP_GNU"
r2="$(make_staged_repo repo-gnu "docs.md")"

set +e
out2=$(cd "$r2" && TMPDIR="$TMP_GNU" PATH="$MOCK_GNU_BIN:$OLD_PATH" bash "$HOOK_SCRIPT" 2>&1)
rc2=$?
set -e

assert_exit_code "hook exits 0 under GNU-strict mktemp" 0 "$rc2" "$out2"
assert_exists "qmd update actually ran under GNU-strict mktemp" "$MARKER_GNU"
assert_contains "reports index updated under GNU-strict mktemp" "$out2" "qmd: index updated."
assert_contains "mktemp received XXXXXX template" "$(cat "$MKTEMP_ARGS_LOG" 2>/dev/null || true)" "qmd-precommit.XXXXXX"

# ---- Test 3: qmd update failure preserves log and exits 0 ------------------

echo "Test 3: qmd update failure preserves log, reports details on stderr, exits 0"
MOCK_FAIL_BIN="$WORK/mock-fail-bin"
mkdir -p "$MOCK_FAIL_BIN"
cat > "$MOCK_FAIL_BIN/qmd" <<'MOCK_EOF'
#!/usr/bin/env bash
echo "simulated qmd index error"
exit 1
MOCK_EOF
chmod +x "$MOCK_FAIL_BIN/qmd"

TMP_FAIL="$WORK/tmp-fail"
mkdir -p "$TMP_FAIL"
r3="$(make_staged_repo repo-fail "guide.md")"

set +e
out3_err="$WORK/test3.stderr"
out3_std=$(cd "$r3" && TMPDIR="$TMP_FAIL" PATH="$MOCK_FAIL_BIN:$OLD_PATH" bash "$HOOK_SCRIPT" 2>"$out3_err")
rc3=$?
set -e
err3="$(cat "$out3_err")"

assert_exit_code "hook remains non-blocking (exit 0) on qmd failure" 0 "$rc3" "$err3"
assert_contains "stderr reports skipped index update" "$err3" "qmd: index update skipped"
assert_contains "stderr reports log details path" "$err3" "details:"

preserved_log="$(printf '%s\n' "$err3" | sed -n 's/.*details:[[:space:]]*//p' | head -n 1)"
assert_exists "preserved failure log exists" "$preserved_log"
assert_contains "preserved log contains qmd failure output" "$(cat "$preserved_log" 2>/dev/null || true)" "simulated qmd index error"

# ---- Test 4: no .md file staged skips immediately --------------------------

echo "Test 4: skips cleanly when no .md file is staged"
MARKER_SKIP="$WORK/qmd-skip.marker"
MOCK_SKIP_BIN="$WORK/mock-skip-bin"
mkdir -p "$MOCK_SKIP_BIN"
cat > "$MOCK_SKIP_BIN/qmd" <<MOCK_EOF
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$MARKER_SKIP"
exit 0
MOCK_EOF
chmod +x "$MOCK_SKIP_BIN/qmd"

r4="$(make_staged_repo repo-skip "notes.txt")"

set +e
out4=$(cd "$r4" && PATH="$MOCK_SKIP_BIN:$OLD_PATH" bash "$HOOK_SCRIPT" 2>&1)
rc4=$?
set -e

assert_exit_code "hook exits 0 when no markdown staged" 0 "$rc4" "$out4"
assert_absent "qmd was not invoked for non-markdown commit" "$MARKER_SKIP"

# ---- Test 5: mktemp failure emits stderr warning and exits 0 ---------------

echo "Test 5: mktemp failure warns on stderr instead of silently no-oping"
MOCK_BAD_MKTEMP_BIN="$WORK/mock-bad-mktemp-bin"
mkdir -p "$MOCK_BAD_MKTEMP_BIN"
MARKER_BAD="$WORK/qmd-bad-mktemp.marker"

cat > "$MOCK_BAD_MKTEMP_BIN/qmd" <<MOCK_EOF
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$MARKER_BAD"
exit 0
MOCK_EOF
chmod +x "$MOCK_BAD_MKTEMP_BIN/qmd"

cat > "$MOCK_BAD_MKTEMP_BIN/mktemp" <<'MOCK_EOF'
#!/usr/bin/env bash
echo "mktemp: simulated failure" >&2
exit 1
MOCK_EOF
chmod +x "$MOCK_BAD_MKTEMP_BIN/mktemp"

r5="$(make_staged_repo repo-bad-mktemp "readme.md")"

set +e
out5_err="$WORK/test5.stderr"
out5_std=$(cd "$r5" && PATH="$MOCK_BAD_MKTEMP_BIN:$OLD_PATH" bash "$HOOK_SCRIPT" 2>"$out5_err")
rc5=$?
set -e
err5="$(cat "$out5_err")"

assert_exit_code "hook exits 0 even when mktemp fails" 0 "$rc5" "$err5"
assert_absent "qmd not invoked when temp log cannot be created" "$MARKER_BAD"
assert_contains "stderr emits diagnostic warning on mktemp failure" "$err5" "failed to create temporary log file"

# ---- Test 6: TMPDIR unset falls back cleanly to /tmp -----------------------

echo "Test 6: TMPDIR unset falls back cleanly to /tmp"
MARKER_NOTMP="$WORK/qmd-notmp.marker"
MOCK_NOTMP_BIN="$WORK/mock-notmp-bin"
mkdir -p "$MOCK_NOTMP_BIN"
cat > "$MOCK_NOTMP_BIN/qmd" <<MOCK_EOF
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$MARKER_NOTMP"
exit 0
MOCK_EOF
chmod +x "$MOCK_NOTMP_BIN/qmd"

r6="$(make_staged_repo repo-notmp "index.md")"

set +e
out6=$(
  unset TMPDIR
  cd "$r6" && PATH="$MOCK_NOTMP_BIN:$OLD_PATH" bash "$HOOK_SCRIPT" 2>&1
)
rc6=$?
set -e

assert_exit_code "hook exits 0 when TMPDIR is unset" 0 "$rc6" "$out6"
assert_exists "qmd update ran when TMPDIR is unset" "$MARKER_NOTMP"

# ---- summary ---------------------------------------------------------------

echo ""
echo "PASS=$PASS FAIL=$FAIL"
[ "$FAIL" -eq 0 ]
