"""Markdown for the v4 report, as REPORT_DESIGN.md lays it out. Formatting only: what goes where
is chosen in conversation.py, every reading comes from the assessment, and every hypothesis and
question is quoted from thresholds.py, which quotes the docs.
"""

import re
from collections.abc import Iterable
from datetime import date, datetime
from pathlib import PurePath

from scanner.v4.areas import ROOT_AREA
from scanner.v4.assessment import (
    MAX_LISTED_PRS,
    NO_APPROVAL,
    NO_APPROVAL_AFTER,
    NOT_BUILT_COUNTING,
    NOT_YET_CHECKED_GROUPS,
    SHARED_READING,
    area_label,
    area_people,
    from_agent_accounts,
    path_list,
    unchecked_prs,
)
from scanner.v4.config import CONFIG_PATTERNS, DOCS_PATTERNS
from scanner.v4.conversation import delegation_unknown, sort_signals, where_to_start
from scanner.v4.levels import COUNTING_SIGNALS
from scanner.v4.models import (
    DELEGATION,
    ENGINEERING,
    AgentReview,
    BranchActivityReading,
    BranchActivitySource,
    Level,
    LevelThreshold,
    PrReviewDepth,
    RecordedLayer,
    RecordedLevel,
    RecordedOutcome,
    RecordedTeam,
    RecordsRead,
    RequiredCheck,
    RequiredChecksReading,
    RequiredChecksSource,
    SignalResult,
    SignalStatus,
    SkeletonAssessment,
    TeamFinding,
    TeamGroup,
    TeamLevel,
    TeamSource,
    Threshold,
)
from scanner.v4.numbers import with_commas
from scanner.v4.thresholds import (
    AGENT_CONFIG_MAINTAINED,
    AGENT_CONFIG_ONE_PERSON,
    AGENT_CONFIG_OUTSIDE,
    CHANGES_THROUGH_PRS,
    CHANGES_THROUGH_PRS_UNKNOWN_QUESTION,
    CHANGES_WITH_TESTS,
    CHECKS_REQUIRED,
    CHECKS_REQUIRED_UNKNOWN_QUESTION,
    CI_RAN,
    COMPREHENSION,
    COMPREHENSION_ANSWER_COLUMN,
    COMPREHENSION_LAYERS,
    COMPREHENSION_LEVELS,
    COMPREHENSION_OPENING,
    HUMAN_REVIEW,
    HUMAN_REVIEW_UNKNOWN_QUESTION,
    MAX_LISTED_CHECKS,
    MAX_LISTED_PUSHES,
    MIN_AGENT_ACCOUNT_PRS,
    MIN_AGENT_INVOLVED_PRS,
    MIN_MERGED_PRS,
    NO_PERSON_QUESTION,
    PLAIN_NAMES,
    QUICK_APPROVAL_MIN_LINES,
    QUICK_APPROVAL_MINUTES,
    REWRITE_QUESTION,
    REWRITES_QUESTION,
    SPOTLIGHT_QUESTION,
    VERIFICATION,
)

TO_BE_CONFIRMED = "To be confirmed in conversation"
# Where the teams came from, as the opening lines say it (decision 38). Nowhere else repeats it.
TEAM_SOURCES = {
    TeamSource.ROSTER: "a roster the organization provided",
    TeamSource.GITHUB_TEAMS: "GitHub team membership",
    TeamSource.WHOLE_REPOSITORY: (
        "no team roster was provided and GitHub team membership wasn't read, so the whole "
        "repository is reported as one team"
    ),
}
# How to read the whole repository's row. Why it's one row is in the opening lines.
WHOLE_REPOSITORY_NOTE = (
    "The whole repository may include several teams' work, so its levels may not describe any one "
    "of them."
)
# The pull requests that count toward no team on the roster (decision 39).
NOT_ON_ROSTER = "Not on the roster"
NO_TEAM_HAS_PRS = "No team on the roster has merged pull requests here"
SPOTLIGHT_HEADING = "✨ What's working"

_THRESHOLDS = {
    "1": HUMAN_REVIEW,
    "2": VERIFICATION,
    "4": AGENT_CONFIG_MAINTAINED,
    "5a": CI_RAN,
    "5b": CHECKS_REQUIRED,
    "5c": CHANGES_THROUGH_PRS,
    "6": CHANGES_WITH_TESTS,
}

# Signal 5b is the repository's setting (decision 41): how its finding says so, and how its line in
# Where to start says so when the report has several teams.
SHARED_SETTING = (
    "This is the repository's setting, so every team working in it shares this reading: it isn't "
    "each team's own practice. It's the setting on the day of the scan, not over the {days} days."
)
SHARED_SETTING_START = "This is the repository's setting, shared by every team in it."
CHECKS_TEAM = (
    "Practicing has no condition here; Sharing needs at least one check required before merging."
)
# Signal 5c is the repository's reading over the window (decision 42): how its finding says so,
# and how its line in Where to start says so when the report has several teams.
CHANGES_SHARED = (
    "This is the repository's reading, so every team working in it shares it: it isn't each "
    "team's own practice."
)
SHARED_READING_START = "This is the repository's reading, shared by every team in it."
CHANGES_TEAM = "Practicing has no condition here; Sharing needs 95%."
PUSHED_REVIEW_NOTE = (
    "A change pushed directly may still have been reviewed, for example in a pull request closed "
    "after its commits were pushed; Aints can't see that."
)
MACHINE_ACCOUNT_HINT = (
    "If an account that pushed here is really automation, such as a release tool, list it as a "
    "machine account (`machine_accounts`) in the configuration. Its pushes are then shown "
    "separately and not counted."
)
AUTOMATION_HEADING = (
    "**Pushed by automation, not counted{most}:** pushes by bots and by accounts the configuration "
    "lists as machine accounts. They're shown so you can see what they changed."
)

# How each way of declaring AI involvement reads, for one PR and for several.
_REASONS = {
    "agent_app": (
        "pull request was opened by an agent app for a person",
        "pull requests were opened by an agent app for a person",
    ),
    "agent_author": (
        "pull request came from an agent account",
        "pull requests came from an agent account",
    ),
    "co_author_trailer": ("had a commit crediting an AI as co-author",) * 2,
    "tool_in_subject": ("named an AI tool in a commit's title",) * 2,
}

# ---------------------------------------------------------------------------- small pieces


def _and(items: list) -> str:
    """a; a and b; a, b and c."""
    items = list(items)
    if len(items) < 2:
        return "".join(items)
    return f"{', '.join(items[:-1])} and {items[-1]}"


def _names(names: Iterable[str]) -> str:
    names = sorted(names)
    return ", ".join(f"`{n}`" for n in names) if names else "none"


def _and_names(names: Iterable[str]) -> str:
    return _and([f"`{n}`" for n in sorted(names)])


def _patterns(patterns: Iterable[str]) -> str:
    return ", ".join(f"`{p}`" for p in patterns) if patterns else "none"


def _plural(number: int, one: str, many: str) -> str:
    return f"{with_commas(number)} {one if number == 1 else many}"


def _lower_first(text: str) -> str:
    """A sentence from the docs, lowercased to follow a label: "Agent output" becomes "agent
    output".
    """
    return text[:1].lower() + text[1:]


# A leading conventional-commit type ("feat:", "fix(api)!:"), and a trailing "(#51)" or "#51".
# Only these types, so a title like "Signal 4: ..." keeps its first words.
_COMMIT_TYPE = re.compile(
    r"^(?:feat|fix|docs|chore|refactor|test|ci|build|perf|style)(?:\([^)]*\))?!?:\s*",
    re.IGNORECASE,
)
_TRAILING_REFERENCE = re.compile(r"\s*(?:\(#\d+\)|#\d+)\s*$")


def display_title(title: str) -> str:
    """A PR title as the report shows it: "feat(report): Add X (#51)" becomes "Add X", and a title
    that's only a prefix becomes "".
    """
    title = _COMMIT_TYPE.sub("", title.strip())
    return _TRAILING_REFERENCE.sub("", title).strip()


def _upper_first(text: str) -> str:
    return text[0].upper() + text[1:] if text else text


def _share(value: float) -> str:
    return f"{value:.0%}"


def _level_name(level: Level | None) -> str:
    return level.name.title() if level else "Unknown"


class _Report:
    """Everything one rendering needs to know about the scan as a whole."""

    def __init__(self, result: SkeletonAssessment, recorded: RecordsRead | None = None):
        self.result = result
        self.days = (result.window_end - result.window_start).days
        self.titles = result.pr_titles
        self.several = len(result.groups) > 1
        self.recorded = recorded
        self._teams = {team.team: team for team in recorded.teams} if recorded else {}

    def recorded_team(self, group: TeamGroup) -> RecordedTeam | None:
        """The team's conversation record, if one was read."""
        return self._teams.get(team_name(self.result, group))

    def recorded_text(self, group: TeamGroup, key: str) -> str:
        """What the team's conversation record says about one finding, or "" if nothing."""
        team = self.recorded_team(group)
        found = team.outcomes.get(key) if team else None
        return recorded_line(found) if found else ""

    def pr(self, number: int) -> str:
        title = display_title(self.titles.get(number, ""))
        return f"#{number} ({title})" if title else f"#{number}"

    def pr_list(self, numbers: tuple) -> str:
        listed = [self.pr(n) for n in numbers[:MAX_LISTED_PRS]]
        more = len(numbers) - MAX_LISTED_PRS
        return ", ".join(listed) + (f" and {with_commas(more)} more" if more > 0 else "")

    def exceptions(self, numbers: tuple) -> str:
        if not numbers:
            return ""
        if len(numbers) == 1:
            return f" The exception is {self.pr(numbers[0])}."
        return f" The exceptions are {self.pr_list(numbers)}."

    def team_name(self, group: TeamGroup) -> str:
        """A team's name in markdown: a roster's names are shown as typed."""
        return plain(team_name(self.result, group))


def team_name(result: SkeletonAssessment, group: TeamGroup) -> str:
    """A team's name as it was given, which is how conversation records are matched."""
    return group.name


# ---------------------------------------------------------------------------- signal findings


class _Block:
    """One signal's finding, in the report's parts, and what Where to start says of it."""

    def __init__(
        self,
        title: str,
        saw: str,
        texts: tuple,
        team: str,
        summary: str,
        label: str | None = None,
        extra: tuple = (),
    ) -> None:
        self.title = title
        self.extra = extra  # paragraphs shown after What we saw, such as lists of commits
        self.saw = saw
        self.hypothesis, self.would_prove_wrong, self.question = texts
        self.team = team
        self.summary = summary
        self.label = label or title

    def spotlight(self, reading: str, healthy: str) -> "_Block":
        """The same finding as good news: the Sharing reading, and the spotlight question."""
        self.hypothesis, self.would_prove_wrong, self.question = (
            reading,
            healthy,
            SPOTLIGHT_QUESTION,
        )
        return self

    def render(self, heading: str, recorded: str = "") -> list:
        """The finding's parts, ending with the question. recorded, what the conversation record
        says, follows the question.
        """
        return [
            f"{heading} {self.title}",
            "",
            f"**What we saw:** {self.saw}",
            "",
            *[line for paragraph in self.extra for line in (paragraph, "")],
            f"**This team:** {self.team}",
            "",
            f"**What it might mean:** {_lower_first(self.hypothesis)}",
            "",
            f"**What would prove it wrong:** {_lower_first(self.would_prove_wrong)}",
            "",
            f"💬 **Question:** {self.question}",
            "",
            *([recorded, ""] if recorded else []),
        ]


def _texts(threshold: Threshold | LevelThreshold) -> tuple:
    return threshold.hypothesis, threshold.would_prove_wrong, threshold.question


def _count_phrase(met: int, total: int, the: bool = True) -> str:
    if met == total:
        return f"all {with_commas(total)}"
    of = "of the" if the else "of"
    return f"{with_commas(met)} {of} {with_commas(total)}"


def _rate_team(signal: SignalResult, threshold: LevelThreshold) -> str:
    starting = (
        f"Practicing needs {_share(threshold.practicing)}, Sharing needs "
        f"{_share(threshold.sharing)}."
    )
    if signal.status is not SignalStatus.ASSESSED:
        return f"unknown, so it counts neither for nor against the team. {starting}"
    return f"{_count_phrase(signal.met, signal.total, the=False)}. {starting}"


def _signal_block(
    key: str, signal: SignalResult, report: _Report, group: TeamGroup | None = None
) -> _Block:
    title = f"{PLAIN_NAMES[key]} (signal {key})"
    threshold = _THRESHOLDS[key]
    if key == "4":
        return _config_block(signal, report, title)
    if key == "5b":
        return _checks_block(report, title)
    if key == "5c":
        return _changes_block(report, title)
    if key == "1":
        reading = group.agent_review if group is not None else None
        return _review_block(signal, report, title, reading or AgentReview())
    assessed = signal.status is SignalStatus.ASSESSED
    if key == "2":
        if assessed:
            count = _count_phrase(signal.met, signal.total)
            saw = (
                f"automated checks ran and passed before merging on {count} pull requests with "
                f"declared AI involvement." + report.exceptions(signal.without)
            )
            summary = (
                f"Automated checks ran and passed before merging on {count} changes agents "
                "helped write."
            )
        else:
            saw = (
                "whether automated checks passed before merging on changes agents helped write "
                f"is unknown, not low ({signal.reason})."
            )
            summary = "Whether automated checks passed on changes agents helped write is unknown."
    elif key == "5a":
        if assessed:
            count = _count_phrase(signal.met, signal.total, the=False)
            saw = (
                f"automated checks ran before merging on {count} merged pull requests."
                + report.exceptions(signal.without)
            )
            summary = f"Automated checks ran before merging on {count} merged pull requests."
        else:
            saw = (
                "whether automated checks ran before merging is unknown, not low "
                f"({signal.reason})."
            )
            summary = "Whether automated checks ran before merging is unknown."
    else:  # "6"
        if assessed:
            count = _count_phrase(signal.met, signal.total)
            saw = (
                f"{count} merged pull requests that changed code also added or changed tests."
                + report.exceptions(signal.without)
            )
            summary = _upper_first(saw.split(".")[0] + ".")
        else:
            saw = f"whether changes arrive with tests is unknown ({signal.reason})."
            summary = "Whether changes arrive with tests is unknown."
    block = _Block(title, saw, _texts(threshold), _rate_team(signal, threshold), summary)
    block.label = PLAIN_NAMES[key]
    return block


def _changed_after(reading: AgentReview) -> tuple:
    """(what follows the headline count in its sentence, the sentence after it) about approved PRs
    that changed after the last approval, or that Aints can't tell about. Empty when neither.
    """
    approved, changed, unknown = (
        len(reading.approved),
        len(reading.changed_after),
        len(reading.cant_tell),
    )
    if approved == 1:
        if changed:
            return "; it changed after the last approval", ""
        if unknown:
            return "", "Aints can't tell whether it changed after the last approval."
        return "", ""
    those = f"of those {with_commas(approved)}"
    clause = f"; {with_commas(changed)} {those} changed after the last approval" if changed else ""
    if not unknown:
        return clause, ""
    if changed:
        others = _plural(unknown, "other", "others")
        return clause, f"Aints can't tell whether {others} did."
    return "", (
        f"Aints can't tell whether {with_commas(unknown)} {those} changed after the last approval."
    )


def _second_person(reading: AgentReview) -> str:
    """Approvals by someone other than the author on agent work people opened. Never counted."""
    count = len(reading.person_prs)
    if not count:
        return ""
    one = count == 1
    opened = (
        "People also opened 1 pull request that declares an agent's help"
        if one
        else f"People also opened {with_commas(count)} pull requests that declare an agent's help"
    )
    if reading.person_unread:
        approvals = (
            "Its reviews couldn't be read, so whether someone other than the author approved it "
            "is unknown."
            if one
            else f"Reviews couldn't be read on {with_commas(reading.person_unread)} of them, so "
            "how many someone other than the author approved is unknown."
        )
    elif not reading.second_person:
        approvals = "No one other than the author approved " + (
            "it before it was merged." if one else "any of them before they were merged."
        )
    else:
        approvals = "Someone other than the author approved " + (
            "it before it was merged."
            if one
            else f"{with_commas(reading.second_person)} of them before they were merged."
        )
    counts = {1: "It doesn't count", 2: "Neither of the 2 counts"}.get(
        count, f"None of the {with_commas(count)} count"
    )
    return (
        f"{opened}, through a co-author credit or a tool name. {approvals} {counts} for or against "
        "the team here: the author may have checked the agent's work themselves, and GitHub "
        "can't show that."
    )


def _agent_kinds(reading: AgentReview, total: int) -> str:
    """Which kinds of agent PR signal 1 counted, once an agent app opened any (decision 43)."""
    apps = len(reading.app_prs)
    them = "it" if apps == 1 else "them"
    opened = f"{'was' if apps == 1 else 'were'} opened by an agent app for the person who asked for"
    after = f" the work, who can't approve {them}, so any approval came from someone else."
    if not reading.agent_prs:
        return f"All {with_commas(total)} {opened}{after}"
    return (
        f"Of the {with_commas(total)}, {_came(len(reading.agent_prs))} and {with_commas(apps)} "
        f"{opened}{after}"
    )


def _came(count: int) -> str:
    """ "1 came from an agent account", "4 came from agent accounts"."""
    accounts = "an agent account" if count == 1 else "agent accounts"
    return f"{with_commas(count)} came from {accounts}"


def _basis(reading: AgentReview, days: int) -> str:
    """Why someone else could approve the agent app's PRs that count (decision 43)."""
    them = "it" if len(reading.app_prs) == 1 else "them"
    if reading.basis == "roster":
        return f"Someone else could approve {them}: the roster lists others on this team."
    return (
        f"Someone else could approve {them}: a person other than their author, whom GitHub shows "
        f"as having access to the repository, approved a pull request here in the {days} days."
    )


def _alone(reading: AgentReview, days: int, also: bool) -> str:
    """The agent app's PRs that can't count, as no one else could approve them (decision 43)."""
    count = len(reading.alone_prs)
    one = count == 1
    prs = "1 pull request" if one else f"{with_commas(count)} pull requests"
    who = (
        "the roster lists no one else on this team who could."
        if reading.basis == "roster"
        else "no one else with access to the repository approved a pull request here in the "
        f"{days} days."
    )
    return (
        f"An agent app {'also ' if also else ''}opened {prs} for the person who asked for the "
        f"work, but {'it' if one else 'they'} can't count here: that person can't approve "
        f"{'it' if one else 'them'}, and {who}"
    )


# A person working alone with agents isn't marked down (decision 18).
SOLO_NOTE = (
    "Working alone with agents is a legitimate way to work, and this counts neither for nor "
    "against the team."
)


def _unchecked(reading: AgentReview) -> str:
    """How many PRs people authored couldn't be checked for an agent app (decision 43)."""
    if not reading.apps_unchecked:
        return ""
    one = reading.apps_unchecked == 1
    return (
        "Aints couldn't check whether an agent app opened "
        f"{unchecked_prs(reading.apps_unchecked, reading.person_authored)}, so "
        + ("if it did, it isn't counted here." if one else "any it did open aren't counted here.")
    )


def _review_block(
    signal: SignalResult, report: _Report, title: str, reading: AgentReview
) -> _Block:
    """Signal 1: PRs from agents that a person approved before the merge. Agents' PRs are those
    from agent accounts and those an agent app opened for a person, where someone else could
    approve them (decision 43).
    """
    texts = _texts(HUMAN_REVIEW)
    apps = bool(reading.app_prs)
    agents = "agents" if apps else "agent accounts"
    if signal.status is SignalStatus.ASSESSED:
        share = _count_phrase(signal.met, signal.total)
        if signal.met == 0:
            share = f"none of the {with_commas(signal.total)}"
        clause, after = _changed_after(reading)
        headline = (
            f"a person approved {share} pull requests from {agents} before they were "
            f"merged{clause}."
        )
        saw = headline + (f" {after}" if after else "")
        if reading.changed_after:
            still = "It still counts" if len(reading.changed_after) == 1 else "They still count"
            saw += (
                f" Changed after the last approval: {report.pr_list(reading.changed_after)}. "
                f"{still} as approved."
            )
            if signal.without:
                if len(signal.without) == 1:
                    saw += (
                        f" The exception, with no approval from a person, is "
                        f"{report.pr(signal.without[0])}."
                    )
                else:
                    saw += (
                        " The exceptions, with no approval from a person, are "
                        f"{report.pr_list(signal.without)}."
                    )
        elif signal.met == 0:
            # None was approved, so these aren't exceptions: they're all of them.
            saw += f" They are {report.pr_list(signal.without)}."
        else:
            saw += report.exceptions(signal.without)
        if apps:
            saw += f" {_agent_kinds(reading, signal.total)} {_basis(reading, report.days)}"
        if reading.alone_prs:
            saw += f" {_alone(reading, report.days, also=True)} {SOLO_NOTE}"
        summary = _upper_first(headline)
    else:
        texts = texts[:2] + (HUMAN_REVIEW_UNKNOWN_QUESTION,)
        unknown = "whether a person approves agent work before it's merged is unknown, not low"
        accounts = len(reading.agent_prs)
        count = accounts + len(reading.app_prs)
        if count < MIN_AGENT_ACCOUNT_PRS and reading.alone_prs and not apps:
            came = (
                "No pull requests came from agent accounts."
                if not accounts
                else f"{_plural(accounts, 'pull request', 'pull requests')} came from agent "
                f"accounts in the {report.days} days, fewer than the {MIN_AGENT_ACCOUNT_PRS} "
                "needed."
            )
            saw = f"{unknown}. {_alone(reading, report.days, also=False)} {came} {SOLO_NOTE}"
        else:
            if count < MIN_AGENT_ACCOUNT_PRS:
                if apps:
                    came = (
                        f"{_plural(count, 'pull request', 'pull requests')} came from agents "
                        f"in the {report.days} days, fewer than the {MIN_AGENT_ACCOUNT_PRS} "
                        f"needed ({from_agent_accounts(accounts)} and "
                        f"{with_commas(len(reading.app_prs))} opened by an agent app for a "
                        "person)."
                    )
                else:
                    came = (
                        "1 pull request came from an agent account"
                        if count == 1
                        else f"{with_commas(count)} pull requests came from agent accounts"
                    ) + (
                        f" in the {report.days} days, fewer than the "
                        f"{MIN_AGENT_ACCOUNT_PRS} needed."
                    )
                saw = f"{unknown}: {came}"
            else:
                saw = (
                    f"{unknown}: reviews couldn't be read on {with_commas(len(reading.unread))} "
                    f"of the {with_commas(count)} pull requests from {agents}. Reading them "
                    "needs permission to read pull requests."
                )
            if apps:
                saw += f" {_basis(reading, report.days)}"
            if reading.alone_prs:
                saw += f" {_alone(reading, report.days, also=True)} {SOLO_NOTE}"
        summary = "Whether a person approves agent work before it's merged is unknown."
    observation = _second_person(reading)
    if observation:
        saw += f" {observation}"
    unchecked = _unchecked(reading)
    if unchecked:
        saw += f" {unchecked}"
    return _Block(title, saw, texts, _rate_team(signal, HUMAN_REVIEW), summary, PLAIN_NAMES["1"])


def _config_block(signal: SignalResult, report: _Report, title: str) -> _Block:
    """Signal 4, the repository's reading, in each team's words."""
    reading = report.result.agent_config
    paths = reading.source.paths if reading else ()
    files = "the files the agents take their instructions and settings from"
    if paths:
        files += f" ({path_list(paths)})"
    starting = (
        f"Practicing needs a change in the {report.days} days. Sharing needs a change, with two or "
        "more people writing or approving it."
    )
    changes = len(reading.pr_numbers) if reading else 0
    people = len(reading.people) if reading else 0
    texts = _texts(AGENT_CONFIG_MAINTAINED)
    if reading is not None and signal.status is SignalStatus.ASSESSED and changes:
        only = reading.only_config
        if changes == 1:
            split = (
                "It changed only those files." if only else "It changed them alongside other work."
            )
        elif only == changes:
            split = f"All {with_commas(changes)} changed only those files."
        elif only == 0:
            split = (
                f"All {with_commas(changes)} changed them alongside other work, never on their "
                "own."
            )
        else:
            split = (
                f"{with_commas(only)} changed only those files; "
                f"{with_commas(changes - only)} changed them alongside other work."
            )
        who = {0: "No person wrote or approved them: only agents or bots did."}.get(
            people,
            (
                "One person wrote or approved all of them."
                if people == 1
                else f"{with_commas(people)} people wrote or approved them."
            ),
        )
        saw = (
            f"{files} changed in {_plural(changes, 'pull request', 'pull requests')}. {split} {who}"
        )
        by = {0: "no person", 1: "one person"}.get(people, f"{with_commas(people)} people")
        summary = (
            "The files the agents take their instructions from changed in "
            f"{_plural(changes, 'pull request', 'pull requests')}"
            + {
                0: ", none of them written or approved by a person.",
                1: ", always written or approved by the same person.",
            }.get(people, f", written or approved by {with_commas(people)} people.")
        )
        if people == 1:
            texts = _texts(AGENT_CONFIG_ONE_PERSON)
        return _Block(title, saw, texts, f"changed, by {by}. {starting}", summary, PLAIN_NAMES["4"])
    if signal.status is SignalStatus.ASSESSED:
        saw = (
            f"{files} are in the repository, but no pull request changed them in the "
            f"{report.days} days."
        )
        summary = (
            f"The files the agents take their instructions from didn't change in the "
            f"{report.days} days."
        )
        team = f"not changed in the {report.days} days. {starting}"
        return _Block(title, saw, texts, team, summary, PLAIN_NAMES["4"])
    if reading is not None and reading.source.status == "missing" and not changes:
        saw = (
            "none of the files this scan looks for is in the repository, and no pull request "
            "changed one. That's unknown, not Exploring: the agents may work from instructions "
            "kept outside the repository, or at a path this scan doesn't know."
        )
        texts = _texts(AGENT_CONFIG_OUTSIDE)
    else:
        saw = f"whether the agent instructions are kept up to date is unknown: {signal.reason}."
    team = f"unknown, so it counts neither for nor against the team. {starting}"
    summary = "Whether the agent instructions are kept up to date is unknown."
    return _Block(title, saw, texts, team, summary, PLAIN_NAMES["4"])


def _check_name(found: RequiredCheck) -> str:
    if not found.workflow:
        return f"`{found.name}`"
    where = " (kept in another repository)" if found.other_repository else ""
    return f"the workflow `{found.name}`{where}"


def _check_list(checks: tuple) -> str:
    names = [_check_name(found) for found in checks[:MAX_LISTED_CHECKS]]
    more = len(checks) - MAX_LISTED_CHECKS
    return ", ".join(names) + f" and {with_commas(more)} more" if more > 0 else _and(names)


def _who_requires(reading: RequiredChecksReading) -> str:
    """Which settings require the checks, and what can't be seen about merging without them. It
    never suggests anyone may skip a ruleset's checks, whoever's token ran the scan (decision 41).
    """
    it = "it" if len(reading.checks) == 1 else "them"
    rulesets = {0: "", 1: "a ruleset"}.get(reading.rulesets, f"{reading.rulesets} rulesets")
    by = _and([s for s in ("branch protection" * reading.by_protection, rulesets) if s])
    several = reading.rulesets > 1 or (reading.rulesets and reading.by_protection)
    out = f"{_upper_first(by)} {'require' if several else 'requires'} {it}."
    if reading.rulesets and reading.by_protection and reading.source.admins_exempt:
        theirs = "the ruleset's" if reading.rulesets == 1 else "the rulesets'"
        out += (
            " Branch protection exempts administrators. Aints can't see whether anyone is allowed "
            f"to merge without {theirs} checks."
        )
    elif reading.rulesets:
        out += f" Aints can't see whether anyone is allowed to merge without {it}."
    elif reading.source.admins_exempt:
        out += f" Branch protection lets administrators merge without {it}."
    return out


def _checks_unknown(reading: RequiredChecksReading, branch: str) -> str:
    """Why signal 5b is unknown, as What we saw says it."""
    source = reading.source
    if source.rules_status == source.protection_status == "not read":
        return (
            "the repository's settings weren't read, so whether a check has to pass before "
            "merging is unknown, not absent."
        )
    unread = [
        (what, f" ({error})" if error else "", error)
        for what, status, error in (
            ("its rulesets", source.rules_status, source.rules_error),
            ("its branch protection", source.protection_status, source.protection_error),
        )
        if status != "read"
    ]
    if len(unread) == 2:
        errors = "; ".join(error for _, _, error in unread if error)
        return (
            f"whether GitHub's settings require a check to pass before a change is merged into "
            f"{branch} is unknown, not absent: neither its rulesets nor its branch protection "
            f"could be read with this scan's access" + (f" ({errors})." if errors else ".")
        )
    if unread and source.rules_complete and not reading.uncounted:
        what, error, _ = unread[0]
        other = (
            "its branch protection requires" if what == "its rulesets" else "its rulesets require"
        )
        return (
            f"{other} no check, but {what} couldn't be read with this scan's access{error}, so a "
            "check may be required there. That's unknown, not absent."
        )
    causes = [
        f"{what} couldn't be read with this scan's access{error}" for what, error, _ in unread
    ]
    if not source.rules_complete:
        causes.append(f"GitHub listed more ruleset rules on {branch} than this scan reads at once")
    if reading.uncounted:
        causes.append(
            f"a ruleset on {branch} has a rule this version can't yet read as a required check "
            f"({_and_names(reading.uncounted)})"
        )
    return (
        ", and ".join(causes)
        + ", so whether a check has to pass before merging is unknown, not absent."
    )


def _checks_block(report: _Report, title: str) -> _Block:
    """Signal 5b, the repository's setting on the day of the scan, in each team's words."""
    reading = report.result.required_checks or RequiredChecksReading(
        RequiredChecksSource(), "unknown"
    )
    name = reading.source.branch
    branch = f"`{name}`" if name else "the default branch"
    shared = SHARED_SETTING.format(days=report.days)
    texts = _texts(CHECKS_REQUIRED)
    if reading.status == "required":
        one = len(reading.checks) == 1
        count = (
            "one automated check" if one else f"{with_commas(len(reading.checks))} automated checks"
        )
        names = (
            "Aints shows the check's name but can't tell what it tests."
            if one
            else "Aints shows the checks' names but can't tell what each one tests."
        )
        saw = (
            f"before a change can be merged into the main line of code ({branch}), {count} must "
            f"pass: {_check_list(reading.checks)}. {_who_requires(reading)} {names} {shared}"
        )
        summary = f"{_upper_first(count)} must pass before any change is merged into {branch}."
        team = "required"
    elif reading.status == "not required":
        if reading.source.protected:
            lead = (
                f"{branch} has protection rules in GitHub's settings, but nothing in them requires "
                "an automated check to pass before merging."
            )
        else:
            lead = (
                "nothing in GitHub's settings requires an automated check to pass before a change "
                f"is merged into the main line of code ({branch}): neither a ruleset nor branch "
                "protection does."
            )
        saw = (
            f"{lead} A check enforced by another tool, such as a separate merge bot, wouldn't "
            "show here. Checks may still run on each change (signal 5a), but GitHub would let a "
            f"change be merged when they fail or haven't finished. {shared}"
        )
        summary = (
            "Nothing in GitHub's settings requires an automated check to pass before a change is "
            f"merged into {branch}."
        )
        team = "not required"
    else:
        saw = f"{_checks_unknown(reading, branch)} {shared}"
        summary = (
            f"Whether GitHub's settings require checks to pass before merging into {branch} is "
            "unknown."
        )
        team = "unknown, so it counts neither for nor against the team"
        texts = texts[:2] + (CHECKS_REQUIRED_UNKNOWN_QUESTION.format(branch=branch),)
    return _Block(title, saw, texts, f"{team}. {CHECKS_TEAM}", summary, PLAIN_NAMES["5b"])


def _commit_lines(updates: tuple, subjects: dict) -> list:
    """Each push as a list item: its last commit's short id, the first line of its message as
    plain text, and the day the branch changed.
    """
    lines = []
    for found in updates[:MAX_LISTED_PUSHES]:
        message = plain(subjects.get(found.after, "")) or "(its message couldn't be read)"
        lines.append(f"- `{found.after[:7]}` {message} ({_day(found.at.date())})")
    more = len(updates) - MAX_LISTED_PUSHES
    return lines + ([f"And {with_commas(more)} more."] if more > 0 else [])


def _commit_list(heading: str, updates: tuple, subjects: dict) -> str:
    """A heading over a list of pushes by commit, as one paragraph."""
    most = f" (the {MAX_LISTED_PUSHES} most recent)" if len(updates) > MAX_LISTED_PUSHES else ""
    return "\n".join([heading.format(most=most), *_commit_lines(updates, subjects)])


def _changes_counted(reading: BranchActivityReading, branch: str, days: int) -> tuple:
    """(What we saw's opening, Where to start's summary) for a reading with changes to count."""
    met, pushed = len(reading.through), len(reading.pushed)
    total = met + pushed
    where = f"to the main line of code ({branch}) in the {days} days"
    short = f"to {branch} in the {days} days"
    if total == 1:
        how = (
            "arrived through a merged pull request"
            if met
            else ("was pushed directly, without a pull request")
        )
        return f"the one change {where} {how}.", f"The one change {short} {how}."
    if not pushed:
        return (
            f"all {with_commas(total)} changes {where} arrived through merged pull requests; none "
            "was pushed directly.",
            f"All {with_commas(total)} changes {short} arrived through merged pull requests.",
        )
    if not met:
        tail = "arrived through merged pull requests; all were pushed directly."
        return (
            f"none of the {with_commas(total)} changes {where} {tail}",
            f"None of the {with_commas(total)} changes {short} {tail}",
        )
    were = "was" if pushed == 1 else "were"
    count = "One" if pushed == 1 else with_commas(pushed)
    return (
        f"{with_commas(met)} of the {with_commas(total)} changes {where} arrived through merged "
        f"pull requests. {count} {were} pushed directly, without a pull request.",
        f"{with_commas(met)} of the {with_commas(total)} changes {short} arrived through merged "
        f"pull requests; {count.lower()} {were} pushed directly.",
    )


def _rewrites(reading: BranchActivityReading, branch: str, days: int) -> tuple:
    """(What we saw's sentences about rewrites of the branch's history, the neutral question
    about them); both empty when there were none. Oldest first.
    """
    found = sorted(reading.rewrites, key=lambda update: update.at)
    if not found:
        return "", ""
    days_with_year = _and([_day(u.at.date()) for u in found])
    plain_days = _and([f"{u.at:%B} {u.at.day}" for u in found])
    if len(found) == 1:
        said = (
            f"The main line's history was rewritten once in the {days} days, on {days_with_year}: "
            f"a force push replaced commits already on {branch}."
        )
        question = REWRITE_QUESTION.format(dates=plain_days)
    else:
        said = (
            f"The main line's history was rewritten {with_commas(len(found))} times in the {days} "
            f"days, on {days_with_year}: force pushes replaced commits already on {branch}."
        )
        question = REWRITES_QUESTION.format(dates=plain_days)
    said += (
        " Rewrites count neither way, and changes that arrived before one still count as they "
        "arrived."
    )
    return said, f"💬 {question}"


def _changes_unknown(reading: BranchActivityReading, branch: str, report: _Report) -> str:
    """Why signal 5c is unknown, as What we saw says it. No figures: a record shorter than the
    window can't be taken for the whole window.
    """
    source, days = reading.source, report.days
    tail = "so whether changes arrive through pull requests is unknown, not low."
    if reading.cause == "unreadable":
        error = f" ({source.error})" if source.error else ""
        return (
            f"GitHub's record of changes to the main line of code ({branch}) couldn't be read "
            f"with this scan's access{error}, {tail}"
        )
    if reading.cause == "starts late" and source.starts_at is not None:
        return (
            f"GitHub's record of changes to {branch} starts on {_day(source.starts_at.date())}, "
            f"after the {days} days began on {_day(report.result.window_start.date())}, and it "
            "doesn't show the branch being created then, so it doesn't cover the whole window. "
            "Whether changes arrive through pull requests is unknown, not low."
        )
    if reading.cause == "empty":
        merged = _plural(reading.merged_into_branch, "pull request", "pull requests")
        were = "was" if reading.merged_into_branch == 1 else "were"
        return (
            f"GitHub's record of changes to {branch} shows none in the {days} days, though "
            f"{merged} {were} merged into it, {tail}"
        )
    if reading.cause == "nothing to count":
        return (
            f"no changes that Aints counts reached the main line of code ({branch}) in the {days} "
            "days, so there's nothing to read this from: unknown, not low."
        )
    return (
        "whether changes reach the main line of code through pull requests is unknown, not low: "
        "GitHub's record of changes to the branch wasn't read."
    )


def _changes_block(report: _Report, title: str) -> _Block:
    """Signal 5c, the repository's reading over the window (decision 42), in each team's words.
    Pushes are listed by commit, never by who pushed.
    """
    reading = report.result.branch_activity or BranchActivityReading(
        BranchActivitySource(), "unknown", cause="not read"
    )
    name = reading.source.branch
    branch = f"`{name}`" if name else "the default branch"
    subjects = dict(reading.source.subjects)
    texts = _texts(CHANGES_THROUGH_PRS)
    extra: list = []
    listed = reading.status == "read" or reading.cause == "nothing to count"
    if reading.status == "read":
        opening, summary = _changes_counted(reading, branch, report.days)
        parts = [opening]
        if reading.pushed:
            parts.append(
                "It's shown by its last commit."
                if len(reading.pushed) == 1
                else "Each is shown by its last commit."
            )
            parts.append(PUSHED_REVIEW_NOTE)
        parts.append(
            f"Aints counts each update to {branch} once, a merged pull request or a push, however "
            "many commits it holds."
        )
        met, total = len(reading.through), len(reading.through) + len(reading.pushed)
        count = f"none of {with_commas(total)}" if not met else _count_phrase(met, total, the=False)
        team = f"{count}. {CHANGES_TEAM}"
        if reading.pushed:
            heading = "**Pushed directly, without a pull request{most}:**"
            extra += [_commit_list(heading, reading.pushed, subjects), MACHINE_ACCOUNT_HINT]
    else:
        parts = [_changes_unknown(reading, branch, report)]
        summary = f"Whether changes reach {branch} through pull requests is unknown."
        team = f"unknown, so it counts neither for nor against the team. {CHANGES_TEAM}"
        texts = texts[:2] + (CHANGES_THROUGH_PRS_UNKNOWN_QUESTION.format(branch=branch),)
    if listed:
        said, question = _rewrites(reading, branch, report.days)
        if said:
            parts.append(said)
            extra.append(question)
        if reading.automation:
            extra.insert(
                len(extra) - (1 if said else 0),
                _commit_list(AUTOMATION_HEADING, reading.automation, subjects),
            )
    saw = " ".join(parts + [CHANGES_SHARED])
    return _Block(title, saw, texts, team, summary, PLAIN_NAMES["5c"], tuple(extra))


def _delegation_block(group: TeamGroup, report: _Report) -> _Block:
    involved = group.agent_involved_count
    saw = (
        f"{with_commas(involved)} of the {with_commas(group.pr_count)} merged pull requests "
        "show declared AI involvement, "
        f"fewer than the {MIN_AGENT_INVOLVED_PRS.value} needed to look at how agent work is "
        "governed. That's unknown, not low: agent work done under a person's own account often "
        "leaves no trace."
    )
    summary = (
        f"{_plural(involved, 'merged pull request shows', 'merged pull requests show')} declared "
        "AI involvement, too few to see how agent work is governed."
    )
    team = "unknown, not low, so it counts neither for nor against the team."
    return _Block(
        "AI Delegation & Governance",
        saw,
        _texts(MIN_AGENT_INVOLVED_PRS),
        team,
        summary,
    )


def _enough_data_block(group: TeamGroup, report: _Report) -> _Block:
    count = _plural(group.pr_count, "merged pull request", "merged pull requests")
    saw = (
        f"{count} in the {report.days} days, fewer than the {MIN_MERGED_PRS.value} needed to "
        "read a pattern."
    )
    summary = f"{count} in the {report.days} days, too few to read a pattern."
    return _Block("Not enough data", saw, _texts(MIN_MERGED_PRS), "no level.", summary)


def _blocks(group: TeamGroup, report: _Report) -> tuple:
    """(to explore, working), each a dict of key to _Block, in the order they're shown."""
    if not group.enough_data:
        return {"enough-data": _enough_data_block(group, report)}, {}
    explore_signals, working_signals = sort_signals(group)
    explore = {}
    if delegation_unknown(group):
        explore["delegation"] = _delegation_block(group, report)
    for signal in explore_signals:
        explore[signal.key] = _signal_block(signal.key, signal, report, group)
    working = {}
    for signal in working_signals:
        threshold = _THRESHOLDS[signal.key]
        working[signal.key] = _signal_block(signal.key, signal, report, group).spotlight(
            threshold.sharing_reading, threshold.healthy_would_prove_wrong
        )
    return explore, working


def team_findings(result: SkeletonAssessment, group: TeamGroup) -> list:
    """A team's findings as the report words them, in the report's order: to explore, then
    what's working. Only the wording, never what was observed, which can name people.
    """
    explore, working = _blocks(group, _Report(result))
    return [
        TeamFinding(
            key, section, block.title, block.hypothesis, block.would_prove_wrong, block.question
        )
        for section, blocks in (("explore", explore), ("working", working))
        for key, block in blocks.items()
    ]


# ---------------------------------------------------------------------------- team sections


def _anchor(group: TeamGroup, report: _Report) -> tuple:
    """(Where to start's sentence, What we saw's sentence) about the Comprehension anchor."""
    anchor = group.anchor
    if anchor is None:
        none = f"no merged pull request in the {report.days} days to anchor the conversation."
        return _upper_first(none), none
    named = report.pr(anchor.number)
    if group.anchor_agent:
        return (
            f"Take a recent change an agent helped write: pull request {named}.",
            f"the most recent change an agent helped write is {named}.",
        )
    return (
        f"No change in the {report.days} days shows declared AI involvement, so take the most "
        f"recent one: pull request {named}.",
        f"no change in the {report.days} days shows declared AI involvement, so the most recent "
        f"change anchors the conversation: {named}.",
    )


def _start_summary(block: _Block, key: str, report: _Report) -> str:
    """A starting point's summary. Signal 5b's says it's the repository's setting, and 5c's that
    it's the repository's reading, when the report has several teams (decisions 41 and 42).
    """
    if key == "5b" and report.several:
        return f"{block.summary} {SHARED_SETTING_START}"
    if key == "5c" and report.several:
        return f"{block.summary} {SHARED_READING_START}"
    return block.summary


def _where_to_start(
    group: TeamGroup, explore: dict, working: dict, report: _Report, h: str
) -> list:
    out = [f"{h} 💬 Where to start the conversation", ""]
    for number, point in enumerate(where_to_start(group), start=1):
        if point.kind == "comprehension":
            out.append(
                f"{number}. **Comprehension.** {_anchor(group, report)[0]} 💬 "
                f"{COMPREHENSION_OPENING}"
            )
        elif point.kind == "working":
            block = working[point.key]
            summary = _start_summary(block, point.key, report)
            out.append(f"{number}. ✨ **What's working.** {summary} 💬 {block.question}")
        else:
            block = explore[point.key if point.kind != "enough-data" else "enough-data"]
            summary = _start_summary(block, point.key, report)
            out.append(f"{number}. **{block.label}.** {summary} 💬 {block.question}")
    out += [
        "",
        "Chosen by a fixed rule: Comprehension always comes first, then the weakest area, then "
        "the strongest practice.",
        "",
    ]
    return out


def _spread(group: TeamGroup, report: _Report) -> str:
    """Signal 8's reading, as part of what Comprehension saw."""
    signal = next((s for s in group.signals if s.key == "8"), None)
    if signal is None or not group.areas:
        return ""
    days = report.days
    if signal.status is not SignalStatus.ASSESSED:
        return f" How many people worked on each area of the code is unknown ({signal.reason})."
    met, total = signal.met, signal.total
    if total == 1:
        who = "two or more people" if met else "fewer than two people"
        return f" The one area of the code changed in the {days} days had {who} working on it."
    if met == 0 and all(len(a.people) == 1 for a in group.areas):
        return (
            f" Every area of the code changed in the {days} days had one person working on it: "
            f"none of the {with_commas(total)} areas had two or more."
        )
    if met == 0:
        return (
            f" None of the {with_commas(total)} areas of the code changed in the {days} days had "
            "two or more people working on it."
        )
    count = _upper_first(_count_phrase(met, total))
    return (
        f" {count} areas of the code changed in the {days} days had two or more people working "
        "on them."
    )


# A quick approval, as the report defines it after "quick approvals:" (signal 10).
QUICK_APPROVAL = (
    f"{QUICK_APPROVAL_MIN_LINES} lines or more, approved within {QUICK_APPROVAL_MINUTES} minutes "
    "of the last change, with no comments from people"
)


def _depth(group: TeamGroup, report: _Report) -> str:
    """Signal 10's reading, as part of what Comprehension saw."""
    signal = next((s for s in group.signals if s.key == "10"), None)
    if signal is None or not group.pr_count:
        return ""
    if signal.status is not SignalStatus.ASSESSED:
        if signal.reason in (NO_APPROVAL, NO_APPROVAL_AFTER):
            after = " after its last change" if signal.reason == NO_APPROVAL_AFTER else ""
            return (
                f" No pull request in the {report.days} days was approved by a person{after}, so "
                "how closely large changes were read can't be seen."
            )
        return (
            " Whether large changes were approved without comment is unknown " f"({signal.reason})."
        )
    met, total = signal.met, signal.total
    if total == 1:
        was = "was a quick approval" if met else "wasn't a quick approval"
        return f" The one pull request a person approved {was}: {QUICK_APPROVAL}."
    if met == 0:
        return (
            f" None of the {with_commas(total)} pull requests a person approved was a quick "
            f"approval: {QUICK_APPROVAL}."
        )
    if met == total:
        return (
            f" All {with_commas(total)} pull requests a person approved were quick approvals: "
            f"{QUICK_APPROVAL}."
        )
    were = "1 was a quick approval" if met == 1 else f"{with_commas(met)} were quick approvals"
    return (
        f" Of the {with_commas(total)} pull requests a person approved, {were}: {QUICK_APPROVAL}."
    )


def _comprehension(group: TeamGroup, report: _Report, h: str) -> list:
    anchor = group.anchor
    wrong = COMPREHENSION.would_prove_wrong
    questions = "💬 **Questions:**"
    if anchor is not None:
        named = report.pr(anchor.number)
        wrong = wrong.replace("approved the change", f"approved {named}")
        questions = f"💬 **Questions, using {named}:**"
    out = [
        f"{h} 🧠 Comprehension",
        "",
        f"{TO_BE_CONFIRMED}. The scan never sets it, and until then it counts neither for nor "
        "against the team.",
        "",
        f"**What we saw:** {_anchor(group, report)[1]}",
        "",
        *_signal_paragraph(SPREAD_LEAD, _spread(group, report), report.recorded_text(group, "8")),
        *_signal_paragraph(DEPTH_LEAD, _depth(group, report), report.recorded_text(group, "10")),
        f"**What it might mean:** {_lower_first(COMPREHENSION.hypothesis)}",
        "",
        f"**What would prove it wrong:** {_lower_first(wrong)}",
        "",
        questions,
        "",
        f"| Layer | Ask | {COMPREHENSION_ANSWER_COLUMN} |",
        "|---|---|---|",
    ]
    out += [f"| {layer} | {ask} | |" for layer, ask in COMPREHENSION_LAYERS]
    out += ["", "**What each level needs:**"]
    out += [f"- {level}: {_lower_first(text)}." for level, text in COMPREHENSION_LEVELS.items()]
    out.append("")
    return out + _recorded_comprehension(report.recorded_team(group))


# The lead-ins of signals 8 and 10's paragraphs in What we saw, so a reader can tell them apart.
SPREAD_LEAD = "**People per area:**"
DEPTH_LEAD = "**Quick approvals:**"


def _signal_paragraph(lead: str, reading: str, recorded: str) -> list:
    """Signal 8 or 10's reading as its own paragraph, and what the conversation record says about
    it on its own line, or nothing when the signal has no reading.
    """
    if not reading:
        return []
    return [f"{lead} {reading.strip()}", "", *([recorded, ""] if recorded else [])]


def _explore(group: TeamGroup, explore: dict, h: str, report: _Report) -> list:
    out = [f"{h} 🔍 Questions to explore", ""]
    if not group.enough_data:
        out += [
            "Too few merged pull requests to read a pattern, so no signal is read for this "
            "team.",
            "",
        ]
    elif not explore:
        out += ["Nothing here: every signal this version checks meets the bar for Sharing.", ""]
    else:
        intro = "Where the bar for Sharing isn't met yet."
        if any("unknown" in block.team for block in explore.values()):
            intro += " Unknowns are here too: they count neither for nor against the team."
        out += [intro, ""]
    for key, block in explore.items():
        out += block.render(h + "#", report.recorded_text(group, key))
    return out


def _working(group: TeamGroup, working: dict, h: str, report: _Report) -> list:
    out = [
        f"{h} {SPOTLIGHT_HEADING}",
        "",
        "Where the bar for Sharing is met. Worth asking how each practice works. A practice is "
        "put forward for other teams to learn from only once Comprehension has been set in "
        "conversation and isn't Exploring.",
        "",
    ]
    if not working:
        out += ["Nothing yet: no signal this version checks meets the bar for Sharing.", ""]
    for key, block in working.items():
        out += block.render(h + "#", report.recorded_text(group, key))
    return out


def _team_sections(group: TeamGroup, report: _Report) -> list:
    h = "###" if report.several else "##"
    out = [f"## {report.team_name(group)}", ""] if report.several else []
    explore, working = _blocks(group, report)
    out += _where_to_start(group, explore, working, report, h)
    out += _comprehension(group, report, h)
    out += _recorded_levels(report.recorded_team(group))
    out += _explore(group, explore, h, report)
    if group.enough_data:
        out += _working(group, working, h, report)
    return out


# ---------------------------------------------------------------------------- whole report


def _window(report: _Report) -> str:
    start, end = report.result.window_start, report.result.window_end
    first = f"{start:%B} {start.day}"
    if start.year != end.year:
        first += f", {start.year}"
    return f"{first} to {end:%B} {end.day}, {end.year}"


# Marks a dimension held at Practicing only because some of its counting signals aren't built
# yet.
HELD_BACK = "🚧"
HELD_BACK_NOTE = (
    f"{HELD_BACK} Every signal checked on this dimension meets Sharing. Shown as Practicing only "
    "because some of its signals aren't checked yet (see *Not yet checked*)."
)

# Each dimension's name with its possessive, as "Before ...'s Sharing can be confirmed" reads.
_DIMENSION_POSSESSIVES = {
    DELEGATION: "AI Delegation & Governance's",
    ENGINEERING: "Engineering Practices'",
}
_DIMENSION_OF = {key: dimension for key, _, dimension in COUNTING_SIGNALS}


def _level_cell(level: Level | None, held_back: bool) -> str:
    """One dimension's cell: its provisional level, or "No level" when none of its signals could
    be read.
    """
    if level is None:
        return "No level"
    mark = f" {HELD_BACK}" if held_back else ""
    return f"{_level_name(level)}{mark} (provisional)"


def _dimensions(group: TeamGroup) -> tuple:
    """The Delegation and Engineering cells. There's no overall level (decision 36)."""
    team = group.level
    if not group.enough_data:
        return "Not enough data", "Not enough data"
    if team is None:
        return "No level", "No level"
    delegation = (
        "Unknown, not low"
        if team.delegation_unknown_reason
        else _level_cell(team.delegation, team.delegation_held_back)
    )
    return delegation, _level_cell(team.engineering, team.engineering_held_back)


def _before_sharing(team: TeamLevel, who: str) -> list:
    """For each dimension at Sharing, what's still unknown on that dimension. Comprehension
    doesn't gate it (decision 37; METHODOLOGY.md, Unknowns and Sharing).
    """
    lines = []
    for dimension, level in ((DELEGATION, team.delegation), (ENGINEERING, team.engineering)):
        unknown_dimension = dimension == DELEGATION and bool(team.delegation_unknown_reason)
        if level is not Level.SHARING or unknown_dimension:
            continue
        keys = [k for k in team.unknown if _DIMENSION_OF.get(k) == dimension]
        if keys:
            unknown = "; ".join(f"{PLAIN_NAMES[k]} (signal {k})" for k in keys)
            name = _DIMENSION_POSSESSIVES[dimension]
            lines += [f"- **Before {name} Sharing can be confirmed{who}:** {unknown}.", ""]
    return lines


def _counts(report: _Report) -> str:
    result = report.result
    merged = result.merged_pr_count
    if not merged:
        return f"No merged pull requests in the {report.days} days."
    text = (
        f"{_plural(merged, 'merged pull request', 'merged pull requests')}, "
        f"{with_commas(result.agent_involved_pr_count)} of them with declared AI involvement."
    )
    people = result.people
    if not people:
        text += " No person wrote or reviewed them"
    elif len(people) == 1:
        text += f" One person ({_names(people)}) wrote or reviewed all of them"
    else:
        text += f" {with_commas(len(people))} people ({_names(people)}) wrote or reviewed them"
    agents = result.agents
    if len(agents) == 1:
        text += f", working with one agent account ({_names(agents)})"
    elif agents:
        text += f", working with {with_commas(len(agents))} agent accounts ({_names(agents)})"
    return text + "."


def _covers_whole_repository(result: SkeletonAssessment) -> bool:
    """Whether the scan fell back to reporting the repository as one team (decision 38)."""
    return result.team_source is TeamSource.WHOLE_REPOSITORY


def _outside_teams(report: _Report) -> list:
    """The lines under the table about what isn't in it: pull requests in no team, then teams with
    no pull requests.
    """
    outside, out = report.result.not_on_roster, []
    if outside is not None and (outside.pr_numbers or outside.no_person):
        people = _plural(len(outside.pr_numbers), "merged pull request", "merged pull requests")
        agents = _plural(len(outside.no_person), "agent pull request", "agent pull requests")
        out += [
            "",
            f"**{NOT_ON_ROSTER}:** {people} whose person isn't on the roster, and {agents} where "
            "no person could be found.",
        ]
    if report.result.quiet_teams:
        names = _and([plain(name) for name in report.result.quiet_teams])
        out += ["", f"On the roster, with no merged pull requests here: {names}."]
    return out


def _not_on_roster(report: _Report) -> list:
    """The pull requests in no team, in two kinds: whose person isn't on the roster, with who to
    add, and agents' with no person found. Only totals: never a count for one person.
    """
    outside = report.result.not_on_roster
    if outside is None or not (outside.pr_numbers or outside.no_person):
        return []
    out = [
        f"## {NOT_ON_ROSTER}",
        "",
        "These merged pull requests aren't part of any team in this report, so they have no levels "
        "or findings.",
        "",
    ]
    if outside.pr_numbers:
        count = _plural(len(outside.pr_numbers), "merged pull request", "merged pull requests")
        text = f"**People who aren't on the roster.** {count} came through people not on it."
        if outside.logins:
            text += (
                " To count this work toward a team, add these logins to the roster: "
                f"{', '.join(f'`{login}`' for login in outside.logins)}."
            )
        if outside.deleted:
            text += " Some came through a deleted account, which can't be added."
        out += [text, ""]
    if outside.no_person:
        numbers = tuple(outside.no_person)
        count = _plural(len(numbers), "agent pull request", "agent pull requests")
        text = (
            f"**Agent pull requests where no person could be found.** {count}: "
            f"{report.pr_list(numbers)}. No co-author, assignee or approval pointed to one team."
        )
        if outside.reviews_unread:
            text += (
                f" Reviews couldn't be read on {with_commas(outside.reviews_unread)} of them, so "
                "who approved those is unknown."
            )
        out += [f"{text} 💬 {NO_PERSON_QUESTION}", ""]
    return out


def _at_a_glance(report: _Report) -> list:
    out = ["## At a glance", ""]
    if report.result.groups:
        out += ["| Team | Delegation | Engineering | Comprehension |", "|---|---|---|---|"]
    else:
        out.append(f"{NO_TEAM_HAS_PRS}, so there are no levels to show.")
    marked = False
    for group in report.result.groups:
        levels = _dimensions(group)
        marked = marked or any(HELD_BACK in cell for cell in levels)
        out.append(f"| {report.team_name(group)} | {' | '.join(levels)} | {TO_BE_CONFIRMED} |")
    if marked:
        out += ["", HELD_BACK_NOTE]
    if _covers_whole_repository(report.result):
        out += ["", WHOLE_REPOSITORY_NOTE]
    out += _outside_teams(report)
    out += [
        "",
        "Delegation is AI Delegation & Governance, and Engineering is Engineering Practices. "
        "Each team gets a level on each dimension; there's no overall level.",
        "",
        _counts(report),
        "",
    ]
    for group in report.result.groups:
        team = group.level
        if team is None or not group.enough_data:
            continue
        prefix = f"{report.team_name(group)}: " if report.several else ""
        if team.delegation_unknown_reason:
            stands = (
                " Engineering Practices' level stands on its own."
                if team.engineering is not None
                else ""
            )
            out += [
                f"{prefix}AI Delegation & Governance is unknown, not low "
                f"({team.delegation_unknown_reason}).{stands}",
                "",
            ]
        if team.engineering is None:
            out += [
                f"{prefix}No level on Engineering Practices: none of its signals could be read.",
                "",
            ]
        who = f" ({report.team_name(group)})" if report.several else ""
        out += _before_sharing(team, who)
    return out


def _details(summary: str, body: list) -> list:
    return ["<details>", f"<summary>{summary}</summary>", ""] + body + ["", "</details>", ""]


def _findings(result: SkeletonAssessment, key: str) -> list:
    return [f for f in result.findings if f.key == key]


def _who_was_counted(report: _Report) -> list:
    result = report.result
    lists = result.account_lists
    agents = []
    if lists.configured_agent_accounts:
        agents.append(f"{_and_names(lists.configured_agent_accounts)} (from the configuration)")
    built_in = lists.agent_accounts - lists.configured_agent_accounts
    if built_in:
        agents.append(f"{_and_names(built_in)} (built in)")
    apps = []
    if lists.configured_agent_apps:
        apps.append(f"{_and_names(lists.configured_agent_apps)} (from the configuration)")
    built_in_apps = lists.agent_apps - lists.configured_agent_apps
    if built_in_apps:
        apps.append(f"{_and_names(built_in_apps)} (built in)")
    apps_line = f"- Agent apps: {'; '.join(apps) or 'none'}"
    if result.apps_unchecked:
        single = result.apps_unchecked == 1
        apps_line += (
            ". Aints couldn't check whether an agent app opened "
            f"{unchecked_prs(result.apps_unchecked, result.person_pr_count)}, so "
            + (
                "if it did, it isn't counted here."
                if single
                else "any it did open aren't counted here."
            )
        )
    body = [
        f"- People: {_names(result.people)} (authors and reviewers of merged pull requests)",
        f"- Agent accounts: {'; '.join(agents) or 'none'}",
        apps_line,
        f"- Other bots: {_names(result.bots)}",
        f"- Other machine accounts from the configuration: {_names(lists.machine_accounts)}",
    ]
    if result.deleted_accounts:
        body.append("- Deleted accounts, not counted as people: a deleted account")
    body.append("")
    for finding in _findings(result, "bots"):
        body += [f"{finding.observation} 💬 {finding.question}", ""]
    for group in result.groups:
        if not group.involvement_counts:
            continue
        parts = []
        for key, count in sorted(group.involvement_counts.items()):
            one, many = _REASONS[key]
            parts.append(_plural(count, one, many))
        where = f" ({report.team_name(group)})" if report.several else ""
        listed = _and(parts) if len(parts) < 3 else f"{', '.join(parts[:-1])}, and {parts[-1]}"
        body += [
            f"How AI involvement was declared{where}: {listed} (a pull request can count more "
            "than once).",
            "",
        ]
    people = _findings(result, "people")
    question = people[0].question if people else ""
    body.append(f"💬 {question} If so, add them to the configuration.")
    return _details("Who was counted", body)


def _teams_found(report: _Report) -> list:
    result = report.result
    source = result.codeowners
    body = [
        "Aints takes teams from a roster the organization provides, then from GitHub team "
        "membership, and otherwise reads the whole repository as one team."
    ]
    if result.team_source is TeamSource.ROSTER:
        body[0] += (
            " Each merged pull request counts toward the team of the person who wrote it. One from "
            "an agent account counts toward the team of the first person found: a co-author "
            "credited in its commits, then whoever is assigned to it, then the last person who "
            "approved it before the merge."
        )
    owners = "CODEOWNERS shows who looks after which code, not who is on a team."
    findings = _findings(result, "ownership")
    if source.status == "missing":
        owners += " This repository has no CODEOWNERS file, so no owners are named."
        body += ["", owners, "", *[f"💬 {f.question}" for f in findings]]
    elif source.status == "unreadable":
        owners += f" It couldn't be read ({source.error}), so who owns which code is unknown."
        body += ["", owners]
    else:
        body += ["", f"{owners} This repository's is `{source.path}`."]
        for finding in findings:
            body += ["", f"**{finding.title}.** {finding.observation} 💬 {finding.question}"]
    return _details("How teams were found", body)


def _areas_by_owner(group: TeamGroup) -> list:
    """A team's areas under who looks after them, those with no named owner last. With no owner
    named anywhere, just the areas.
    """
    if not any(area.owners for area in group.areas):
        return _area_lines(group.areas) + [""]
    lines = []
    for owners in sorted({a.owners for a in group.areas}, key=lambda o: (not o, o)):
        # In the order CODEOWNERS gives them.
        named = ", ".join(f"`{owner}`" for owner in owners)
        lines += [f"Looked after by {named}:" if owners else "No named owner:", ""]
        lines += _area_lines([a for a in group.areas if a.owners == owners]) + [""]
    return lines


def _area_lines(areas: list) -> list:
    """Areas that share the same people share a line; the root area comes last."""
    areas = sorted(areas, key=lambda a: (a.area == ROOT_AREA, a.area))
    by_people: dict = {}
    for area in areas:
        by_people.setdefault(area_people(area), []).append(area)
    lines = []
    for people, shared in by_people.items():
        labels = [area_label(a) for a in shared]
        labels = [labels[0]] + [
            label[0].lower() + label[1:] if label == ROOT_AREA else label for label in labels[1:]
        ]
        if len(shared) == 1:
            lines.append(f"- {labels[0]}: {people}")
        else:
            lines.append(f"- {_and(labels)}: {people} in each")
    return lines


def _nothing(report: _Report, what: str) -> str:
    """Why a part that lists something for each team is empty."""
    if not report.result.groups:
        return f"{NO_TEAM_HAS_PRS}."
    return f"{what} in the {report.days} days."


def _people_per_area(report: _Report) -> list:
    body = [
        "An area is a path named in CODEOWNERS, or a top-level folder where no CODEOWNERS rule "
        "names an owner; files at the root form one area. People are the authors of merged PRs "
        "that changed files there, and everyone who submitted a review on them. Agents, bots and "
        "deleted accounts never count. If an agent or other automation appears here, add it to "
        "the configuration.",
        "",
    ]
    groups = [g for g in report.result.groups if g.areas]
    if not groups:
        body.append(_nothing(report, "No areas changed"))
    for group in groups:
        if report.several:
            body += [f"**{report.team_name(group)}:**", ""]
        body += _areas_by_owner(group)
    return _details("People per area (signal 8)", body[:-1] if body[-1] == "" else body)


def _duration(minutes: float) -> str:
    """How long, in whole units: under a minute, minutes, hours past two hours, days past two."""
    whole = int(abs(minutes))
    if whole < 1:
        return "under a minute"
    if whole < 120:
        return _plural(whole, "minute", "minutes")
    if whole < 48 * 60:
        return f"{whole // 60} hours"
    return f"{whole // (24 * 60)} days"


def _timed(reading: PrReviewDepth) -> bool:
    """Whether the reading's line says how long after the last change it was approved, and so
    which clock stood for the last change.
    """
    return not (reading.basis == "commit" and reading.minutes is None) and not (
        reading.before_checks
    )


def _depth_line(reading: PrReviewDepth, report: _Report, clock: str) -> str:
    """One PR's line. clock, the one stated above the list, isn't repeated: only a different
    clock is shown on the line.
    """
    lines = "lines unknown" if reading.lines is None else _plural(reading.lines, "line", "lines")
    start = f"  - {report.pr(reading.number)}: {lines}, "
    if reading.basis == "commit" and reading.minutes is None:
        return start + "approved an earlier commit, not the final one"
    if reading.before_checks:
        return start + (
            "approved the final commit before its first check started, counted as 0 minutes"
        )
    minutes = reading.minutes or 0.0
    when = "before" if minutes < 0 else "after"
    approved = (
        "approved under a minute after"
        if minutes >= 0 and _duration(minutes) == "under a minute"
        else f"approved {_duration(minutes)} {when}"
    )
    own = f" (clock: {reading.clock})" if reading.clock != clock else ""
    return start + f"{approved} the last change{own}"


def _depth_list(title: str, readings: tuple, report: _Report, clock: str) -> list:
    if not readings:
        return [f"- {title}: none"]
    shown = [_depth_line(r, report, clock) for r in readings[:MAX_LISTED_PRS]]
    more = len(readings) - MAX_LISTED_PRS
    if more > 0:
        shown.append(f"  - and {with_commas(more)} more")
    return [f"- {title} ({with_commas(len(readings))}):"] + shown


def _shared_clock(readings: list) -> tuple:
    """(the clock most of the listed lines use, or "" with none, and the sentence that states it
    once above the lists). On a tie, the first listed wins.
    """
    clocks = [r.clock for r in readings if _timed(r)]
    if not clocks:
        return "", []
    clock = max(dict.fromkeys(clocks), key=clocks.count)
    if all(c == clock for c in clocks):
        return clock, [f"Every time below is measured from {clock}.", ""]
    return clock, [
        f"Times below are measured from {clock}, unless an entry names another clock.",
        "",
    ]


def _quick_approvals(report: _Report) -> list:
    body = [
        "- **Which pull requests count:** a pull request counts here if a person approved it "
        "after its last change. A pull request whose latest approval by a person was of an "
        "earlier commit is in neither count; where GitHub doesn't record which commit was "
        "approved, one approved before its last change is in neither count. Agents, bots and "
        "deleted accounts never count.",
        "- **What makes one quick:** it's a quick approval if it changed "
        f"{QUICK_APPROVAL_MIN_LINES} lines or more (lines added plus lines removed, leaving out "
        'the files under "File patterns used"), the latest approval by a person came within '
        f"{QUICK_APPROVAL_MINUTES} minutes of its last change, and no person other than its "
        "author commented. An approval of the final commit made before its first check started "
        "counts as 0 minutes.",
        "- **What counts as a comment:** one on lines of code, in the conversation, or in a "
        "review that commented or asked for changes. The text of an approval doesn't count as a "
        "comment.",
        "- **What the clock measures:** the last change. The last change is when the first check "
        "started on the final commit, or, with no checks, the final commit's date.",
        "",
    ]
    groups = [g for g in report.result.groups if g.review_depth is not None and g.pr_count]
    if not groups:
        body.append(_nothing(report, "No merged pull requests"))
    for group in groups:
        depth = group.review_depth
        if report.several:
            body += [f"**{report.team_name(group)}:**", ""]
        listed = [*depth.quick[:MAX_LISTED_PRS], *depth.before_last_change[:MAX_LISTED_PRS]]
        clock, stated = _shared_clock(listed)
        body += stated
        body += _depth_list("Quick approvals", depth.quick, report, clock)
        body += _depth_list(
            "Approved before their last change, left out of both counts",
            depth.before_last_change,
            report,
            clock,
        )
        signal = next((s for s in group.signals if s.key == "10"), None)
        if signal is not None and signal.status is not SignalStatus.ASSESSED:
            body.append(f"- Unknown: {signal.reason}")
        body.append("")
    return _details("Quick approvals (signal 10)", body[:-1] if body[-1] == "" else body)


def _how_levels() -> list:
    return _details(
        "How levels are determined",
        [
            "Each team gets a level on each of three dimensions: AI Delegation & Governance, "
            "Engineering Practices and Comprehension. There's no overall level. Within each "
            "dimension, the lowest signal sets the level. Comprehension is set only in "
            "conversation, and it never lowers the other two. Unknown signals count neither way. "
            "While any signal that counts toward a dimension isn't built yet, the highest level "
            "it shows is Practicing.",
        ],
    )


def _agent_config_part(result: SkeletonAssessment) -> list:
    """What signal 4 looked for and found, and who was counted. Names only, no counts."""
    reading, patterns = result.agent_config, result.agent_config_patterns
    if reading is None or patterns is None:
        return []
    found = {
        "found": path_list(reading.source.paths),
        "missing": "none",
        "unreadable": f"unknown: the file list couldn't be read ({reading.source.error})",
    }.get(reading.source.status, "not read")
    prs = ", ".join(f"#{n}" for n in reading.pr_numbers) or "none"
    people = _names(reading.people)
    if reading.deleted:
        people += ", and a deleted account, not counted"
    if not reading.complete:
        people += " (reviews on some of these PRs couldn't be read)"
    return [
        "",
        "**Agent instructions and settings (signal 4)**",
        "",
        f"{SHARED_READING} They're any file matching these patterns. A merged PR changed them if "
        "it added, changed or removed one. People are the authors of those PRs and everyone who "
        "approved one. Agents, bots and deleted accounts never count.",
        "",
        f"- **Built in:** {_patterns(patterns.builtin)}",
        f"- **Added by the configuration:** {_patterns(patterns.configured)}",
        f"- **Found in the repository (default branch, now):** {found}",
        f"- **Merged PRs that changed it:** {prs}",
        f"- **People who wrote or approved them:** {people}",
        "",
        "If your agents work from files at other paths, they read as never changed. Add the paths "
        "as `agent_config_patterns` in the configuration.",
    ]


def _size_part(result: SkeletonAssessment) -> list:
    """The files left out of a pull request's line count (signal 10)."""
    patterns = result.size_patterns
    if patterns is None:
        return []
    return [
        "",
        "**Left out of the line count (signal 10)**",
        "",
        "Generated files, dependency lock files and copied third-party code: nobody writes or "
        "reviews them line by line, so they don't count toward a pull request's size.",
        "",
        f"- **Built in:** {_patterns(patterns.builtin)}",
        f"- **From the configuration:** {_patterns(patterns.configured)}",
        "",
        "If your generated or copied code is elsewhere, it counts toward size. Add patterns as "
        "`size_excluded_patterns` in the configuration.",
    ]


def _file_patterns(result: SkeletonAssessment) -> list:
    patterns = result.test_patterns
    body = [
        "**Test files (signal 6)**",
        "",
        "A PR counts toward signal 6 if it changes code, and arrives with tests if it adds or "
        "changes a file matching one of these patterns.",
        "",
        f"- **Built in:** {_patterns(patterns.builtin)}",
        f"- **From the configuration:** {_patterns(patterns.configured)}",
        f"- **Documentation, not counted as code:** {_patterns(DOCS_PATTERNS)}",
        f"- **Configuration, not counted as code:** {_patterns(CONFIG_PATTERNS)}",
        "",
        "If a language's test files don't match these, its changes read as arriving without "
        "tests. Add patterns as `test_patterns` in the configuration.",
    ]
    return _details("File patterns used", body + _agent_config_part(result) + _size_part(result))


# ---------------------------------------------------------------------------- conversation records

# Characters a coach's text could use to make markdown or HTML: each is shown as typed.
_MARKUP = set("\\`*_[]<>#|~&")


def plain(text: str) -> str:
    """Text a coach typed, shown as plain text in markdown: runs of whitespace, newlines included,
    become one space, so it can't start a heading, list or table, and every character that could
    make markdown or HTML is escaped.
    """
    return "".join(f"\\{char}" if char in _MARKUP else char for char in " ".join(text.split()))


def _then(values: dict) -> str:
    """What the scan concluded when the record was written, after "Recorded when the scan"."""
    if values.get("status") == "unknown":
        return "couldn't assess this"
    level = _level_word(values)
    return f"read this as {level}" if level else "could assess this"


def _now(values: dict) -> str:
    """What the scan concludes now, after "it now"."""
    if values.get("status") == "unknown":
        return "can't assess it"
    level = _level_word(values)
    return f"reads it as {level}" if level else "can"


def _level_word(values: dict) -> str:
    level = values.get("level")
    return level.title() if isinstance(level, str) and level not in ("", "unknown") else ""


def _what_changed(found: RecordedOutcome) -> str:
    """What the scan concluded then and concludes now, in those terms: the status or level, or,
    for signals 8 and 10, whether the signal raised its question.
    """
    then, now = found.then, found.now
    if then.get("status") != now.get("status") or then.get("level") != now.get("level"):
        return f"Recorded when the scan {_then(then)}; it now {_now(now)}."
    if then.get("raises_question"):
        return "Recorded when this raised its question; it no longer does."
    return "Recorded when this didn't raise its question; it now does."


def _day(day: date) -> str:
    return f"{day:%B} {day.day}, {day.year}"


def _recorded_comprehension(team: RecordedTeam | None) -> list:
    """Comprehension's level as the coach recorded it, then what they recorded for each layer."""
    if team is None:
        return []
    out = []
    if team.comprehension_level:
        out += [
            f"**Recorded in conversation ({_day(team.recorded_on)}):** Comprehension is "
            f"{team.comprehension_level.title()}. This version shows what was recorded, but "
            "doesn't use it to set the level.",
            "",
        ]
    if team.layers:
        out += [f"**Layers recorded in conversation ({_day(team.recorded_on)}):**", ""]
        out += [f"- **{layer.layer}:** {_recorded_layer(layer)}." for layer in team.layers]
        out.append("")
        if any(layer.before_format_3 for layer in team.layers):
            out += [FORMER_LAYERS_NOTE, ""]
    return out


# Under the layers of a record written before format 3 (decision 40).
FORMER_LAYERS_NOTE = (
    "Recorded before the record asked about whoever directed or approved the change, so whether "
    "they understand it isn't known. Only people's understanding counts toward Comprehension, not "
    "that of agents or written artifacts."
)

_DIRECTOR_OR_APPROVER = {
    "yes": "whoever directed or approved the change understands it",
    "no": "whoever directed or approved the change doesn't understand it",
}
_PEOPLE = {
    "none": "nobody on the team understands it",
    "one": "one person on the team understands it",
    "more than one": "more than one person on the team understands it",
}
_MORE_THAN_ONE = {
    "yes": "more than one person understands it",
    "no": "no more than one person understands it",
}
_COVERED = {
    "yes": "the team's review covered it",
    "no": "the team's review didn't cover it",
}


def _recorded_layer(found: RecordedLayer) -> str:
    """What the coach recorded for one layer, leaving out what they left blank."""
    by = f"recorded as understood by {_and(list(found.understood_by))}"
    parts = [
        by if found.understood_by else "",
        _MORE_THAN_ONE.get(found.more_than_one_person, ""),
        _DIRECTOR_OR_APPROVER.get(found.director_or_approver, ""),
        _PEOPLE.get(found.people, ""),
        _COVERED.get(found.covered_in_review, ""),
    ]
    return "; ".join(part for part in parts if part)


def _reported(value: str) -> str:
    """A level the scan reported, as the recorded levels name it."""
    return "no level" if value == "none" else plain(value.title())


def _whole_team_outcome(found: RecordedLevel) -> str:
    """Format 1's outcome for the team as a whole, with whatever the coach left blank."""
    outcome = found.outcome or "no outcome"
    if found.outcome and found.reported:
        outcome += f" {'as' if found.outcome == 'confirmed' else 'from'} "
        outcome += _reported(found.reported)
    if found.outcome == "changed":
        new = f" to {found.changed_to.title()}" if found.changed_to else ""
        return outcome + (new or ", without saying to which level")
    if found.changed_to:
        outcome += f", with {found.changed_to.title()} as its new level"
    return outcome


def _dimension_outcome(found: RecordedLevel) -> str:
    """One dimension's outcome, why, and, only if it differs, what the scan reports now."""
    if found.outcome == "changed":
        text = f"changed from {_reported(found.reported)} to {found.changed_to.title()}."
    else:
        text = f"confirmed as {_reported(found.reported)}."
    if found.explanation.strip():
        text += f" {plain(found.explanation)}"
    if found.now != found.reported:
        now = {"unknown": "can't assess it", "none": "gives it no level"}
        text += f" The scan now {now.get(found.now, f'reads it as {_reported(found.now)}')}."
    return text


def _recorded_levels(team: RecordedTeam | None) -> list:
    """Each level outcome the conversation recorded, once per dimension. An outcome recorded for
    the team as a whole is shown as it was, and never applied to a dimension (decision 40).
    """
    if team is None or not team.levels:
        return []
    out = [f"**Levels recorded in conversation ({_day(team.recorded_on)}):**", ""]
    for found in team.levels:
        if found.dimension:
            out.append(f"- **{found.dimension}:** {_dimension_outcome(found)}")
        else:
            out.append(
                f"- **The team's level as a whole:** {_whole_team_outcome(found)}. Recorded "
                "before each dimension had its own level, so it isn't applied to either one."
            )
    return out + [""]


# The coach's answer about something the scan couldn't assess (meets_sharing), as what the team
# said: it never changes a level.
_MEETS_SHARING = {
    "yes": "the team says it meets the bar for Sharing here.",
    "no": "the team says it doesn't meet the bar for Sharing here.",
}


def recorded_line(found: RecordedOutcome) -> str:
    """What the conversation record says about one finding: its outcome, the answer about what the
    scan couldn't assess, and the explanation, leaving out any left blank. Then, only when what the
    scan concludes has changed since, what it concluded then and concludes now. Counts alone never
    show it: the finding already gives the current counts.
    """
    text = f"**Recorded in conversation ({_day(found.recorded_on)}):**"
    answer = _MEETS_SHARING.get(found.meets_sharing, "")
    if found.outcome:
        text += f" {found.outcome}."
        answer = _upper_first(answer)
    if answer:
        text += f" {answer}"
    if found.explanation.strip():
        text += f" {plain(found.explanation)}"
    if found.changed:
        text += f" {_what_changed(found)}"
    return text


def _conversation_records(recorded: RecordsRead | None) -> list:
    if recorded is None:
        return _details(
            "Conversation records",
            [
                "No conversation records were read. To show what a conversation recorded beside "
                "each finding, give the scan an earlier scan's records folder with --record.",
            ],
        )
    body = [f"Read from the records folder {plain(PurePath(recorded.folder).name)}."]
    if not recorded.files:
        body[0] += " It held no records."
    if recorded.teams:
        body += ["", "Each record and its team:"]
        body += [f"- {plain(team.file)}: {plain(team.team)}" for team in recorded.teams]
    if recorded.unmatched_teams or recorded.unmatched_findings:
        body += ["", "Not matched:"]
        body += [
            f"- {plain(file)}: the team {plain(team)}, which this scan didn't find"
            for file, team in recorded.unmatched_teams
        ]
        body += [
            f"- {plain(file)}: the finding {plain(finding)} for {plain(team)}, which this scan "
            "didn't produce"
            for file, team, finding in recorded.unmatched_findings
        ]
    return _details("Conversation records", body)


def _run_line(ran_at: datetime, commit: str | None, local_changes: bool) -> str:
    """When the scan ran, in ran_at's own time zone (it must have one), and which commit of Aints
    ran it. AM and PM are written here, not by the machine's locale.
    """
    hour = ran_at.hour % 12 or 12
    noon = "AM" if ran_at.hour < 12 else "PM"
    line = (
        f"Run on {ran_at:%B} {ran_at.day}, {ran_at.year} at {hour}:{ran_at:%M} {noon} {ran_at:%Z}"
    )
    if commit:
        line += f", by Aints v4 preview at commit {commit}"
        if local_changes:
            line += ", with local changes"
    return line + "."


def render(
    result: SkeletonAssessment,
    ran_at: datetime | None = None,
    commit: str | None = None,
    local_changes: bool = False,
    recorded: RecordsRead | None = None,
) -> str:
    """The whole report as markdown. With ran_at, a line under the title says when the scan ran
    and, given a commit, which version of Aints ran it. The caller reads the clock and git. With
    recorded, the conversation records an earlier scan wrote, each outcome is shown beside its
    finding; nothing else changes.
    """
    report = _Report(result, recorded)
    built = len(COUNTING_SIGNALS) - len(NOT_BUILT_COUNTING)
    callout = (
        "> ⏳ **Everything here is provisional.** Each level and finding is a hypothesis to test "
        "with the team. The scan never confirms a level, and it never sets Comprehension: only "
        f"the conversation can. This version checks {built} of the {len(COUNTING_SIGNALS)} "
        "signals that count toward a level"
    )
    if NOT_BUILT_COUNTING:
        callout += (
            ", so no level can be Sharing yet. As more are built, a level may go down, or rise "
            "from Practicing to Sharing"
        )
    out = [
        f"# Aints report: {result.repository}",
        "",
    ]
    if ran_at is not None:
        out += [_run_line(ran_at, commit, local_changes), ""]
    out += [
        "**About this report.** This report shows what this repository says about how its "
        "teams work with AI agents, as hypotheses to test with each team, so a coach can see "
        "where to focus their coaching. Read **At a glance** and **Where to start**, take the "
        "questions into the conversation, and record what the team says. It isn't a score, and "
        "it isn't for comparing teams.",
        "",
        f"**What Aints looked at:** the last {report.days} days of work in this repository "
        f"({_window(report)}): merged pull requests, their reviews, comments and automated "
        "checks; the repository's ownership and agent instruction files; and the settings for its "
        "main line of code and GitHub's record of changes to it.",
        "",
        f"**Where the teams came from:** {TEAM_SOURCES[result.team_source]}.",
        "",
        callout + ".",
        "",
    ]
    out += _at_a_glance(report)
    for group in result.groups:
        out += _team_sections(group, report)
    out += _not_on_roster(report)
    out += [
        "## 🌫️ What this scan can't see",
        "",
        "Unknown here, which isn't the same as absent.",
        "",
    ]
    out += [f"- {item}" for item in result.cant_see]
    out += [
        "",
        "## 🚧 Not yet checked by this version",
        "",
        "Part of the design, but not built yet. Not unknown, just not looked at.",
    ]
    for title, items in NOT_YET_CHECKED_GROUPS:
        out += ["", f"{title}:"] + [f"- {item}" for item in items]
    out += ["", "## How this scan works", ""]
    out += _who_was_counted(report)
    out += _teams_found(report)
    out += _people_per_area(report)
    out += _quick_approvals(report)
    out += _how_levels()
    out += _file_patterns(result)
    out += _conversation_records(recorded)
    return "\n".join(out)
