#!/usr/bin/env python3
"""Fail when a change lowers test coverage compared with the base branch.

Usage: coverage_ratchet.py BASE_JSON HEAD_JSON [--approved]

Each file is a coverage.py JSON report (pytest --cov-report=json). A small tolerance absorbs
rounding. A human can approve a deliberate drop with the `approved: test changes` PR label
(CI passes --approved). Agents never apply that label.
"""

import argparse
import json
import sys

TOLERANCE = 0.1


def check(base, head, tolerance=TOLERANCE):
    """Return a message if coverage dropped by more than the tolerance, else None."""
    if head < base - tolerance:
        return f"Coverage dropped from {base:.2f}% on the base branch to {head:.2f}%."
    return None


def _percent(path):
    with open(path, encoding="utf-8") as handle:
        return float(json.load(handle)["totals"]["percent_covered"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("base_json")
    parser.add_argument("head_json")
    parser.add_argument(
        "--approved", action="store_true", help="A human has approved this coverage drop"
    )
    args = parser.parse_args(argv)

    base, head = _percent(args.base_json), _percent(args.head_json)
    message = check(base, head)
    if message is None:
        print(f"Coverage ratchet: {head:.2f}% (base {base:.2f}%), not lower.")
        return 0
    print(f"Coverage ratchet: {message}")
    if args.approved:
        print("Approved by a human ('approved: test changes'), so not failing.")
        return 0
    print(
        "Add tests to restore coverage. If the drop is intended, a human can approve it with "
        "the 'approved: test changes' PR label. Agents must never apply this label."
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
