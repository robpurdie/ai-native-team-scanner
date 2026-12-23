"""Data models for Aints v4. Data only, no logic."""

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum


class AccountKind(Enum):
    """Who an account is. Agents and bots are never counted as people."""

    PERSON = "person"
    AGENT = "agent"
    BOT = "bot"


class TeamSource(Enum):
    """Where a scan's teams came from, in order of preference (DECISIONS.md, decision 38)."""

    ROSTER = "roster"
    GITHUB_TEAMS = "github_teams"
    WHOLE_REPOSITORY = "whole_repository"


class Involvement(Enum):
    """The declared ways a PR shows AI involvement (DECISIONS.md, decision 8)."""

    AGENT_AUTHOR = "agent_author"
    AGENT_APP = "agent_app"  # a listed agent app opened it for a person (decision 43)
    CO_AUTHOR_TRAILER = "co_author_trailer"
    TOOL_IN_SUBJECT = "tool_in_subject"


class Level(Enum):
    """The three levels, in order. Every level the scanner reports is provisional."""

    EXPLORING = 1
    PRACTICING = 2
    SHARING = 3


class SignalStatus(Enum):
    """Whether a counting signal was read. Unknown and not built count neither way."""

    ASSESSED = "assessed"
    UNKNOWN = "unknown"  # built, but there was nothing the scan could read it from
    NOT_BUILT = "not_built"  # part of the v4 design, not yet checked by this version


class FileKind(Enum):
    """What a changed file is, for signal 6."""

    TEST = "test"
    DOCS = "docs"
    CONFIG = "config"
    CODE = "code"


DELEGATION = "AI Delegation & Governance"
ENGINEERING = "Engineering Practices"
COMPREHENSION = "Comprehension"  # set only in conversation: the scan never gives it a level


@dataclass(frozen=True)
class AccountLists:
    """Accounts that aren't people, beyond what GitHub flags as bots.

    agent_accounts: accounts AI agents work under; their PRs are agent-involved.
    machine_accounts: other automation; not people, and not agent work.
    configured_agent_accounts: the agent accounts that came from config, not built in.
    agent_apps: the slugs of GitHub Apps that are agents: a PR one of them opened for a person is
        agent-involved (decision 43). configured_agent_apps: those that came from config.
    """

    agent_accounts: frozenset
    machine_accounts: frozenset
    configured_agent_accounts: frozenset = frozenset()
    agent_apps: frozenset = frozenset()
    configured_agent_apps: frozenset = frozenset()


@dataclass(frozen=True)
class Roster:
    """The teams an organization's configuration lists (DECISIONS.md, decision 38). Used only to
    work out which team did the work: the report shows a member's login only for their own part in
    it, as it does without a roster.

    teams: every team's name, in the order listed.
    team_of: each person's login, in lower case, and the one team their work counts toward: their
        primary team when they're on several.
    members: each team's name and the logins listed on it, in lower case, so whether anyone else
        on a person's team could approve their agent app's PRs (decision 43).
    """

    teams: tuple
    team_of: dict
    members: dict = field(default_factory=dict)


# The two places CI reports to GitHub, for signals 2 and 5a.
CI_SOURCES = ("check runs", "commit statuses")


@dataclass(frozen=True)
class CiResult:
    """One check run or one commit status on a PR's final commit, for signal 2.

    source: one of CI_SOURCES. name: the check run's name, or the status's context.
    started_at: when the check run started, or the status was created.
    completed_at: when it finished; None while it was running (a pending status never finishes).
    outcome: the check run's conclusion or the status's state; "" while a check run is running.
    """

    source: str
    name: str
    started_at: datetime | None
    completed_at: datetime | None
    outcome: str


@dataclass(frozen=True)
class Review:
    """One review on a PR, for signals 8, 4 and 10. state is GitHub's own value: APPROVED,
    CHANGES_REQUESTED, COMMENTED, DISMISSED or PENDING (started, not submitted). commit_id is the
    commit the review was made on, as GitHub records it; None if it isn't known. author_association
    is GitHub's word for the reviewer's access to the repository, such as OWNER, MEMBER,
    COLLABORATOR, CONTRIBUTOR or NONE; "" if it isn't known.
    """

    reviewer: str
    reviewer_is_bot: bool
    state: str
    submitted_at: datetime | None
    commit_id: str | None = None
    author_association: str = ""


@dataclass(frozen=True)
class Comment:
    """One comment on a PR, for signal 10. kind: "line" (on a line of code, including one submitted
    with a review) or "conversation" (in the PR's conversation). The login is "ghost" for a deleted
    account.
    """

    author: str
    author_is_bot: bool
    created_at: datetime | None
    kind: str


@dataclass(frozen=True)
class PullRequest:
    """A merged pull request, the unit of analysis.

    ci_times: when each check run started and each commit status was created, on the PR's final
    commit, for every one the scan could read.
    ci_unread: which of CI_SOURCES couldn't be read. A PR built without CI data has read neither,
    so whether CI ran on it is unknown, not "didn't run".
    ci_results: the same check runs and statuses, with their names and outcomes (CiResult).
    reviews: the PR's reviews (Review), as GitHub returned them.
    reviews_unread: whether the reviews couldn't be read. A PR built without review data hasn't
    read them, so who reviewed it is unknown, not "nobody".
    title: the PR's title, so the report can name a PR as "#51 (title)"; "" if it has none.
    file_lines: (path, additions, deletions) for each changed file, for signal 10 (and 9).
    lines_unread: whether the line counts weren't read. A PR built without them hasn't read them.
    files_complete: False when GitHub cut the file list short, so there may be more lines.
    head_committed_at: the final commit's committer date, if it was read.
    comments: the PR's line and conversation comments (Comment), for signal 10.
    comments_unread: whether the comments couldn't be read, or weren't read. A PR built without
    comment data hasn't read them, so whether anyone commented is unknown, not "nobody".
    head_sha: the PR's final commit; "" if it isn't known.
    assignees: (login, is_bot) for each account assigned to the PR.
    merge_sha: the commit GitHub recorded for the PR's merge, for signal 5c; "" if it isn't known.
    base: the branch the PR was merged into; "" if it isn't known.
    opened_by_app: the slug of the GitHub App that opened the PR for a person; "" when none did;
    None when it couldn't be checked. A PR built without it had no app: only the command reads it,
    and it always sets one of the three (decision 43).
    """

    number: int
    author: str
    author_is_bot: bool
    merged_at: datetime
    commit_messages: tuple
    files: tuple
    ci_times: tuple = ()
    ci_unread: tuple = CI_SOURCES
    ci_results: tuple = ()
    reviews: tuple = ()
    reviews_unread: bool = True
    title: str = ""
    file_lines: tuple = ()
    lines_unread: bool = True
    files_complete: bool = True
    head_committed_at: datetime | None = None
    comments: tuple = ()
    comments_unread: bool = True
    head_sha: str = ""
    assignees: tuple = ()
    merge_sha: str = ""
    base: str = ""
    opened_by_app: str | None = ""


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
class LevelThreshold:
    """A counting signal's starting values for Practicing and Sharing (decision 21).

    sharing_reading and healthy_would_prove_wrong are for a team that meets the Sharing value:
    what that might mean, and how the practice could look healthy without being healthy.
    """

    practicing: float
    sharing: float
    name: str
    source: str
    hypothesis: str
    would_prove_wrong: str
    question: str
    sharing_reading: str = ""
    healthy_would_prove_wrong: str = ""


@dataclass(frozen=True)
class TestFilePatterns:
    """Gitignore-style patterns that find test files: built in, plus any from the configuration."""

    __test__ = False  # not a pytest test class

    builtin: tuple
    configured: tuple = ()

    @property
    def all(self) -> tuple:
        """Every pattern used, built-in first."""
        return self.builtin + self.configured


@dataclass(frozen=True)
class AgentConfigPatterns:
    """Gitignore-style patterns that find agent configuration (signal 4): built in, plus any from
    the configuration.
    """

    builtin: tuple
    configured: tuple = ()

    @property
    def all(self) -> tuple:
        """Every pattern used, built-in first."""
        return self.builtin + self.configured


@dataclass(frozen=True)
class SizeExcludedPatterns:
    """Gitignore-style patterns for files left out of a PR's line count (signals 9 and 10):
    generated files, dependency lock files and copied third-party code. Built in, plus any from
    the configuration.
    """

    builtin: tuple
    configured: tuple = ()

    @property
    def all(self) -> tuple:
        """Every pattern used, built-in first."""
        return self.builtin + self.configured


class ReviewDepthKind(Enum):
    """How signal 10 reads one merged PR."""

    NOT_REVIEWED = "not reviewed"  # no approval from a person: not in either count
    QUICK = "quick"  # a quick approval
    NOT_QUICK = "not quick"  # reviewed, and not a quick approval
    BEFORE_LAST_CHANGE = "before last change"  # approved only before its last change: in neither
    UNKNOWN = "unknown"  # something needed couldn't be read


@dataclass(frozen=True)
class PrReviewDepth:
    """Signal 10's reading of one merged PR.

    lines: lines changed, leaving out excluded files; None if unknown.
    minutes: from the last change to the latest approval by a person; negative when the approval
    came first; 0 for an approval of the final commit made before its first check started.
    clock: which time stood for the last change. unread: what couldn't be read, for an unknown
    reading. basis: "commit" when the approval's commit decided whether it was fresh, "time" when
    that commit wasn't known and the times were compared. before_checks: an approval of the final
    commit made before its first check started.
    """

    number: int
    kind: ReviewDepthKind
    lines: int | None = None
    minutes: float | None = None
    clock: str = ""
    unread: str = ""
    basis: str = "time"
    before_checks: bool = False


@dataclass(frozen=True)
class ReviewDepth:
    """Signal 10 for one team: its quick approvals, its PRs approved only before their last change
    (left out of both counts), how many PRs were reviewed, and the readings that are unknown.
    """

    quick: tuple = ()
    before_last_change: tuple = ()
    reviewed: int = 0
    unknown: tuple = ()


@dataclass(frozen=True)
class AgentReview:
    """Signal 1's readings for one team, kept for the report.

    agent_prs: the team's merged PRs from agent accounts. app_prs: the PRs a listed agent app
    opened for a person that count, as someone else could approve them; alone_prs: those that
    don't, as no one else could; basis: how that was decided, "roster" or "approvals" (decision
    43). approved and not_approved: of agent_prs and app_prs together, those with and without a
    standing approval by a person before the merge. changed_after: approved PRs that
    changed after the last approval; cant_tell: approved PRs where that can't be told. unread:
    counted PRs whose reviews couldn't be read.
    person_prs: other agent-involved PRs that people opened, which never count. second_person:
    how many of them someone other than the author approved; person_unread: on how many the reviews
    couldn't be read. apps_unchecked: how many of the person_authored PRs (all the team's PRs a
    person authored) couldn't be checked for an agent app.
    """

    agent_prs: tuple = ()
    approved: tuple = ()
    not_approved: tuple = ()
    changed_after: tuple = ()
    cant_tell: tuple = ()
    unread: tuple = ()
    person_prs: tuple = ()
    second_person: int = 0
    person_unread: int = 0
    app_prs: tuple = ()
    alone_prs: tuple = ()
    basis: str = ""
    apps_unchecked: int = 0
    person_authored: int = 0


@dataclass(frozen=True)
class AgentConfigSource:
    """Agent configuration on the default branch now.

    status: "found", "missing" (none of the patterns matched), "unreadable" (the file list couldn't
    be read whole) or "not read" (the scan didn't look).
    paths: the files that matched, sorted.
    """

    status: str
    paths: tuple = ()
    error: str = ""


@dataclass(frozen=True)
class AgentConfigReading:
    """Signal 4, read once for the whole repository and shared by every team in it.

    pr_numbers: merged PRs in the window that changed agent configuration.
    people: their human authors and the humans who approved one, sorted.
    complete: False when reviews couldn't be read on one of them, so there may be more people.
    unread: how many of them had reviews that couldn't be read.
    deleted: a deleted account authored or approved one of them.
    """

    source: AgentConfigSource
    pr_numbers: tuple = ()
    people: tuple = ()
    complete: bool = True
    unread: int = 0
    deleted: bool = False
    only_config: int = 0  # of pr_numbers, how many changed agent configuration and nothing else


@dataclass(frozen=True)
class RequiredCheck:
    """A check GitHub's settings require before merging (signal 5b): a status check by name, or a
    workflow by its file's path, kept in this repository or in another.
    """

    name: str
    workflow: bool = False
    other_repository: bool = False


@dataclass(frozen=True)
class BranchRule:
    """One rule a ruleset sets on the default branch: GitHub's type for it, the ruleset it's from
    (None if GitHub didn't say), and the checks it names (status checks or workflows only).
    """

    kind: str
    ruleset: int | None = None
    checks: tuple = ()


@dataclass(frozen=True)
class RequiredChecksSource:
    """GitHub's settings for the default branch on the day of the scan, for signal 5b.

    rules_status, protection_status: "read", "unreadable" or "not read".
    rules: BranchRule for each rule from rulesets.
    rules_complete: False if the list of rules may have been cut short.
    protection_checks: the checks branch protection requires, when it's on and enforced.
    admins_exempt: branch protection doesn't apply its checks to administrators.
    protected: GitHub marks the branch protected, by a ruleset or by branch protection.
    """

    branch: str = ""
    rules: tuple = ()
    rules_status: str = "not read"
    rules_complete: bool = True
    rules_error: str = ""
    protection_status: str = "not read"
    protection_checks: tuple = ()
    admins_exempt: bool = False
    protected: bool = False
    protection_error: str = ""


@dataclass(frozen=True)
class RequiredChecksReading:
    """Signal 5b, read once for the repository and shared by every team in it (decision 41).

    status: "required", "not required" or "unknown". checks: every required check, branch
    protection's first, each once. rulesets: how many rulesets require one. by_protection: branch
    protection requires one. uncounted: rule types that could block a merge but aren't counted.
    """

    source: RequiredChecksSource
    status: str
    checks: tuple = ()
    rulesets: int = 0
    by_protection: bool = False
    uncounted: tuple = ()


@dataclass(frozen=True)
class BranchUpdate:
    """One update to the default branch, from GitHub's record of changes to it (signal 5c).

    kind: GitHub's type for it: "pr_merge", "merge_queue_merge", "push", "force_push",
    "branch_creation" or "branch_deletion". at: when the branch changed. actor, actor_is_bot: who
    changed it; "" if GitHub didn't say. before, after: the branch's commit before and after.
    """

    kind: str
    at: datetime
    actor: str = ""
    actor_is_bot: bool = False
    before: str = ""
    after: str = ""


@dataclass(frozen=True)
class BranchActivitySource:
    """GitHub's record of changes to the default branch, for signal 5c.

    status: "read", "unreadable" or "not read". updates: each BranchUpdate in the window, newest
    first. starts_at: when the record's oldest entry was made, None if it has none;
    starts_with_creation: that entry is the branch being created. subjects: (commit, the first line
    of its message, "" if it couldn't be read) for the pushes the report lists.
    """

    branch: str = ""
    status: str = "not read"
    updates: tuple = ()
    starts_at: datetime | None = None
    starts_with_creation: bool = False
    error: str = ""
    subjects: tuple = ()


@dataclass(frozen=True)
class BranchActivityReading:
    """Signal 5c, read once for the repository and shared by every team in it (decision 42).

    status: "read" or "unknown". cause, when unknown: "not read", "unreadable", "starts late",
    "empty" or "nothing to count". through: updates that arrived through a merged PR. pushed:
    pushed directly, by a person or an agent account. automation: pushes by bots and other machine
    accounts, not counted. rewrites: force pushes, counted neither way. Each newest first.
    merged_into_branch: PRs merged into the default branch in the window.
    """

    source: BranchActivitySource
    status: str
    cause: str = ""
    through: tuple = ()
    pushed: tuple = ()
    automation: tuple = ()
    rewrites: tuple = ()
    merged_into_branch: int = 0


@dataclass(frozen=True)
class SignalResult:
    """One signal for one team. `without` lists the PRs that didn't meet it. `detail` describes an
    assessed signal that isn't read as a share of PRs. `raises_question` is set only on a
    question-only signal (signals 8 and 10), which never has a level.
    """

    key: str
    name: str
    dimension: str
    status: SignalStatus
    level: Level | None = None
    met: int = 0
    total: int = 0
    without: tuple = ()
    reason: str = ""
    detail: str = ""
    raises_question: bool = False


@dataclass(frozen=True)
class TeamLevel:
    """A team's level on each dimension and how it was reached. Always provisional: there is no
    confirmed state, and there is no overall level (decision 36).

    delegation_held_back, engineering_held_back: the dimension's level is Practicing only because
    some of its counting signals aren't built yet: every signal checked meets Sharing.
    no_level_reason: why the team has no level on any dimension, or none on Engineering Practices.
    """

    delegation: Level | None
    engineering: Level | None
    assessed: tuple
    unknown: tuple
    not_built: tuple
    delegation_unknown_reason: str = ""
    no_level_reason: str = ""
    delegation_held_back: bool = False
    engineering_held_back: bool = False


@dataclass(frozen=True)
class AreaPeople:
    """One area of code a team changed in the window, and the people counted there (signal 8).

    people: names, sorted; agents, bots and deleted accounts are never among them.
    complete: False when reviews couldn't be read on one of its PRs, so there may be more people.
    deleted: a deleted account authored or reviewed one of its PRs.
    owners: who CODEOWNERS says looks after the area; empty when it names nobody.
    """

    area: str
    people: tuple
    complete: bool
    pr_numbers: tuple
    deleted: bool = False
    owners: tuple = ()


@dataclass(frozen=True)
class Finding:
    """A finding, always in four parts: never a bare verdict (DECISIONS.md, decision 22).

    key: where the report puts a finding that isn't about a counting signal: "people", "bots",
    "ownership", "enough-data" or "delegation-unknown"; "" for the others.
    """

    title: str
    observation: str
    hypothesis: str
    would_prove_wrong: str
    question: str
    key: str = ""


@dataclass(frozen=True)
class StartingPoint:
    """One place to start the conversation with a team (METHODOLOGY.md, "Where to start").

    kind: "comprehension"; "explore" (a signal below its Sharing value); "unknown" (an unknown
    signal, or key "delegation" for an unknown AI Delegation & Governance); "working" (a signal
    at its Sharing value); or "enough-data" (too few PRs to read a pattern).
    key: the signal's key, for "explore", "unknown" and "working".
    """

    kind: str
    key: str = ""


@dataclass(frozen=True)
class TeamFinding:
    """One of a team's findings as the report words it, without what was observed, which can name
    people. key: the signal's key, "delegation" or "enough-data". section: "explore" or "working".
    """

    key: str
    section: str
    title: str
    hypothesis: str
    would_prove_wrong: str
    question: str


@dataclass
class TeamGroup:
    """One team's merged PRs in the window, and what was read from them."""

    name: str
    pr_numbers: list = field(default_factory=list)
    agent_involved_count: int = 0
    involvement_counts: dict = field(default_factory=dict)
    enough_data: bool = False
    delegation_unknown: bool = True
    signals: list = field(default_factory=list)
    level: TeamLevel | None = None
    areas: list = field(default_factory=list)
    anchor: PullRequest | None = None  # the PR the Comprehension questions are asked about
    anchor_agent: bool = False  # whether the anchor shows declared AI involvement
    review_depth: ReviewDepth | None = None  # signal 10's readings
    agent_review: AgentReview | None = None  # signal 1's readings

    @property
    def pr_count(self) -> int:
        """Number of merged PRs counted for this group."""
        return len(self.pr_numbers)


@dataclass
class NotOnRoster:
    """Merged PRs that count toward no team on the roster (decision 39). Not a team, so it has no
    levels, findings or conversation record, and it holds no count for any one person.

    pr_numbers: PRs whose person isn't on the roster. logins: those people, sorted, to add to it.
    deleted: a deleted account is among them; it can't be added.
    no_person: agent PRs where no person could be found. reviews_unread: on how many of those the
    reviews couldn't be read, so who approved them is unknown.
    """

    pr_numbers: list = field(default_factory=list)
    logins: tuple = ()
    deleted: bool = False
    no_person: list = field(default_factory=list)
    reviews_unread: int = 0


@dataclass(frozen=True)
class Attribution:
    """Where every counted PR landed, given a roster: each team's PRs by the team's name, the rest,
    and the teams with none.
    """

    teams: dict
    not_on_roster: NotOnRoster
    quiet_teams: tuple = ()


@dataclass
class SkeletonAssessment:
    """Everything the v4 preview report shows, including each team's provisional level."""

    repository: str
    window_start: datetime
    window_end: datetime
    account_lists: AccountLists
    people: list
    agents: list
    bots: list
    bot_pr_count: int
    codeowners: CodeownersSource
    team_source: TeamSource
    groups: list
    findings: list
    cant_see: list
    not_yet_checked: list
    test_patterns: TestFilePatterns
    deleted_accounts: bool = False  # a deleted account authored or reviewed a counted PR
    agent_config: AgentConfigReading | None = None
    agent_config_patterns: AgentConfigPatterns | None = None
    size_patterns: SizeExcludedPatterns | None = None
    pr_titles: dict = field(default_factory=dict)  # every counted PR's title, by number
    merged_pr_count: int = 0  # counted PRs, each once, whichever teams own it
    agent_involved_pr_count: int = 0  # of those, the ones with declared AI involvement
    not_on_roster: NotOnRoster | None = None  # PRs in no team; None without a roster
    quiet_teams: tuple = ()  # the roster's teams with no merged PRs here, in its order
    required_checks: RequiredChecksReading | None = None  # signal 5b, for the whole repository
    branch_activity: BranchActivityReading | None = None  # signal 5c, for the whole repository
    person_pr_count: int = 0  # counted PRs a person authored, which an agent app could have opened
    apps_unchecked: int = 0  # of those, the ones whose opening app couldn't be checked


# ---------------------------------------------------------------------------- conversation records


@dataclass(frozen=True)
class RecordedOutcome:
    """What a conversation record says about one finding, or signal 8 or 10 (decision 33), and
    what the scan concluded when the record was written (then) and now. Then and now hold only
    what's compared, never counts: a finding's status and level, or signal 8 or 10's status and
    raises_question. changed is true only when one of those differs. A finding the scan couldn't
    assess also holds whether the team says it meets the bar for Sharing: at least one of outcome
    and meets_sharing is filled in.
    """

    key: str  # the report's key: "2", "4", "5a", "6", "8", "10", "delegation" or "enough-data"
    outcome: str  # confirmed, revised or disproved, or "" when only meets_sharing is filled in
    explanation: str  # as the coach typed it
    recorded_on: date  # the record's ran_at
    then: dict = field(default_factory=dict)
    now: dict = field(default_factory=dict)
    changed: bool = False  # what the scan concludes has changed
    meets_sharing: str = ""  # yes or no, or "" if blank or not asked; never changes a level


@dataclass(frozen=True)
class RecordedLevel:
    """A level outcome a conversation record holds (decision 40). reported and now are what the
    scan reported when the record was written and what it reports now: a level, "unknown" or
    "none", in lower case. dimension is "" for an outcome recorded for the team as a whole, before
    each dimension had its own (format 1): it belongs to neither dimension, so it has no now, and
    any part of it can be blank.
    """

    dimension: str
    outcome: str  # confirmed or changed
    reported: str
    changed_to: str  # a level, or "" unless the outcome is changed
    explanation: str  # as the coach typed it
    recorded_on: date  # the record's ran_at
    now: str = ""


@dataclass(frozen=True)
class RecordedLayer:
    """What a conversation record says about one Comprehension layer; "" for what the coach left
    blank. Only people's understanding counts (decision 34). Records before format 3 asked who
    understood the layer, agents and written artifacts included, and didn't ask about whoever
    directed or approved the change: those answers are kept apart, and nothing is assumed from
    them.
    """

    layer: str  # Intent, Behavior or Implementation
    covered_in_review: str  # yes or no
    director_or_approver: str = ""  # yes or no: whether whoever directed or approved it does
    people: str = ""  # none, one or more than one, of the people on the team
    before_format_3: bool = False
    understood_by: tuple = ()  # before format 3: any of people, agents, written artifacts
    more_than_one_person: str = ""  # before format 3: yes or no


@dataclass(frozen=True)
class RecordedTeam:
    """A record matched to a team this scan found."""

    file: str  # the record's file name
    team: str  # the team's name, as the report shows it
    recorded_on: date  # the record's ran_at
    outcomes: dict = field(default_factory=dict)  # report key to RecordedOutcome
    levels: tuple = ()  # RecordedLevel, for each level outcome the coach recorded
    comprehension_level: str = ""  # as the coach set it, or "" if the conversation didn't
    layers: tuple = ()  # RecordedLayer, for each Comprehension layer with an answer


@dataclass(frozen=True)
class RecordsRead:
    """What --record read: the folder, each record matched to a team, and what didn't match."""

    folder: str
    teams: tuple = ()  # RecordedTeam, in file name order
    unmatched_teams: tuple = ()  # (file, team): a team this scan didn't find
    unmatched_findings: tuple = ()  # (file, team, finding id): one this scan didn't produce
    files: int = 0  # how many records the folder held
