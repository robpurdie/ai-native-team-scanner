"""Builds the v4 assessment: teams, enough data, declared involvement, signals 1, 2, 4, 5a, 5b,
5c and 6, signals 8 and 10 as Comprehension questions, findings, and each team's provisional level.
Comprehension is never given a level here: it's set only in conversation (decision 32).
Thresholds come from thresholds.py only.
"""

from collections.abc import Callable, Iterable
from functools import partial

from scanner.models import ObservationWindow
from scanner.v4.areas import ROOT_AREA, area_of
from scanner.v4.attribution import attribute
from scanner.v4.codeowners import parse_codeowners, rule_for
from scanner.v4.config import (
    BUILTIN_AGENT_CONFIG_PATTERNS,
    BUILTIN_SIZE_EXCLUDED_PATTERNS,
    BUILTIN_TEST_PATTERNS,
)
from scanner.v4.detectors import (
    agent_involvement,
    approved_by_other_person,
    approvers_with_access,
    arrives_with_tests,
    changed_after_approval,
    changes_agent_config,
    changes_code,
    changes_only_agent_config,
    changes_through_prs,
    checks_passed,
    ci_ran,
    classify_account,
    is_deleted_account,
    opened_by_agent_app,
    pr_people,
)
from scanner.v4.detectors import required_checks as read_required_checks
from scanner.v4.detectors import review_depth, standing_human_approvals
from scanner.v4.levels import (
    COUNTING_SIGNALS,
    QUESTION_SIGNALS,
    assessed_signal,
    not_built,
    question_signal,
    rate_signal,
    team_level,
    unknown_signal,
)
from scanner.v4.models import (
    AccountKind,
    AccountLists,
    AgentConfigPatterns,
    AgentConfigReading,
    AgentConfigSource,
    AgentReview,
    AreaPeople,
    Attribution,
    BranchActivityReading,
    BranchActivitySource,
    CodeownersSource,
    Finding,
    Level,
    LevelThreshold,
    PullRequest,
    RequiredChecksReading,
    RequiredChecksSource,
    ReviewDepth,
    ReviewDepthKind,
    Roster,
    SignalResult,
    SignalStatus,
    SizeExcludedPatterns,
    SkeletonAssessment,
    TeamGroup,
    TeamSource,
    TestFilePatterns,
    Threshold,
)
from scanner.v4.numbers import with_commas
from scanner.v4.thresholds import (
    AGENT_CONFIG_MAINTAINED,
    AGENT_CONFIG_OUTSIDE,
    BOT_PULL_REQUESTS,
    CHANGES_THROUGH_PRS,
    CHANGES_WITH_TESTS,
    CI_RAN,
    COMPREHENSION,
    HUMAN_REVIEW,
    HUMAN_REVIEW_UNKNOWN_QUESTION,
    MAX_UNOWNED_FILE_SHARE,
    MIN_AGENT_ACCOUNT_PRS,
    MIN_AGENT_INVOLVED_PRS,
    MIN_MERGED_PRS,
    MIN_PEOPLE_PER_AREA,
    NO_CODEOWNERS_QUESTION,
    OWNERSHIP_SPREAD,
    PEOPLE_AND_BOTS,
    PLAIN_NAMES,
    QUICK_APPROVAL_MIN_LINES,
    QUICK_APPROVAL_MINUTES,
    REVIEW_DEPTH,
    VERIFICATION,
)

# The one team reported when nothing names teams (decision 38). Conversation records are matched
# by this name.
WHOLE_REPOSITORY = "Whole repository"

# What read access can't see, for the checks this version makes (SIGNALS.md, "What read access
# can't see"). Different from NOT_YET_CHECKED: these stay unknown however the scanner improves.
CANT_SEE = [
    "Agent work under a person's own account, when nothing in the commit says an agent helped. "
    "Figures about agent work count only the work that's declared.",
    "Machine accounts that look like people, unless they're in the configuration.",
    "Agent instructions and settings kept outside the repository.",
    "Understanding itself: it lives in people, so Comprehension is set only in conversation.",
]

# Built into the v4 design but not into this version. Not unknown: just not checked yet.
NOT_YET_CHECKED = [
    "Issues assigned to agents (declared AI involvement)",
    "GitHub team membership, and whether a named owning team worked on its code in the window "
    "(team grouping)",
    "Signal 3: Controls that stop agents weakening checks",
    "Signal 7: Tests weakened alongside code",
    "Signal 9: Changes small enough to understand",
    "Signal 11: Context kept current",
    "Signal 12: Rework of agent changes",
    "Signal 13: Intent written down",
    "System signals S1 to S4",
    "Using the record of the conversation with the team to confirm or change a provisional "
    "level (records are read back and shown, not yet used for levels)",
]

# The counting signals this version doesn't check yet.
NOT_BUILT_COUNTING = ("3", "7")


def _named(key: str) -> str:
    return f"{PLAIN_NAMES[key]} (signal {key})"


# NOT_YET_CHECKED as the report groups it, with each signal's plain name.
NOT_YET_CHECKED_GROUPS = (
    ("Signals that count toward a level", tuple(_named(k) for k in NOT_BUILT_COUNTING)),
    (
        "Signals that raise Comprehension questions",
        tuple(_named(k) for k in ("9", "12", "13")),
    ),
    ("Other questions", (_named("11"), "Patterns across many teams (system signals S1 to S4)")),
    (
        "Also not yet built",
        (
            "Issues assigned to agents",
            "GitHub team membership",
            "Using the conversation record to change levels: the scan reads records back and "
            "shows each outcome beside its finding, but doesn't yet change a level or set "
            "Comprehension",
        ),
    ),
)

# Where the report puts the findings that aren't about a counting signal (Finding.key).
_KEYS = (
    (PEOPLE_AND_BOTS, "people"),
    (BOT_PULL_REQUESTS, "bots"),
    (MAX_UNOWNED_FILE_SHARE, "ownership"),
    (MIN_MERGED_PRS, "enough-data"),
    (MIN_AGENT_INVOLVED_PRS, "delegation-unknown"),
)

# How many PR numbers a finding lists before saying how many more there are.
MAX_LISTED_PRS = 20

# How many files a finding or the report lists before saying how many more there are.
MAX_LISTED_PATHS = 20

# Signal 4 counts the people who approved a change to agent configuration, not other reviewers.
APPROVED = frozenset({"APPROVED"})

# Agent configuration the scan didn't look for in the repository's files.
NOT_READ = AgentConfigSource(status="not read")

# Why signal 10 has nothing to read, when no merged PR is reviewed.
NO_APPROVAL = "no merged PR was approved by a person"
NO_APPROVAL_AFTER = "no merged PR was approved by a person after its last change"

# Signal 4 is read once for the repository, and every team gets the same reading.
SHARED_READING = (
    "This reading is shared by every team in the repository: it isn't each team's own practice."
)


def _finding(
    title: str,
    observation: str,
    threshold: Threshold | LevelThreshold,
    question: str | None = None,
) -> Finding:
    return Finding(
        title=title,
        observation=observation,
        hypothesis=threshold.hypothesis,
        would_prove_wrong=threshold.would_prove_wrong,
        question=question or threshold.question,
        key=next((key for known, key in _KEYS if known is threshold), ""),
    )


def _names(names: Iterable[str]) -> str:
    return ", ".join(sorted(names)) if names else "none"


def _teams(counted: list, attribution: Attribution | None) -> tuple:
    """(where the teams came from, each team's merged PRs by the team's name). With a roster, each
    PR is attributed to a team through a person. Without one, nothing the scan reads names teams yet
    (GitHub team membership is #89), so the whole repository is one team. CODEOWNERS never names
    teams: it shows who looks after which code (decision 38).
    """
    if attribution is not None:
        return TeamSource.ROSTER, attribution.teams
    return TeamSource.WHOLE_REPOSITORY, {WHOLE_REPOSITORY: counted}


def _could_approve(roster: Roster | None, approvers: frozenset) -> Callable:
    """could_approve(team, author): whether someone other than the author could approve the PRs
    an agent app opened for them (decision 43). With a roster, someone else is listed on the team.
    Without one, someone else approved a merged PR in the window with access to the repository.
    """

    def could_approve(team: str, author: str) -> bool:
        login = author.lower()
        if roster is not None:
            return any(member != login for member in roster.members.get(team, ()))
        return bool(approvers - {login})

    return could_approve


def _owners_and_area(path: str, rules: list) -> tuple:
    """(owners, area) for one changed file. No owners when no rule names any for it."""
    rule = rule_for(path, rules)
    return (tuple(rule.owners) if rule else ()), area_of(path, rule)


def _accounts(pulls: list, counted: list) -> list:
    """(login, is_bot) for every author, and every submitted review on the counted PRs."""
    accounts = [(pr.author, pr.author_is_bot) for pr in pulls]
    for pr in counted:
        accounts += [(r.reviewer, r.reviewer_is_bot) for r in pr.reviews if r.state != "PENDING"]
    return accounts


def _areas(pulls: list, rules: list, lists: AccountLists) -> list:
    """The areas of code a team's PRs changed, each with its owners and the people counted there
    (signal 8). An owned path and an unowned folder of the same name are two areas.
    """
    by_area: dict = {}
    for pr in pulls:
        for path in pr.files:
            owners, area = _owners_and_area(path, rules)
            if pr not in by_area.setdefault((area, owners), []):
                by_area[area, owners].append(pr)
    areas = []
    for (area, owners), area_prs in sorted(by_area.items()):
        people, complete = set(), True
        for pr in area_prs:
            found, read = pr_people(pr, lists)
            people |= found
            complete = complete and read
        deleted = any(
            is_deleted_account(login)
            for pr in area_prs
            for login in [pr.author] + [r.reviewer for r in pr.reviews if r.state != "PENDING"]
        )
        areas.append(
            AreaPeople(
                area=area,
                people=tuple(sorted(people)),
                complete=complete,
                pr_numbers=tuple(pr.number for pr in area_prs),
                deleted=deleted,
                owners=owners,
            )
        )
    return areas


def _agent_config_reading(
    counted: list, patterns: AgentConfigPatterns, lists: AccountLists, source: AgentConfigSource
) -> AgentConfigReading:
    """Signal 4 for the whole repository: the merged PRs that changed agent configuration, and
    their human authors and approvers.
    """
    changed = [pr for pr in counted if changes_agent_config(pr, patterns)]
    people: set = set()
    unread, deleted = 0, False
    for pr in changed:
        found, read = pr_people(pr, lists, APPROVED)
        people |= found
        unread += not read
        approvers = [r.reviewer for r in pr.reviews if r.state in APPROVED]
        deleted = deleted or any(is_deleted_account(login) for login in [pr.author] + approvers)
    only = [pr for pr in changed if changes_only_agent_config(pr, patterns)]
    return AgentConfigReading(
        source=source,
        only_config=len(only),
        pr_numbers=tuple(pr.number for pr in changed),
        people=tuple(sorted(people)),
        complete=unread == 0,
        unread=unread,
        deleted=deleted,
    )


def unchecked_prs(unchecked: int, total: int) -> str:
    """The pull requests people authored that weren't checked for an agent app, out of all of
    them: "12 of the 40 pull requests people authored", "any of the 40…", "the 1 pull request…".
    """
    if total == 1:
        return "the 1 pull request people authored"
    share = "any" if unchecked == total else with_commas(unchecked)
    return f"{share} of the {with_commas(total)} pull requests people authored"


def _count(number: int, one: str, many: str | None = None) -> str:
    return f"{number} {one if number == 1 else many or one + 's'}"


def _config_signal(reading: AgentConfigReading) -> SignalResult:
    """Signal 4. Changed with two or more people is Sharing; changed is Practicing, unless reviews
    couldn't all be read, which makes it unknown, never "one person". Not changed is Exploring if
    the repository holds configuration, and unknown if it holds none: it may be kept outside it.
    """
    changes, people = len(reading.pr_numbers), len(reading.people)
    if changes >= AGENT_CONFIG_MAINTAINED.practicing:
        detail = f"{_count(changes, 'merged PR')} changed it; {_count(people, 'person', 'people')}"
        if people >= AGENT_CONFIG_MAINTAINED.sharing:
            return assessed_signal("4", Level.SHARING, detail)
        if not reading.complete:
            return unknown_signal(
                "4",
                f"couldn't read reviews on {with_commas(reading.unread)} of {with_commas(changes)} "
                f"merged PRs that changed "
                "agent configuration",
            )
        return assessed_signal("4", Level.PRACTICING, detail)
    status = reading.source.status
    if status == "found":
        return assessed_signal(
            "4", Level.EXPLORING, "agent configuration in the repository, not changed in the window"
        )
    reasons = {
        "missing": "no agent configuration found in the repository; it may be kept outside it",
        "unreadable": "no merged PR changed agent configuration, and the repository's file list "
        "couldn't be read",
    }
    return unknown_signal(
        "4",
        reasons.get(
            status,
            "no merged PR changed agent configuration, and the repository's files weren't read",
        ),
    )


def assess(
    repository: str,
    window: ObservationWindow,
    pulls: list,
    source: CodeownersSource,
    lists: AccountLists,
    test_patterns: TestFilePatterns | None = None,
    agent_config_patterns: AgentConfigPatterns | None = None,
    agent_config: AgentConfigSource | None = None,
    size_patterns: SizeExcludedPatterns | None = None,
    roster: Roster | None = None,
    required_checks: RequiredChecksSource | None = None,
    branch_activity: BranchActivitySource | None = None,
) -> SkeletonAssessment:
    """Assess one repository's merged PRs in the window, with each team's provisional level.
    agent_config is what the repository's files hold now; without it, signal 4 can only be read
    from PRs that changed agent configuration. size_patterns are the files left out of a PR's line
    count (signal 10). roster is the organization's teams; without it, the repository is one team.
    required_checks is GitHub's settings for the default branch; without it, signal 5b is unknown.
    branch_activity is GitHub's record of changes to the default branch; without it, signal 5c is
    unknown.
    """
    patterns = test_patterns or TestFilePatterns(builtin=BUILTIN_TEST_PATTERNS)
    config_patterns = agent_config_patterns or AgentConfigPatterns(
        builtin=BUILTIN_AGENT_CONFIG_PATTERNS
    )
    excluded = size_patterns or SizeExcludedPatterns(builtin=BUILTIN_SIZE_EXCLUDED_PATTERNS)
    kinds = {pr.author: classify_account(pr.author, pr.author_is_bot, lists) for pr in pulls}
    counted = [pr for pr in pulls if kinds[pr.author] is not AccountKind.BOT]
    bot_prs = [pr for pr in pulls if kinds[pr.author] is AccountKind.BOT]
    accounts = _accounts(pulls, counted)
    deleted = any(is_deleted_account(login) for login, _ in accounts)
    every_kind = {
        login: classify_account(login, is_bot, lists)
        for login, is_bot in accounts
        if not is_deleted_account(login)
    }
    people = sorted({a for a, k in every_kind.items() if k is AccountKind.PERSON})
    agents = sorted({a for a, k in every_kind.items() if k is AccountKind.AGENT})
    bots = sorted({a for a, k in every_kind.items() if k is AccountKind.BOT})

    rules, errors = parse_codeowners(source.text) if source.status == "found" else ([], [])
    changed = {path for pr in counted for path in pr.files}
    unowned = {path for path in changed if not _owners_and_area(path, rules)[0]}
    groups = []
    attribution = attribute(counted, kinds, roster, lists) if roster is not None else None
    team_source, group_prs = _teams(counted, attribution)
    group_agent_prs: dict = {}
    for name in sorted(group_prs):
        group = TeamGroup(name=name)
        groups.append(group)
        for pr in group_prs[name]:
            group.pr_numbers.append(pr.number)
            reasons = agent_involvement(pr, kinds[pr.author], lists.agent_apps)
            if reasons:
                group.agent_involved_count += 1
                group_agent_prs.setdefault(name, []).append(pr)
            for reason in reasons:
                key = reason.value
                group.involvement_counts[key] = group.involvement_counts.get(key, 0) + 1

    findings = [
        _finding(
            "Who was counted as people",
            f"Counted as people (authors and reviewers of merged PRs): {_names(people)}. "
            f"Agent accounts: {_names(agents)}. Other bots: {_names(bots)}.",
            PEOPLE_AND_BOTS,
        )
    ]
    if bot_prs:
        findings.append(
            _finding(
                "Pull requests from bots",
                f"{with_commas(len(bot_prs))} merged PRs came from bots that aren't agents "
                f"({_names({pr.author for pr in bot_prs})}). They're left out of every count "
                "and rate below.",
                BOT_PULL_REQUESTS,
            )
        )
    findings.extend(_ownership_findings(source, errors, changed, unowned, window.duration_days))
    reading = _agent_config_reading(counted, config_patterns, lists, agent_config or NOT_READ)
    config_signal = _config_signal(reading)
    findings.extend(_agent_config_findings(reading, config_signal))
    checks = read_required_checks(required_checks or RequiredChecksSource())
    checks_signal = _checks_signal(checks)
    changes = changes_through_prs(branch_activity or BranchActivitySource(), pulls, lists, window)
    changes_signal = _changes_signal(changes)

    could_approve = _could_approve(roster, approvers_with_access(pulls, lists))
    for group in groups:
        group.enough_data = group.pr_count >= MIN_MERGED_PRS.value
        group.delegation_unknown = group.agent_involved_count < MIN_AGENT_INVOLVED_PRS.value
        group.areas = _areas(group_prs[group.name], rules, lists)
        readings = [
            review_depth(pr, lists, excluded, QUICK_APPROVAL_MIN_LINES, QUICK_APPROVAL_MINUTES)
            for pr in group_prs[group.name]
        ]
        group.review_depth = _review_depth(readings)
        group.agent_review = _agent_review(
            group_prs[group.name],
            kinds,
            lists,
            partial(could_approve, group.name),
            "roster" if roster is not None else "approvals",
        )
        group.signals = _signals(
            group_prs[group.name],
            group_agent_prs.get(group.name, []),
            patterns,
            group.areas,
            config_signal,
            checks_signal,
            changes_signal,
            _review_depth_signal(readings),
            _human_review_signal(group.agent_review),
        )
        group.level = team_level(group.signals, group.enough_data, group.agent_involved_count)
        agent_anchor = _latest(group_agent_prs.get(group.name, []))
        group.anchor = agent_anchor or _latest(group_prs[group.name])
        group.anchor_agent = agent_anchor is not None
        findings.extend(
            _group_findings(
                group,
                group_prs[group.name],
                group_agent_prs.get(group.name, []),
                window.duration_days,
            )
        )

    cant_see = list(CANT_SEE)
    person_prs = [pr for pr in counted if kinds[pr.author] is AccountKind.PERSON]
    unchecked = [pr for pr in person_prs if pr.opened_by_app is None]
    if unchecked:
        cant_see.append(
            f"Whether an agent app opened {unchecked_prs(len(unchecked), len(person_prs))}: "
            "GitHub's list of issues and pull requests couldn't be read, or didn't include them. "
            "Any an agent app opened aren't counted as agent-involved."
        )
    ci_unread = [pr for pr in counted if pr.ci_unread]
    if ci_unread:
        sources = sorted({name for pr in ci_unread for name in pr.ci_unread})
        cant_see.append(
            f"CI results ({' and '.join(sources)}, for signals 2 and 5a): they couldn't be read "
            f"on {with_commas(len(ci_unread))} merged PRs. Reading them needs permission to read "
            f"checks. "
            "Where nothing else showed that CI ran, or that a check failed, the reading is "
            "unknown, not absent."
        )
    agent_unread = sum(
        len(group.agent_review.unread) for group in groups if group.agent_review is not None
    )
    if agent_unread:
        unread_prs = _count(
            agent_unread, "merged PR from an agent account", "merged PRs from agent accounts"
        )
        cant_see.append(
            f"Reviews on pull requests from agent accounts (for signal 1): they couldn't be read "
            f"on {unread_prs}, so whether a person approved them is unknown, not low."
        )
    reviews_unread = [pr for pr in counted if pr.reviews_unread]
    if reviews_unread:
        cant_see.append(
            f"Reviews (for signal 8): they couldn't be read on {with_commas(len(reviews_unread))} "
            f"merged PRs. "
            "Where an area shows fewer than two people, how many worked on it is unknown, not "
            "one person."
        )
    unread_comments = {
        r.number
        for group in groups
        if group.review_depth is not None
        for r in group.review_depth.unknown
        if r.unread == "comments"
    }
    if unread_comments:
        cant_see.append(
            f"Comments (for signal 10): they couldn't be read on "
            f"{with_commas(len(unread_comments))} merged "
            "PRs. Where a large change was approved within minutes, whether anyone commented on "
            'it is unknown, not "no comments".'
        )
    if reading.unread:
        cant_see.append(
            f"Approvals (for signal 4): reviews couldn't be read on {with_commas(reading.unread)} "
            f"merged PRs "
            "that changed agent configuration, so who approved them is unknown."
        )
    if reading.source.status == "unreadable":
        cant_see.append(
            f"The repository's file list (for signal 4): it couldn't be read "
            f"({reading.source.error}), so whether the repository holds agent configuration is "
            "unknown."
        )
    if checks_signal.status is SignalStatus.UNKNOWN and checks.source != RequiredChecksSource():
        cant_see.append(
            f"GitHub's settings for `{checks.source.branch}` (for signal 5b): "
            f"{checks_signal.reason}, so whether checks must pass before merging is unknown, not "
            "absent."
        )
    if changes.cause in ("unreadable", "starts late", "empty"):
        cant_see.append(
            f"GitHub's record of changes to `{changes.source.branch}` (for signal 5c): "
            f"{changes_signal.reason}, so whether changes arrive through pull requests is unknown, "
            "not absent."
        )
    if source.status == "unreadable":
        cant_see.append(
            f"CODEOWNERS: it couldn't be read ({source.error}), so who owns which code is unknown."
        )
    return SkeletonAssessment(
        repository=repository,
        window_start=window.start_date,
        window_end=window.end_date,
        account_lists=lists,
        people=people,
        agents=agents,
        bots=bots,
        bot_pr_count=len(bot_prs),
        codeowners=source,
        team_source=team_source,
        groups=groups,
        findings=findings,
        cant_see=cant_see,
        not_yet_checked=list(NOT_YET_CHECKED),
        test_patterns=patterns,
        deleted_accounts=deleted,
        agent_config=reading,
        agent_config_patterns=config_patterns,
        size_patterns=excluded,
        pr_titles={pr.number: pr.title for pr in counted},
        merged_pr_count=len(counted),
        agent_involved_pr_count=sum(
            1 for pr in counted if agent_involvement(pr, kinds[pr.author], lists.agent_apps)
        ),
        person_pr_count=len(person_prs),
        apps_unchecked=len(unchecked),
        not_on_roster=attribution.not_on_roster if attribution else None,
        quiet_teams=attribution.quiet_teams if attribution else (),
        required_checks=checks,
        branch_activity=changes,
    )


def _signals(
    pulls: list,
    agent_pulls: list,
    patterns: TestFilePatterns,
    areas: list,
    config_signal: SignalResult,
    checks_signal: SignalResult,
    changes_signal: SignalResult,
    depth_signal: SignalResult,
    review_signal: SignalResult,
) -> list:
    """Every signal for one team: the counting signals (1, 2, 4, 5a, 5b, 5c and 6 are read, the
    rest aren't built yet), then the question-only signals (8 and 10). Signals 4, 5b and 5c are
    the repository's readings, the same for every team.
    """
    code = [pr for pr in pulls if changes_code(pr, patterns)]
    without = tuple(pr.number for pr in code if not arrives_with_tests(pr, patterns))
    built = {
        "1": review_signal,
        "2": _verification_signal(agent_pulls),
        "4": config_signal,
        "5a": _ci_signal(pulls),
        "5b": checks_signal,
        "5c": changes_signal,
        "6": rate_signal("6", len(code) - len(without), len(code), CHANGES_WITH_TESTS, without),
        "8": _ownership_signal(pulls, areas),
        "10": depth_signal,
    }
    counting = [built.get(key) or not_built(key) for key, _, _ in COUNTING_SIGNALS]
    return counting + [built[key] for key, _, _ in QUESTION_SIGNALS]


def _changes_signal(reading: BranchActivityReading) -> SignalResult:
    """Signal 5c (decision 42): the share of updates to the default branch that arrived through a
    merged PR, out of those and the ones pushed directly. Practicing has no condition. Anything the
    scan couldn't read, or be sure of, is unknown, with no figures.
    """
    if reading.status == "read":
        met = len(reading.through)
        return rate_signal("5c", met, met + len(reading.pushed), CHANGES_THROUGH_PRS)
    source = reading.source
    if reading.cause == "unreadable":
        reason = "it couldn't be read" + (f" ({source.error})" if source.error else "")
    elif reading.cause == "starts late" and source.starts_at is not None:
        day = source.starts_at
        reason = f"it starts on {day:%B} {day.day}, {day.year}, after the window began"
    elif reading.cause == "empty":
        merged = _count(reading.merged_into_branch, "pull request")
        were = "was" if reading.merged_into_branch == 1 else "were"
        reason = f"it shows no change in the window, though {merged} {were} merged into the branch"
    elif reading.cause == "nothing to count":
        reason = "no changes that count reached the branch in the window"
    else:
        reason = "GitHub's record of changes to the branch wasn't read"
    return unknown_signal("5c", reason)


def _checks_signal(reading: RequiredChecksReading) -> SignalResult:
    """Signal 5b (decision 41): required is Sharing; not required is Practicing, since Practicing
    has no condition; anything the scan couldn't read, or doesn't count yet, is unknown.
    """
    if reading.status == "required":
        return assessed_signal(
            "5b", Level.SHARING, f"{_count(len(reading.checks), 'check')} required"
        )
    if reading.status == "not required":
        return assessed_signal("5b", Level.PRACTICING, "no check required")
    source = reading.source
    if source.rules_status == source.protection_status == "not read":
        return unknown_signal("5b", "the repository's settings weren't read")
    causes = [
        f"{what} couldn't be read" + (f" ({error})" if error else "")
        for what, status, error in (
            ("its rulesets", source.rules_status, source.rules_error),
            ("its branch protection", source.protection_status, source.protection_error),
        )
        if status != "read"
    ]
    if not source.rules_complete:
        causes.append("the list of its ruleset rules may be cut short")
    if reading.uncounted:
        kinds = " and ".join(f"`{kind}`" for kind in reading.uncounted)
        causes.append(f"a ruleset has a rule not counted yet ({kinds})")
    return unknown_signal("5b", "; ".join(causes))


def _ci_signal(pulls: list) -> SignalResult:
    """Signal 5a. If CI couldn't be read on any PR, the signal is unknown: never 0%."""
    readings = [(pr.number, ci_ran(pr)) for pr in pulls]
    unknown = [number for number, ran in readings if ran is None]
    if unknown:
        return unknown_signal(
            "5a",
            f"couldn't read check runs or commit statuses on {with_commas(len(unknown))} of "
            f"{with_commas(len(pulls))} "
            "merged PRs",
        )
    without = tuple(number for number, ran in readings if not ran)
    return rate_signal("5a", len(pulls) - len(without), len(pulls), CI_RAN, without)


def _ownership_signal(pulls: list, areas: list) -> SignalResult:
    """Signal 8, a Comprehension question with no level. An area below two people whose reviews
    couldn't all be read makes the signal unknown: never "one person". An area with two or more
    people is met either way.
    """
    met = [a for a in areas if len(a.people) >= MIN_PEOPLE_PER_AREA]
    if any(not a.complete for a in areas if a not in met):
        unread = [pr for pr in pulls if pr.reviews_unread]
        return unknown_signal(
            "8",
            f"couldn't read reviews on {with_commas(len(unread))} of {with_commas(len(pulls))} "
            f"merged PRs",
        )
    return question_signal("8", len(met), len(areas), OWNERSHIP_SPREAD)


def _review_depth(readings: list) -> ReviewDepth:
    """Signal 10's readings for one team, kept for the report."""

    def of(kind: ReviewDepthKind) -> tuple:
        return tuple(r for r in readings if r.kind is kind)

    return ReviewDepth(
        quick=of(ReviewDepthKind.QUICK),
        before_last_change=of(ReviewDepthKind.BEFORE_LAST_CHANGE),
        reviewed=len(of(ReviewDepthKind.QUICK)) + len(of(ReviewDepthKind.NOT_QUICK)),
        unknown=of(ReviewDepthKind.UNKNOWN),
    )


def _review_depth_signal(readings: list) -> SignalResult:
    """Signal 10, a Comprehension question with no level. Reviewed PRs are those with an approval
    by a person after their last change; a PR approved only before it is in neither count. Any PR
    whose reading is unknown makes the signal unknown: never "no comments".
    """
    unknown = [r for r in readings if r.kind is ReviewDepthKind.UNKNOWN]
    if unknown:
        counts: dict = {}
        for r in unknown:
            counts[r.unread] = counts.get(r.unread, 0) + 1
        parts = [f"{what} on {with_commas(count)}" for what, count in counts.items()]
        listed = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
        return unknown_signal(
            "10", f"couldn't read {listed} of {with_commas(len(readings))} merged PRs"
        )
    depth = _review_depth(readings)
    if not depth.reviewed:
        return unknown_signal("10", NO_APPROVAL_AFTER if depth.before_last_change else NO_APPROVAL)
    return question_signal("10", len(depth.quick), depth.reviewed, REVIEW_DEPTH, raises_above=True)


def _agent_review(
    pulls: list, kinds: dict, lists: AccountLists, could_approve: Callable, basis: str
) -> AgentReview:
    """Signal 1's readings for one team: its PRs from agent accounts, and those a listed agent app
    opened for a person where could_approve(author) says someone else could approve them; whose
    approval by a person stood at the merge, and which changed after it. basis says how
    could_approve decides: "roster" or "approvals" (decision 43). Other agent work under a person's
    own account is read only for the observation: a second person's approval on it never counts.
    """
    agent = [pr for pr in pulls if kinds[pr.author] is AccountKind.AGENT]
    authored = [pr for pr in pulls if kinds[pr.author] is AccountKind.PERSON]
    by_app = [pr for pr in authored if opened_by_agent_app(pr, lists)]
    app_numbers = {pr.number for pr in by_app if could_approve(pr.author)}
    counted_numbers = app_numbers | {pr.number for pr in agent}
    counted = [pr for pr in pulls if pr.number in counted_numbers]
    readable = [pr for pr in counted if not pr.reviews_unread]
    approved = [pr for pr in readable if standing_human_approvals(pr, lists)]
    approved_numbers = {pr.number for pr in approved}
    changed = {pr.number: changed_after_approval(pr, lists) for pr in approved}
    app_opened = {pr.number for pr in by_app}
    person = [
        pr
        for pr in authored
        if pr.number not in app_opened and agent_involvement(pr, kinds[pr.author], lists.agent_apps)
    ]
    others = [approved_by_other_person(pr, lists) for pr in person]
    return AgentReview(
        agent_prs=tuple(pr.number for pr in agent),
        approved=tuple(pr.number for pr in approved),
        not_approved=tuple(pr.number for pr in readable if pr.number not in approved_numbers),
        changed_after=tuple(n for n, was in changed.items() if was is True),
        cant_tell=tuple(n for n, was in changed.items() if was is None),
        unread=tuple(pr.number for pr in counted if pr.reviews_unread),
        person_prs=tuple(pr.number for pr in person),
        second_person=sum(1 for found in others if found is True),
        person_unread=sum(1 for found in others if found is None),
        app_prs=tuple(pr.number for pr in by_app if pr.number in app_numbers),
        alone_prs=tuple(pr.number for pr in by_app if pr.number not in app_numbers),
        basis=basis,
        apps_unchecked=sum(1 for pr in authored if pr.opened_by_app is None),
        person_authored=len(authored),
    )


def from_agent_accounts(count: int) -> str:
    """ "1 from an agent account", "2 from agent accounts"."""
    return f"{with_commas(count)} from {'an agent account' if count == 1 else 'agent accounts'}"


def _human_review_signal(reading: AgentReview) -> SignalResult:
    """Signal 1, on PRs from agent accounts and those a listed agent app opened for a person that
    someone else could approve. Below the minimum of such PRs, or if reviews couldn't be read on
    any of them, the signal is unknown: never 0%. A PR whose app couldn't be checked never makes
    it unknown by itself (decision 43).
    """
    apps = len(reading.app_prs)
    count = len(reading.agent_prs) + apps
    if count < MIN_AGENT_ACCOUNT_PRS:
        if not apps:
            return unknown_signal(
                "1",
                f"{with_commas(count)} PRs from agent accounts, fewer than the "
                f"{MIN_AGENT_ACCOUNT_PRS} needed",
            )
        return unknown_signal(
            "1",
            f"{with_commas(count)} PRs from agents, fewer than the {MIN_AGENT_ACCOUNT_PRS} "
            f"needed: {from_agent_accounts(len(reading.agent_prs))} and {with_commas(apps)} "
            "opened by an agent app for a person",
        )
    if reading.unread:
        kind = "PRs from agents" if apps else "PRs from agent accounts"
        return unknown_signal(
            "1",
            f"couldn't read reviews on {with_commas(len(reading.unread))} of "
            f"{with_commas(count)} {kind}",
        )
    return rate_signal("1", len(reading.approved), count, HUMAN_REVIEW, reading.not_approved)


def _verification_signal(agent_pulls: list) -> SignalResult:
    """Signal 2, on agent-involved PRs only. Below the minimum of agent-involved PRs, or if checks
    couldn't be read on any of them, the signal is unknown: never 0%.
    """
    count = len(agent_pulls)
    if count < MIN_AGENT_INVOLVED_PRS.value:
        return unknown_signal(
            "2",
            f"{with_commas(count)} agent-involved PRs, fewer than the "
            f"{MIN_AGENT_INVOLVED_PRS.value} needed",
        )
    readings = [(pr.number, checks_passed(pr)) for pr in agent_pulls]
    unknown = [number for number, passed in readings if passed is None]
    if unknown:
        return unknown_signal(
            "2",
            f"couldn't read check runs or commit statuses on {with_commas(len(unknown))} of "
            f"{with_commas(count)} "
            "agent-involved PRs",
        )
    without = tuple(number for number, passed in readings if not passed)
    return rate_signal("2", count - len(without), count, VERIFICATION, without)


def _pr_list(numbers: tuple) -> str:
    listed = ", ".join(f"#{n}" for n in numbers[:MAX_LISTED_PRS])
    more = len(numbers) - MAX_LISTED_PRS
    return listed + (f" and {more} more" if more > 0 else "")


def path_list(paths: tuple) -> str:
    """Files as a finding or the report lists them, in code font, up to MAX_LISTED_PATHS."""
    listed = ", ".join(f"`{p}`" for p in paths[:MAX_LISTED_PATHS])
    more = len(paths) - MAX_LISTED_PATHS
    return listed + (f" and {more} more" if more > 0 else "")


def config_people(reading: AgentConfigReading) -> str:
    """Who wrote or approved changes to agent configuration: names only, no counts."""
    names = _names(reading.people)
    if reading.deleted:
        names += ", and a deleted account, not counted"
    return names


def _agent_config_findings(reading: AgentConfigReading, signal: SignalResult) -> list:
    """Signal 4's one finding for the repository, saying it's shared by every team."""
    changes = len(reading.pr_numbers)
    if changes:
        observation = (
            f"{SHARED_READING} {_count(changes, 'merged PR')} changed agent configuration in the "
            f"window ({_pr_list(reading.pr_numbers)}). People who wrote or approved them: "
            f"{config_people(reading)}."
        )
        if not reading.people:
            observation += " No person wrote or approved these changes: only agents or bots did."
        if signal.status is SignalStatus.UNKNOWN:
            observation += (
                f" Reviews couldn't be read on {with_commas(reading.unread)} of them, so whether "
                f"two or more "
                "people wrote or approved them is unknown, not one person. The signal counts "
                "neither for nor against any team."
            )
            return [
                _finding(
                    "Agent configuration maintained, unknown", observation, AGENT_CONFIG_MAINTAINED
                )
            ]
        observation += (
            " The starting values are a change in the window for Practicing, and at least two "
            "people writing or approving the changes for Sharing."
        )
        return [_finding("Agent configuration maintained", observation, AGENT_CONFIG_MAINTAINED)]
    source = reading.source
    if source.status == "found":
        return [
            _finding(
                "Agent configuration maintained",
                f"{SHARED_READING} Agent configuration is in the repository "
                f"({path_list(source.paths)}), but no merged PR changed it in the window.",
                AGENT_CONFIG_MAINTAINED,
            )
        ]
    if source.status == "missing":
        return [
            _finding(
                "Agent configuration not found in the repository",
                f"{SHARED_READING} None of the paths this scan looks for is in the repository, "
                "and no merged PR changed one in the window. That's unknown, not Exploring: the "
                "team's agents may work from configuration kept outside the repository, or at a "
                "path this scan doesn't know. The signal counts neither for nor against any team.",
                AGENT_CONFIG_OUTSIDE,
            )
        ]
    unread = (
        f"the repository's file list couldn't be read ({source.error})"
        if source.status == "unreadable"
        else "the repository's files weren't read"
    )
    return [
        _finding(
            "Agent configuration maintained, unknown",
            f"{SHARED_READING} No merged PR changed agent configuration in the window, and "
            f"{unread}, so whether the repository holds any is unknown. The signal counts neither "
            "for nor against any team.",
            AGENT_CONFIG_MAINTAINED,
        )
    ]


def _ownership_findings(
    source: CodeownersSource, errors: list, changed: set, unowned: set, days: int
) -> list:
    findings = []
    if source.status == "missing":
        findings.append(
            _finding(
                "No declared ownership",
                "The repository has no CODEOWNERS file, so none of the code changed in the "
                "window has a declared owner.",
                MAX_UNOWNED_FILE_SHARE,
                question=NO_CODEOWNERS_QUESTION.format(days=days),
            )
        )
    if errors:
        lines = "; ".join(f"line {e.line}: `{e.text}` ({e.reason})" for e in errors)
        findings.append(
            _finding(
                "CODEOWNERS lines GitHub ignores",
                f"{with_commas(len(errors))} line(s) of {source.path} can't be read, and GitHub "
                f"ignores "
                f"them: {lines}.",
                MAX_UNOWNED_FILE_SHARE,
                question="Some ownership lines don't take effect. Who looks after that code?",
            )
        )
    if source.status == "found" and changed:
        share = len(unowned) / len(changed)
        if share > MAX_UNOWNED_FILE_SHARE.value:
            findings.append(
                _finding(
                    "Code with no declared owner",
                    f"{with_commas(len(unowned))} of {with_commas(len(changed))} files changed in "
                    f"the window match no "
                    f"CODEOWNERS rule ({share:.0%}; the question is raised above "
                    f"{MAX_UNOWNED_FILE_SHARE.value:.0%}).",
                    MAX_UNOWNED_FILE_SHARE,
                    question=MAX_UNOWNED_FILE_SHARE.question.format(days=days),
                )
            )
    return findings


def _group_findings(group: TeamGroup, pulls: list, agent_pulls: list, days: int) -> list:
    findings = []
    if not group.enough_data:
        findings.append(
            _finding(
                f"Not enough data: {group.name}",
                f"{with_commas(group.pr_count)} merged PRs in the window, fewer than the "
                f"{MIN_MERGED_PRS.value} needed to read a pattern. No level.",
                MIN_MERGED_PRS,
            )
        )
    findings.extend(_human_review_findings(group))
    findings.extend(_verification_findings(group))
    findings.extend(_ci_findings(group))
    tests = next(s for s in group.signals if s.key == "6")
    if tests.status is SignalStatus.ASSESSED:
        observation = (
            f"{with_commas(tests.met)} of {with_commas(tests.total)} merged PRs that change code "
            f"also added or changed "
            f"tests ({tests.met / tests.total:.0%}). The starting values are "
            f"{CHANGES_WITH_TESTS.practicing:.0%} for Practicing and "
            f"{CHANGES_WITH_TESTS.sharing:.0%} for Sharing."
        )
        if tests.without:
            observation += f" Arrived without tests: {_pr_list(tests.without)}."
        findings.append(
            _finding(f"Changes arrive with tests: {group.name}", observation, CHANGES_WITH_TESTS)
        )
    if group.delegation_unknown:
        findings.append(
            _finding(
                f"AI Delegation & Governance unknown, not low: {group.name}",
                f"{with_commas(group.agent_involved_count)} of {with_commas(group.pr_count)} "
                f"merged PRs show declared AI "
                f"involvement, fewer than the {MIN_AGENT_INVOLVED_PRS.value} needed to look at "
                "how agent work is governed. That's unknown, not low: agent work done under a "
                "person's own account often leaves no trace.",
                MIN_AGENT_INVOLVED_PRS,
            )
        )
    findings.append(_comprehension_finding(group, pulls, agent_pulls))
    findings.extend(_ownership_spread_findings(group, days))
    findings.extend(_review_depth_findings(group))
    return findings


def _latest(pulls: list) -> PullRequest | None:
    """The most recently merged PR; the higher number wins a tie."""
    return max(pulls, key=lambda pr: (pr.merged_at, pr.number), default=None)


def _spread_context(group: TeamGroup) -> str:
    """Signal 8's result, as context for the Comprehension finding."""
    signal = next(s for s in group.signals if s.key == "8")
    if not group.areas:
        return "Signal 8, ownership spread: no areas changed in the window."
    if signal.status is not SignalStatus.ASSESSED:
        return f"Signal 8, ownership spread: unknown ({signal.reason})."
    share = (
        f"Signal 8, ownership spread: {with_commas(signal.met)} of {with_commas(signal.total)} "
        f"areas changed in the window "
        f"had two or more people ({signal.met / signal.total:.0%}), "
    )
    if signal.raises_question:
        return (
            share + f"below the starting value of {OWNERSHIP_SPREAD.value:.0%}, so it raises its "
            "question (see Ownership spread)."
        )
    return (
        share + f"at or above the starting value of {OWNERSHIP_SPREAD.value:.0%}, so it raises no "
        "question."
    )


def _quick_share(signal: SignalResult) -> str:
    return (
        f"{with_commas(signal.met)} of {with_commas(signal.total)} merged PRs a person approved "
        f"were quick approvals "
        f"({signal.met / signal.total:.0%})"
    )


def _depth_context(group: TeamGroup) -> str:
    """Signal 10's result, as context for the Comprehension finding."""
    signal = next(s for s in group.signals if s.key == "10")
    if signal.status is not SignalStatus.ASSESSED:
        return f"Signal 10, review depth: unknown ({signal.reason})."
    side = "above" if signal.raises_question else "at or below"
    raised = "raises its question (see Review depth)" if signal.raises_question else "raises none"
    return (
        f"Signal 10, review depth: {_quick_share(signal)}, {side} the starting value of "
        f"{REVIEW_DEPTH.value:.0%}, so it {raised}."
    )


def _review_depth_findings(group: TeamGroup) -> list:
    """Signal 10's finding, for a team with merged PRs. It asks its question only above the
    starting value, and never sets a level.
    """
    if not group.pr_count:
        return []
    signal = next(s for s in group.signals if s.key == "10")
    depth = group.review_depth or ReviewDepth()
    definition = (
        f"A quick approval changed {QUICK_APPROVAL_MIN_LINES} lines or more, was approved by a "
        f"person within {QUICK_APPROVAL_MINUTES} minutes of its last change, and had no comments "
        "from people other than its author."
    )
    before = ""
    if depth.before_last_change:
        numbers = tuple(r.number for r in depth.before_last_change)
        before = (
            f" Approved only before their last change, and left out of both counts: "
            f"{_pr_list(numbers)}."
        )
    if signal.status is SignalStatus.ASSESSED:
        observation = (
            f"{_quick_share(signal)}. {definition} It's a Comprehension question and counts "
            f"toward no level: it raises its question above {REVIEW_DEPTH.value:.0%}."
        )
        if depth.quick:
            observation += f" Quick approvals: {_pr_list(tuple(r.number for r in depth.quick))}."
        question = REVIEW_DEPTH.question
        if not signal.raises_question:
            question = (
                f"None raised: no more than {REVIEW_DEPTH.value:.0%} of reviewed PRs were quick "
                "approvals."
            )
        return [
            _finding(f"Review depth: {group.name}", observation + before, REVIEW_DEPTH, question)
        ]
    if signal.reason in (NO_APPROVAL, NO_APPROVAL_AFTER):
        observation = (
            f"There's nothing to read: {signal.reason}. The signal counts neither for nor "
            "against the team."
        )
    else:
        observation = (
            f"Some of what's needed couldn't be read ({signal.reason}), so how many large "
            "changes were approved without comment is unknown, not none. The signal counts "
            "neither for nor against the team."
        )
    return [
        _finding(
            f"Review depth, unknown: {group.name}",
            observation + before,
            REVIEW_DEPTH,
        )
    ]


def _comprehension_finding(group: TeamGroup, pulls: list, agent_pulls: list) -> Finding:
    """One per team: the layer questions, anchored on a recent agent-involved PR, with signal 8's
    result as context. It never gives Comprehension a level (decision 32).
    """
    observation = (
        "Comprehension is to be confirmed in conversation: the scan never sets its level, and it "
        "counts neither for nor against the team."
    )
    anchor = _latest(agent_pulls)
    if anchor is not None:
        observation += f" A recent agent-involved PR to anchor the conversation: #{anchor.number}."
    else:
        anchor = _latest(pulls)
        if anchor is not None:
            observation += (
                " The team's merged PRs in the window show no declared AI involvement, so the "
                f"most recent one anchors the conversation: #{anchor.number}."
            )
        else:
            observation += " No merged PR in the window to anchor the conversation."
    observation += " " + _spread_context(group) + " " + _depth_context(group)
    question = COMPREHENSION.question
    if anchor is not None:
        question = f"Take #{anchor.number}. {question}"
    return _finding(f"Comprehension: {group.name}", observation, COMPREHENSION, question)


def _human_review_findings(group: TeamGroup) -> list:
    """Signal 1's finding. None when AI Delegation & Governance itself is unknown: the delegation
    finding covers that. Agent work under a person's own account is reported, never counted.
    """
    if group.delegation_unknown:
        return []
    signal = next(s for s in group.signals if s.key == "1")
    reading = group.agent_review or AgentReview()
    if signal.status is SignalStatus.ASSESSED:
        share = f"{with_commas(signal.met)} of {with_commas(signal.total)}"
        percent = f"{signal.met / signal.total:.0%}"
        if reading.app_prs:
            observation = (
                f"A person approved {share} PRs from agents before the merge ({percent}): "
                f"{from_agent_accounts(len(reading.agent_prs))} and "
                f"{with_commas(len(reading.app_prs))} opened by an agent app for a person."
            )
        else:
            observation = (
                f"A person approved {share} PRs from agent accounts before the merge ({percent})."
            )
        observation += (
            f" The starting values are {HUMAN_REVIEW.practicing:.0%} for Practicing and "
            f"{HUMAN_REVIEW.sharing:.0%} for Sharing."
        )
        if signal.without:
            observation += f" Merged without a person's approval: {_pr_list(signal.without)}."
        if reading.changed_after:
            observation += (
                " Changed after the last approval, still counted as approved: "
                f"{_pr_list(reading.changed_after)}."
            )
        if reading.cant_tell:
            observation += (
                " Whether these changed after the last approval can't be told: "
                f"{_pr_list(reading.cant_tell)}."
            )
        title, question = f"Human review of agent work: {group.name}", None
    else:
        observation = (
            f"Whether a person approves agent work before it's merged is unknown, not low "
            f"({signal.reason}). The signal counts neither for nor against the team."
        )
        title = f"Human review of agent work, unknown: {group.name}"
        question = HUMAN_REVIEW_UNKNOWN_QUESTION
    if reading.person_prs:
        observation += (
            f" Agent-involved PRs people opened, which never count: "
            f"{with_commas(len(reading.person_prs))}; approved by someone other than the author: "
            + (
                "unknown, reviews couldn't be read on some"
                if reading.person_unread
                else with_commas(reading.second_person)
            )
            + "."
        )
    observation += _agent_app_notes(reading)
    return [_finding(title, observation, HUMAN_REVIEW, question)]


def _agent_app_notes(reading: AgentReview) -> str:
    """Signal 1's finding: on what basis the agent app's PRs count or don't, and how many PRs
    couldn't be checked for an app (decision 43).
    """
    roster = reading.basis == "roster"
    notes = ""
    if reading.app_prs:
        notes += " Someone else could approve the app's PRs: " + (
            "the roster lists others on this team."
            if roster
            else "someone other than their author, with access to the repository, approved a PR "
            "in the window."
        )
    if reading.alone_prs:
        notes += (
            " PRs an agent app opened for a person, not counted because no one else could "
            "approve them ("
            + (
                "the roster lists no one else on this team"
                if roster
                else "no one else with access to the repository approved a PR in the window"
            )
            + f"): {with_commas(len(reading.alone_prs))}."
        )
    if reading.apps_unchecked:
        notes += (
            " PRs people authored that couldn't be checked for an agent app: "
            f"{with_commas(reading.apps_unchecked)} of {with_commas(reading.person_authored)}."
        )
    return notes


def _verification_findings(group: TeamGroup) -> list:
    """Signal 2's finding. None below the minimum: the delegation finding covers that."""
    signal = next(s for s in group.signals if s.key == "2")
    if signal.status is SignalStatus.ASSESSED:
        observation = (
            f"Checks ran and passed before the merge on {with_commas(signal.met)} of "
            f"{with_commas(signal.total)} "
            f"agent-involved PRs ({signal.met / signal.total:.0%}), on the final commit. The "
            f"starting values are {VERIFICATION.practicing:.0%} for Practicing and "
            f"{VERIFICATION.sharing:.0%} for Sharing."
        )
        if signal.without:
            observation += (
                f" Merged without checks passing: {_pr_list(signal.without)}. Verification "
                "outside GitHub reads as not verified, so ask how these were checked."
            )
        return [_finding(f"Verification of agent work: {group.name}", observation, VERIFICATION)]
    if group.agent_involved_count >= MIN_AGENT_INVOLVED_PRS.value:
        return [
            _finding(
                f"Verification of agent work, unknown: {group.name}",
                f"Check runs or commit statuses couldn't be read ({signal.reason}), so whether "
                "agent work was verified is unknown, not low. Reading them needs permission to "
                "read checks. The signal counts neither for nor against the team.",
                VERIFICATION,
            )
        ]
    return []


def _ci_findings(group: TeamGroup) -> list:
    ci = next(s for s in group.signals if s.key == "5a")
    if ci.status is SignalStatus.ASSESSED:
        observation = (
            f"CI ran before the merge on {with_commas(ci.met)} of {with_commas(ci.total)} merged "
            f"PRs "
            f"({ci.met / ci.total:.0%}): at least one check run or commit status on the final "
            f"commit. The starting values are {CI_RAN.practicing:.0%} for Practicing and "
            f"{CI_RAN.sharing:.0%} for Sharing."
        )
        if ci.without:
            observation += (
                f" CI didn't run on: {_pr_list(ci.without)}. CI that reports somewhere other "
                "than GitHub reads as CI didn't run, so ask where these were checked."
            )
        return [_finding(f"CI ran on merged PRs: {group.name}", observation, CI_RAN)]
    if ci.status is SignalStatus.UNKNOWN and group.pr_count:
        return [
            _finding(
                f"CI ran on merged PRs, unknown: {group.name}",
                f"Check runs or commit statuses couldn't be read ({ci.reason}), so whether CI "
                "ran is unknown, not low. Reading them needs permission to read checks. The "
                "signal counts neither for nor against the team.",
                CI_RAN,
            )
        ]
    return []


def area_label(area: AreaPeople) -> str:
    """An area's name as shown: a path in code font; the root area as plain words."""
    return area.area if area.area == ROOT_AREA else f"`{area.area}`"


def area_people(area: AreaPeople) -> str:
    """Who was counted in an area, as the report and findings show it: names only, no counts."""
    names = ", ".join(f"`{name}`" for name in area.people)
    if area.deleted:
        names = f"{names}, a deleted account" if names else "none (a deleted account)"
    names = names or "none"
    if not area.complete:
        names += " (reviews on some of its PRs couldn't be read)"
    return names


def _ownership_spread_findings(group: TeamGroup, days: int) -> list:
    """Signal 8's finding, for a team that changed at least one area. It asks its question only
    below the starting value, and never sets a level.
    """
    if not group.areas:
        return []
    signal = next(s for s in group.signals if s.key == "8")
    if signal.status is SignalStatus.ASSESSED:
        observation = (
            f"{with_commas(signal.met)} of {with_commas(signal.total)} areas changed in the window "
            f"had two or more people "
            f"({signal.met / signal.total:.0%}), counting the authors and reviewers of merged "
            f"PRs. It's a Comprehension question and counts toward no level: it raises its "
            f"question below {OWNERSHIP_SPREAD.value:.0%}."
        )
        below = [a for a in group.areas if len(a.people) < MIN_PEOPLE_PER_AREA]
        if below:
            listed = "; ".join(f"{area_label(a)} ({area_people(a)})" for a in below)
            observation += f" Areas with fewer than two people: {listed}."
        question = OWNERSHIP_SPREAD.question.format(days=days)
        if not signal.raises_question:
            question = (
                f"None raised: at least {OWNERSHIP_SPREAD.value:.0%} of areas changed in the "
                "window had two or more people."
            )
        return [
            _finding(f"Ownership spread: {group.name}", observation, OWNERSHIP_SPREAD, question)
        ]
    return [
        _finding(
            f"Ownership spread, unknown: {group.name}",
            f"Reviews couldn't be read ({signal.reason}), so how many people worked on some "
            "areas is unknown, not one person. The signal counts neither for nor against the "
            "team.",
            OWNERSHIP_SPREAD,
            OWNERSHIP_SPREAD.question.format(days=days),
        )
    ]
