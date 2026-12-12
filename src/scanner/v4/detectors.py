"""v4 detection only: who an account is, declared AI involvement, and test files. No scoring.

Only declarations count. Aints never infers AI use from writing style (DECISIONS.md, decision 8).
"""

from scanner.detectors import CoAuthorDetector, CommitPatternDetector
from scanner.v4.config import CONFIG_PATTERNS, DOCS_PATTERNS
from scanner.v4.models import (
    AccountKind,
    AccountLists,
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


def ci_ran(pr: PullRequest) -> bool | None:
    """Whether CI ran before the merge: a check run or status on the final commit, created at or
    before the merge. None (unknown) when a source couldn't be read and the rest show nothing
    before the merge. No checks at all is "didn't run", not unknown.
    """
    if any(when is not None and when <= pr.merged_at for when in pr.ci_times):
        return True
    return None if pr.ci_unread else False
