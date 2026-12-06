#!/bin/bash
#
# Runs every check a change must pass before it's merged: formatting, lint,
# types and tests for Python, JavaScript, HTML/CSS, shell and Swift.
#
# Usage: scripts/check.sh [--fix]
#   --fix  Format files in place first, then check.

set -euo pipefail

cd "$(dirname "$0")/.."

readonly JS_FILES=(corebot/static/*.js desktop/*.js tests/js/*.js eslint.config.js)
readonly SH_FILES=(deploy/*.sh desktop/*.sh desktop/listen/*.sh scripts/*.sh)
readonly SWIFT_FILES=(desktop/listen/main.swift corebot/static/avatar-src/make-avatar.swift)

failed=()

#######################################
# Runs one check and records it if it fails.
# Arguments:
#   A short name, then the command to run.
#######################################
step() {
  local name="$1"
  shift
  printf '%-24s' "${name}"
  local output
  if output="$("$@" 2>&1)"; then
    echo 'ok'
  else
    echo 'FAILED'
    printf '    %s\n' "${output//$'\n'/$'\n'    }"
    failed+=("${name}")
  fi
}

#######################################
# Runs a check if its tool is installed, else says how to get it.
# Arguments:
#   The tool, a short name, then the command to run.
#######################################
optional() {
  local tool="$1"
  shift
  if command -v "${tool}" >/dev/null; then
    step "$@"
  else
    printf '%-24s%s\n' "$1" "skipped (install ${tool})"
  fi
}

main() {
  if [[ ! -d node_modules ]]; then
    npm install --no-audit --no-fund >/dev/null
  fi
  if [[ "${1:-}" == '--fix' ]]; then
    uv run --extra dev ruff format . >/dev/null
    uv run --extra dev ruff check --fix . >/dev/null || true
    clang-format -i "${JS_FILES[@]}"
    npx prettier --write --log-level warn '**/*.{html,css}'
    shfmt -i 2 -bn -ci -w "${SH_FILES[@]}"
    swift format format --in-place --configuration .swift-format "${SWIFT_FILES[@]}"
  fi

  step 'python format' uv run --extra dev ruff format --check .
  step 'python lint' uv run --extra dev ruff check .
  step 'python types' uv run --extra dev mypy
  step 'python tests' uv run --extra dev pytest -q
  optional clang-format 'js format' clang-format --dry-run -Werror "${JS_FILES[@]}"
  step 'js lint' npx eslint .
  step 'js tests' node --test 'tests/js/*.test.js'
  step 'html/css format' npx prettier --check '**/*.{html,css}'
  optional shellcheck 'shell lint' shellcheck "${SH_FILES[@]}"
  optional shfmt 'shell format' shfmt -i 2 -bn -ci -d "${SH_FILES[@]}"
  optional swift 'swift format' swift format lint --strict --configuration .swift-format "${SWIFT_FILES[@]}"

  if ((${#failed[@]})); then
    echo
    echo "Failed: ${failed[*]}" >&2
    exit 1
  fi
  echo
  echo 'All checks passed.'
}

main "$@"
