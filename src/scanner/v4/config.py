"""Reads the v4 configuration: which accounts are agents or other automation, test files, and
agent configuration paths.
"""

import tomllib
from pathlib import Path

from scanner.v4.models import (
    AccountLists,
    AgentConfigPatterns,
    SizeExcludedPatterns,
    TestFilePatterns,
)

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

# Gitignore-style patterns that find agent configuration (signal 4): the instructions, settings,
# skills and rules agents work from. A tool whose paths these miss reads as "never changed", so the
# report shows them, and agent_config_patterns in the configuration adds more. A name with no "/"
# matches at any depth, so a nested AGENTS.md counts too.
BUILTIN_AGENT_CONFIG_PATTERNS = (
    # Cross-tool agent instructions (Codex, Copilot, Cursor, Jules, Amp and others).
    "AGENTS.md",
    # Claude Code: project instructions; settings, commands, subagents, skills and hooks; MCP
    # servers.
    "CLAUDE.md",
    ".claude/",
    ".mcp.json",
    # Gemini CLI: instructions, and settings and commands.
    "GEMINI.md",
    ".gemini/",
    # Cursor: the legacy rules file, and the rules and settings folder.
    ".cursorrules",
    ".cursor/",
    # GitHub Copilot: repository instructions, path-specific instructions, prompt files, custom
    # agents, and the coding agent's environment.
    ".github/copilot-instructions.md",
    ".github/instructions/",
    ".github/prompts/",
    ".github/agents/",
    ".github/workflows/copilot-setup-steps.yml",
    # Windsurf: the legacy rules file, and the rules folder.
    ".windsurfrules",
    ".windsurf/",
    # Cline: rules, as a file or a folder.
    ".clinerules",
    # Roo Code: rules folder, and custom modes.
    ".roo/",
    ".roomodes",
    # Aider: settings.
    ".aider.conf.yml",
    # Continue: rules and settings.
    ".continue/",
    # JetBrains Junie: guidelines.
    ".junie/",
    # Amazon Q Developer: rules.
    ".amazonq/",
    # Kiro: steering files.
    ".kiro/steering/",
    # OpenHands: microagents.
    ".openhands/",
    # Goose: instructions.
    ".goosehints",
)

# Gitignore-style patterns for files left out of a PR's line count (signals 9 and 10): changes
# nobody writes or reviews line by line. A team whose generated or copied code lives elsewhere
# reads as making larger changes, so the report shows these, and size_excluded_patterns in the
# configuration adds more.
BUILTIN_SIZE_EXCLUDED_PATTERNS = (
    # Dependency lock files.
    "*.lock",
    "package-lock.json",
    "npm-shrinkwrap.json",
    "pnpm-lock.yaml",
    "go.sum",
    # Copied third-party code.
    "vendor/",
    "third_party/",
    "node_modules/",
    # Generated files: minified assets, source maps, protocol buffers, snapshots.
    "*.min.js",
    "*.min.css",
    "*.map",
    "*_pb2.py",
    "*_pb2_grpc.py",
    "*.pb.go",
    "*.generated.*",
    "__snapshots__/",
    "*.snap",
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


def _patterns(path: str | Path | None, key: str) -> tuple:
    if path is None:
        return ()
    value = _read(path).get(key, [])
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{key} must be a list of path patterns")
    return tuple(value)


def load_test_patterns(path: str | Path | None) -> TestFilePatterns:
    """Test file patterns: the built-in ones, plus test_patterns from a TOML file."""
    return TestFilePatterns(
        builtin=BUILTIN_TEST_PATTERNS, configured=_patterns(path, "test_patterns")
    )


def load_agent_config_patterns(path: str | Path | None) -> AgentConfigPatterns:
    """Agent configuration patterns: the built-in ones, plus agent_config_patterns from a TOML
    file.
    """
    return AgentConfigPatterns(
        builtin=BUILTIN_AGENT_CONFIG_PATTERNS,
        configured=_patterns(path, "agent_config_patterns"),
    )


def load_size_excluded_patterns(path: str | Path | None) -> SizeExcludedPatterns:
    """Patterns for files left out of a PR's line count: the built-in ones, plus
    size_excluded_patterns from a TOML file.
    """
    return SizeExcludedPatterns(
        builtin=BUILTIN_SIZE_EXCLUDED_PATTERNS,
        configured=_patterns(path, "size_excluded_patterns"),
    )
