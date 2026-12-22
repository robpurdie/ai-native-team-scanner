"""v4: signal 5c, changes arrive through pull requests (DECISIONS.md, decision 42). No network.

One change is one update to the default branch, read from GitHub's record of changes to it: a PR
merge, a merge queue's merge, or a push of a merged PR's merge commit arrived through a PR; any
other push by a person or an agent account was pushed directly; pushes by bots and other machine
accounts are listed but not counted; force pushes (rewrites) count neither way. Anything Aints
can't be sure of is unknown, never "pushed directly".
"""

from datetime import timedelta
from unittest.mock import Mock

import pytest
from github import GithubException

from scanner.v4.config import BUILTIN_AGENT_ACCOUNTS
from scanner.v4.detectors import changes_through_prs, pushes_to_list
from scanner.v4.github_source import (
    ACTIVITY_PAGE,
    fetch_branch_activity,
    fetch_commit_subjects,
    fetch_merged_prs,
)
from scanner.v4.models import AccountLists, BranchActivitySource, BranchUpdate
from scanner.v4.thresholds import MAX_LISTED_PUSHES
from tests.v4_helpers import NO_LISTS, WINDOW, WINDOW_END, load_recorded, mock_repo, pr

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
