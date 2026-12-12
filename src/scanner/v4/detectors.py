"""v4 detection only: who an account is, and declared AI involvement. No scoring.

Only declarations count. Aints never infers AI use from writing style (DECISIONS.md, decision 8).
"""

from scanner.detectors import CoAuthorDetector, CommitPatternDetector
from scanner.v4.models import AccountKind, AccountLists, Involvement, PullRequest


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
