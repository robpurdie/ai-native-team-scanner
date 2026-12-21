"""v4: the two shapes of a Copilot coding agent PR, as observed on December 21, 2026 (#36).

Since late October 2026, most Copilot agent PRs are authored by the person who asked, with
Copilot credited only as co-author in the commits. Older PRs keep Copilot as their author. Both
must count as agent-involved, Copilot must never count as a person, and with a roster each PR
must count toward the right person's team (decisions 8, 38 and 39).
"""

from scanner.v4.assessment import assess
from scanner.v4.attribution import attribute
from scanner.v4.config import BUILTIN_AGENT_ACCOUNTS, load_account_lists
from scanner.v4.detectors import agent_involvement, classify_account, human_coauthors, pr_people
from scanner.v4.models import AccountKind, Involvement, Roster
from tests.v4_helpers import NO_CODEOWNERS, WINDOW, pr, review

BUILT_IN = load_account_lists(None)
ROSTER = Roster(teams=("Payments", "Search"), team_of={"alice": "Payments", "bob": "Search"})

# The trailers as GitHub writes them: the coding agent's, and the Copilot CLI's.
AGENT_TRAILER = (
    "Co-authored-by: copilot-swe-agent[bot] <198982749+Copilot@users.noreply.github.com>"
)
CLI_TRAILER = "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"


def todays_pr(trailer=AGENT_TRAILER, **kwargs):
    """A Copilot agent PR in today's shape: a person is the author of the PR and every commit."""
    return pr(
        author="alice",
        messages=("Initial plan", f"Fix rounding in refunds\n\n{trailer}"),
        **kwargs,
    )


def older_pr(messages=("Fix rounding in refunds",), **kwargs):
    """A Copilot agent PR in the older shape: Copilot, a bot, is the author."""
    return pr(author="Copilot", is_bot=True, messages=messages, **kwargs)


def kind(pull):
    return classify_account(pull.author, pull.author_is_bot, BUILT_IN)


def team_of(pull):
    result = attribute([pull], {pull.author: kind(pull)}, ROSTER, BUILT_IN)
    return next(iter(result.teams), None)


class TestTodaysShape:
    def test_is_agent_involved_through_the_trailer(self):
        assert agent_involvement(todays_pr(), kind(todays_pr())) == frozenset(
            {Involvement.CO_AUTHOR_TRAILER}
        )

    def test_the_copilot_cli_trailer_counts_the_same(self):
        pull = todays_pr(trailer=CLI_TRAILER)
        assert agent_involvement(pull, kind(pull)) == frozenset({Involvement.CO_AUTHOR_TRAILER})

    def test_its_author_is_a_person(self):
        assert kind(todays_pr()) is AccountKind.PERSON

    def test_copilot_is_never_a_person(self):
        pull = todays_pr(
            assignees=(("Copilot", True), ("alice", False)),
            reviews=(
                review("Copilot", state="COMMENTED", is_bot=True),
                review("copilot-swe-agent[bot]", state="COMMENTED", is_bot=True),
            ),
        )
        people, _ = pr_people(pull, BUILT_IN)
        assert people == frozenset({"alice"})
        assert human_coauthors(pull, BUILT_IN) == ()

    def test_no_trailer_names_a_person(self):
        for trailer in (AGENT_TRAILER, CLI_TRAILER):
            assert human_coauthors(todays_pr(trailer=trailer), BUILT_IN) == ()

    def test_counts_toward_the_authors_team(self):
        assert team_of(todays_pr()) == "Payments"

    def test_copilot_as_assignee_changes_nothing(self):
        pull = todays_pr(assignees=(("Copilot", True), ("alice", False)))
        assert team_of(pull) == "Payments"
        assert agent_involvement(pull, kind(pull)) == frozenset({Involvement.CO_AUTHOR_TRAILER})

    def test_an_approval_by_someone_on_another_team_doesnt_move_it(self):
        assert team_of(todays_pr(reviews=(review("bob"),))) == "Payments"

    def test_the_assessment_counts_it_as_agent_involved(self):
        result = assess(
            "example-org/example-repo",
            WINDOW,
            [todays_pr()],
            NO_CODEOWNERS,
            BUILT_IN,
            roster=ROSTER,
        )
        assert result.agent_involved_pr_count == 1
        (group,) = result.groups
        assert group.name == "Payments"
        assert group.agent_involved_count == 1


class TestOlderShape:
    def test_copilot_as_author_is_an_agent(self):
        assert kind(older_pr()) is AccountKind.AGENT

    def test_is_agent_involved_as_an_agent_authored_pr(self):
        assert Involvement.AGENT_AUTHOR in agent_involvement(older_pr(), kind(older_pr()))

    def test_a_co_author_who_is_a_person_decides_the_team(self):
        message = "Fix rounding\n\nCo-authored-by: bob <5678+bob@users.noreply.github.com>"
        assert team_of(older_pr(messages=(message,))) == "Search"

    def test_without_a_person_trailer_the_assignee_decides(self):
        pull = older_pr(assignees=(("bob", False), ("Copilot", True)))
        assert team_of(pull) == "Search"


class TestBuiltInAgentAccounts:
    def test_both_copilot_logins_stay(self):
        # "copilot" is the login most REST endpoints show for the agent; "copilot-swe-agent[bot]"
        # is its bot login, which the reviews endpoint shows, and the name in its trailers.
        assert {"copilot", "copilot-swe-agent[bot]"} <= BUILTIN_AGENT_ACCOUNTS
