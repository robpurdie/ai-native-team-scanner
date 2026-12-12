"""v4: people, agents and bots (SIGNALS.md, People and bots)."""

import pytest

from scanner.v4.config import BUILTIN_AGENT_ACCOUNTS, load_account_lists
from scanner.v4.detectors import classify_account
from scanner.v4.models import AccountKind, AccountLists

LISTS = AccountLists(
    agent_accounts=frozenset({"agent-robpurdie"}),
    machine_accounts=frozenset({"release-robot"}),
)


class TestClassifyAccount:
    def test_ordinary_user_is_a_person(self):
        assert classify_account("alice", False, LISTS) is AccountKind.PERSON

    def test_github_bot_flag_is_never_a_person(self):
        assert classify_account("some-app", True, LISTS) is AccountKind.BOT

    def test_name_ending_in_bot_suffix_is_never_a_person(self):
        assert classify_account("dependabot[bot]", False, LISTS) is AccountKind.BOT

    def test_listed_machine_account_is_never_a_person(self):
        assert classify_account("release-robot", False, LISTS) is AccountKind.BOT

    def test_listed_agent_account_github_does_not_flag_is_an_agent(self):
        # GitHub reports agent-robpurdie as an ordinary user; only the list tells us otherwise.
        assert classify_account("agent-robpurdie", False, LISTS) is AccountKind.AGENT

    def test_agent_list_wins_over_bot_flag(self):
        lists = AccountLists(frozenset({"helper[bot]"}), frozenset())
        assert classify_account("helper[bot]", True, lists) is AccountKind.AGENT

    def test_matching_ignores_case(self):
        assert classify_account("Agent-RobPurdie", False, LISTS) is AccountKind.AGENT
        assert classify_account("Release-Robot", False, LISTS) is AccountKind.BOT

    def test_unlisted_agent_account_is_counted_as_a_person(self):
        # The known failure mode: the report must make this visible (see reporter tests).
        empty = AccountLists(frozenset(), frozenset())
        assert classify_account("agent-robpurdie", False, empty) is AccountKind.PERSON


class TestLoadAccountLists:
    def test_no_config_gives_built_in_agents_only(self):
        lists = load_account_lists(None)
        assert lists.agent_accounts == BUILTIN_AGENT_ACCOUNTS
        assert lists.machine_accounts == frozenset()

    def test_built_in_agents_include_copilot_coding_agent(self):
        assert "copilot-swe-agent[bot]" in BUILTIN_AGENT_ACCOUNTS

    def test_config_adds_to_built_in_agents(self, tmp_path):
        config = tmp_path / "aints.toml"
        config.write_text(
            'agent_accounts = ["agent-robpurdie"]\nmachine_accounts = ["release-robot"]\n'
        )
        lists = load_account_lists(config)
        assert "agent-robpurdie" in lists.agent_accounts
        assert BUILTIN_AGENT_ACCOUNTS <= lists.agent_accounts
        assert lists.machine_accounts == frozenset({"release-robot"})
        assert lists.configured_agent_accounts == frozenset({"agent-robpurdie"})

    def test_lists_are_lowercased(self, tmp_path):
        config = tmp_path / "aints.toml"
        config.write_text('agent_accounts = ["Agent-RobPurdie"]\n')
        assert "agent-robpurdie" in load_account_lists(config).agent_accounts

    def test_config_with_wrong_type_is_rejected(self, tmp_path):
        config = tmp_path / "aints.toml"
        config.write_text('agent_accounts = "agent-robpurdie"\n')
        with pytest.raises(ValueError, match="agent_accounts"):
            load_account_lists(config)

    def test_this_repo_lists_its_agent_account(self):
        lists = load_account_lists("aints.toml")
        assert "agent-robpurdie" in lists.agent_accounts
