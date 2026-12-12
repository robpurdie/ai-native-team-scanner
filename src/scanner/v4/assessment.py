"""Builds the v4 skeleton assessment: teams, enough data, declared involvement, findings.

No levels: those come later (issue #29). Thresholds come from thresholds.py only.
"""

from collections.abc import Iterable

from scanner.models import ObservationWindow
from scanner.v4.codeowners import owners_for, parse_codeowners
from scanner.v4.detectors import agent_involvement, classify_account
from scanner.v4.models import (
    AccountKind,
    AccountLists,
    CodeownersSource,
    Finding,
    PullRequest,
    SkeletonAssessment,
    TeamGroup,
    Threshold,
)
from scanner.v4.thresholds import (
    BOT_PULL_REQUESTS,
    MAX_UNOWNED_FILE_SHARE,
    MIN_AGENT_INVOLVED_PRS,
    MIN_MERGED_PRS,
    PEOPLE_AND_BOTS,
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
    "Signal 2: Verification of agent work",
    "Signal 3: Controls that stop agents weakening checks",
    "Signal 4: Agent configuration maintained",
    "Signal 5: Discipline built into tooling",
    "Signal 6: Changes arrive with tests",
    "Signal 7: Tests weakened alongside code",
    "Signal 8: Ownership spread",
    "Signal 9: Changes small enough to understand",
    "Signal 10: Review depth relative to size",
    "Signal 11: Context kept current",
    "Signal 12: Rework of agent changes",
    "Signal 13: Intent written down",
    "System signals S1 to S4",
    "Levels, and the record of the conversation with the team",
]


def _finding(
    title: str, observation: str, threshold: Threshold, question: str | None = None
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
) -> SkeletonAssessment:
    """Assess one repository's merged PRs in the window. Reports no level."""
    kinds = {pr.author: classify_account(pr.author, pr.author_is_bot, lists) for pr in pulls}
    people = sorted({a for a, k in kinds.items() if k is AccountKind.PERSON})
    agents = sorted({a for a, k in kinds.items() if k is AccountKind.AGENT})
    bots = sorted({a for a, k in kinds.items() if k is AccountKind.BOT})
    counted = [pr for pr in pulls if kinds[pr.author] is not AccountKind.BOT]
    bot_prs = [pr for pr in pulls if kinds[pr.author] is AccountKind.BOT]

    rules, errors = parse_codeowners(source.text) if source.status == "found" else ([], [])
    groups: dict = {}
    changed, unowned = set(), set()
    for pr in counted:
        names, pr_unowned = _group_names(pr, source, rules)
        changed.update(pr.files)
        unowned.update(pr_unowned)
        reasons = agent_involvement(pr, kinds[pr.author])
        for name in names:
            group = groups.setdefault(name, TeamGroup(name=name))
            group.pr_numbers.append(pr.number)
            if reasons:
                group.agent_involved_count += 1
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
        findings.extend(_group_findings(group))

    cant_see = list(CANT_SEE)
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
    )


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
