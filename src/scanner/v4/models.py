"""Data models for Aints v4. Data only, no logic."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class AccountKind(Enum):
    """Who an account is. Agents and bots are never counted as people."""

    PERSON = "person"
    AGENT = "agent"
    BOT = "bot"


class Involvement(Enum):
    """The declared ways a PR shows AI involvement (DECISIONS.md, decision 8)."""

    AGENT_AUTHOR = "agent_author"
    CO_AUTHOR_TRAILER = "co_author_trailer"
    TOOL_IN_SUBJECT = "tool_in_subject"


@dataclass(frozen=True)
class AccountLists:
    """Accounts that aren't people, beyond what GitHub flags as bots.

    agent_accounts: accounts AI agents work under; their PRs are agent-involved.
    machine_accounts: other automation; not people, and not agent work.
    configured_agent_accounts: the agent accounts that came from config, not built in.
    """

    agent_accounts: frozenset
    machine_accounts: frozenset
    configured_agent_accounts: frozenset = frozenset()


@dataclass(frozen=True)
class PullRequest:
    """A merged pull request, the unit of analysis."""

    number: int
    author: str
    author_is_bot: bool
    merged_at: datetime
    commit_messages: tuple
    files: tuple


@dataclass(frozen=True)
class CodeownersSource:
    """What the scan found when it looked for a CODEOWNERS file.

    status: "found", "missing" (no file anywhere) or "unreadable" (couldn't be read).
    """

    status: str
    path: str | None = None
    text: str = ""
    error: str = ""


@dataclass(frozen=True)
class CodeownersRule:
    """One valid line of a CODEOWNERS file."""

    line: int
    pattern: str
    owners: tuple


@dataclass(frozen=True)
class CodeownersError:
    """One line of a CODEOWNERS file that GitHub would ignore."""

    line: int
    text: str
    reason: str


@dataclass(frozen=True)
class Threshold:
    """A starting threshold, published as a hypothesis (DECISIONS.md, decision 21)."""

    value: float
    name: str
    source: str
    hypothesis: str
    would_prove_wrong: str
    question: str


@dataclass(frozen=True)
class Finding:
    """A finding, always in four parts: never a bare verdict (DECISIONS.md, decision 22)."""

    title: str
    observation: str
    hypothesis: str
    would_prove_wrong: str
    question: str


@dataclass
class TeamGroup:
    """The merged PRs owned by one team (or no declared owner) in the window."""

    name: str
    pr_numbers: list = field(default_factory=list)
    agent_involved_count: int = 0
    involvement_counts: dict = field(default_factory=dict)
    enough_data: bool = False
    delegation_unknown: bool = True

    @property
    def pr_count(self) -> int:
        """Number of merged PRs counted for this group."""
        return len(self.pr_numbers)


@dataclass
class SkeletonAssessment:
    """Everything the skeleton report shows. No level."""

    repository: str
    window_start: datetime
    window_end: datetime
    account_lists: AccountLists
    people: list
    agents: list
    bots: list
    bot_pr_count: int
    codeowners: CodeownersSource
    groups: list
    findings: list
    cant_see: list
    not_yet_checked: list
