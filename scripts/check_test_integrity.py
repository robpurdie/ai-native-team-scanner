#!/usr/bin/env python3
"""Fail when a change weakens the tests that verify it.

Compares the current branch with a base (default: origin/main) and flags:
- deleted test files, or test functions removed without being re-added elsewhere
- new skip or xfail markers in tests
- more assertions removed than added in tests
- coverage thresholds lowered or removed

Tests sometimes need to change. When they legitimately do, a human approves it with the
`approved: test changes` PR label (CI passes --approved). Agents never apply that label.

The pre-push hook passes --warn: it lists the same findings but doesn't fail, because the label
can only go on a PR and a PR needs a pushed branch. --warn is ignored in CI (CI or GITHUB_ACTIONS
is true), so CI always blocks until a human applies the label.
"""

import argparse
import os
import re
import subprocess
import sys

TEST_PATH = re.compile(r"(^|/)tests?/|(^|/)test_[^/]*\.py$|_test\.py$")
TEST_FUNC = re.compile(r"^\s*(?:async\s+)?def\s+(test_\w+)\s*\(")
# Real skip markers start a statement; text inside string literals doesn't count
SKIP = re.compile(
    r"^\s*@pytest\.mark\.(skip|skipif|xfail)\b"
    r"|^\s*pytest\.(skip|xfail)\("
    r"|^\s*@unittest\.(skip|skipIf|skipUnless|expectedFailure)\b"
)
ASSERTION = re.compile(r"^\s*assert\b|\.assert\w*\(|pytest\.raises\(")
THRESHOLD = re.compile(r"(?:cov-fail-under|fail_under)\s*=?\s*([0-9]+(?:\.[0-9]+)?)")

APPROVAL_HELP = (
    "If these test changes are intended, a human can approve them by adding the "
    "'approved: test changes' label to the PR. Agents must never apply this label."
)
WARN_ONLY = (
    "Warning only, so the push can go ahead: CI will block this PR until a human applies the "
    "'approved: test changes' label. Agents must never apply this label."
)
WARN_IGNORED = "--warn is ignored in CI: CI always blocks weakened tests without the label."


def _in_ci():
    return os.environ.get("CI") == "true" or os.environ.get("GITHUB_ACTIONS") == "true"


def _parse(diff_text):
    """Yield (path, deleted_file, removed_lines, added_lines) per file in a unified diff."""
    files = []
    current = None
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            path = line.split(" b/", 1)[-1]
            current = {"path": path, "deleted": False, "removed": [], "added": []}
            files.append(current)
        elif current is None:
            continue
        elif line.startswith("deleted file mode"):
            current["deleted"] = True
        elif line.startswith("--- ") or line.startswith("+++ "):
            continue
        elif line.startswith("-"):
            current["removed"].append(line[1:])
        elif line.startswith("+"):
            current["added"].append(line[1:])
    return files


def find_violations(diff_text):
    """Return a list of human-readable violations found in a unified diff."""
    files = _parse(diff_text)
    violations = []

    added_tests = set()
    for f in files:
        if TEST_PATH.search(f["path"]):
            for line in f["added"]:
                match = TEST_FUNC.match(line)
                if match:
                    added_tests.add(match.group(1))

    for f in files:
        path = f["path"]
        if TEST_PATH.search(path):
            if f["deleted"]:
                violations.append(f"{path}: deleted test file")
            for line in f["removed"]:
                match = TEST_FUNC.match(line)
                if match and match.group(1) not in added_tests and not f["deleted"]:
                    violations.append(f"{path}: test removed: {match.group(1)}")
            for line in f["added"]:
                if SKIP.search(line):
                    violations.append(f"{path}: skip or xfail added: {line.strip()}")
            removed_asserts = sum(1 for line in f["removed"] if ASSERTION.search(line))
            added_asserts = sum(1 for line in f["added"] if ASSERTION.search(line))
            if removed_asserts > added_asserts and not f["deleted"]:
                violations.append(
                    f"{path}: {removed_asserts - added_asserts} more assertion(s) removed "
                    "than added"
                )

        old = [float(m.group(1)) for line in f["removed"] for m in THRESHOLD.finditer(line)]
        new = [float(m.group(1)) for line in f["added"] for m in THRESHOLD.finditer(line)]
        if old and (not new or min(new) < min(old)):
            lowered_to = f"{min(new):g}" if new else "removed"
            violations.append(f"{path}: coverage threshold lowered ({min(old):g} -> {lowered_to})")

    return violations


def _git_diff(base):
    result = subprocess.run(  # nosec B603 B607 - fixed git command, no shell
        ["git", "diff", "--unified=0", f"{base}...HEAD"],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="origin/main", help="Base ref to compare with")
    parser.add_argument("--diff-text", help="Use this diff instead of running git (for tests)")
    parser.add_argument(
        "--approved", action="store_true", help="A human has approved these test changes"
    )
    parser.add_argument(
        "--warn",
        action="store_true",
        help="List findings without failing (pre-push only; ignored in CI)",
    )
    args = parser.parse_args(argv)

    diff_text = args.diff_text if args.diff_text is not None else _git_diff(args.base)
    violations = find_violations(diff_text)

    if not violations:
        print("Test integrity: no weakened tests.")
        return 0

    print("Test integrity: this change weakens tests:")
    for violation in violations:
        print(f"  - {violation}")
    if args.approved:
        print("Approved by a human ('approved: test changes'), so not failing.")
        return 0
    if args.warn:
        if not _in_ci():
            print(WARN_ONLY)
            return 0
        print(WARN_IGNORED)
    print(APPROVAL_HELP)
    return 1


if __name__ == "__main__":
    sys.exit(main())
