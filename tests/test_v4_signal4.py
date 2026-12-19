"""v4: signal 4, agent configuration maintained. Paths, people, levels, fetch, report. No network.

A merged PR changed agent configuration if it added, changed or removed a file matching a built-in
or configured pattern. People are the human authors of those PRs and the humans who approved one.
Practicing: changed at least once in the window. Sharing: changed, with two or more people.
Configuration in the repository that wasn't changed is Exploring; none in the repository at all is
unknown, because it may be kept outside it (DECISIONS.md, decision 10). The reading is repo-wide:
every team gets the same one.
"""

import dataclasses

import pytest
from github import GithubException

from scanner.v4.assessment import NOT_YET_CHECKED, WHOLE_REPOSITORY, assess
from scanner.v4.config import BUILTIN_AGENT_CONFIG_PATTERNS, load_agent_config_patterns
from scanner.v4.detectors import changes_agent_config
from scanner.v4.github_source import fetch_agent_config
from scanner.v4.models import (
    AccountLists,
    AgentConfigPatterns,
    AgentConfigSource,
    CiResult,
    Level,
    SignalStatus,
)
from scanner.v4.reporter import render
from scanner.v4.thresholds import AGENT_CONFIG_MAINTAINED, AGENT_CONFIG_OUTSIDE
from tests.v4_helpers import (
    MERGED_AT,
    NO_CODEOWNERS,
    WINDOW,
    assess_teams,
    forbidden,
    load_recorded,
    mock_repo,
    pr,
    prs,
    review,
)

LISTS = AccountLists(
    agent_accounts=frozenset({"agent-robpurdie"}),
    machine_accounts=frozenset({"release-robot"}),
)
PATTERNS = AgentConfigPatterns(builtin=BUILTIN_AGENT_CONFIG_PATTERNS)
FOUND = AgentConfigSource(status="found", paths=("AGENTS.md", ".claude/settings.json"))
MISSING = AgentConfigSource(status="missing")
UNREADABLE = AgentConfigSource(status="unreadable", error="403 Forbidden")
SHARED = "shared by every team in the repository"
CONFIG = ("AGENTS.md",)


def run(pulls, source=NO_CODEOWNERS, config=FOUND, patterns=None, lists=LISTS):
    return assess(
        "example-org/example-repo",
        WINDOW,
        pulls,
        source,
        lists,
        agent_config_patterns=patterns,
        agent_config=config,
    )


def signal4(result, name=WHOLE_REPOSITORY):
    group = next(g for g in result.groups if g.name == name)
    return next(s for s in group.signals if s.key == "4")


def finding4(result):
    return next(f for f in result.findings if f.title.startswith("Agent configuration"))


def config_pr(number=1, author="alice", reviews=(), **kwargs):
    kwargs.setdefault("files", CONFIG)
    return pr(number, author, reviews=reviews, **kwargs)


def section(text, heading):
    return text.split(heading)[1].split("\n## ")[0]


class TestPatterns:
    @pytest.mark.parametrize(
        "path",
        [
            "AGENTS.md",
            "CLAUDE.md",
            ".claude/settings.json",
            ".claude/skills/review/SKILL.md",
            ".mcp.json",
            "GEMINI.md",
            ".gemini/settings.json",
            ".cursorrules",
            ".cursor/rules/style.mdc",
            ".github/copilot-instructions.md",
            ".github/instructions/python.instructions.md",
            ".github/prompts/release.prompt.md",
            ".github/agents/reviewer.agent.md",
            ".github/workflows/copilot-setup-steps.yml",
            ".windsurfrules",
            ".windsurf/rules/style.md",
            ".clinerules",
            ".clinerules/style.md",
            ".roo/rules/style.md",
            ".roomodes",
            ".aider.conf.yml",
            ".continue/rules/style.md",
            ".junie/guidelines.md",
            ".amazonq/rules/style.md",
            ".kiro/steering/product.md",
            ".openhands/microagents/repo.md",
            ".goosehints",
        ],
    )
    def test_built_in_paths_are_agent_configuration(self, path):
        assert changes_agent_config(pr(files=(path,)), PATTERNS)

    def test_nested_instruction_file_counts(self):
        assert changes_agent_config(pr(files=("services/billing/AGENTS.md",)), PATTERNS)

    @pytest.mark.parametrize(
        "path", ["docs/agents.md", "README.md", "src/claude.py", ".github/workflows/ci.yml"]
    )
    def test_other_files_are_not(self, path):
        assert not changes_agent_config(pr(files=(path,)), PATTERNS)

    def test_one_matching_file_is_enough(self):
        assert changes_agent_config(pr(files=("src/app.py", "CLAUDE.md")), PATTERNS)

    def test_configured_patterns_are_added(self):
        patterns = AgentConfigPatterns(builtin=BUILTIN_AGENT_CONFIG_PATTERNS, configured=("ai/",))
        assert patterns.all == BUILTIN_AGENT_CONFIG_PATTERNS + ("ai/",)
        assert changes_agent_config(pr(files=("ai/prompts.md",)), patterns)
        assert not changes_agent_config(pr(files=("ai/prompts.md",)), PATTERNS)


class TestLoadPatterns:
    def test_no_config_gives_built_in_only(self):
        assert load_agent_config_patterns(None) == PATTERNS

    def test_config_adds_patterns(self, tmp_path):
        config = tmp_path / "aints.toml"
        config.write_text('agent_config_patterns = ["ai/", "PROMPTS.md"]\n')
        loaded = load_agent_config_patterns(config)
        assert loaded.builtin == BUILTIN_AGENT_CONFIG_PATTERNS
        assert loaded.configured == ("ai/", "PROMPTS.md")

    def test_wrong_type_is_rejected(self, tmp_path):
        config = tmp_path / "aints.toml"
        config.write_text('agent_config_patterns = "ai/"\n')
        with pytest.raises(ValueError, match="agent_config_patterns"):
            load_agent_config_patterns(config)


class TestThreshold:
    def test_values(self):
        assert (AGENT_CONFIG_MAINTAINED.practicing, AGENT_CONFIG_MAINTAINED.sharing) == (1, 2)

    def test_carries_its_hypothesis_from_signals_md(self):
        assert AGENT_CONFIG_MAINTAINED.source == "SIGNALS.md, 4. Agent configuration maintained"
        assert "keeps changing, together" in AGENT_CONFIG_MAINTAINED.hypothesis
        assert "stable because it's still right" in AGENT_CONFIG_MAINTAINED.would_prove_wrong
        assert "agent instructions last change" in AGENT_CONFIG_MAINTAINED.question

    def test_outside_the_repository_has_its_own_question(self):
        assert "outside the repository" in AGENT_CONFIG_OUTSIDE.hypothesis
        assert AGENT_CONFIG_OUTSIDE.question


class TestPeople:
    def test_one_person_is_practicing(self):
        signal = signal4(run([config_pr(1, "alice")]))
        assert (signal.status, signal.level) == (SignalStatus.ASSESSED, Level.PRACTICING)

    def test_author_and_approver_is_sharing(self):
        signal = signal4(run([config_pr(1, "alice", reviews=(review("bob"),))]))
        assert signal.level is Level.SHARING

    def test_two_authors_is_sharing(self):
        signal = signal4(run([config_pr(1, "alice"), config_pr(2, "bob")]))
        assert signal.level is Level.SHARING

    def test_agent_author_does_not_count(self):
        pulls = [config_pr(1, "agent-robpurdie", reviews=(review("alice"),))]
        result = run(pulls)
        assert result.agent_config.people == ("alice",)
        assert signal4(result).level is Level.PRACTICING

    def test_agent_only_change_is_practicing_with_no_people(self):
        result = run([config_pr(1, "agent-robpurdie")])
        assert result.agent_config.people == ()
        assert signal4(result).level is Level.PRACTICING
        assert "none" in finding4(result).observation

    def test_bots_do_not_count(self):
        pulls = [
            config_pr(1, "alice", reviews=(review("release-robot"), review("ci[bot]", is_bot=True)))
        ]
        assert run(pulls).agent_config.people == ("alice",)

    def test_non_agent_bot_prs_are_left_out(self):
        result = run([config_pr(1, "renovate[bot]", is_bot=True)])
        assert result.agent_config.pr_numbers == ()

    def test_deleted_account_counts_as_nobody(self):
        result = run([config_pr(1, "alice", reviews=(review("ghost"),))])
        assert result.agent_config.people == ("alice",)
        assert result.agent_config.deleted is True
        assert signal4(result).level is Level.PRACTICING

    @pytest.mark.parametrize("state", ["COMMENTED", "CHANGES_REQUESTED", "DISMISSED", "PENDING"])
    def test_only_approvals_count(self, state):
        result = run([config_pr(1, "alice", reviews=(review("bob", state=state),))])
        assert result.agent_config.people == ("alice",)

    def test_author_who_also_approves_counts_once(self):
        result = run([config_pr(1, "alice", reviews=(review("alice"),))])
        assert result.agent_config.people == ("alice",)

    def test_prs_that_dont_change_configuration_dont_count(self):
        pulls = [config_pr(1, "alice"), pr(2, "bob", files=("src/app.py",), reviews=())]
        result = run(pulls)
        assert result.agent_config.pr_numbers == (1,)
        assert signal4(result).level is Level.PRACTICING


class TestNoChange:
    def test_configuration_present_but_unchanged_is_exploring(self):
        signal = signal4(run([pr(1, "alice", reviews=())], config=FOUND))
        assert (signal.status, signal.level) == (SignalStatus.ASSESSED, Level.EXPLORING)

    def test_exploring_finding_lists_what_was_found(self):
        observation = finding4(run([pr(1, reviews=())], config=FOUND)).observation
        assert "AGENTS.md" in observation and "no merged PR changed it" in observation

    def test_no_configuration_in_the_repository_is_unknown_not_exploring(self):
        result = run([pr(1, reviews=())], config=MISSING)
        signal = signal4(result)
        assert signal.status is SignalStatus.UNKNOWN and signal.level is None
        finding = finding4(result)
        assert "unknown, not Exploring" in finding.observation
        assert finding.question == AGENT_CONFIG_OUTSIDE.question

    def test_unreadable_file_list_is_unknown(self):
        result = run([pr(1, reviews=())], config=UNREADABLE)
        assert signal4(result).status is SignalStatus.UNKNOWN
        assert any("file list" in item and "signal 4" in item for item in result.cant_see)

    def test_files_not_read_is_unknown(self):
        result = assess(
            "example-org/example-repo", WINDOW, [pr(1, reviews=())], NO_CODEOWNERS, LISTS
        )
        assert signal4(result).status is SignalStatus.UNKNOWN

    def test_a_change_needs_no_file_list(self):
        assert signal4(run([config_pr(1, "alice")], config=UNREADABLE)).level is Level.PRACTICING


class TestUnreadableReviews:
    def test_one_known_person_is_unknown_never_one_person(self):
        result = run([config_pr(1, "alice", reviews=None, reviews_unread=True)])
        signal = signal4(result)
        assert signal.status is SignalStatus.UNKNOWN
        assert "reviews" in signal.reason
        assert result.agent_config.complete is False
        assert "unknown" in finding4(result).title

    def test_two_known_people_is_still_sharing(self):
        pulls = [
            config_pr(1, "alice", reviews=None, reviews_unread=True),
            config_pr(2, "bob", reviews=None, reviews_unread=True),
        ]
        assert signal4(run(pulls)).level is Level.SHARING

    def test_cant_see_says_approvals_couldnt_be_read(self):
        result = run([config_pr(1, "alice", reviews=None, reviews_unread=True)])
        assert any("signal 4" in item and "approved" in item for item in result.cant_see)


class TestRepoWide:
    @staticmethod
    def several():
        """Three teams, one of which changed agent configuration."""
        teams = {
            "@org/docs": [config_pr(1, "alice", files=("AGENTS.md",))],
            "@org/payments": [pr(2, "bob", files=("payments/a.py",), reviews=())],
            "@org/web": [pr(3, "carol", files=("web/b.py",), reviews=())],
        }
        return assess_teams(teams, LISTS, agent_config=FOUND)

    def test_every_team_gets_the_same_reading(self):
        result = self.several()
        readings = {g.name: next(s for s in g.signals if s.key == "4") for g in result.groups}
        assert readings["@org/payments"] == readings["@org/web"] == readings["@org/docs"]
        assert readings["@org/web"].level is Level.PRACTICING

    def test_one_finding_saying_its_shared(self):
        result = self.several()
        found = [f for f in result.findings if f.title.startswith("Agent configuration")]
        assert len(found) == 1
        assert SHARED in found[0].observation
        assert "isn't each team's own practice" in found[0].observation


class TestLevel:
    PASSED = (
        CiResult(
            source="check runs",
            name="tests",
            started_at=MERGED_AT,
            completed_at=MERGED_AT,
            outcome="success",
        ),
    )

    def agent_prs(self, count, start=1):
        return [
            pr(
                start + i,
                "agent-robpurdie",
                files=("src/a.py", "tests/test_a.py"),
                ci_results=self.PASSED,
                ci_times=(MERGED_AT,),
                ci_unread=(),
                reviews=(review("alice"), review("bob")),
            )
            for i in range(count)
        ]

    def team(self, result):
        return next(g for g in result.groups if g.name == WHOLE_REPOSITORY).level

    def test_exploring_signal_4_makes_delegation_exploring(self):
        result = run(self.agent_prs(10), config=FOUND)
        assert "4" in self.team(result).assessed
        assert self.team(result).delegation is Level.EXPLORING

    def test_unknown_signal_4_counts_neither_way(self):
        result = run(self.agent_prs(10), config=MISSING)
        assert "4" in self.team(result).unknown
        assert self.team(result).delegation is Level.PRACTICING

    def test_is_built(self):
        assert not any("Signal 4" in item for item in NOT_YET_CHECKED)
        assert not any("Signal 4" in item for item in run([]).not_yet_checked)

    def test_configuration_outside_the_repository_is_always_cant_see(self):
        assert any("outside the repository" in item for item in run([]).cant_see)


class TestFetch:
    def test_finds_configuration_files_on_the_default_branch(self):
        repo = mock_repo(load_recorded())
        source = fetch_agent_config(repo, PATTERNS)
        repo.get_git_tree.assert_called_once_with("main", recursive=True)
        assert source.status == "found"
        assert source.paths == (".claude/settings.json", "AGENTS.md")

    def test_folders_themselves_are_not_listed(self):
        source = fetch_agent_config(mock_repo(load_recorded()), PATTERNS)
        assert ".claude" not in source.paths

    def test_configured_patterns_are_used(self):
        patterns = AgentConfigPatterns(builtin=(), configured=("payments/",))
        assert fetch_agent_config(mock_repo(load_recorded()), patterns).paths == (
            "payments/refunds.py",
        )

    def test_none_found_is_missing(self):
        recorded = load_recorded()
        recorded["tree"]["entries"] = [{"path": "app.py", "type": "blob"}]
        assert fetch_agent_config(mock_repo(recorded), PATTERNS).status == "missing"

    def test_truncated_with_nothing_found_is_unreadable_not_missing(self):
        recorded = load_recorded()
        recorded["tree"] = {"truncated": True, "entries": [{"path": "app.py", "type": "blob"}]}
        source = fetch_agent_config(mock_repo(recorded), PATTERNS)
        assert source.status == "unreadable"
        assert "too large" in source.error

    def test_truncated_with_something_found_is_found(self):
        recorded = load_recorded()
        recorded["tree"]["truncated"] = True
        assert fetch_agent_config(mock_repo(recorded), PATTERNS).status == "found"

    def test_permission_error_is_unreadable(self):
        source = fetch_agent_config(mock_repo(load_recorded(), tree_error=forbidden()), PATTERNS)
        assert source.status == "unreadable"
        assert "403" in source.error

    @pytest.mark.parametrize("status", [404, 409])
    def test_empty_repository_is_missing(self, status):
        error = GithubException(status, {"message": "Git Repository is empty."}, None)
        source = fetch_agent_config(mock_repo(load_recorded(), tree_error=error), PATTERNS)
        assert source.status == "missing"

    def test_other_errors_are_raised(self):
        error = GithubException(500, {"message": "Server Error"}, None)
        with pytest.raises(GithubException):
            fetch_agent_config(mock_repo(load_recorded(), tree_error=error), PATTERNS)


class TestReport:
    # Signal 4's part of "File patterns used", under "How this scan works".
    HEADING = "**Agent instructions and settings (signal 4)**"

    def text(self, pulls=None, config=FOUND, patterns=None):
        pulls = [config_pr(1, "alice", reviews=(review("bob"),))] if pulls is None else pulls
        return render(run(pulls, config=config, patterns=patterns))

    def test_lists_every_built_in_pattern(self):
        part = section(self.text(), self.HEADING)
        for pattern in BUILTIN_AGENT_CONFIG_PATTERNS:
            assert f"`{pattern}`" in part

    def test_shows_configured_patterns_as_configured(self):
        patterns = AgentConfigPatterns(builtin=BUILTIN_AGENT_CONFIG_PATTERNS, configured=("ai/",))
        part = section(self.text(patterns=patterns), self.HEADING)
        line = next(x for x in part.splitlines() if "Added by the configuration" in x)
        assert "`ai/`" in line

    def test_says_the_reading_is_shared(self):
        assert SHARED in section(self.text(), self.HEADING)

    def test_shows_files_prs_and_people(self):
        part = section(self.text(), self.HEADING)
        assert "`AGENTS.md`" in part and "`.claude/settings.json`" in part
        assert "#1" in part
        assert "`alice`, `bob`" in part

    def test_says_how_to_add_a_path(self):
        assert "agent_config_patterns" in section(self.text(), self.HEADING)

    def test_file_list_that_couldnt_be_read(self):
        part = section(self.text(pulls=[], config=UNREADABLE), self.HEADING)
        assert "couldn't be read" in part

    def test_shows_a_deleted_account_and_unread_reviews(self):
        pulls = [
            config_pr(1, "alice", reviews=(review("ghost"),)),
            config_pr(2, "bob", reviews=None, reviews_unread=True),
        ]
        line = next(
            x
            for x in section(self.text(pulls=pulls), self.HEADING).splitlines()
            if "People who wrote or approved them" in x
        )
        assert "`alice`, `bob`, and a deleted account, not counted" in line
        assert "(reviews on some of these PRs couldn't be read)" in line

    def test_no_section_without_a_reading(self):
        result = dataclasses.replace(run([]), agent_config=None)
        assert self.HEADING not in render(result)

    def test_team_section_describes_signal_4(self):
        # Enough other PRs for the team to be read, so its signals are reported.
        pulls = [config_pr(1, "alice", reviews=(review("bob"),))] + prs(10, start=100, reviews=())
        text = self.text(pulls=pulls)
        block = text.split("### Agent instructions kept up to date (signal 4)")[1]
        block = block.split("\n### ")[0].split("\n## ")[0]
        assert "changed in 1 pull request. It changed only those files." in block
        assert "2 people wrote or approved them." in block
        assert "**This team:** changed, by 2 people." in block
