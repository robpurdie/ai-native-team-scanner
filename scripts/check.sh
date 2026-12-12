#!/usr/bin/env bash
# Runs the same checks as CI. CI calls this script, so local and CI checks can't drift apart.
# Run it from the repository root, in the project's virtual environment.
#
# --local: used by the pre-push hook only. The test-integrity check lists weakened tests but
#   doesn't fail, because the label that approves them can only go on a pushed PR. Ignored in CI
#   (CI or GITHUB_ACTIONS is true): CI always blocks. Every other check fails as usual.
# BASE_REF: the branch to compare with for the test-integrity check (default: origin/main).
# TEST_CHANGES_APPROVED=true: the 'approved: test changes' PR label is on the PR. Before anything
#   else, scripts/check_label_approval.py confirms a human applied it, not the agent or a bot.
set -euo pipefail

LOCAL=false
for arg in "$@"; do
  case "$arg" in
    --local) LOCAL=true ;;
    *) echo "check.sh: unknown argument: $arg (the only option is --local)" >&2; exit 2 ;;
  esac
done

# Outside a virtualenv these checks would audit and test whatever Python is on the PATH, not the
# project's environment. CI (CI=true) installs dependencies into its own Python, so it's exempt.
if [ -z "${VIRTUAL_ENV:-}" ] && [ "${CI:-}" != "true" ]; then
  echo "check.sh: no virtualenv is active. Activate the project's virtualenv first" \
       "(source venv/bin/activate), then run this again." >&2
  exit 1
fi

BASE_REF="${BASE_REF:-origin/main}"
APPROVED_FLAG=""
if [ "${TEST_CHANGES_APPROVED:-false}" = "true" ]; then
  echo "==> label approval"; python scripts/check_label_approval.py
  APPROVED_FLAG="--approved"
fi

WARN_FLAG=""
if [ "$LOCAL" = "true" ]; then
  if [ "${CI:-}" = "true" ] || [ "${GITHUB_ACTIONS:-}" = "true" ]; then
    echo "check.sh: --local is ignored in CI: the test-integrity check blocks."
  else
    WARN_FLAG="--warn"
  fi
fi

echo "==> black";          black --check src tests scripts
echo "==> isort";          isort --check-only src tests scripts
echo "==> flake8";         flake8 src tests scripts --max-line-length=100
echo "==> mypy";           mypy src
echo "==> bandit";         bandit -r src -ll
echo "==> pip-audit";      pip-audit --ignore-vuln CVE-2026-4539
echo "==> test integrity"; python scripts/check_test_integrity.py --base "$BASE_REF" \
                             $APPROVED_FLAG $WARN_FLAG
echo "==> pytest";         pytest --cov=src --cov-report=term-missing --cov-report=json:coverage.json \
                             --cov-fail-under=80

echo "All checks passed."
