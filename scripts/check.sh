#!/usr/bin/env bash
# Runs the same checks as CI. CI calls this script, so local and CI checks can't drift apart.
# Run it from the repository root, in the project's virtual environment.
set -euo pipefail

echo "==> black";     black --check src tests
echo "==> isort";     isort --check-only src tests
echo "==> flake8";    flake8 src tests --max-line-length=100
echo "==> mypy";      mypy src
echo "==> bandit";    bandit -r src -ll
echo "==> pip-audit"; pip-audit --ignore-vuln CVE-2026-4539
echo "==> pytest";    pytest --cov=src --cov-report=term-missing --cov-fail-under=80

echo "All checks passed."
