"""v4: signal 5c, changes arrive through pull requests (DECISIONS.md, decision 42). No network.

One change is one update to the default branch, read from GitHub's record of changes to it: a PR
merge, a merge queue's merge, or a push of a merged PR's merge commit arrived through a PR; any
other push by a person or an agent account was pushed directly; pushes by bots and other machine
accounts are listed but not counted; force pushes (rewrites) count neither way. Anything Aints
can't be sure of is unknown, never "pushed directly".
"""

from dataclasses import replace
from datetime import timedelta
from unittest.mock import Mock, patch

import pytest
from github import GithubException

from scanner.v4 import cli
from scanner.v4.assessment import NOT_BUILT_COUNTING, NOT_YET_CHECKED, WHOLE_REPOSITORY, assess
from scanner.v4.config import BUILTIN_AGENT_ACCOUNTS
from scanner.v4.detectors import changes_through_prs, pushes_to_list
from scanner.v4.github_source import (
    ACTIVITY_PAGE,
    fetch_branch_activity,
    fetch_commit_subjects,
    fetch_merged_prs,
)
from scanner.v4.models import (
    AccountLists,
    BranchActivitySource,
    BranchUpdate,
    CiResult,
    Level,
    SignalStatus,
)
from scanner.v4.record import FORMAT_VERSION, build_records, can_overwrite
from scanner.v4.record_read import read_records
from scanner.v4.reporter import render
from scanner.v4.thresholds import CHANGES_THROUGH_PRS, MAX_LISTED_PUSHES
from tests.v4_helpers import (
    MERGED_AT,
    NO_CODEOWNERS,
    NO_LISTS,
    WINDOW,
    WINDOW_END,
    assess_teams,
    load_recorded,
    mock_repo,
    pr,
    prs,
)
from tests.v4_old_records import filled_old_record
from tests.v4_record_scenario import REPOSITORY, fill, save

URL = "https://api.github.com/repos/example-org/example-repo"
IN_WINDOW = WINDOW_END - timedelta(days=3)
BEFORE_WINDOW = WINDOW.start_date - timedelta(days=1)
CREATED = WINDOW.start_date - timedelta(days=400)


def stamp(when):
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def entry(kind="pr_merge", when=IN_WINDOW, actor="alice", actor_type="User", after="a1"):
    return {
        "id": 1,
        "before": "b0",
        "after": after,
        "ref": "refs/heads/main",
        "timestamp": stamp(when),
        "activity_type": kind,
        "actor": {"login": actor, "type": actor_type} if actor is not None else None,
    }


def link(cursor):
    return {"link": f'<{URL}/activity?per_page=100&after={cursor}>; rel="next"'}


def fake_repo(pages=None, oldest=None, error=None, name="main"):
    """A Mock shaped like PyGithub's Repository, serving the activity GETs 5c makes. pages are
    (entries, cursor) pairs, newest first; oldest is the record's oldest entry.
    """
    repo = Mock()
    repo.default_branch = name
    repo.url = URL
    pages = list(pages if pages is not None else [([], None)])
    first = [oldest] if oldest is not None else [entry("branch_creation", CREATED)]

    def request(verb, url, parameters=None):
        assert verb == "GET"
        if error is not None:
            raise error
        if parameters.get("direction") == "asc":
            return {}, first
        entries, cursor = pages.pop(0)
        return (link(cursor) if cursor else {}), entries

    repo.requester.requestJsonAndCheck.side_effect = request
    return repo


def calls(repo):
    return [c.kwargs["parameters"] for c in repo.requester.requestJsonAndCheck.call_args_list]


def error(status):
    return GithubException(status, {"message": "nope"}, None)


def update(kind="pr_merge", actor="alice", is_bot=False, after="a1", when=IN_WINDOW):
    return BranchUpdate(kind, when, actor, is_bot, "b0", after)


def source(*updates, status="read", starts_at=CREATED, creation=True, error=""):
    return BranchActivitySource(
        branch="main",
        status=status,
        updates=tuple(updates),
        starts_at=starts_at,
        starts_with_creation=creation,
        error=error,
    )


def read(src, pulls=(), lists=NO_LISTS):
    return changes_through_prs(src, list(pulls), lists, WINDOW)


def merged(number, sha, base="main"):
    return pr(number=number, merge_sha=sha, base=base)


# ---------------------------------------------------------------------------- reading GitHub


class TestFetch:
    def test_reads_the_default_branchs_record(self):
        repo = fake_repo(name="trunk")
        fetch_branch_activity(repo, WINDOW)
        url = repo.requester.requestJsonAndCheck.call_args.args[1]
        assert url == f"{URL}/activity"
        oldest, newest = calls(repo)
        assert oldest == {"ref": "refs/heads/trunk", "direction": "asc", "per_page": 1}
        assert newest == {"ref": "refs/heads/trunk", "per_page": ACTIVITY_PAGE}

    def test_reads_each_update(self):
        repo = fake_repo([([entry("push", actor="ci[bot]", actor_type="Bot", after="c3")], None)])
        found = fetch_branch_activity(repo, WINDOW)
        assert found.status == "read"
        assert found.branch == "main"
        assert found.updates == (BranchUpdate("push", IN_WINDOW, "ci[bot]", True, "b0", "c3"),)

    def test_an_update_with_no_actor(self):
        repo = fake_repo([([entry("push", actor=None)], None)])
        assert fetch_branch_activity(repo, WINDOW).updates[0].actor == ""

    def test_follows_the_cursor_until_the_window_starts(self):
        first = [entry(after="n1"), entry(after="n2")]
        second = [entry(after="n3"), entry(when=BEFORE_WINDOW, after="old")]
        repo = fake_repo([(first, "abc"), (second, "def")])
        found = fetch_branch_activity(repo, WINDOW)
        assert [u.after for u in found.updates] == ["n1", "n2", "n3"]
        assert calls(repo)[2]["after"] == "abc"
        assert len(calls(repo)) == 3  # stops at the window's start: no call for "def"

    def test_stops_when_there_are_no_more_pages(self):
        repo = fake_repo([([entry(after="n1")], None)])
        assert [u.after for u in fetch_branch_activity(repo, WINDOW).updates] == ["n1"]
        assert len(calls(repo)) == 2

    def test_leaves_out_updates_after_the_window(self):
        later = entry(when=WINDOW_END + timedelta(hours=2), after="later")
        repo = fake_repo([([later, entry(after="n1")], None)])
        assert [u.after for u in fetch_branch_activity(repo, WINDOW).updates] == ["n1"]

    def test_where_the_record_starts(self):
        repo = fake_repo(oldest=entry("push", when=IN_WINDOW))
        found = fetch_branch_activity(repo, WINDOW)
        assert found.starts_at == IN_WINDOW
        assert found.starts_with_creation is False

    def test_a_record_that_starts_with_the_branch_being_created(self):
        found = fetch_branch_activity(fake_repo(), WINDOW)
        assert found.starts_at == CREATED
        assert found.starts_with_creation is True

    def test_an_empty_record(self):
        repo = fake_repo()
        repo.requester.requestJsonAndCheck.side_effect = lambda verb, url, parameters=None: ({}, [])
        found = fetch_branch_activity(repo, WINDOW)
        assert found.status == "read"
        assert found.starts_at is None
        assert found.updates == ()

    @pytest.mark.parametrize("status", [401, 403, 404])
    def test_a_record_that_cant_be_read(self, status):
        found = fetch_branch_activity(fake_repo(error=error(status)), WINDOW)
        assert found.status == "unreadable"
        assert found.branch == "main"
        assert "nope" in found.error
        assert found.updates == ()

    def test_other_errors_are_raised(self):
        with pytest.raises(GithubException):
            fetch_branch_activity(fake_repo(error=error(500)), WINDOW)


class TestCommitSubjects:
    def commit(self, message):
        found = Mock()
        found.commit.message = message
        return found

    def test_the_first_line_of_each_message(self):
        repo = Mock()
        messages = {"c1": "Fix a bug\n\nLonger text", "c2": "Release 1.2"}
        repo.get_commit.side_effect = lambda sha: self.commit(messages[sha])
        assert fetch_commit_subjects(repo, ("c1", "c2")) == (
            ("c1", "Fix a bug"),
            ("c2", "Release 1.2"),
        )

    @pytest.mark.parametrize("status", [401, 403, 404, 422])
    def test_a_commit_that_cant_be_read_has_no_subject(self, status):
        repo = Mock()
        repo.get_commit.side_effect = error(status)
        assert fetch_commit_subjects(repo, ("gone",)) == (("gone", ""),)

    def test_other_errors_are_raised(self):
        repo = Mock()
        repo.get_commit.side_effect = error(500)
        with pytest.raises(GithubException):
            fetch_commit_subjects(repo, ("c1",))

    def test_nothing_to_read(self):
        repo = Mock()
        assert fetch_commit_subjects(repo, ()) == ()
        repo.get_commit.assert_not_called()


class TestMergedPrs:
    def test_keeps_each_prs_merge_commit_and_base(self):
        recorded = load_recorded()
        recorded["pulls"][0]["merge_commit_sha"] = "m1"
        recorded["pulls"][0]["base"] = {"ref": "release"}
        pulls = fetch_merged_prs(mock_repo(recorded), WINDOW)
        first = next(p for p in pulls if p.number == recorded["pulls"][0]["number"])
        assert (first.merge_sha, first.base) == ("m1", "release")

    def test_a_pr_without_them(self):
        pulls = fetch_merged_prs(mock_repo(load_recorded()), WINDOW)
        assert all(p.merge_sha == "" and p.base == "main" for p in pulls)


# ---------------------------------------------------------------------------- classifying updates


class TestThroughPullRequests:
    @pytest.mark.parametrize("kind", ["pr_merge", "merge_queue_merge"])
    def test_merges(self, kind):
        reading = read(source(update(kind, actor="github-merge-queue[bot]", is_bot=True)))
        assert reading.status == "read"
        assert len(reading.through) == 1
        assert reading.pushed == reading.automation == ()

    def test_a_push_of_a_merged_prs_merge_commit(self):
        bors = update("push", actor="merge-bot[bot]", is_bot=True, after="m7")
        person = update("push", actor="alice", after="m8")
        reading = read(source(bors, person), [merged(7, "m7"), merged(8, "m8")])
        assert reading.through == (bors, person)
        assert reading.pushed == reading.automation == ()

    def test_a_merge_commit_of_a_pr_into_another_branch_doesnt_count(self):
        push = update("push", after="m7")
        reading = read(source(push), [merged(7, "m7", base="release")])
        assert reading.pushed == (push,)

    def test_a_pr_with_no_merge_commit_matches_nothing(self):
        push = update("push", after="")
        assert read(source(push), [merged(7, "")]).pushed == (push,)


class TestPushes:
    def test_a_persons_push_is_pushed_directly(self):
        push = update("push", actor="alice")
        reading = read(source(push))
        assert reading.pushed == (push,)
        assert reading.through == reading.automation == ()

    def test_an_agent_account_github_types_as_a_bot_is_pushed_directly_not_automation(self):
        """Copilot is a built-in agent account, though GitHub marks it a bot: agent accounts are
        recognized before bots (decision 42)."""
        lists = AccountLists(BUILTIN_AGENT_ACCOUNTS, frozenset())
        push = update("push", actor="Copilot", is_bot=True)
        reading = read(source(push), lists=lists)
        assert reading.pushed == (push,)
        assert reading.automation == ()

    def test_a_configured_agent_accounts_push_is_pushed_directly(self):
        lists = AccountLists(frozenset({"agent-x"}), frozenset())
        push = update("push", actor="agent-x")
        assert read(source(push), lists=lists).pushed == (push,)

    @pytest.mark.parametrize(
        "actor, is_bot", [("release-tool", True), ("next-js-bot[bot]", False), ("k8s-robot", False)]
    )
    def test_bots_and_machine_accounts_are_automation(self, actor, is_bot):
        lists = AccountLists(frozenset(), frozenset({"k8s-robot"}))
        push = update("push", actor=actor, is_bot=is_bot)
        reading = read(source(push, update()), lists=lists)
        assert reading.automation == (push,)
        assert reading.pushed == ()

    def test_machine_accounts_match_whatever_their_case(self):
        lists = AccountLists(frozenset(), frozenset({"k8s-robot"}))
        push = update("push", actor="K8s-Robot")
        assert read(source(push, update()), lists=lists).automation == (push,)


class TestRewritesAndOtherUpdates:
    def test_force_pushes_are_rewrites_counted_neither_way(self):
        rewrite = update("force_push", actor="alice")
        reading = read(source(update(), rewrite))
        assert reading.rewrites == (rewrite,)
        assert reading.pushed == ()
        assert len(reading.through) == 1

    @pytest.mark.parametrize("kind", ["branch_creation", "branch_deletion"])
    def test_creating_or_deleting_the_branch_is_ignored(self, kind):
        reading = read(source(update(), update(kind)))
        assert len(reading.through) == 1
        assert reading.pushed == reading.automation == reading.rewrites == ()

    def test_keeps_the_records_order_newest_first(self):
        newer = update("push", after="p2", when=IN_WINDOW)
        older = update("push", after="p1", when=IN_WINDOW - timedelta(days=1))
        assert read(source(newer, older)).pushed == (newer, older)


class TestUnknown:
    def test_not_read(self):
        reading = read(BranchActivitySource())
        assert (reading.status, reading.cause) == ("unknown", "not read")

    def test_unreadable(self):
        reading = read(source(status="unreadable", error="403 nope"))
        assert (reading.status, reading.cause) == ("unknown", "unreadable")

    def test_a_record_that_starts_after_the_window_began(self):
        late = WINDOW.start_date + timedelta(days=9)
        reading = read(source(update(), starts_at=late, creation=False))
        assert (reading.status, reading.cause) == ("unknown", "starts late")
        assert reading.through == reading.pushed == ()  # no figures for a shorter period

    def test_a_branch_created_in_the_window_is_covered(self):
        late = WINDOW.start_date + timedelta(days=9)
        assert read(source(update(), starts_at=late, creation=True)).status == "read"

    def test_a_record_that_starts_exactly_at_the_window_start_is_covered(self):
        assert read(source(update(), starts_at=WINDOW.start_date, creation=False)).status == "read"

    def test_an_empty_record_though_prs_were_merged_into_the_branch(self):
        reading = read(source(starts_at=None, creation=False), [merged(1, "m1"), merged(2, "m2")])
        assert (reading.status, reading.cause) == ("unknown", "empty")
        assert reading.merged_into_branch == 2

    def test_prs_merged_into_another_branch_dont_make_it_empty(self):
        reading = read(source(starts_at=None, creation=False), [merged(1, "m1", base="dev")])
        assert (reading.status, reading.cause) == ("unknown", "nothing to count")

    def test_nothing_to_count(self):
        reading = read(source())
        assert (reading.status, reading.cause) == ("unknown", "nothing to count")

    def test_only_automation_and_rewrites_is_nothing_to_count_but_they_are_kept(self):
        bot = update("push", actor="ci[bot]", is_bot=True)
        rewrite = update("force_push")
        reading = read(source(bot, rewrite))
        assert (reading.status, reading.cause) == ("unknown", "nothing to count")
        assert reading.automation == (bot,)
        assert reading.rewrites == (rewrite,)

    def test_a_reading_keeps_its_source(self):
        src = source(update())
        assert read(src).source == src


class TestPushesToList:
    def test_the_newest_of_each_kind(self):
        people = [update("push", after=f"p{n}") for n in range(MAX_LISTED_PUSHES + 2)]
        bots = [update("push", actor="ci[bot]", after=f"b{n}") for n in range(3)]
        reading = read(source(*people, *bots))
        assert pushes_to_list(reading) == tuple(
            [f"p{n}" for n in range(MAX_LISTED_PUSHES)] + ["b0", "b1", "b2"]
        )

    def test_none(self):
        assert pushes_to_list(read(source(update()))) == ()

    def test_limit(self):
        assert MAX_LISTED_PUSHES == 10


# ---------------------------------------------------------------------------- levels

CHECKED = MERGED_AT - timedelta(minutes=30)
PASSED = (CiResult("check runs", "tests", CHECKED, CHECKED, "success"),)
WITH_TESTS = ("src/app.py", "tests/test_app.py")
SHARED = (
    "This is the repository's reading, so every team working in it shares it: it isn't each "
    "team's own practice."
)
SHARED_START = "This is the repository's reading, shared by every team in it."
COUNTING = (
    "Aints counts each update to `main` once, a merged pull request or a push, however many "
    "commits it holds."
)
REVIEW_NOTE = (
    "A change pushed directly may still have been reviewed, for example in a pull request closed "
    "after its commits were pushed; Aints can't see that."
)
TEAM_LINE = "Practicing has no condition here; Sharing needs 95%."
MACHINE_HINT = (
    "If an account that pushed here is really automation, such as a release tool, list it as a "
    "machine account (`machine_accounts`) in the configuration. Its pushes are then shown "
    "separately and not counted."
)
UNKNOWN_QUESTION = (
    "How do changes reach `main`: always through a pull request, or sometimes pushed directly?"
)


def healthy_prs(count=10, start=1, **kwargs):
    """PRs whose checks ran and passed, each arriving with tests: 5a and 6 meet Sharing."""
    kwargs.setdefault("files", WITH_TESTS)
    return prs(count, start=start, ci_times=(CHECKED,), ci_unread=(), ci_results=PASSED, **kwargs)


def sha(prefix, n):
    return f"{prefix}{n:06d}" + "0" * 33


def merges(count):
    return [update(after=sha("m", n), when=IN_WINDOW - timedelta(hours=n)) for n in range(count)]


def pushes(count, actor="alice", is_bot=False, prefix="p", start=0):
    return [
        update("push", actor, is_bot, sha(prefix, n), IN_WINDOW - timedelta(hours=start + n))
        for n in range(count)
    ]


def with_subjects(src, **subjects):
    """The source with each listed commit's message: subjects by short id."""
    pairs = tuple((u.after, subjects.get(u.after[:7], "Fix a typo")) for u in src.updates)
    return replace(src, subjects=pairs)


def run(src=None, pulls=None, lists=NO_LISTS, repository="example-org/example-repo"):
    return assess(
        repository,
        WINDOW,
        pulls if pulls is not None else healthy_prs(),
        NO_CODEOWNERS,
        lists,
        branch_activity=src,
    )


ALL_THROUGH = source(*merges(20))
SOME_PUSHED = with_subjects(source(*merges(18), *pushes(2, start=20)))


def signal5c(result, name=WHOLE_REPOSITORY):
    group = next(g for g in result.groups if g.name == name)
    return next(s for s in group.signals if s.key == "5c")


def flat(text):
    return " ".join(text.split())


def raw_block(text):
    part = text.split("### Changes arrive through pull requests (signal 5c)")[1]
    return part.split("\n### ")[0].split("\n## ")[0]


def block(text):
    return flat(raw_block(text))


def part(text, label):
    return block(text).split(f"**{label}:** ")[1].split(" **")[0].split(" 💬")[0]


def saw(text):
    return part(text, "What we saw")


def where_to_start(text):
    return flat(text.split("Where to start the conversation")[1].split("\n## ")[0])


def cant_see(text):
    return flat(text.split("What this scan can't see")[1].split("\n## ")[0])


class TestLevels:
    def test_all_through_prs_is_sharing(self):
        signal = signal5c(run(ALL_THROUGH))
        assert (signal.status, signal.level) == (SignalStatus.ASSESSED, Level.SHARING)
        assert (signal.met, signal.total) == (20, 20)

    def test_95_percent_is_sharing(self):
        signal = signal5c(run(source(*merges(19), *pushes(1, start=19))))
        assert (signal.met, signal.total, signal.level) == (19, 20, Level.SHARING)

    def test_below_95_percent_is_practicing(self):
        signal = signal5c(run(SOME_PUSHED))
        assert (signal.met, signal.total, signal.level) == (18, 20, Level.PRACTICING)

    def test_none_through_prs_is_practicing_never_exploring(self):
        signal = signal5c(run(source(*pushes(5))))
        assert (signal.met, signal.total, signal.level) == (0, 5, Level.PRACTICING)

    def test_automation_and_rewrites_arent_counted(self):
        src = source(*merges(20), *pushes(3, "ci[bot]", True, "b"), update("force_push"))
        assert (signal5c(run(src)).met, signal5c(run(src)).total) == (20, 20)

    def test_unknown_counts_neither_way(self):
        signal = signal5c(run(source(status="unreadable", error="403 nope")))
        assert signal.status is SignalStatus.UNKNOWN
        assert signal.reason

    def test_without_a_source_it_is_unknown_never_pushed(self):
        signal = signal5c(run(None))
        assert signal.status is SignalStatus.UNKNOWN
        assert "wasn't read" in signal.reason

    def test_thresholds(self):
        assert (CHANGES_THROUGH_PRS.practicing, CHANGES_THROUGH_PRS.sharing) == (0, 0.95)

    def test_no_teams_level_goes_down(self):
        for src in (ALL_THROUGH, SOME_PUSHED, source(*pushes(5)), source(status="unreadable")):
            assert run(src).groups[0].level.engineering is Level.PRACTICING

    def test_held_back_only_while_5c_isnt_what_holds_it(self):
        assert run(ALL_THROUGH).groups[0].level.engineering_held_back is True
        assert run(SOME_PUSHED).groups[0].level.engineering_held_back is False

    def test_every_team_gets_the_same_reading(self):
        result = assess_teams(
            {"Search": healthy_prs(10), "Payments": healthy_prs(10, start=100)},
            branch_activity=SOME_PUSHED,
        )
        assert signal5c(result, "Search") == signal5c(result, "Payments")

    def test_no_longer_listed_as_not_yet_checked(self):
        assert NOT_BUILT_COUNTING == ("3", "7")
        assert not any(item.startswith("Signal 5c") for item in NOT_YET_CHECKED)
        section = render(run(ALL_THROUGH)).split("## 🚧 Not yet checked by this version")[1]
        assert "(signal 5c)" not in section.split("\n## ")[0]
        assert "7 of the 9 signals" in render(run(ALL_THROUGH))


# ---------------------------------------------------------------------------- the report


class TestThroughPullRequestsText:
    def test_all_through_prs(self):
        text = render(run(ALL_THROUGH))
        assert saw(text) == (
            "all 20 changes to the main line of code (`main`) in the 90 days arrived through "
            f"merged pull requests; none was pushed directly. {COUNTING} {SHARED}"
        )
        assert part(text, "This team") == f"all 20. {TEAM_LINE}"
        assert "every change is open to review before it joins the main line of code" in block(text)
        assert "How does this practice help your team" in block(text)
        working = text.split("## ✨ What's working")[1].split("\n## ")[0]
        assert "(signal 5c)" in working

    def test_the_one_change(self):
        text = render(run(source(*merges(1))))
        assert saw(text).startswith(
            "the one change to the main line of code (`main`) in the 90 days arrived through a "
            "merged pull request. "
        )
        assert part(text, "This team") == f"all 1. {TEAM_LINE}"

    def test_no_commit_list_or_hint_without_direct_pushes(self):
        text = block(render(run(ALL_THROUGH)))
        assert "Pushed directly, without a pull request:" not in text
        assert "machine_accounts" not in text


class TestDirectPushesText:
    def test_one_push(self):
        src = with_subjects(source(*merges(19), *pushes(1, start=19)), p000000="Fix the build")
        text = render(run(src))
        assert saw(text) == (
            "19 of the 20 changes to the main line of code (`main`) in the 90 days arrived "
            "through merged pull requests. One was pushed directly, without a pull request. It's "
            f"shown by its last commit. {REVIEW_NOTE} {COUNTING} {SHARED}"
        )
        lines = raw_block(text)
        assert (
            "**Pushed directly, without a pull request:**\n"
            "- `p000000` Fix the build (December 8, 2026)\n" in lines
        )
        assert MACHINE_HINT in flat(lines)
        assert part(render(run(src)), "This team") == f"19 of 20. {TEAM_LINE}"

    def test_several_pushes_newest_first(self):
        text = render(run(SOME_PUSHED))
        assert (
            "2 were pushed directly, without a pull request. Each is shown by its last commit."
            in saw(text)
        )
        lines = raw_block(text)
        assert lines.index("`p000000`") < lines.index("`p000001`")

    def test_more_than_ten_lists_the_newest_ten_and_counts_the_rest(self):
        text = render(run(with_subjects(source(*merges(3), *pushes(12, start=3)))))
        lines = raw_block(text)
        assert "**Pushed directly, without a pull request (the 10 most recent):**" in lines
        assert lines.count("- `p0000") == 10
        assert "`p000011`" not in lines
        assert "And 2 more." in lines

    def test_a_message_that_couldnt_be_read(self):
        src = with_subjects(source(*merges(19), *pushes(1, start=19)), p000000="")
        assert "- `p000000` (its message couldn't be read) (December 8, 2026)" in raw_block(
            render(run(src))
        )

    def test_a_message_is_shown_as_plain_text(self):
        src = with_subjects(source(*merges(19), *pushes(1, start=19)), p000000="Use `x` <b>#1")
        assert r"- `p000000` Use \`x\` \<b\>\#1 (December 8, 2026)" in raw_block(render(run(src)))

    def test_never_names_who_pushed(self):
        src = with_subjects(source(*merges(18), *pushes(2, actor="dana-pusher", start=18)))
        assert "dana-pusher" not in render(run(src))

    def test_an_agent_account_typed_as_a_bot_is_listed_as_pushed_directly(self):
        lists = AccountLists(BUILTIN_AGENT_ACCOUNTS, frozenset())
        src = with_subjects(source(*merges(19), *pushes(1, "Copilot", True, start=19)))
        text = raw_block(render(run(src, lists=lists)))
        assert "**Pushed directly, without a pull request:**\n- `p000000`" in text
        assert "Pushed by automation" not in text

    def test_none_through_prs(self):
        text = render(run(with_subjects(source(*pushes(5)))))
        assert saw(text).startswith(
            "none of the 5 changes to the main line of code (`main`) in the 90 days arrived "
            "through merged pull requests; all were pushed directly. Each is shown by its last "
            "commit."
        )
        assert part(text, "This team") == f"none of 5. {TEAM_LINE}"

    def test_the_one_change_pushed_directly(self):
        text = render(run(with_subjects(source(*pushes(1)))))
        assert saw(text).startswith(
            "the one change to the main line of code (`main`) in the 90 days was pushed "
            "directly, without a pull request. It's shown by its last commit."
        )

    def test_below_sharing_asks_signal_5s_question(self):
        assert "💬 **Question:** Which of your team's rules would stop a change" in block(
            render(run(SOME_PUSHED))
        )


class TestAutomationText:
    def test_listed_under_its_own_heading_and_not_counted(self):
        bots = pushes(2, "release-tool[bot]", True, "b", start=20)
        src = with_subjects(source(*merges(20), *bots), b000000="v1.2.3")
        text = render(run(src))
        lines = raw_block(text)
        assert (
            "**Pushed by automation, not counted:** pushes by bots and by accounts the "
            "configuration lists as machine accounts. They're shown so you can see what they "
            "changed.\n- `b000000` v1.2.3 (December 8, 2026)\n- `b000001` Fix a typo" in lines
        )
        assert saw(text).startswith("all 20 changes")
        assert "release-tool" not in text

    def test_listed_machine_accounts_are_automation(self):
        lists = AccountLists(frozenset(), frozenset({"k8s-robot"}))
        src = with_subjects(source(*merges(20), *pushes(1, "k8s-robot", prefix="b", start=20)))
        assert "Pushed by automation, not counted:" in raw_block(render(run(src, lists=lists)))

    def test_more_than_ten(self):
        src = with_subjects(source(*merges(3), *pushes(11, "ci[bot]", True, "b", start=3)))
        lines = raw_block(render(run(src)))
        assert "**Pushed by automation, not counted (the 10 most recent):**" in lines
        assert "And 1 more." in lines


class TestRewritesText:
    def test_one_rewrite_with_a_neutral_question(self):
        src = source(*merges(20), update("force_push", when=IN_WINDOW))
        text = render(run(src))
        assert (
            "The main line's history was rewritten once in the 90 days, on December 9, 2026: a "
            "force push replaced commits already on `main`. Rewrites count neither way, and "
            "changes that arrived before one still count as they arrived." in saw(text)
        )
        assert (
            "💬 The main line's history was rewritten on December 9. What was the rewrite for, "
            "and did anyone check what it changed?" in block(text)
        )
        assert saw(text).startswith("all 20 changes")

    def test_several_rewrites_oldest_first(self):
        older = update("force_push", when=IN_WINDOW - timedelta(days=1))
        src = source(*merges(20), update("force_push", when=IN_WINDOW), older)
        text = block(render(run(src)))
        assert (
            "rewritten 2 times in the 90 days, on December 8, 2026 and December 9, 2026: force "
            "pushes replaced commits already on `main`." in text
        )
        assert (
            "💬 The main line's history was rewritten on December 8 and December 9. What were "
            "the rewrites for, and did anyone check what they changed?" in text
        )

    def test_no_rewrite_no_question(self):
        assert "rewritten" not in block(render(run(ALL_THROUGH)))


class TestUnknownText:
    def unknown(self, text, question=UNKNOWN_QUESTION):
        assert part(text, "This team") == (
            f"unknown, so it counts neither for nor against the team. {TEAM_LINE}"
        )
        assert f"💬 **Question:** {question}" in block(text)

    def test_not_read(self):
        text = render(run(None))
        assert saw(text) == (
            "whether changes reach the main line of code through pull requests is unknown, not "
            f"low: GitHub's record of changes to the branch wasn't read. {SHARED}"
        )
        # Without the record, the scan doesn't know the branch's name.
        self.unknown(text, UNKNOWN_QUESTION.replace("`main`", "the default branch"))
        assert "(for signal 5c)" not in cant_see(text)

    def test_couldnt_be_read(self):
        text = render(run(source(status="unreadable", error="403 nope")))
        assert saw(text) == (
            "GitHub's record of changes to the main line of code (`main`) couldn't be read with "
            "this scan's access (403 nope), so whether changes arrive through pull requests is "
            f"unknown, not low. {SHARED}"
        )
        self.unknown(text)
        assert (
            "GitHub's record of changes to `main` (for signal 5c): it couldn't be read (403 "
            "nope), so whether changes arrive through pull requests is unknown, not absent."
            in cant_see(text)
        )

    def test_a_record_shorter_than_the_window_shows_no_figures(self):
        late = WINDOW.start_date + timedelta(days=9)
        src = with_subjects(source(*merges(5), *pushes(2), starts_at=late, creation=False))
        text = render(run(src))
        assert saw(text) == (
            "GitHub's record of changes to `main` starts on September 22, 2026, after the 90 days "
            "began on September 13, 2026, and it doesn't show the branch being created then, so "
            "it doesn't cover the whole window. Whether changes arrive through pull requests is "
            f"unknown, not low. {SHARED}"
        )
        assert "Pushed directly" not in block(text)
        self.unknown(text)
        assert (
            "(for signal 5c): it starts on September 22, 2026, after the window began, so"
            in cant_see(text)
        )

    def test_empty_though_prs_were_merged(self):
        text = render(run(source(starts_at=None, creation=False)))
        assert saw(text) == (
            "GitHub's record of changes to `main` shows none in the 90 days, though 10 pull "
            "requests were merged into it, so whether changes arrive through pull requests is "
            f"unknown, not low. {SHARED}"
        )
        self.unknown(text)
        assert (
            "(for signal 5c): it shows no change in the window, though 10 pull requests were "
            "merged into the branch, so" in cant_see(text)
        )

    def test_nothing_to_count_still_lists_automation(self):
        src = with_subjects(source(*pushes(1, "ci[bot]", True, "b")))
        text = render(run(src, pulls=healthy_prs(10, base="dev")))
        assert saw(text) == (
            "no changes that Aints counts reached the main line of code (`main`) in the 90 days, "
            f"so there's nothing to read this from: unknown, not low. {SHARED}"
        )
        assert "Pushed by automation, not counted:" in raw_block(text)
        self.unknown(text)
        assert "(for signal 5c)" not in cant_see(text)


class TestWhereToStart:
    def test_sharing_as_whats_working(self):
        # No CI read on these PRs, so 5a is unknown, and 5c is the first practice that's working.
        text = where_to_start(render(run(ALL_THROUGH, pulls=prs(10))))
        assert (
            "✨ **What's working.** All 20 changes to `main` in the 90 days arrived through "
            "merged pull requests. 💬 How does this practice help" in text
        )

    def test_practicing_as_the_one_to_explore(self):
        assert (
            "**Changes arrive through pull requests.** 18 of the 20 changes to `main` in the 90 "
            "days arrived through merged pull requests; 2 were pushed directly. 💬 Which of your "
            "team's rules" in where_to_start(render(run(SOME_PUSHED)))
        )

    def test_several_teams_are_told_its_the_repositorys_reading(self):
        result = assess_teams(
            {"Search": healthy_prs(10), "Payments": healthy_prs(10, start=100)},
            branch_activity=SOME_PUSHED,
        )
        assert (
            "18 of the 20 changes to `main` in the 90 days arrived through merged pull requests; "
            f"2 were pushed directly. {SHARED_START} 💬" in where_to_start(render(result))
        )

    def test_one_team_isnt(self):
        assert SHARED_START not in render(run(SOME_PUSHED))


class TestWhatAintsLookedAt:
    def test_names_the_branch_settings_and_its_record_of_changes(self):
        assert (
            "the settings for its main line of code and GitHub's record of changes to it."
            in flat(render(run(ALL_THROUGH)))
        )


# ---------------------------------------------------------------------------- the record


def record_block(result):
    text = build_records(result, MERGED_AT)[0][1]
    return text, text.split('id = "signal-5c"')[1].split("[[finding]]")[0]


class TestRecord:
    def test_writes_status_level_met_and_total_only(self):
        text, found = record_block(run(SOME_PUSHED))
        assert 'status = "assessed"' in found
        assert 'level = "practicing"' in found
        assert "met = 18" in found and "total = 20" in found
        assert "not_met" not in found and "pushed" not in found and "automation" not in found
        assert f"format_version = {FORMAT_VERSION}" in text
        assert FORMAT_VERSION == 3

    def test_a_fresh_record_can_be_replaced(self):
        text, _ = record_block(run(SOME_PUSHED))
        assert can_overwrite(text, text)

    def test_unknown_asks_whether_it_meets_sharing(self):
        _, found = record_block(run(source(status="unreadable")))
        assert 'status = "unknown"' in found
        assert "met = " not in found
        assert 'meets_sharing = ""' in found

    def test_a_rescan_shows_a_changed_reading(self, tmp_path):
        text = fill(build_records(run(SOME_PUSHED), MERGED_AT)[0][1], "signal-5c", "confirmed", "")
        save(tmp_path / "records", "whole-repository.toml", text)
        recorded = read_records(tmp_path / "records", run(ALL_THROUGH))
        outcome = recorded.teams[0].outcomes["5c"]
        assert outcome.then == {"status": "assessed", "level": "practicing"}
        assert outcome.now == {"status": "assessed", "level": "sharing"}
        assert outcome.changed is True

    @pytest.mark.parametrize("version", [1, 2])
    def test_older_records_still_read(self, tmp_path, version):
        result = run(ALL_THROUGH, pulls=prs(10), repository=REPOSITORY)
        save(tmp_path / "records", "whole-repository.toml", filled_old_record(version))
        recorded = read_records(tmp_path / "records", result)
        assert "5c" not in recorded.teams[0].outcomes
        assert not any(found == "signal-5c" for _, _, found in recorded.unmatched_findings)


# ---------------------------------------------------------------------------- the command


def command(tmp_path, monkeypatch, activity=None, messages=None):
    """What the command passed to the assessment as signal 5c's record, against a fake GitHub
    serving recorded data and, if given, the branch's activity; and the report's text.
    """
    monkeypatch.setenv("GH_TOKEN", "agent-token")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    recorded = load_recorded()
    if activity is not None:
        recorded["activity"] = activity
    repo = mock_repo(recorded)
    if messages is not None:
        commits = repo.get_commit.side_effect

        def get_commit(found):
            if found in messages:
                commit = Mock()
                commit.commit.message = messages[found]
                return commit
            return commits(found)

        repo.get_commit.side_effect = get_commit
    client = Mock()
    client.get_repo.return_value = repo
    out = tmp_path / "report.md"
    with patch("scanner.v4.cli.assess", wraps=assess) as assessed:
        code = cli.main(
            ["example-org/example-repo", "--report", str(out)],
            client_factory=Mock(return_value=client),
            now=WINDOW_END,
        )
    assert code == 0
    return assessed.call_args.kwargs["branch_activity"], out.read_text()


class TestCommand:
    def test_the_record_and_listed_messages_reach_the_assessment(self, tmp_path, monkeypatch):
        pushed = sha("p", 0)
        activity = [
            entry("push", when=IN_WINDOW, after=pushed),
            entry("pr_merge", when=IN_WINDOW - timedelta(hours=1), after="m1"),
            entry("branch_creation", when=CREATED, after="c0"),
        ]
        passed, text = command(tmp_path, monkeypatch, activity, {pushed: "Fix the build\n\nMore"})
        assert passed.status == "read"
        assert [u.kind for u in passed.updates] == ["push", "pr_merge"]
        assert passed.starts_with_creation is True
        assert passed.subjects == ((pushed, "Fix the build"),)
        assert "Signal 5c" not in text.split("Not yet checked by this version")[1]

    def test_a_record_github_wont_show_is_unknown(self, tmp_path, monkeypatch):
        passed, text = command(tmp_path, monkeypatch)
        assert passed.status == "unreadable"
        assert "(for signal 5c)" in cant_see(text)
