"""Reads the v4 configuration: which accounts are agents or other automation, and test files."""

import tomllib
from pathlib import Path

from scanner.v4.models import AccountLists, TestFilePatterns

# Known agent accounts, recognized without configuration. Logins are compared ignoring case.
# Kept short on purpose: an account missing from here shows up in the report's list of people,
# where a coach can spot it and add it to the config.
BUILTIN_AGENT_ACCOUNTS = frozenset(
    {
        # GitHub Copilot coding agent: its commits are authored as copilot-swe-agent[bot].
        "copilot-swe-agent[bot]",
        # GitHub Copilot coding agent, as the REST API names the author of the PRs it opens.
        "copilot",
    }
)

# Gitignore-style patterns that find test files (signal 6). A language whose test files these
# miss reads low, so the report shows them, and test_patterns in the configuration adds more.
BUILTIN_TEST_PATTERNS = (
    "test/",
    "tests/",
    "__tests__/",
    "spec/",
    "test_*.py",
    "*_test.py",
    "conftest.py",
    "*_test.go",
    "*.test.*",
    "*.spec.*",
    "*Test.java",
    "*Tests.java",
    "*Test.kt",
    "*Tests.cs",
    "*_spec.rb",
)

# Changes that aren't code, for signal 6: a PR that changes only these (and tests) isn't counted.
DOCS_PATTERNS = ("*.md", "*.markdown", "*.rst", "*.adoc", "*.txt", "docs/", "doc/", "LICENSE")
CONFIG_PATTERNS = (
    "*.json",
    "*.yml",
    "*.yaml",
    "*.toml",
    "*.ini",
    "*.cfg",
    "*.conf",
    "*.lock",
    "go.sum",
    ".*",
)


def _names(config: dict, key: str) -> frozenset:
    value = config.get(key, [])
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{key} must be a list of account names")
    return frozenset(item.lower() for item in value)


def _read(path: str | Path) -> dict:
    with open(path, "rb") as handle:
        return tomllib.load(handle)


def load_account_lists(path: str | Path | None) -> AccountLists:
    """Load agent and machine accounts from a TOML file, added to the built-in agents."""
    if path is None:
        return AccountLists(BUILTIN_AGENT_ACCOUNTS, frozenset())
    config = _read(path)
    configured = _names(config, "agent_accounts")
    return AccountLists(
        agent_accounts=BUILTIN_AGENT_ACCOUNTS | configured,
        machine_accounts=_names(config, "machine_accounts"),
        configured_agent_accounts=configured,
    )


def load_test_patterns(path: str | Path | None) -> TestFilePatterns:
    """Test file patterns: the built-in ones, plus test_patterns from a TOML file."""
    if path is None:
        return TestFilePatterns(builtin=BUILTIN_TEST_PATTERNS)
    value = _read(path).get("test_patterns", [])
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError("test_patterns must be a list of path patterns")
    return TestFilePatterns(builtin=BUILTIN_TEST_PATTERNS, configured=tuple(value))
