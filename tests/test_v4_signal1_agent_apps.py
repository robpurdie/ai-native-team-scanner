"""v4: signal 1 counts pull requests an agent app opened for a person (#107, decision 43).

They count with PRs from agent accounts, toward the minimum of 5 and the share, but only where
someone other than their author could approve them: the person who asked can't. With a roster,
someone else is listed on the author's team. Without one, someone other than the author approved a
merged PR in the window, and GitHub marks them as an owner, member or collaborator. Otherwise a
person working alone with agents stays unknown on signal 1, never low (decision 18). A PR whose app
couldn't be checked never makes signal 1 unknown by itself. No network.
"""

from datetime import timedelta

from scanner.v4.assessment import WHOLE_REPOSITORY, assess
from scanner.v4.config import BUILTIN_AGENT_APPS
from scanner.v4.models import AccountLists, CiResult, Level, Roster, SignalStatus
from scanner.v4.record import build_records
from scanner.v4.reporter import render
from tests.v4_helpers import MERGED_AT, NO_CODEOWNERS, WINDOW, pr, prs, review

AGENT = "agent-bot"
LISTS = AccountLists(
    agent_accounts=frozenset({AGENT, "copilot"}),
    machine_accounts=frozenset(),
    configured_agent_accounts=frozenset({AGENT}),
    agent_apps=BUILTIN_AGENT_APPS,
)
APP = "copilot-swe-agent"
WITH_TESTS = ("src/app.py", "tests/test_app.py")
CHECKED = MERGED_AT - timedelta(minutes=30)
PASSED = (CiResult("check runs", "tests", CHECKED, CHECKED, "success"),)
# An approval from someone GitHub shows as having access to the repository.
ACCESS = review("carol", author_association="COLLABORATOR")
SOLO_NOTE = (
    "Working alone with agents is a legitimate way to work, and this counts neither for nor "
    "against the team."
)


def checked(**kwargs):
    kwargs.setdefault("files", WITH_TESTS)
    kwargs.setdefault("ci_times", (CHECKED,))
    kwargs.setdefault("ci_unread", ())
    kwargs.setdefault("ci_results", PASSED)
    return kwargs


def agent_prs(count, start=1, reviews=(review("alice"),)):
    """PRs from an agent account, approved by a person unless reviews say otherwise."""
    return prs(count, start=start, author=AGENT, **checked(reviews=reviews))


def app_prs(count, start=200, author="bob", reviews=(ACCESS,), app=APP, **kwargs):
    """PRs an agent app opened for `author`, with checks passed."""
    return prs(count, start=start, author=author, opened_by_app=app, **checked(reviews=reviews))


def trailer_prs(count, start=700, author="bob"):
    """Agent-involved PRs a person opened, through a trailer: enough for the dimension."""
    trailer = ("Fix\n\nCo-Authored-By: Claude <noreply@anthropic.com>",)
    return prs(count, start=start, author=author, messages=trailer, **checked(reviews=()))


def filler(count, author="bob"):
    """PRs with no agent in them, so a team has the 10 merged PRs it needs to be assessed."""
    return prs(count, start=600, author=author, **checked(reviews=()))


def run(pulls, roster=None, lists=LISTS):
    return assess("example-org/example-repo", WINDOW, pulls, NO_CODEOWNERS, lists, roster=roster)


def roster(**teams):
    """A roster from team=(logins), each person on one team."""
    team_of = {login: name for name, logins in teams.items() for login in logins}
    return Roster(teams=tuple(teams), team_of=team_of, members=dict(teams))


def group(result, name=WHOLE_REPOSITORY):
    return next(g for g in result.groups if g.name == name)


def signal1(result, name=WHOLE_REPOSITORY):
    return next(s for s in group(result, name).signals if s.key == "1")


def reading(result, name=WHOLE_REPOSITORY):
    return group(result, name).agent_review


def section(text):
    return text.split("## Human review of agent work (signal 1)")[1].split("\n## ")[0]


def saw(text):
    return section(text).split("**What we saw:** ")[1].split("\n\n")[0].replace("\n", " ")


# ---------------------------------------------------------------------------- counting


class TestCounting:
    def test_counted_with_agent_account_prs(self):
        result = signal1(run(agent_prs(3) + app_prs(2)))
        assert (result.status, result.met, result.total) == (SignalStatus.ASSESSED, 5, 5)

    def test_app_prs_alone_reach_the_minimum(self):
        result = signal1(run(app_prs(5)))
        assert (result.status, result.met, result.total) == (SignalStatus.ASSESSED, 5, 5)

    def test_4_together_is_unknown_with_both_kinds_in_the_reason(self):
        result = signal1(run(agent_prs(2) + app_prs(2)))
        assert result.status is SignalStatus.UNKNOWN
        assert result.reason == (
            "4 PRs from agents, fewer than the 5 needed: 2 from agent accounts and 2 opened by an "
            "agent app for a person"
        )

    def test_the_share_and_the_prs_without_an_approval(self):
        result = signal1(run(app_prs(3) + app_prs(7, start=300, reviews=())))
        assert (result.met, result.total, result.level) == (3, 10, Level.EXPLORING)
        assert result.without == tuple(range(300, 307))

    def test_unread_reviews_on_an_app_pr_make_it_unknown(self):
        pulls = (
            agent_prs(5)
            + [pr(9, author="bob", opened_by_app=APP, reviews_unread=True, **checked())]
            + app_prs(1, reviews=(ACCESS,))
        )
        result = signal1(run(pulls))
        assert result.status is SignalStatus.UNKNOWN
        assert result.reason == "couldn't read reviews on 1 of 7 PRs from agents"

    def test_an_unlisted_app_doesnt_count(self):
        result = signal1(run(agent_prs(5) + app_prs(5, app="graphite-app")))
        assert result.total == 5

    def test_app_prs_leave_the_observation_on_agent_work_people_opened(self):
        trailer = ("Fix\n\nCo-Authored-By: Claude <noreply@anthropic.com>",)
        pulls = agent_prs(5) + app_prs(3) + prs(2, start=400, author="dana", messages=trailer)
        assert reading(run(pulls)).person_prs == (400, 401)

    def test_the_author_stays_on_their_roster_team(self):
        result = run(app_prs(5, author="bob"), roster(Payments=("bob", "dana")))
        assert [g.name for g in result.groups] == ["Payments"]
        assert signal1(result, "Payments").total == 5


# ---------------------------------------------------------------------------- who could approve


class TestWithARoster:
    def test_a_team_of_one_stays_unknown(self):
        result = run(app_prs(87, reviews=()), roster(Solo=("bob",)))
        signal = signal1(result, "Solo")
        assert signal.status is SignalStatus.UNKNOWN and signal.level is None
        assert reading(result, "Solo").alone_prs == tuple(range(200, 287))
        assert reading(result, "Solo").app_prs == ()
        assert reading(result, "Solo").basis == "roster"

    def test_a_team_of_one_still_counts_its_agent_account_prs(self):
        pulls = agent_prs(5, reviews=(review("bob"),)) + app_prs(87, reviews=())
        result = run(pulls, roster(Solo=("bob",)))
        signal = signal1(result, "Solo")
        assert (signal.status, signal.met, signal.total) == (SignalStatus.ASSESSED, 5, 5)

    def test_two_people_count_even_when_the_other_is_quiet(self):
        result = run(app_prs(5, reviews=()), roster(Pair=("bob", "dana")))
        signal = signal1(result, "Pair")
        assert (signal.met, signal.total, signal.level) == (0, 5, Level.EXPLORING)

    def test_a_large_team_counts(self):
        team = roster(Big=("bob", "dana", "erin", "frank", "gina"))
        assert signal1(run(app_prs(6, reviews=(review("dana"),)), team), "Big").met == 6

    def test_the_roster_decides_even_with_approvals_from_outside(self):
        result = run(app_prs(5, reviews=(ACCESS,)), roster(Solo=("bob",)))
        assert signal1(result, "Solo").status is SignalStatus.UNKNOWN


class TestWithoutARoster:
    def test_one_person_working_alone_stays_unknown(self):
        result = run(app_prs(10, reviews=()))
        assert signal1(result).status is SignalStatus.UNKNOWN
        assert reading(result).alone_prs == tuple(range(200, 210))
        assert reading(result).basis == "approvals"

    def test_a_solo_maintainer_approving_outsiders_prs(self):
        # The maintainer is the app PRs' author, so their own approvals don't show anyone else.
        mine = app_prs(10, reviews=())
        theirs = prs(
            5, start=500, author="erin", reviews=(review("bob", author_association="OWNER"),)
        )
        assert signal1(run(mine + theirs)).status is SignalStatus.UNKNOWN

    def test_a_drive_by_approval_doesnt_show_that_someone_could(self):
        for association in ("CONTRIBUTOR", "NONE", "FIRST_TIME_CONTRIBUTOR", ""):
            outside = review("frank", author_association=association)
            pulls = app_prs(10, reviews=()) + prs(1, start=500, author="erin", reviews=(outside,))
            assert signal1(run(pulls)).status is SignalStatus.UNKNOWN, association

    def test_a_collaborators_approval_does(self):
        pulls = app_prs(10, reviews=()) + prs(1, start=500, author="erin", reviews=(ACCESS,))
        signal = signal1(run(pulls))
        assert (signal.status, signal.met, signal.total) == (SignalStatus.ASSESSED, 0, 10)

    def test_owner_and_member_too(self):
        for association in ("OWNER", "MEMBER"):
            approver = review("carol", author_association=association)
            pulls = app_prs(5, reviews=()) + prs(1, start=500, reviews=(approver,))
            assert signal1(run(pulls)).status is SignalStatus.ASSESSED, association

    def test_an_approval_on_a_bot_pr_counts(self):
        bot = prs(1, start=500, author="dependabot[bot]", is_bot=True, reviews=(ACCESS,))
        assert signal1(run(app_prs(5, reviews=()) + bot)).status is SignalStatus.ASSESSED

    def test_an_approval_after_the_merge_doesnt(self):
        late = review(
            "carol", author_association="COLLABORATOR", submitted_at=MERGED_AT + timedelta(days=1)
        )
        pulls = app_prs(5, reviews=()) + prs(1, start=500, reviews=(late,))
        assert signal1(run(pulls)).status is SignalStatus.UNKNOWN

    def test_each_author_by_who_else_approved(self):
        # Only bob approves others' work: dana's app PRs count, bob's don't.
        owner = review("bob", author_association="OWNER")
        pulls = app_prs(5, author="dana", reviews=(owner,)) + app_prs(
            3, start=300, author="bob", reviews=()
        )
        result = run(pulls)
        assert reading(result).app_prs == tuple(range(200, 205))
        assert reading(result).alone_prs == (300, 301, 302)


# ---------------------------------------------------------------------------- couldn't check


class TestCouldntCheck:
    def test_never_makes_it_unknown(self):
        pulls = agent_prs(5) + prs(3, start=50, opened_by_app=None, **checked(reviews=()))
        signal = signal1(run(pulls))
        assert (signal.status, signal.met, signal.total) == (SignalStatus.ASSESSED, 5, 5)
        assert (reading(run(pulls)).apps_unchecked, reading(run(pulls)).person_authored) == (3, 3)

    def test_the_minimum_still_applies(self):
        pulls = agent_prs(4) + prs(3, start=50, opened_by_app=None)
        signal = signal1(run(pulls))
        assert signal.status is SignalStatus.UNKNOWN
        assert signal.reason == "4 PRs from agent accounts, fewer than the 5 needed"

    def test_the_identified_app_prs_still_count(self):
        pulls = app_prs(5) + prs(3, start=50, opened_by_app=None)
        assert signal1(run(pulls)).total == 5


# ---------------------------------------------------------------------------- levels


class TestLevels:
    def test_a_team_of_one_isnt_lowered_by_its_app_prs(self):
        result = run(app_prs(87, reviews=()), roster(Solo=("bob",)))
        level = group(result, "Solo").level
        assert "1" not in level.assessed
        assert level.delegation is not Level.EXPLORING

    def test_a_team_with_someone_else_can_be_lowered(self):
        result = run(app_prs(10, reviews=()), roster(Pair=("bob", "dana")))
        assert group(result, "Pair").level.delegation is Level.EXPLORING


# ---------------------------------------------------------------------------- the report


class TestReportCounted:
    def test_both_kinds(self):
        pulls = agent_prs(4) + app_prs(3) + app_prs(2, start=300, reviews=()) + filler(1)
        text = render(run(pulls))
        assert saw(text).startswith(
            "a person approved 7 of the 9 pull requests from agents before they were merged."
        )
        assert (
            "Of the 9, 4 came from agent accounts and 5 were opened by an agent app for the "
            "person who asked for the work, who can't approve them, so any approval came from "
            "someone else. Someone else could approve them: a person other than their author, "
            "whom GitHub shows as having access to the repository, approved a pull request here "
            "in the 90 days."
        ) in saw(text)

    def test_only_app_prs(self):
        assert (
            "All 5 were opened by an agent app for the person who asked for the work, who can't "
            "approve them, so any approval came from someone else."
        ) in saw(render(run(app_prs(5) + filler(5))))

    def test_one_app_pr(self):
        text = saw(render(run(agent_prs(5) + app_prs(1) + filler(4))))
        assert (
            "Of the 6, 5 came from agent accounts and 1 was opened by an agent app for the person "
            "who asked for the work, who can't approve it, so any approval came from someone "
            "else. Someone else could approve it:"
        ) in text

    def test_one_agent_account_pr(self):
        assert "Of the 6, 1 came from an agent account and 5 were opened" in saw(
            render(run(agent_prs(1) + app_prs(5) + filler(4)))
        )

    def test_the_roster_as_the_basis(self):
        text = saw(render(run(app_prs(5) + filler(5), roster(Pair=("bob", "dana")))))
        assert "Someone else could approve them: the roster lists others on this team." in text

    def test_the_summary_in_whats_working(self):
        text = render(run(agent_prs(4) + app_prs(6)))
        assert (
            "3. ✨ **What's working.** A person approved all 10 pull requests from agents before "
            "they were merged."
        ) in text

    def test_only_agent_account_prs_reads_as_before(self):
        assert saw(render(run(agent_prs(10)))) == (
            "a person approved all 10 pull requests from agent accounts before they were merged."
        )


class TestReportUnknown:
    def test_too_few(self):
        text = saw(render(run(agent_prs(1) + app_prs(2) + trailer_prs(3) + prs(4, start=600))))
        assert text.startswith(
            "whether a person approves agent work before it's merged is unknown, not low: 3 pull "
            "requests came from agents in the 90 days, fewer than the 5 needed (1 from an agent "
            "account and 2 opened by an agent app for a person). Someone else could approve them:"
        )

    def test_a_team_of_one_with_a_roster(self):
        result = run(app_prs(87, reviews=()) + prs(3, start=600), roster(Solo=("bob",)))
        assert saw(render(result)) == (
            "whether a person approves agent work before it's merged is unknown, not low. An "
            "agent app opened 87 pull requests for the person who asked for the work, but they "
            "can't count here: that person can't approve them, and the roster lists no one else "
            "on this team who could. No pull requests came from agent accounts. " + SOLO_NOTE
        )

    def test_one_person_without_a_roster(self):
        assert saw(render(run(app_prs(10, reviews=())))) == (
            "whether a person approves agent work before it's merged is unknown, not low. An "
            "agent app opened 10 pull requests for the person who asked for the work, but they "
            "can't count here: that person can't approve them, and no one else with access to "
            "the repository approved a pull request here in the 90 days. No pull requests came "
            "from agent accounts. " + SOLO_NOTE
        )

    def test_one_app_pr_and_a_few_agent_account_prs(self):
        pulls = (
            agent_prs(2, reviews=(review("bob"),))
            + app_prs(1, reviews=())
            + trailer_prs(3)
            + filler(4)
        )
        assert saw(render(run(pulls, roster(Solo=("bob",))))).startswith(
            "whether a person approves agent work before it's merged is unknown, not low. An "
            "agent app opened 1 pull request for the person who asked for the work, but it can't "
            "count here: that person can't approve it, and the roster lists no one else on this "
            "team who could. 2 pull requests came from agent accounts in the 90 days, fewer than "
            "the 5 needed. " + SOLO_NOTE
        )

    def test_a_team_of_one_assessed_on_agent_account_prs(self):
        pulls = agent_prs(5, reviews=(review("bob"),)) + app_prs(3, reviews=()) + filler(2)
        assert saw(render(run(pulls, roster(Solo=("bob",))))) == (
            "a person approved all 5 pull requests from agent accounts before they were merged. "
            "An agent app also opened 3 pull requests for the person who asked for the work, but "
            "they can't count here: that person can't approve them, and the roster lists no one "
            "else on this team who could. " + SOLO_NOTE
        )

    def test_the_summary_and_question_are_unchanged(self):
        part = section(render(run(app_prs(10, reviews=()))))
        assert (
            "💬 **Question:** When an agent writes a change, what happens before it's merged?"
            in (part)
        )
        assert "**This team:** unknown, so it counts neither for nor against the team." in part


class TestReportCouldntCheck:
    def test_added_to_the_reading(self):
        pulls = agent_prs(5) + prs(3, start=50, opened_by_app=None) + prs(5, start=60)
        assert saw(render(run(pulls))).endswith(
            "Aints couldn't check whether an agent app opened 3 of the 8 pull requests people "
            "authored, so any it did open aren't counted here."
        )

    def test_one(self):
        pulls = agent_prs(5) + prs(1, start=50, opened_by_app=None) + prs(5, start=60)
        assert saw(render(run(pulls))).endswith(
            "Aints couldn't check whether an agent app opened 1 of the 6 pull requests people "
            "authored, so if it did, it isn't counted here."
        )


class TestFinding:
    def finding(self, result, unknown=False, name=WHOLE_REPOSITORY):
        title = "Human review of agent work" + (", unknown" if unknown else "")
        return next(f for f in result.findings if f.title == f"{title}: {name}")

    def test_both_kinds_and_the_basis(self):
        observation = self.finding(run(agent_prs(4) + app_prs(5))).observation
        assert observation.startswith(
            "A person approved 9 of 9 PRs from agents before the merge (100%): 4 from agent "
            "accounts and 5 opened by an agent app for a person."
        )
        assert (
            "Someone else could approve the app's PRs: someone other than their author, with "
            "access to the repository, approved a PR in the window."
        ) in observation

    def test_a_team_of_one(self):
        result = run(
            agent_prs(5, reviews=(review("bob"),)) + app_prs(3, reviews=()), roster(Solo=("bob",))
        )
        assert (
            "PRs an agent app opened for a person, not counted because no one else could approve "
            "them (the roster lists no one else on this team): 3."
        ) in self.finding(result, name="Solo").observation


class TestRecord:
    def test_the_counts_include_app_prs_with_no_format_change(self):
        text = build_records(run(agent_prs(4) + app_prs(5) + filler(1)), MERGED_AT)[0][1]
        block = text.split('id = "signal-1"')[1].split("[[finding]]")[0]
        assert "met = 9" in block and "total = 9" in block
        assert "format_version = 3" in text
