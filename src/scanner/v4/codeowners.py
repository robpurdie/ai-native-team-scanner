"""Reads CODEOWNERS files and matches paths to owners. No grouping or reporting.

Follows GitHub's rules: gitignore-style patterns, the last matching line wins, and lines GitHub
can't read are skipped. Unlike GitHub, which skips them silently, they're returned as errors.
"""

import re

from scanner.v4.models import CodeownersError, CodeownersRule
from scanner.v4.paths import path_matches

_USER_OR_TEAM = re.compile(r"^@[A-Za-z0-9](?:[A-Za-z0-9-]*)(?:/[A-Za-z0-9._-]+)?$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _pattern_problem(pattern: str) -> str | None:
    if pattern.startswith("!"):
        return "uses `!` to exclude paths, which CODEOWNERS doesn't support"
    if "[" in pattern or "]" in pattern:
        return "uses `[ ]` character ranges, which CODEOWNERS doesn't support"
    if pattern.startswith("\\#"):
        return "uses `\\#` to escape a pattern starting with #, which CODEOWNERS doesn't support"
    return None


def parse_codeowners(text: str) -> tuple:
    """Return (rules, errors). Erroneous lines are left out of the rules."""
    rules, errors = [], []
    for number, raw in enumerate(text.splitlines(), start=1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        tokens = []
        for token in stripped.split():
            if token.startswith("#"):
                break
            tokens.append(token)
        pattern, owners = tokens[0], tuple(tokens[1:])
        problem = _pattern_problem(pattern)
        if problem is None:
            bad = [o for o in owners if not (_USER_OR_TEAM.match(o) or _EMAIL.match(o))]
            if bad:
                problem = f"owner {', '.join(bad)} isn't a @user, @org/team or email address"
        if problem:
            errors.append(CodeownersError(line=number, text=stripped, reason=problem))
        else:
            rules.append(CodeownersRule(line=number, pattern=pattern, owners=owners))
    return rules, errors


def rule_for(path: str, rules: list) -> CodeownersRule | None:
    """The last rule matching a path, or None if none does. It may name no owners."""
    found = None
    for rule in rules:
        if path_matches(rule.pattern, path):
            found = rule
    return found


def owners_for(path: str, rules: list) -> tuple | None:
    """The owners of a path (the last matching rule), or None if it has no declared owner."""
    rule = rule_for(path, rules)
    return (rule.owners or None) if rule else None
