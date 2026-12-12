"""Reads the v4 configuration: which accounts are agents or other automation."""

import tomllib
from pathlib import Path

from scanner.v4.models import AccountLists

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


def _names(config: dict, key: str) -> frozenset:
    value = config.get(key, [])
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{key} must be a list of account names")
    return frozenset(item.lower() for item in value)


def load_account_lists(path: str | Path | None) -> AccountLists:
    """Load agent and machine accounts from a TOML file, added to the built-in agents."""
    if path is None:
        return AccountLists(BUILTIN_AGENT_ACCOUNTS, frozenset())
    with open(path, "rb") as handle:
        config = tomllib.load(handle)
    configured = _names(config, "agent_accounts")
    return AccountLists(
        agent_accounts=BUILTIN_AGENT_ACCOUNTS | configured,
        machine_accounts=_names(config, "machine_accounts"),
        configured_agent_accounts=configured,
    )
