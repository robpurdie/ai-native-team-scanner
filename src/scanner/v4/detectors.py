"""v4 detection only: who an account is, declared AI involvement, test files, agent
configuration, whose approval stood at the merge, how closely a large change was reviewed, and
which checks GitHub's settings require before merging, and how changes reached the default
branch. No scoring.

Only declarations count. Aints never infers AI use from writing style (DECISIONS.md, decision 8).
"""

import re
from collections.abc import Iterable
from dataclasses import replace
from datetime import datetime

from scanner.detectors import CoAuthorDetector, CommitPatternDetector
from scanner.models import ObservationWindow
from scanner.v4.config import CONFIG_PATTERNS, DOCS_PATTERNS
from scanner.v4.models import (
    AccountKind,
    AccountLists,
    AgentConfigPatterns,
    BranchActivityReading,
    BranchActivitySource,
    FileKind,
    Involvement,
    PrReviewDepth,
    PullRequest,
    RequiredChecksReading,
    RequiredChecksSource,
    Review,
    ReviewDepthKind,
    SizeExcludedPatterns,
    TestFilePatterns,
)
from scanner.v4.paths import path_matches
from scanner.v4.thresholds import MAX_LISTED_PUSHES


def classify_account(login: str, is_bot: bool, lists: AccountLists) -> AccountKind:
    """Person, agent or bot. A listed agent account is an agent even when GitHub flags a bot."""
    name = login.lower()
    if name in lists.agent_accounts:
        return AccountKind.AGENT
    if is_bot or name.endswith("[bot]") or name in lists.machine_accounts:
        return AccountKind.BOT
    return AccountKind.PERSON


# The login GitHub gives a deleted account. It counts as nobody: it has already left.
DELETED_ACCOUNT = "ghost"

# A review started but not submitted. Only submitted reviews count.
PENDING_REVIEW = "PENDING"


def is_deleted_account(login: str) -> bool:
    """Whether a login is GitHub's placeholder for a deleted account."""
    return login.lower() == DELETED_ACCOUNT


def pr_people(pr: PullRequest, lists: AccountLists, states: Iterable[str] | None = None) -> tuple:
    """(people, complete): the PR's author if a person, and each person who submitted a review
    (only reviews in `states`, if given). Agents, bots and deleted accounts never count.
    complete is False when the reviews couldn't be read, so there may be more people.
    """
    wanted = None if states is None else frozenset(states)
    candidates = [(pr.author, pr.author_is_bot)]
    for review in pr.reviews:
        if review.state == PENDING_REVIEW or (wanted is not None and review.state not in wanted):
            continue
        candidates.append((review.reviewer, review.reviewer_is_bot))
    people = {
        login
        for login, is_bot in candidates
        if not is_deleted_account(login)
        and classify_account(login, is_bot, lists) is AccountKind.PERSON
    }
    return frozenset(people), not pr.reviews_unread


def agent_involvement(
    pr: PullRequest, author_kind: AccountKind, agent_apps: frozenset = frozenset()
) -> frozenset:
    """The declared reasons this PR is agent-involved; empty if none. agent_apps are the slugs of
    the apps that are agents: only those count, never any app (decision 43).
    """
    reasons = set()
    if author_kind is AccountKind.AGENT:
        reasons.add(Involvement.AGENT_AUTHOR)
    if pr.opened_by_app and pr.opened_by_app.lower() in agent_apps:
        reasons.add(Involvement.AGENT_APP)
    for message in pr.commit_messages:
        if CoAuthorDetector.detect_ai_coauthor(message)[0]:
            reasons.add(Involvement.CO_AUTHOR_TRAILER)
        subject = message.splitlines()[0] if message else ""
        if CommitPatternDetector.is_ai_assisted(subject):
            reasons.add(Involvement.TOOL_IN_SUBJECT)
    return frozenset(reasons)


def _any_match(patterns: tuple, path: str) -> bool:
    return any(path_matches(pattern, path) for pattern in patterns)


def classify_file(path: str, patterns: TestFilePatterns) -> FileKind:
    """Test, docs, config or code, checked in that order: a fixture in tests/ is a test file."""
    if _any_match(patterns.all, path):
        return FileKind.TEST
    if _any_match(DOCS_PATTERNS, path):
        return FileKind.DOCS
    if _any_match(CONFIG_PATTERNS, path):
        return FileKind.CONFIG
    return FileKind.CODE


def changes_code(pr: PullRequest, patterns: TestFilePatterns) -> bool:
    """Whether the PR changes code: not only docs, configuration or tests."""
    return any(classify_file(path, patterns) is FileKind.CODE for path in pr.files)


def arrives_with_tests(pr: PullRequest, patterns: TestFilePatterns) -> bool:
    """Whether the PR adds or changes a test file."""
    return any(classify_file(path, patterns) is FileKind.TEST for path in pr.files)


def changes_agent_config(pr: PullRequest, patterns: AgentConfigPatterns) -> bool:
    """Whether the PR adds, changes or removes agent configuration (signal 4)."""
    return any(_any_match(patterns.all, path) for path in pr.files)


def changes_only_agent_config(pr: PullRequest, patterns: AgentConfigPatterns) -> bool:
    """Whether every file the PR changed is agent configuration (signal 4)."""
    return bool(pr.files) and all(_any_match(patterns.all, path) for path in pr.files)


def ci_ran(pr: PullRequest) -> bool | None:
    """Whether CI ran before the merge: a check run or status on the final commit, created at or
    before the merge. None (unknown) when a source couldn't be read and the rest show nothing
    before the merge. No checks at all is "didn't run", not unknown.
    """
    if any(when is not None and when <= pr.merged_at for when in pr.ci_times):
        return True
    return None if pr.ci_unread else False


# Signal 2 outcomes. Skipped and neutral neither pass nor fail; anything else that isn't a
# success (failure, error, cancelled, timed out, action required, stale) fails.
PASSING_OUTCOMES = frozenset({"success"})
NEUTRAL_OUTCOMES = frozenset({"skipped", "neutral"})


def _deciding_results(pr: PullRequest) -> list:
    """Per check (source and name), the latest run that started at or before the merge."""
    latest: dict = {}
    for result in pr.ci_results:
        if result.started_at is None or result.started_at > pr.merged_at:
            continue  # started after the merge: a re-run there doesn't count
        key = (result.source, result.name)
        if key not in latest or result.started_at >= latest[key].started_at:
            latest[key] = result
    return list(latest.values())


def checks_passed(pr: PullRequest) -> bool | None:
    """Whether checks on the final commit ran and passed before the merge (signal 2).

    Passed: no check's deciding run failed or was still running at the merge, and at least one
    passed. None (unknown) when a source couldn't be read and nothing readable failed.
    """
    outcomes = []
    for result in _deciding_results(pr):
        finished = result.completed_at is not None and result.completed_at <= pr.merged_at
        outcomes.append(result.outcome if finished else "running")
    if any(o not in PASSING_OUTCOMES | NEUTRAL_OUTCOMES for o in outcomes):
        return False
    if pr.ci_unread:
        return None
    return any(o in PASSING_OUTCOMES for o in outcomes)


# ---------------------------------------------------------------------------- signal 10


# Which time stood for a PR's last change: GitHub's own clock on the final commit, or the
# commit's date when GitHub recorded nothing there.
CI_CLOCK = "the first check on the final commit"
COMMIT_CLOCK = "the final commit's date"

# Reviews that count as a comment from a person. An approval is the sign-off, not a comment, and
# a dismissed review no longer shows whether it approved or asked for changes.
COMMENTING_REVIEWS = frozenset({"COMMENTED", "CHANGES_REQUESTED"})
APPROVED_REVIEW = "APPROVED"


def counted_lines(pr: PullRequest, patterns: SizeExcludedPatterns) -> tuple:
    """(lines, complete): lines added plus lines removed, leaving out files that match `patterns`.
    lines is None when the line counts weren't read. complete is False when GitHub cut the file
    list short, so there may be more.
    """
    if pr.lines_unread:
        return None, False
    lines = sum(
        additions + deletions
        for path, additions, deletions in pr.file_lines
        if not _any_match(patterns.all, path)
    )
    return lines, pr.files_complete


def last_change(pr: PullRequest) -> tuple:
    """(when, clock): when the PR's final version was made. The first check run started or status
    created on the final commit, at or before the merge, by GitHub's clock; without one, the final
    commit's date, which the machine or agent that made it sets. (None, "") if neither is known.
    """
    times = [when for when in pr.ci_times if when is not None and when <= pr.merged_at]
    if times:
        return min(times), CI_CLOCK
    if pr.head_committed_at is not None:
        return pr.head_committed_at, COMMIT_CLOCK
    return None, ""


def _is_person(login: str, is_bot: bool, lists: AccountLists) -> bool:
    return (
        not is_deleted_account(login)
        and classify_account(login, is_bot, lists) is AccountKind.PERSON
    )


def _before_merge(pr: PullRequest, when: datetime | None) -> bool:
    return when is not None and when <= pr.merged_at


def latest_human_approval(pr: PullRequest, lists: AccountLists) -> Review | None:
    """The latest approval by a person, submitted at or before the merge."""
    approvals = [
        r
        for r in pr.reviews
        if r.state == APPROVED_REVIEW
        and _before_merge(pr, r.submitted_at)
        and _is_person(r.reviewer, r.reviewer_is_bot, lists)
    ]
    return max(approvals, key=lambda r: r.submitted_at, default=None)


# A co-author trailer with GitHub's no-reply address, the only kind that holds a login. Any other
# address is left alone: turning it into a login would be a guess.
_NOREPLY_COAUTHOR = re.compile(
    r"^co-authored-by:(.*<(?:\d+\+)?([a-z0-9-]+)@users\.noreply\.github\.com>)\s*$",
    re.IGNORECASE | re.MULTILINE,
)


def _people(accounts: Iterable[tuple], lists: AccountLists) -> tuple:
    """The people among (login, is_bot) pairs, each once, in order."""
    found: dict = {}
    for login, is_bot in accounts:
        if _is_person(login, is_bot, lists):
            found.setdefault(login.lower(), login)
    return tuple(found.values())


def human_coauthors(pr: PullRequest, lists: AccountLists) -> tuple:
    """The people credited as co-authors in the PR's commits, where the trailer holds a login. A
    trailer that names an AI tool never counts, even if its address looks like a person's.
    """
    return _people(
        (
            (login, False)
            for message in pr.commit_messages
            for value, login in _NOREPLY_COAUTHOR.findall(message)
            if not CoAuthorDetector.detect_ai_coauthor(f"Co-authored-by: {value}")[0]
        ),
        lists,
    )


def assigned_people(pr: PullRequest, lists: AccountLists) -> tuple:
    """The people assigned to the PR."""
    return _people(pr.assignees, lists)


def approved_final_commit(pr: PullRequest, approval: Review) -> bool | None:
    """Whether the approval was made on the PR's final commit, as GitHub records it. None when the
    review's commit or the final commit isn't known: then only the times can be compared.
    """
    if not approval.commit_id or not pr.head_sha:
        return None
    return approval.commit_id == pr.head_sha


def human_comment(pr: PullRequest, lists: AccountLists) -> bool | None:
    """Whether a person other than the PR's author commented before the merge: on a line of code,
    in the conversation, or in a review that commented or asked for changes. None (unknown) when
    the comments or reviews couldn't be read and what could be read shows none.
    """
    author = pr.author.lower()

    def counts(login: str, is_bot: bool, when: datetime | None) -> bool:
        return (
            login.lower() != author and _before_merge(pr, when) and _is_person(login, is_bot, lists)
        )

    if any(
        r.state in COMMENTING_REVIEWS and counts(r.reviewer, r.reviewer_is_bot, r.submitted_at)
        for r in pr.reviews
    ):
        return True
    if any(counts(c.author, c.author_is_bot, c.created_at) for c in pr.comments):
        return True
    if pr.comments_unread or pr.reviews_unread:
        return None
    return False


def review_depth(
    pr: PullRequest,
    lists: AccountLists,
    patterns: SizeExcludedPatterns,
    min_lines: int,
    max_minutes: float,
) -> PrReviewDepth:
    """Signal 10's reading of one merged PR. A quick approval changed `min_lines` lines or more,
    had its latest approval by a person within `max_minutes` of its last change, and no comment
    from a person other than its author. Approved only before its last change, it's neither a
    quick approval nor reviewed. Whether an approval came before the last change is read from
    the commit it was made on: an approval of the final commit is fresh, even if it came before
    the first check started (its minutes are then 0), and one of an earlier commit isn't. Only
    when the commit isn't known are the times compared. Whatever couldn't be read makes it
    unknown, never "no comments".
    """
    if pr.reviews_unread:
        return PrReviewDepth(pr.number, ReviewDepthKind.UNKNOWN, unread="reviews")
    approval = latest_human_approval(pr, lists)
    if approval is None:
        return PrReviewDepth(pr.number, ReviewDepthKind.NOT_REVIEWED)
    lines, complete = counted_lines(pr, patterns)
    fresh = approved_final_commit(pr, approval)
    if fresh is False:
        # It approved an earlier commit: the final version had no fresh approval.
        return PrReviewDepth(pr.number, ReviewDepthKind.BEFORE_LAST_CHANGE, lines, basis="commit")
    changed, clock = last_change(pr)
    if changed is None:
        return PrReviewDepth(pr.number, ReviewDepthKind.UNKNOWN, unread="the last change")
    minutes = (approval.submitted_at - changed).total_seconds() / 60
    basis = "time" if fresh is None else "commit"
    before_checks = fresh is True and minutes < 0
    if before_checks:
        minutes = 0.0  # it approved the final version before CI started: as quick as it gets

    def reading(kind: ReviewDepthKind, unread: str = "") -> PrReviewDepth:
        return PrReviewDepth(pr.number, kind, lines, minutes, clock, unread, basis, before_checks)

    if minutes < 0:
        return reading(ReviewDepthKind.BEFORE_LAST_CHANGE)
    if lines is None:
        return reading(ReviewDepthKind.UNKNOWN, "line counts")
    if lines < min_lines:
        if complete:
            return reading(ReviewDepthKind.NOT_QUICK)
        return reading(ReviewDepthKind.UNKNOWN, "the file list")
    if minutes > max_minutes:
        return reading(ReviewDepthKind.NOT_QUICK)
    commented = human_comment(pr, lists)
    if commented is None:
        return reading(ReviewDepthKind.UNKNOWN, "comments")
    return reading(ReviewDepthKind.NOT_QUICK if commented else ReviewDepthKind.QUICK)


# ---------------------------------------------------------------------------- signal 1


# The reviews that say where a person stands on a PR: an approval, or a request for changes,
# which withdraws that person's earlier approval. A comment doesn't change where they stand.
_STANDING_REVIEWS = frozenset({APPROVED_REVIEW, "CHANGES_REQUESTED"})


def standing_human_approvals(pr: PullRequest, lists: AccountLists) -> tuple:
    """The approvals by people that still stood at the merge: for each person, their latest
    approval or request for changes submitted at or before the merge, when it's an approval.
    Agents, bots and deleted accounts never count. Signal 1 only: signal 10 and attribution use
    latest_human_approval.
    """
    latest: dict = {}
    for r in pr.reviews:
        if r.state not in _STANDING_REVIEWS or not _before_merge(pr, r.submitted_at):
            continue
        if not _is_person(r.reviewer, r.reviewer_is_bot, lists):
            continue
        key = r.reviewer.lower()
        if key not in latest or r.submitted_at >= latest[key].submitted_at:
            latest[key] = r
    approvals = [r for r in latest.values() if r.state == APPROVED_REVIEW]
    return tuple(sorted(approvals, key=lambda r: r.submitted_at))


def changed_after_approval(pr: PullRequest, lists: AccountLists) -> bool | None:
    """Whether the PR changed after its latest standing approval by a person. The commit the
    approval was made on decides; when GitHub doesn't record it, the approval's time is compared
    with the last change. None when neither can tell, or there's no standing approval.
    """
    approvals = standing_human_approvals(pr, lists)
    if not approvals:
        return None
    approval = approvals[-1]
    fresh = approved_final_commit(pr, approval)
    if fresh is not None:
        return not fresh
    changed, _ = last_change(pr)
    if changed is None:
        return None
    return bool(approval.submitted_at < changed)


def opened_by_agent_app(pr: PullRequest, lists: AccountLists) -> bool:
    """Whether a listed agent app opened this PR for a person (decision 43)."""
    app = pr.opened_by_app
    return bool(app) and app is not None and app.lower() in lists.agent_apps


# The access GitHub marks a reviewer with that shows they could approve: the repository's owner, a
# member of its organization, or a collaborator. Anyone can leave an approving review on a public
# repository, so CONTRIBUTOR, NONE and the like don't show it (decision 43).
APPROVING_ACCESS = frozenset({"OWNER", "MEMBER", "COLLABORATOR"})


def approvers_with_access(pulls: Iterable, lists: AccountLists) -> frozenset:
    """The people, in lower case, who approved any of these merged PRs before its merge and whom
    GitHub marks with APPROVING_ACCESS. Bots' PRs count too: an approval anywhere shows the person
    can review.
    """
    return frozenset(
        r.reviewer.lower()
        for pr in pulls
        for r in pr.reviews
        if r.state == APPROVED_REVIEW
        and r.author_association in APPROVING_ACCESS
        and _before_merge(pr, r.submitted_at)
        and _is_person(r.reviewer, r.reviewer_is_bot, lists)
    )


def approved_by_other_person(pr: PullRequest, lists: AccountLists) -> bool | None:
    """Whether a person other than the PR's author had a standing approval at the merge. None
    (unknown) when the reviews couldn't be read.
    """
    if pr.reviews_unread:
        return None
    author = pr.author.lower()
    return any(r.reviewer.lower() != author for r in standing_human_approvals(pr, lists))


# Ruleset rules that require checks to pass, and count toward signal 5b (decision 41).
COUNTED_RULES = frozenset({"required_status_checks", "workflows"})

# Ruleset rules that never require a check to pass, from GitHub's REST API description on
# December 21, 2026 (decision 41). Any other rule could block a merge on an automated result and
# isn't counted yet, such as code scanning (#120), so with nothing counted it makes 5b unknown.
NOT_CHECK_RULES = frozenset(
    {
        "code_coverage",  # doesn't wait for coverage results, so no check has to pass
        "merge_queue",  # runs the required checks, but sets none
        "copilot_code_review",  # requests a review without blocking
        "pull_request",  # a person's approval (signals 3 and 5c)
        "creation",
        "update",
        "deletion",
        "required_linear_history",
        "required_signatures",
        "non_fast_forward",
        "commit_message_pattern",
        "commit_author_email_pattern",
        "committer_email_pattern",
        "branch_name_pattern",
        "tag_name_pattern",
        "file_path_restriction",
        "max_file_path_length",
        "file_extension_restriction",
        "max_file_size",
    }
)


def required_checks(source: RequiredChecksSource) -> RequiredChecksReading:
    """Signal 5b from GitHub's settings (decision 41). Required if either source requires a check,
    even with the other unread; not required only if both were read whole, neither requires one,
    and no rule that could block a merge is left uncounted; otherwise unknown.
    """
    counted = [r for r in source.rules if r.kind in COUNTED_RULES and r.checks]
    checks: list = []
    for found in list(source.protection_checks) + [c for r in counted for c in r.checks]:
        if found not in checks:
            checks.append(found)
    uncounted = tuple(sorted({r.kind for r in source.rules} - COUNTED_RULES - NOT_CHECK_RULES))
    if checks:
        status = "required"
    elif (
        source.rules_status == source.protection_status == "read"
        and source.rules_complete
        and not uncounted
    ):
        status = "not required"
    else:
        status = "unknown"
    return RequiredChecksReading(
        source=source,
        status=status,
        checks=tuple(checks),
        rulesets=len({r.ruleset for r in counted}),
        by_protection=bool(source.protection_checks),
        uncounted=uncounted,
    )


# Updates that merge a pull request into the branch (decision 42).
PR_MERGES = frozenset({"pr_merge", "merge_queue_merge"})


def changes_through_prs(
    source: BranchActivitySource, pulls: list, lists: AccountLists, window: ObservationWindow
) -> BranchActivityReading:
    """Signal 5c from GitHub's record of changes to the default branch (decision 42). A PR merge,
    a merge queue's merge, or a push of the merge commit of a PR merged into the branch arrived
    through a PR. Any other push is automation if a bot or machine account made it, and otherwise,
    agent accounts included, pushed directly. Force pushes are rewrites, counted neither way.
    Unknown when the record wasn't read or couldn't be, starts after the window began without the
    branch being created then, is empty though PRs were merged into the branch, or holds nothing
    that counts: never "pushed directly".
    """
    into = [pr for pr in pulls if pr.base == source.branch]
    unknown = BranchActivityReading(source, "unknown", merged_into_branch=len(into))
    if source.status != "read":
        return replace(unknown, cause=source.status)
    late = source.starts_at is not None and source.starts_at > window.start_date
    if late and not source.starts_with_creation:
        return replace(unknown, cause="starts late")
    if not source.updates and into:
        return replace(unknown, cause="empty")
    merges = {pr.merge_sha for pr in into if pr.merge_sha}
    sorted_updates: dict = {"through": [], "pushed": [], "automation": [], "rewrites": []}
    for update in source.updates:
        if update.kind in PR_MERGES or (update.kind == "push" and update.after in merges):
            sorted_updates["through"].append(update)
        elif update.kind == "push":
            kind = classify_account(update.actor, update.actor_is_bot, lists)
            sorted_updates["automation" if kind is AccountKind.BOT else "pushed"].append(update)
        elif update.kind == "force_push":
            sorted_updates["rewrites"].append(update)
    counted = sorted_updates["through"] or sorted_updates["pushed"]
    return replace(
        unknown,
        status="read" if counted else "unknown",
        cause="" if counted else "nothing to count",
        through=tuple(sorted_updates["through"]),
        pushed=tuple(sorted_updates["pushed"]),
        automation=tuple(sorted_updates["automation"]),
        rewrites=tuple(sorted_updates["rewrites"]),
    )


def pushes_to_list(reading: BranchActivityReading) -> tuple:
    """The commits whose messages a signal-5c finding shows: the newest pushes of each kind."""
    listed = reading.pushed[:MAX_LISTED_PUSHES] + reading.automation[:MAX_LISTED_PUSHES]
    return tuple(update.after for update in listed)
