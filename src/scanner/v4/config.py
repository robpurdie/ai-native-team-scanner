"""Reads the v4 configuration: which accounts are agents or other automation, the team roster,
test files, and agent configuration paths.
"""

import tomllib
from pathlib import Path

from scanner.v4.models import (
    AccountLists,
    AgentConfigPatterns,
    Roster,
    SizeExcludedPatterns,
    TestFilePatterns,
)

# Known agent accounts, recognized without configuration. Logins are compared ignoring case.
# Kept short on purpose: an account missing from here shows up in the report's list of people,
# where a coach can spot it and add it to the config.
#
# GitHub Copilot coding agent, as observed on December 21, 2026 (#36): since late October 2026,
# most of its PRs are authored by the person who asked, and count as agent-involved only through
# its co-author trailer. Older PRs, and a few since, keep Copilot as their author. SIGNALS.md,
# "People and bots", has more.
BUILTIN_AGENT_ACCOUNTS = frozenset(
    {
        # The agent's bot login: the reviews endpoint names it as the author of the comment-only
        # reviews it leaves on its PRs, while most other endpoints show "Copilot". It's also the
        # git author name on its older commits and the name in its co-author trailer.
        "copilot-swe-agent[bot]",
        # The login the REST API gives the agent as the author of its older PRs, and of its
        # commits, assignments and comments. The Copilot CLI's app has the same login.
        "copilot",
    }
)

# Known agent apps, by the slug GitHub gives in performed_via_github_app: a PR one of them opened
# for a person is agent-involved (decision 43). Only these and configured ones count, never any
# GitHub App: release, stacked-PR and editor tools open PRs for people too, such as graphite-app
# and github-codespaces, and so does the chat connector claude-github-mcp-connector, left out.
# Each was observed on December 23, 2026 (#107), opening merged PRs authored by a person, on
# GitHub's issues list (the pull request list doesn't carry the field), with an example:
BUILTIN_AGENT_APPS = frozenset(
    {
        # GitHub's Copilot coding agent. Azure/awesome-azd#1160: no trailer or tool name.
        "copilot-swe-agent",
        # OpenAI's app, for Codex and ChatGPT's GitHub connector alike, so the report names the
        # slug, not a product. openai/openai-python#4527: no trailer, as in 8 of 8 checked.
        "chatgpt-codex-connector",
        # Cursor's background agents. huggingface/hub-docs#3180: its trailer credits a person.
        "cursor",
        # Anthropic's Claude app, for Claude Code. getsentry/sentry#135635: Claude's trailer.
        "claude",
        # Cognition's Devin. calcom/companion#246: a trailer naming its bot account, which the
        # trailer detector doesn't recognize.
        "devin-ai-integration",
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


def _names(config: dict, key: str, what: str = "account names") -> frozenset:
    value = config.get(key, [])
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{key} must be a list of {what}")
    return frozenset(item.lower() for item in value)


def _read(path: str | Path) -> dict:
    with open(path, "rb") as handle:
        return tomllib.load(handle)


def load_account_lists(path: str | Path | None) -> AccountLists:
    """Load agent and machine accounts, and agent apps, from a TOML file, added to the built-in
    agents and agent apps.
    """
    if path is None:
        return AccountLists(BUILTIN_AGENT_ACCOUNTS, frozenset(), agent_apps=BUILTIN_AGENT_APPS)
    config = _read(path)
    configured = _names(config, "agent_accounts")
    apps = _names(config, "agent_apps", "app slugs")
    return AccountLists(
        agent_accounts=BUILTIN_AGENT_ACCOUNTS | configured,
        machine_accounts=_names(config, "machine_accounts"),
        configured_agent_accounts=configured,
        agent_apps=BUILTIN_AGENT_APPS | apps,
        configured_agent_apps=apps,
    )


def _members(entry: dict, name: str) -> list:
    """One team's logins, in lower case, each once."""
    members = entry.get("members", [])
    if not isinstance(members, list) or not all(
        isinstance(login, str) and login.strip() and not login.strip().startswith("@")
        for login in members
    ):
        raise ValueError(
            f"the members of team {name} must be a list of GitHub logins, written without the @"
        )
    if not members:
        raise ValueError(f"team {name} has no members. List their GitHub logins, or remove it.")
    return list(dict.fromkeys(login.strip().lower() for login in members))


def _roster_teams(config: dict) -> dict:
    """Each team's name and its members' logins, in the order listed."""
    entries = config.get("teams", [])
    if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
        raise ValueError("teams must be written as [[teams]], each with a name and members")
    teams: dict = {}
    for entry in entries:
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("every team under [[teams]] needs a name")
        name = name.strip()
        unknown = sorted(set(entry) - {"name", "members"})
        if unknown:
            raise ValueError(
                f"team {name} has settings that don't belong to a team: {', '.join(unknown)}. "
                "Settings for the whole scan go above the first [[teams]]."
            )
        if name.lower() in {known.lower() for known in teams}:
            raise ValueError(f"two teams are named {name}. Give each team its own name.")
        teams[name] = _members(entry, name)
    return teams


def _primary_teams(config: dict) -> dict:
    """Each login under [primary_teams], in lower case, and the team named for it."""
    table = config.get("primary_teams", {})
    if not isinstance(table, dict):
        raise ValueError("primary_teams must be a table of GitHub logins, each with a team's name")
    primary: dict = {}
    for key, named in table.items():
        if not isinstance(named, str):
            raise ValueError(
                f"{key} under [primary_teams] must be a GitHub login with one team's name. "
                "Settings for the whole scan go above the first [[teams]]."
            )
        login = key.strip().lower()
        if login in primary:
            raise ValueError(f"{login} is listed more than once under [primary_teams]")
        primary[login] = named.strip()
    return primary


def load_roster(path: str | Path | None, lists: AccountLists) -> Roster | None:
    """The team roster from a TOML file, checked, or None when it lists no teams. lists are the
    accounts that aren't people, so can't be on a team.
    """
    if path is None:
        return None
    config = _read(path)
    teams = _roster_teams(config)
    primary = _primary_teams(config)
    teams_of: dict = {}
    for name, members in teams.items():
        for login in members:
            teams_of.setdefault(login, []).append(name)

    automated = [
        f"{login} ({', '.join(names)})"
        for login, names in teams_of.items()
        if login in lists.agent_accounts | lists.machine_accounts or login.endswith("[bot]")
    ]
    if automated:
        raise ValueError(
            "a team's members must be people, and each of these is an agent or machine account: "
            f"{', '.join(automated)}. Remove them from the teams."
        )
    team_of = {login: names[0] for login, names in teams_of.items()}
    for login, named in primary.items():
        own = next((t for t in teams_of.get(login, []) if t.lower() == named.lower()), None)
        if own is None:
            raise ValueError(
                f"{login}'s primary team is {named}, but {login} is not on a team with that name. "
                "Name a team they're on, or add them to its members."
            )
        team_of[login] = own
    undecided = [
        f"{login} ({', '.join(names)})"
        for login, names in teams_of.items()
        if len(names) > 1 and login not in primary
    ]
    if undecided:
        raise ValueError(
            "anyone on two or more teams needs a primary team, so their work counts toward one. "
            f"Add these to [primary_teams]: {', '.join(undecided)}."
        )
    if not teams:
        return None
    members = {name: tuple(logins) for name, logins in teams.items()}
    return Roster(teams=tuple(teams), team_of=team_of, members=members)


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
