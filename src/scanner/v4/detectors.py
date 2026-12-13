"""v4 detection only: who an account is, declared AI involvement, test files and agent
configuration. No scoring.

Only declarations count. Aints never infers AI use from writing style (DECISIONS.md, decision 8).
"""

from collections.abc import Iterable

from scanner.detectors import CoAuthorDetector, CommitPatternDetector
from scanner.v4.config import CONFIG_PATTERNS, DOCS_PATTERNS
from scanner.v4.models import (
    AccountKind,
    AccountLists,
    AgentConfigPatterns,
    FileKind,
    Involvement,
    PullRequest,
    TestFilePatterns,
)
from scanner.v4.paths import path_matches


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


def agent_involvement(pr: PullRequest, author_kind: AccountKind) -> frozenset:
    """The declared reasons this PR is agent-involved; empty if none."""
    reasons = set()
    if author_kind is AccountKind.AGENT:
        reasons.add(Involvement.AGENT_AUTHOR)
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
