"""Builds the v4 assessment: teams, enough data, declared involvement, signals 2, 5a and 6,
findings, and each team's provisional level. Thresholds come from thresholds.py only.
"""

from collections.abc import Iterable

from scanner.models import ObservationWindow
from scanner.v4.codeowners import owners_for, parse_codeowners
from scanner.v4.config import BUILTIN_TEST_PATTERNS
from scanner.v4.detectors import (
    agent_involvement,
    arrives_with_tests,
    changes_code,
    checks_passed,
    ci_ran,
    classify_account,
)
from scanner.v4.levels import COUNTING_SIGNALS, not_built, rate_signal, team_level, unknown_signal
from scanner.v4.models import (
    AccountKind,
    AccountLists,
    CodeownersSource,
    Finding,
    LevelThreshold,
    PullRequest,
    SignalResult,
    SignalStatus,
    SkeletonAssessment,
    TeamGroup,
    TestFilePatterns,
    Threshold,
)
from scanner.v4.thresholds import (
    BOT_PULL_REQUESTS,
    CHANGES_WITH_TESTS,
    CI_RAN,
    MAX_UNOWNED_FILE_SHARE,
    MIN_AGENT_INVOLVED_PRS,
    MIN_MERGED_PRS,
    PEOPLE_AND_BOTS,
    VERIFICATION,
)

NO_DECLARED_OWNER = "No declared owner"
OWNERSHIP_UNKNOWN = "Ownership unknown (CODEOWNERS couldn't be read)"

# What read access can't see, for the checks this version makes (SIGNALS.md, "What read access
# can't see"). Different from NOT_YET_CHECKED: these stay unknown however the scanner improves.
CANT_SEE = [
    "Agent work done under a person's own account, with no co-author trailer or tool name: "
    "nothing in the repository declares it, so it isn't counted as agent-involved.",
    "Machine accounts that look like people: unless they're on the configured list, GitHub "
    "can't tell them apart, so check who was counted as people.",
]

# Built into the v4 design but not into this version. Not unknown: just not checked yet.
NOT_YET_CHECKED = [
    "Issues assigned to agents (declared AI involvement)",
    "GitHub team membership, and whether a named owning team worked on its code in the window "
    "(team grouping)",
    "Signal 1: Human review of agent work",
    "Signal 3: Controls that stop agents weakening checks",
    "Signal 4: Agent configuration maintained",
    "Signal 5b: Checks required before merging",
    "Signal 5c: Changes arrive through PRs",
    "Signal 7: Tests weakened alongside code",
    "Signal 8: Ownership spread",
    "Signal 9: Changes small enough to understand",
    "Signal 10: Review depth relative to size",
    "Signal 11: Context kept current",
    "Signal 12: Rework of agent changes",
    "Signal 13: Intent written down",
    "System signals S1 to S4",
    "The record of the conversation with the team, which is how a provisional level is "
    "confirmed or changed",
]

# How many PR numbers a finding lists before saying how many more there are.
MAX_LISTED_PRS = 20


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
    )


def _names(names: Iterable[str]) -> str:
    return ", ".join(sorted(names)) if names else "none"


def _group_names(pr: PullRequest, source: CodeownersSource, rules: list) -> tuple:
    if source.status == "unreadable":
        return (OWNERSHIP_UNKNOWN,), []
    names, unowned = [], []
    for path in pr.files:
        owners = owners_for(path, rules) if source.status == "found" else None
        if owners is None:
            unowned.append(path)
            name = NO_DECLARED_OWNER
        else:
            name = " ".join(owners)
        if name not in names:
            names.append(name)
    return tuple(names or [NO_DECLARED_OWNER]), unowned


def assess(
    repository: str,
    window: ObservationWindow,
    pulls: list,
    source: CodeownersSource,
    lists: AccountLists,
    test_patterns: TestFilePatterns | None = None,
) -> SkeletonAssessment:
    """Assess one repository's merged PRs in the window, with each team's provisional level."""
    patterns = test_patterns or TestFilePatterns(builtin=BUILTIN_TEST_PATTERNS)
    kinds = {pr.author: classify_account(pr.author, pr.author_is_bot, lists) for pr in pulls}
    people = sorted({a for a, k in kinds.items() if k is AccountKind.PERSON})
    agents = sorted({a for a, k in kinds.items() if k is AccountKind.AGENT})
    bots = sorted({a for a, k in kinds.items() if k is AccountKind.BOT})
    counted = [pr for pr in pulls if kinds[pr.author] is not AccountKind.BOT]
    bot_prs = [pr for pr in pulls if kinds[pr.author] is AccountKind.BOT]

    rules, errors = parse_codeowners(source.text) if source.status == "found" else ([], [])
    groups: dict = {}
    group_prs: dict = {}
    group_agent_prs: dict = {}
    changed, unowned = set(), set()
    for pr in counted:
        names, pr_unowned = _group_names(pr, source, rules)
        changed.update(pr.files)
        unowned.update(pr_unowned)
        reasons = agent_involvement(pr, kinds[pr.author])
        for name in names:
            group = groups.setdefault(name, TeamGroup(name=name))
            group.pr_numbers.append(pr.number)
            group_prs.setdefault(name, []).append(pr)
            if reasons:
                group.agent_involved_count += 1
                group_agent_prs.setdefault(name, []).append(pr)
            for reason in reasons:
                key = reason.value
                group.involvement_counts[key] = group.involvement_counts.get(key, 0) + 1
    if not groups:
        default = OWNERSHIP_UNKNOWN if source.status == "unreadable" else NO_DECLARED_OWNER
        groups[default] = TeamGroup(name=default)

    findings = [
        _finding(
            "Who was counted as people",
            f"Counted as people (authors of merged PRs): {_names(people)}. "
            f"Agent accounts: {_names(agents)}. Other bots: {_names(bots)}.",
            PEOPLE_AND_BOTS,
        )
    ]
    if bot_prs:
        findings.append(
            _finding(
                "Pull requests from bots",
                f"{len(bot_prs)} merged PRs came from bots that aren't agents "
                f"({_names({pr.author for pr in bot_prs})}). They're left out of every count "
                "and rate below.",
                BOT_PULL_REQUESTS,
            )
        )
    findings.extend(_ownership_findings(source, errors, changed, unowned))

    ordered = sorted(groups.values(), key=lambda g: (g.name == NO_DECLARED_OWNER, g.name))
    for group in ordered:
        group.enough_data = group.pr_count >= MIN_MERGED_PRS.value
        group.delegation_unknown = group.agent_involved_count < MIN_AGENT_INVOLVED_PRS.value
        group.signals = _signals(
            group_prs.get(group.name, []), group_agent_prs.get(group.name, []), patterns
        )
        group.level = team_level(group.signals, group.enough_data, group.agent_involved_count)
        findings.extend(_group_findings(group))

    cant_see = list(CANT_SEE)
    ci_unread = [pr for pr in counted if pr.ci_unread]
    if ci_unread:
        sources = sorted({name for pr in ci_unread for name in pr.ci_unread})
        cant_see.append(
            f"CI results ({' and '.join(sources)}, for signals 2 and 5a): they couldn't be read "
            f"on {len(ci_unread)} merged PRs. Reading them needs permission to read checks. "
            "Where nothing else showed that CI ran, or that a check failed, the reading is "
            "unknown, not absent."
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
        groups=ordered,
        findings=findings,
        cant_see=cant_see,
        not_yet_checked=list(NOT_YET_CHECKED),
        test_patterns=patterns,
    )


def _signals(pulls: list, agent_pulls: list, patterns: TestFilePatterns) -> list:
    """Every counting signal for one team: 2, 5a and 6 are read, the rest aren't built yet."""
    code = [pr for pr in pulls if changes_code(pr, patterns)]
    without = tuple(pr.number for pr in code if not arrives_with_tests(pr, patterns))
    built = {
        "2": _verification_signal(agent_pulls),
        "5a": _ci_signal(pulls),
        "6": rate_signal("6", len(code) - len(without), len(code), CHANGES_WITH_TESTS, without),
    }
    return [built.get(key) or not_built(key) for key, _, _ in COUNTING_SIGNALS]


def _ci_signal(pulls: list) -> SignalResult:
    """Signal 5a. If CI couldn't be read on any PR, the signal is unknown: never 0%."""
    readings = [(pr.number, ci_ran(pr)) for pr in pulls]
    unknown = [number for number, ran in readings if ran is None]
    if unknown:
        return unknown_signal(
            "5a",
            f"couldn't read check runs or commit statuses on {len(unknown)} of {len(pulls)} "
            "merged PRs",
        )
    without = tuple(number for number, ran in readings if not ran)
    return rate_signal("5a", len(pulls) - len(without), len(pulls), CI_RAN, without)


def _verification_signal(agent_pulls: list) -> SignalResult:
    """Signal 2, on agent-involved PRs only. Below the minimum of agent-involved PRs, or if checks
    couldn't be read on any of them, the signal is unknown: never 0%.
    """
    count = len(agent_pulls)
    if count < MIN_AGENT_INVOLVED_PRS.value:
        return unknown_signal(
            "2",
            f"{count} agent-involved PRs, fewer than the {MIN_AGENT_INVOLVED_PRS.value} needed",
        )
    readings = [(pr.number, checks_passed(pr)) for pr in agent_pulls]
    unknown = [number for number, passed in readings if passed is None]
    if unknown:
        return unknown_signal(
            "2",
            f"couldn't read check runs or commit statuses on {len(unknown)} of {count} "
            "agent-involved PRs",
        )
    without = tuple(number for number, passed in readings if not passed)
    return rate_signal("2", count - len(without), count, VERIFICATION, without)


def _pr_list(numbers: tuple) -> str:
    listed = ", ".join(f"#{n}" for n in numbers[:MAX_LISTED_PRS])
    more = len(numbers) - MAX_LISTED_PRS
    return listed + (f" and {more} more" if more > 0 else "")


def _ownership_findings(source: CodeownersSource, errors: list, changed: set, unowned: set) -> list:
    findings = []
    if source.status == "missing":
        findings.append(
            _finding(
                "No declared ownership",
                "The repository has no CODEOWNERS file, so none of the code changed in the "
                "window has a declared owner. Its work is read as one group.",
                MAX_UNOWNED_FILE_SHARE,
            )
        )
    if errors:
        lines = "; ".join(f"line {e.line}: `{e.text}` ({e.reason})" for e in errors)
        findings.append(
            _finding(
                "CODEOWNERS lines GitHub ignores",
                f"{len(errors)} line(s) of {source.path} can't be read, and GitHub ignores "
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
                    f"{len(unowned)} of {len(changed)} files changed in the window match no "
                    f"CODEOWNERS rule ({share:.0%}; the question is raised above "
                    f"{MAX_UNOWNED_FILE_SHARE.value:.0%}).",
                    MAX_UNOWNED_FILE_SHARE,
                )
            )
    return findings


def _group_findings(group: TeamGroup) -> list:
    findings = []
    if not group.enough_data:
        findings.append(
            _finding(
                f"Not enough data: {group.name}",
                f"{group.pr_count} merged PRs in the window, fewer than the "
                f"{MIN_MERGED_PRS.value} needed to read a pattern. No level.",
                MIN_MERGED_PRS,
            )
        )
    findings.extend(_verification_findings(group))
    findings.extend(_ci_findings(group))
    tests = next(s for s in group.signals if s.key == "6")
    if tests.status is SignalStatus.ASSESSED:
        observation = (
            f"{tests.met} of {tests.total} merged PRs that change code also added or changed "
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
                f"{group.agent_involved_count} of {group.pr_count} merged PRs show declared AI "
                f"involvement, fewer than the {MIN_AGENT_INVOLVED_PRS.value} needed to look at "
                "how agent work is governed. That's unknown, not low: agent work done under a "
                "person's own account often leaves no trace.",
                MIN_AGENT_INVOLVED_PRS,
            )
        )
    return findings


def _verification_findings(group: TeamGroup) -> list:
    """Signal 2's finding. None below the minimum: the delegation finding covers that."""
    signal = next(s for s in group.signals if s.key == "2")
    if signal.status is SignalStatus.ASSESSED:
        observation = (
            f"Checks ran and passed before the merge on {signal.met} of {signal.total} "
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
            f"CI ran before the merge on {ci.met} of {ci.total} merged PRs "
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
