#!/usr/bin/env bash
# test_setup_flags.sh — Behavioral verification for non-interactive setup-leap.sh flags.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$HERE/../.."

PASS=0
FAIL=0

# Sourcing assertion helpers
source "$(dirname "${BASH_SOURCE[0]}")/../lib/assert.sh"

# Create temp workspace
TEMP_DIR=$(mktemp -d)
trap 'rm -rf "$TEMP_DIR"' EXIT

echo "Created temp workspace at $TEMP_DIR"

cd "$TEMP_DIR"
git init -q
git config user.name "Test User"
git config user.email "test@example.com"

# Replicate structures
mkdir -p scripts/qmd
cp "$ROOT/scripts/setup-leap.sh" scripts/
cp "$ROOT/scripts/install-skills.py" scripts/
cp -r "$ROOT/.skills" .skills
cp -r "$ROOT/scripts/qmd" scripts/

# Test 1: Help flag
echo "Testing setup-leap.sh --help..."
set +e
out=$(bash scripts/setup-leap.sh --help 2>&1)
code=$?
set -e
assert_exit_code "--help exits with 0" 0 "$code"
if [[ "$out" =~ "Usage:" ]] && [[ "$out" =~ "--yes" ]]; then
  PASS=$((PASS+1))
  echo "  ok   --help output contains Usage and --yes"
else
  FAIL=$((FAIL+1))
  echo "  FAIL --help output missing key sections: $out"
fi
assert_contains "--help output documents --agy" "$out" "--agy"

# Test 2: Non-interactive --no mode (rejects everything)
echo "Testing setup-leap.sh --no (non-interactive, stdin from /dev/null)..."
set +e
# Run with stdin redirected to /dev/null to guarantee it cannot read from terminal
out=$(bash scripts/setup-leap.sh --no < /dev/null 2>&1)
code=$?
set -e
assert_exit_code "--no exits with 0" 0 "$code"
assert_not_exists "CLAUDE.md" "CLAUDE.md"
assert_not_exists "GEMINI.md" "GEMINI.md"
assert_not_exists ".cursorrules" ".cursorrules"

# Test 3: Selective component non-interactive mode
echo "Testing selective setup-leap.sh --no --claude --gemini (stdin from /dev/null)..."
# Clean up files if any
rm -f CLAUDE.md GEMINI.md .cursorrules
set +e
out=$(bash scripts/setup-leap.sh --no --claude --gemini < /dev/null 2>&1)
code=$?
set -e
assert_exit_code "Selective override exits with 0" 0 "$code"
assert_exists "CLAUDE.md" "CLAUDE.md"
assert_exists "GEMINI.md" "GEMINI.md"
assert_not_exists ".cursorrules" ".cursorrules"

# Test 4: --qmd flag passes --remove-legacy to qmd-config
echo "Testing setup-leap.sh --qmd passes --remove-legacy..."
# Create a spy qmd-config in the sandboxed workspace's scripts/qmd directory
rm -f qmd_args.log
cat > scripts/qmd/qmd-config << 'EOF'
#!/usr/bin/env bash
echo "$@" > qmd_args.log
exit 0
EOF
chmod +x scripts/qmd/qmd-config

set +e
out=$(bash scripts/setup-leap.sh --yes --qmd < /dev/null 2>&1)
code=$?
set -e
assert_exit_code "Setup with --qmd exits with 0" 0 "$code"
assert_exists "qmd_args.log" "qmd_args.log"
assert_contains "qmd-config was invoked with --remove-legacy" "$(cat qmd_args.log)" "--remove-legacy"

# Test 5: Interactive default behavior (pressing Enter defaults to "yes" for standard options)
echo "Testing setup-leap.sh interactive defaults (piping empty input)..."
# Clean up files first
rm -f CLAUDE.md GEMINI.md .cursorrules .github/copilot-instructions.md .gitignore .git/hooks/pre-commit
# Create an empty .gitignore and pre-commit hook destination directory
touch .gitignore
mkdir -p .git/hooks

set +e
# Disable pipefail temporarily because yes "" will receive SIGPIPE (141) when setup-leap.sh exits
set +o pipefail
out=$(yes "" | bash scripts/setup-leap.sh 2>&1)
code=$?
set -o pipefail
set -e

assert_exit_code "Interactive setup with empty input exits with 0" 0 "$code"
assert_exists "CLAUDE.md" "CLAUDE.md"
assert_exists "GEMINI.md" "GEMINI.md"
assert_exists ".cursorrules" ".cursorrules"
assert_exists ".github/copilot-instructions.md" ".github/copilot-instructions.md"

# Test 6: Non-interactive username configuration via LEAP_USER env var
echo "Testing setup-leap.sh username config via LEAP_USER env var (non-interactive)..."
git config --unset leap.user || true
set +e
out=$(LEAP_USER="Env_User.123!" bash scripts/setup-leap.sh --yes < /dev/null 2>&1)
code=$?
set -e
assert_exit_code "Setup exits with 0 under LEAP_USER" 0 "$code"
cfg_user=$(git config leap.user || echo "")
assert_equals "Saves sanitized LEAP_USER in git config" "env_user.123" "$cfg_user"

# Test 7: Propose smart default from existing directory when no git config is set
echo "Testing setup-leap.sh smart default detection..."
git config --unset leap.user || true
# Create a single user directory in kb/feature/
mkdir -p kb/feature/smartuser
set +e
out=$(bash scripts/setup-leap.sh --yes < /dev/null 2>&1)
code=$?
set -e
assert_exit_code "Setup exits with 0" 0 "$code"
cfg_user=$(git config leap.user || echo "")
assert_equals "Resolves smart default from existing folder" "smartuser" "$cfg_user"
rm -rf kb/feature/smartuser

# Test 8: Interactive prompt for username
echo "Testing setup-leap.sh interactive username prompt (entering custom username)..."
git config --unset leap.user || true
set +o pipefail
out=$((echo "custom.User_7"; yes "") | bash scripts/setup-leap.sh 2>&1)
code=$?
set -o pipefail
set -e
assert_exit_code "Interactive setup with custom username exits with 0" 0 "$code"
cfg_user=$(git config leap.user || echo "")
assert_equals "Saves sanitized custom username from interactive prompt" "custom.user_7" "$cfg_user"

# Test 9: --no --gemini --skills projects both .gemini/skills/ and .agents/skills/
echo "Testing setup-leap.sh --no --gemini --skills projects both gemini and agy skills..."
rm -rf CLAUDE.md GEMINI.md .cursorrules .gemini .agents .claude .cursor .windsurf .aider
set +e
out=$(bash scripts/setup-leap.sh --no --gemini --skills < /dev/null 2>&1)
code=$?
set -e
assert_exit_code "--no --gemini --skills exits with 0" 0 "$code" "$out"
assert_exists "GEMINI.md" "GEMINI.md"
assert_absent "CLAUDE.md" "CLAUDE.md"
assert_absent ".cursorrules" ".cursorrules"
assert_exists ".gemini/skills/leap-start/SKILL.md" ".gemini/skills/leap-start/SKILL.md"
assert_exists ".agents/skills/leap-start/SKILL.md" ".agents/skills/leap-start/SKILL.md"
gemini_rel_symlink="false"
if [ -L ".gemini/skills/leap-start/SKILL.md" ] && [[ "$(readlink ".gemini/skills/leap-start/SKILL.md")" != /* ]]; then
  gemini_rel_symlink="true"
fi
assert_true ".gemini/skills/leap-start/SKILL.md is a relative symlink" "$gemini_rel_symlink"
agy_rel_symlink="false"
if [ -L ".agents/skills/leap-start/SKILL.md" ] && [[ "$(readlink ".agents/skills/leap-start/SKILL.md")" != /* ]]; then
  agy_rel_symlink="true"
fi
assert_true ".agents/skills/leap-start/SKILL.md is a relative symlink" "$agy_rel_symlink"

# Test 10: --no --agy --skills configures GEMINI.md and projects agy and gemini skills
echo "Testing setup-leap.sh --no --agy --skills..."
rm -rf CLAUDE.md GEMINI.md .cursorrules .gemini .agents .claude .cursor .windsurf .aider
set +e
out=$(bash scripts/setup-leap.sh --no --agy --skills < /dev/null 2>&1)
code=$?
set -e
assert_exit_code "--no --agy --skills exits with 0" 0 "$code" "$out"
assert_exists "GEMINI.md" "GEMINI.md"
assert_absent "CLAUDE.md" "CLAUDE.md"
assert_absent ".cursorrules" ".cursorrules"
assert_exists ".agents/skills/leap-start/SKILL.md" ".agents/skills/leap-start/SKILL.md"
assert_exists ".gemini/skills/leap-start/SKILL.md" ".gemini/skills/leap-start/SKILL.md"
agy_flag_rel_symlink="false"
if [ -L ".agents/skills/leap-start/SKILL.md" ] && [[ "$(readlink ".agents/skills/leap-start/SKILL.md")" != /* ]]; then
  agy_flag_rel_symlink="true"
fi
assert_true ".agents/skills/leap-start/SKILL.md is a relative symlink via --agy" "$agy_flag_rel_symlink"

# Test 11: --no --gitignore appends /.agents/ idempotently
echo "Testing setup-leap.sh --no --gitignore appends /.agents/ idempotently..."
rm -f .gitignore .gitignore.bak
set +e
out=$(bash scripts/setup-leap.sh --no --gitignore < /dev/null 2>&1)
code=$?
set -e
assert_exit_code "First --no --gitignore run exits with 0" 0 "$code" "$out"
assert_exists ".gitignore" ".gitignore"
agents_count_1=$(grep -cFx "/.agents/" .gitignore || true)
assert_equals "First run adds /.agents/ once to .gitignore" "1" "$agents_count_1"

set +e
out=$(bash scripts/setup-leap.sh --no --gitignore < /dev/null 2>&1)
code=$?
set -e
assert_exit_code "Second --no --gitignore run exits with 0" 0 "$code" "$out"
agents_count_2=$(grep -cFx "/.agents/" .gitignore || true)
assert_equals "Second run preserves /.agents/ idempotently (count remains 1)" "1" "$agents_count_2"

# Test 12: Monorepo subdirectory .gitmodules detection (REQ-4)
echo "Testing setup-leap.sh detects submodule in monorepo subdirectory (.gitmodules at top-level)..."
MONO_REPO="$TEMP_DIR/monorepo-submod"
MONO_SUB="$MONO_REPO/apps/balldata"
mkdir -p "$MONO_SUB/leap/scripts"
git -C "$MONO_REPO" init -q
git -C "$MONO_REPO" config user.name "Test User"
git -C "$MONO_REPO" config user.email "test@example.com"
cat > "$MONO_REPO/.gitmodules" <<'EOF'
[submodule "apps/balldata/leap"]
	path = apps/balldata/leap
	url = https://github.com/blunderstone/leap.git
EOF
cp "$ROOT/scripts/setup-leap.sh" "$MONO_SUB/leap/scripts/"

set +e
out=$(cd "$MONO_SUB" && bash leap/scripts/setup-leap.sh --no --submodule-recurse < /dev/null 2>&1)
code=$?
set -e
assert_exit_code "Monorepo subdir setup with --submodule-recurse exits with 0" 0 "$code" "$out"
mono_recurse=$(git -C "$MONO_REPO" config --get submodule.recurse || echo "")
assert_equals "Monorepo subdir sets git config submodule.recurse=true" "true" "$mono_recurse"

# Test 13: Root-level submodule .gitmodules detection
echo "Testing setup-leap.sh detects root-level leap submodule (.gitmodules at root)..."
ROOT_SUBMOD="$TEMP_DIR/root-submod"
mkdir -p "$ROOT_SUBMOD/leap/scripts"
git -C "$ROOT_SUBMOD" init -q
git -C "$ROOT_SUBMOD" config user.name "Test User"
git -C "$ROOT_SUBMOD" config user.email "test@example.com"
cat > "$ROOT_SUBMOD/.gitmodules" <<'EOF'
[submodule "leap"]
	path = leap
	url = https://github.com/blunderstone/leap.git
EOF
cp "$ROOT/scripts/setup-leap.sh" "$ROOT_SUBMOD/leap/scripts/"

set +e
out=$(cd "$ROOT_SUBMOD" && bash leap/scripts/setup-leap.sh --no --submodule-recurse < /dev/null 2>&1)
code=$?
set -e
assert_exit_code "Root-level submodule setup exits with 0" 0 "$code" "$out"
root_recurse=$(git -C "$ROOT_SUBMOD" config --get submodule.recurse || echo "")
assert_equals "Root-level submodule sets git config submodule.recurse=true" "true" "$root_recurse"

# Test 14: Non-submodule directory (or non-matching .gitmodules path) does not set submodule.recurse
echo "Testing setup-leap.sh skips submodule.recurse when .gitmodules does not match leap path..."
NON_SUBMOD="$TEMP_DIR/non-submod"
NON_SUB="$NON_SUBMOD/apps/balldata"
mkdir -p "$NON_SUB/leap/scripts"
git -C "$NON_SUBMOD" init -q
git -C "$NON_SUBMOD" config user.name "Test User"
git -C "$NON_SUBMOD" config user.email "test@example.com"
cat > "$NON_SUBMOD/.gitmodules" <<'EOF'
[submodule "other/leap"]
	path = other/leap
	url = https://github.com/blunderstone/leap.git
EOF
cp "$ROOT/scripts/setup-leap.sh" "$NON_SUB/leap/scripts/"

set +e
out=$(cd "$NON_SUB" && bash leap/scripts/setup-leap.sh --no --submodule-recurse < /dev/null 2>&1)
code=$?
set -e
assert_exit_code "Non-submodule setup exits with 0" 0 "$code" "$out"
non_recurse=$(git -C "$NON_SUBMOD" config --get submodule.recurse || echo "")
assert_equals "Non-matching .gitmodules entry leaves submodule.recurse unset" "" "$non_recurse"

echo ""
echo "Test summary: PASS=$PASS FAIL=$FAIL"

if [ "$FAIL" -gt 0 ]; then
  exit 1
else
  exit 0
fi
