"""v4: signal 8, ownership spread. Review data, areas, assessment and report."""

import re
from datetime import datetime, timedelta, timezone

import pytest
from github import GithubException

from scanner.models import ObservationWindow
from scanner.v4.areas import ROOT_AREA, area_of
from scanner.v4.assessment import NOT_YET_CHECKED, WHOLE_REPOSITORY, assess
from scanner.v4.codeowners import parse_codeowners, rule_for
from scanner.v4.detectors import is_deleted_account, pr_people
from scanner.v4.github_source import fetch_merged_prs
from scanner.v4.models import COMPREHENSION, AccountLists, Level, Review, SignalStatus
from scanner.v4.reporter import render
from scanner.v4.thresholds import MIN_PEOPLE_PER_AREA, OWNERSHIP_SPREAD
from tests.v4_helpers import NO_CODEOWNERS, WINDOW, codeowners, load_recorded, mock_repo, pr, review

LISTS = AccountLists(
    agent_accounts=frozenset({"agent-robpurdie"}),
    machine_accounts=frozenset({"release-robot"}),
)
OWNERS = "* @org/platform\n/payments/ @org/payments\n"


def run(pulls, source=NO_CODEOWNERS, lists=LISTS):
    return assess("example-org/example-repo", WINDOW, pulls, source, lists)


def window_of(days):
    """A window of this many days, ending where the shared WINDOW ends."""
    return ObservationWindow(
        start_date=WINDOW.end_date - timedelta(days=days), end_date=WINDOW.end_date
    )


def team(result, name=WHOLE_REPOSITORY):
    return next(g for g in result.groups if g.name == name)


def signal8(result, name=WHOLE_REPOSITORY):
    return next(s for s in team(result, name).signals if s.key == "8")


def spread_finding(result):
    return next(f for f in result.findings if f.title.startswith("Ownership spread"))


def areas(result, name=WHOLE_REPOSITORY):
    return {a.area: a for a in team(result, name).areas}


def spread(met, total):
    """`total` PRs, each in its own area; `met` of them reviewed by a second person."""
    return [
        pr(i, "alice", files=(f"a{i}/x.py",), reviews=(review("bob"),) if i <= met else ())
        for i in range(1, total + 1)
    ]


def section(text, heading):
    return text.split(heading)[1].split("\n## ")[0]


# The report's list of areas and their people, under "How this scan works".
AREAS = "<summary>People per area (signal 8)</summary>"


class TestPrPeople:
    def test_author_and_reviewers_who_are_people(self):
        people, complete = pr_people(pr(1, "alice", reviews=(review("bob"),)), LISTS)
        assert people == {"alice", "bob"} and complete is True

    def test_agent_author_doesnt_count_but_its_human_reviewer_does(self):
        people, _ = pr_people(pr(1, "agent-robpurdie", reviews=(review("alice"),)), LISTS)
        assert people == {"alice"}

    @pytest.mark.parametrize(
        "reviewer",
        [
            review("copilot-pull-request-reviewer", is_bot=True),
            review("renovate[bot]"),
            review("release-robot"),
            review("agent-robpurdie"),
        ],
    )
    def test_agents_and_bots_never_count_as_reviewers(self, reviewer):
        people, _ = pr_people(pr(1, "alice", reviews=(reviewer,)), LISTS)
        assert people == {"alice"}

    def test_author_who_also_reviewed_counts_once(self):
        pull = pr(1, "alice", reviews=(review("alice", "COMMENTED"), review("alice")))
        assert pr_people(pull, LISTS)[0] == {"alice"}

    def test_pending_reviews_dont_count(self):
        pull = pr(1, "alice", reviews=(review("bob", "PENDING", submitted_at=None),))
        assert pr_people(pull, LISTS)[0] == {"alice"}

    @pytest.mark.parametrize("state", ["APPROVED", "CHANGES_REQUESTED", "COMMENTED", "DISMISSED"])
    def test_any_submitted_review_counts(self, state):
        assert "bob" in pr_people(pr(1, "alice", reviews=(review("bob", state),)), LISTS)[0]

    def test_states_narrows_the_reviews_counted(self):
        pull = pr(1, "alice", reviews=(review("bob"), review("carol", "COMMENTED")))
        people, _ = pr_people(pull, LISTS, states={"APPROVED"})
        assert people == {"alice", "bob"}

    def test_unread_reviews_are_incomplete(self):
        people, complete = pr_people(pr(1, "alice"), LISTS)
        assert people == {"alice"} and complete is False

    def test_deleted_accounts_count_as_nobody(self):
        assert pr_people(pr(1, "ghost", reviews=(review("ghost"),)), LISTS)[0] == set()

    def test_is_deleted_account(self):
        assert is_deleted_account("ghost") and is_deleted_account("Ghost")
        assert not is_deleted_account("alice")


class TestAreaOf:
    def test_top_level_folder_without_a_rule(self):
        assert area_of("src/app.py", None) == "src/"
        assert area_of("src/a/b/c.py", None) == "src/"

    def test_root_files_form_one_area(self):
        assert area_of("README.md", None) == ROOT_AREA
        assert area_of("setup.py", None) == ROOT_AREA

    def test_owned_rule_gives_its_pattern(self):
        rules, _ = parse_codeowners(OWNERS)
        assert area_of("payments/x.py", rule_for("payments/x.py", rules)) == "/payments/"
        assert area_of("src/x.py", rule_for("src/x.py", rules)) == "*"

    def test_rule_with_no_owners_falls_back_to_the_top_level_folder(self):
        rules, _ = parse_codeowners("* @all\n/vendor/\n")
        assert area_of("vendor/lib.js", rule_for("vendor/lib.js", rules)) == "vendor/"


class TestAreasInTheAssessment:
    def test_no_codeowners_uses_top_level_folders_and_one_root_area(self):
        pulls = [pr(1, files=("src/a.py", "docs/x.md", "README.md", "setup.py"), reviews=())]
        assert set(areas(run(pulls))) == {"src/", "docs/", ROOT_AREA}

    def test_people_per_area(self):
        pulls = [
            pr(1, "alice", files=("src/a.py",), reviews=(review("bob"),)),
            pr(2, "carol", files=("docs/x.md",), reviews=()),
            pr(3, "dave", files=("src/b.py",), reviews=()),
        ]
        found = areas(run(pulls))
        assert found["src/"].people == ("alice", "bob", "dave")
        assert found["src/"].pr_numbers == (1, 3)
        assert found["docs/"].people == ("carol",)

    def test_agent_work_with_no_human_review_has_no_people(self):
        found = areas(run([pr(1, "agent-robpurdie", files=("src/a.py",), reviews=())]))
        assert found["src/"].people == ()

    def test_codeowners_areas_are_rule_patterns_and_each_keeps_its_owners(self):
        pulls = [pr(1, "alice", files=("payments/x.py", "src/a.py"), reviews=())]
        result = run(pulls, codeowners(OWNERS))
        assert [g.name for g in result.groups] == [WHOLE_REPOSITORY]
        assert {name: a.owners for name, a in areas(result).items()} == {
            "/payments/": ("@org/payments",),
            "*": ("@org/platform",),
        }

    def test_files_no_rule_matches_fall_back_to_top_level_folders(self):
        pulls = [pr(1, files=("payments/x.py", "src/a.py"), reviews=())]
        result = run(pulls, codeowners("/payments/ @org/payments\n"))
        assert set(areas(result)) == {"/payments/", "src/"}
        assert areas(result)["src/"].owners == ()

    def test_an_owned_path_and_an_unowned_folder_of_the_same_name_stay_apart(self):
        # The second rule names no owners, so payments/vendor/ has none, and its area is its
        # top-level folder: payments/, the same text as the first rule's path.
        source = codeowners("payments/ @org/payments\npayments/vendor/\n")
        pulls = [
            pr(1, "alice", files=("payments/x.py",), reviews=()),
            pr(2, "bob", files=("payments/vendor/y.py",), reviews=()),
        ]
        found = [(a.area, a.owners, a.people) for a in team(run(pulls, source)).areas]
        assert found == [
            ("payments/", (), ("bob",)),
            ("payments/", ("@org/payments",), ("alice",)),
        ]

    def test_unreadable_codeowners_falls_back_to_top_level_folders(self):
        from scanner.v4.models import CodeownersSource

        source = CodeownersSource(status="unreadable", path="CODEOWNERS", error="403")
        result = run([pr(1, files=("src/a.py",), reviews=())], source)
        assert set(areas(result)) == {"src/"}

    def test_bot_prs_and_their_reviewers_are_left_out(self):
        pulls = [
            pr(1, "dependabot[bot]", files=("deps/x.txt",), reviews=(review("carol"),)),
            pr(2, "alice", files=("src/a.py",), reviews=()),
        ]
        result = run(pulls)
        assert set(areas(result)) == {"src/"}
        assert "carol" not in result.people


class TestSignal8:
    def test_threshold(self):
        assert OWNERSHIP_SPREAD.value == 0.80
        assert MIN_PEOPLE_PER_AREA == 2
        assert "8. Ownership spread" in OWNERSHIP_SPREAD.source

    def test_80_percent_raises_no_question(self):
        result = signal8(run(spread(80, 100)))
        assert (result.met, result.total, result.raises_question) == (80, 100, False)
        assert result.level is None

    def test_79_percent_raises_the_question(self):
        result = signal8(run(spread(79, 100)))
        assert (result.met, result.total, result.raises_question) == (79, 100, True)

    def test_has_no_level(self):
        result = signal8(run(spread(0, 10)))
        assert result.raises_question is True
        assert result.level is None

    def test_area_with_no_people_is_below_two(self):
        pulls = [pr(1, "agent-robpurdie", files=("src/a.py",), reviews=())]
        assert signal8(run(pulls)).met == 0

    def test_is_built_and_counts_toward_no_level(self):
        result = run(spread(10, 10))
        assert signal8(result).status is SignalStatus.ASSESSED
        assert signal8(result).dimension == COMPREHENSION
        assert "8" not in team(result).level.assessed
        assert not any("Signal 8" in item for item in NOT_YET_CHECKED)
        assert not any("Signal 8" in item for item in result.not_yet_checked)

    def test_same_team_at_0_and_100_percent_gets_the_same_level(self):
        """Decisions 11 and 32: signal 8 raises a question; it can't lower a team's level."""

        def team_at(met):
            pulls = [
                pr(
                    i,
                    "alice",
                    files=(f"a{i}/x.py", f"a{i}/test_x.py"),
                    reviews=(review("bob"),) if i <= met else (),
                )
                for i in range(1, 11)
            ]
            return team(run(pulls)).level

        low, high = team_at(0), team_at(10)
        assert signal8(run(spread(0, 10))).raises_question is True
        assert low == high
        assert low.engineering is Level.PRACTICING

    def test_finding_asks_its_question_only_below_80_percent(self):
        below = run(spread(79, 100))
        at = run(spread(80, 100))
        assert spread_finding(below).question == OWNERSHIP_SPREAD.question.format(days=90)
        assert spread_finding(at).question.startswith("None raised")
        assert "80%" in spread_finding(at).question
        assert "no level" in spread_finding(at).observation

    @pytest.mark.parametrize("days", [90, 30])
    def test_question_uses_the_windows_length(self, days):
        result = assess(
            "example-org/example-repo", window_of(days), spread(0, 10), NO_CODEOWNERS, LISTS
        )
        assert spread_finding(result).question == (
            f"If the one person who's worked on this area in the {days} days were away, "
            "who would pick it up?"
        )


class TestUnreadableReviews:
    def test_one_known_person_is_unknown_never_one_person(self):
        pulls = [pr(1, "alice", files=("src/a.py",), reviews_unread=True)]
        result = run(pulls)
        assert areas(result)["src/"].complete is False
        signal = signal8(result)
        assert signal.status is SignalStatus.UNKNOWN
        assert "reviews" in signal.reason

    def test_two_known_people_is_still_met(self):
        pulls = [pr(1, "alice", files=("src/a.py",)), pr(2, "bob", files=("src/b.py",))]
        signal = signal8(run(pulls))
        assert signal.status is SignalStatus.ASSESSED and (signal.met, signal.total) == (1, 1)

    def test_cant_see_says_reviews_couldnt_be_read(self):
        result = run([pr(1, "alice", files=("src/a.py",))])
        assert any("Reviews" in item and "signal 8" in item for item in result.cant_see)

    def test_no_cant_see_line_when_reviews_were_read(self):
        result = run([pr(1, "alice", files=("src/a.py",), reviews=())])
        assert not any("Reviews" in item for item in result.cant_see)

    def test_unknown_finding(self):
        result = run([pr(1, "alice", files=("src/a.py",))])
        finding = next(f for f in result.findings if f.title.startswith("Ownership spread"))
        assert finding.title == f"Ownership spread, unknown: {WHOLE_REPOSITORY}"
        assert "unknown, not one person" in finding.observation

    def test_unknown_finding_asks_with_the_windows_length(self):
        pulls = [pr(1, "alice", files=("src/a.py",))]
        result = assess("example-org/example-repo", window_of(30), pulls, NO_CODEOWNERS, LISTS)
        question = spread_finding(result).question
        assert "in the 30 days" in question
        assert "{days}" not in question


class TestDeletedAccounts:
    def test_deleted_account_counts_as_nobody(self):
        pulls = [pr(1, "alice", files=("src/a.py",), reviews=(review("ghost"),))]
        result = run(pulls)
        area = areas(result)["src/"]
        assert area.people == ("alice",) and area.deleted is True
        assert signal8(result).met == 0

    def test_deleted_account_isnt_among_the_people(self):
        result = run([pr(1, "ghost", files=("src/a.py",), reviews=())])
        assert "ghost" not in result.people
        assert "- Deleted accounts, not counted as people: a deleted account" in render(result)

    def test_area_table_shows_a_deleted_account(self):
        pulls = [
            pr(1, "alice", files=("src/a.py",), reviews=(review("ghost"),)),
            pr(2, "ghost", files=("docs/a.md",), reviews=()),
        ]
        text = section(render(run(pulls)), AREAS)
        assert "- `src/`: `alice`, a deleted account" in text
        assert "- `docs/`: none (a deleted account)" in text

    def test_no_deleted_accounts_line_without_one(self):
        text = render(run([pr(1, "alice", reviews=())]))
        assert "Deleted accounts" not in text


class TestWhoWasCounted:
    def test_human_reviewer_is_counted_as_a_person(self):
        result = run([pr(1, "alice", reviews=(review("bob"),))])
        assert result.people == ["alice", "bob"]

    def test_agent_and_bot_reviewers_are_listed_under_their_kind(self):
        reviews = (review("agent-robpurdie"), review("copilot-reviewer", is_bot=True))
        result = run([pr(1, "alice", reviews=reviews)])
        assert result.people == ["alice"]
        assert "agent-robpurdie" in result.agents
        assert "copilot-reviewer" in result.bots

    def test_unlisted_automation_reviewer_shows_among_the_people(self):
        result = run([pr(1, "alice", reviews=(review("deploy-helper"),))])
        assert "deploy-helper" in result.people

    def test_finding_and_report_say_authors_and_reviewers(self):
        result = run([pr(1, "alice", reviews=(review("bob"),))])
        finding = next(f for f in result.findings if f.title == "Who was counted as people")
        assert "authors and reviewers of merged PRs" in finding.observation
        assert "(authors and reviewers of merged pull requests)" in render(result)


class TestFindingAndReport:
    def test_finding_gives_the_share_and_the_areas_below_two(self):
        pulls = [
            pr(1, "alice", files=("src/a.py",), reviews=(review("bob"),)),
            pr(2, "carol", files=("docs/x.md",), reviews=()),
        ]
        result = run(pulls)
        finding = next(f for f in result.findings if f.title.startswith("Ownership spread"))
        assert finding.title == f"Ownership spread: {WHOLE_REPOSITORY}"
        assert "1 of 2 areas" in finding.observation and "50%" in finding.observation
        assert "`docs/` (`carol`)" in finding.observation
        assert "`src/`" not in finding.observation
        assert finding.hypothesis == OWNERSHIP_SPREAD.hypothesis
        assert finding.would_prove_wrong and finding.question

    def test_report_lists_each_area_with_names_and_no_counts(self):
        pulls = [
            pr(1, "alice", files=("src/a.py",), reviews=(review("bob"),)),
            pr(2, "alice", files=("src/b.py",), reviews=(review("bob"),)),
            pr(3, "carol", files=("docs/x.md",), reviews=()),
        ]
        text = section(render(run(pulls)), AREAS)
        # One team: its areas are listed without a team label.
        assert "Whole repository" not in text
        assert "- `src/`: `alice`, `bob`" in text
        assert "- `docs/`: `carol`" in text
        for name in ("alice", "bob", "carol"):
            assert not re.search(rf"{name}`?\W*\(?\d", text)

    def test_report_says_who_looks_after_each_area(self):
        source = codeowners("/payments/ @org/payments @org/risk\n/web/ @org/web\n")
        pulls = [
            pr(1, "alice", files=("payments/x.py", "src/a.py"), reviews=()),
            pr(2, "bob", files=("web/y.py",), reviews=()),
        ]
        text = section(render(run(pulls, source)), AREAS)
        assert (
            "Looked after by `@org/payments`, `@org/risk`:\n\n- `/payments/`: `alice`\n\n"
            "Looked after by `@org/web`:\n\n- `/web/`: `bob`\n\n"
            "No named owner:\n\n- `src/`: `alice`"
        ) in text

    def test_report_has_no_owner_headings_when_no_owner_is_named(self):
        text = section(render(run([pr(1, files=("src/a.py",), reviews=())])), AREAS)
        assert "Looked after by" not in text
        assert "No named owner" not in text

    def test_report_marks_areas_where_reviews_couldnt_be_read(self):
        text = section(render(run([pr(1, "alice", files=("src/a.py",))])), AREAS)
        assert "`alice` (reviews on some of its PRs couldn't be read)" in text

    def test_root_area_is_a_label_not_a_path(self):
        result = run([pr(1, "alice", files=("README.md",), reviews=())])
        text = section(render(result), AREAS)
        assert f"- {ROOT_AREA}: `alice`" in text
        finding = next(f for f in result.findings if f.title.startswith("Ownership spread"))
        assert f"{ROOT_AREA} (`alice`)" in finding.observation
        assert f"`{ROOT_AREA}`" not in finding.observation

    def test_team_with_no_areas_gets_no_list_or_finding(self):
        result = run([])
        assert not any(f.title.startswith("Ownership spread") for f in result.findings)
        assert "### " not in section(render(result), AREAS)

    def test_report_shows_none_for_an_area_with_no_people(self):
        pulls = [pr(1, "agent-robpurdie", files=("src/a.py",), reviews=())]
        text = section(render(run(pulls)), AREAS)
        assert "- `src/`: none" in text


class TestFetchReviews:
    def fetch(self, recorded=None):
        repo = mock_repo(recorded or load_recorded())
        return repo, {p.number: p for p in fetch_merged_prs(repo, WINDOW)}

    def test_converts_reviews(self):
        _, pulls = self.fetch()
        assert pulls[102].reviews_unread is False
        assert pulls[102].reviews == (
            Review(
                "copilot-pull-request-reviewer[bot]",
                True,
                "COMMENTED",
                datetime(2026, 11, 20, 8, 40, tzinfo=timezone.utc),
            ),
            Review("alice", False, "APPROVED", datetime(2026, 11, 20, 8, 58, tzinfo=timezone.utc)),
        )
        assert pulls[99].reviews == () and pulls[99].reviews_unread is False

    def test_forbidden_is_unread(self):
        recorded = load_recorded()
        next(p for p in recorded["pulls"] if p["number"] == 101)["reviews"] = "forbidden"
        _, pulls = self.fetch(recorded)
        assert pulls[101].reviews == () and pulls[101].reviews_unread is True

    def test_other_errors_are_raised(self):
        repo = mock_repo(load_recorded())
        target = next(p for p in repo.get_pulls.return_value if p.number == 101)
        target.get_reviews.side_effect = GithubException(500, {"message": "boom"}, None)
        with pytest.raises(GithubException):
            fetch_merged_prs(repo, WINDOW)

    def test_missing_user_is_a_deleted_account(self):
        recorded = load_recorded()
        target = next(p for p in recorded["pulls"] if p["number"] == 99)
        target["reviews"] = [{"user": None, "state": "COMMENTED", "submitted_at": None}]
        _, pulls = self.fetch(recorded)
        assert pulls[99].reviews[0].reviewer == "ghost"

    def test_one_call_per_merged_pr_in_the_window(self):
        repo, pulls = self.fetch()
        for pull in repo.get_pulls.return_value:
            if pull.number in pulls:
                pull.get_reviews.assert_called_once_with()
            else:
                pull.get_reviews.assert_not_called()
