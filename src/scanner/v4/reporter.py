"""Markdown for the v4 preview report. Formatting only, no assessment logic."""

from collections.abc import Iterable

from scanner.v4.assessment import SHARED_READING, area_label, area_people, path_list
from scanner.v4.config import CONFIG_PATTERNS, DOCS_PATTERNS
from scanner.v4.levels import COUNTING_SIGNALS
from scanner.v4.models import Level, SignalStatus, SkeletonAssessment, TeamGroup, TeamLevel

# Comprehension is set only in conversation (decision 32): the report never shows it as a level.
TO_BE_CONFIRMED = "to be confirmed in conversation"

_REASONS = {
    "agent_author": "authored by an agent account",
    "co_author_trailer": "AI co-author trailer",
    "tool_in_subject": "AI tool named in a commit subject",
}


def _names(names: Iterable[str]) -> str:
    return ", ".join(f"`{n}`" for n in sorted(names)) if names else "none"


def _patterns(patterns: Iterable[str]) -> str:
    return ", ".join(f"`{p}`" for p in patterns) if patterns else "none"


def _level_name(level: Level | None) -> str:
    return f"{level.name.title()} (provisional)" if level else "unknown"


def _level(team: TeamLevel | None) -> str:
    """A level as the report shows it: always provisional, never confirmed."""
    if team is None:
        return "no level"
    if team.level is None:
        return f"no level: {team.no_level_reason}"
    return _level_name(team.level)


def _signal(key: str, signals: dict) -> str:
    result = signals[key]
    text = f"{key}. {result.name}"
    if result.total:
        text += f" ({result.met} of {result.total}, {result.met / result.total:.0%})"
    elif result.reason:
        text += f" ({result.reason})"
    elif result.detail:
        text += f" ({result.detail})"
    return text


def _comprehension(signals: dict) -> str:
    """The Comprehension line: never a level, only the questions its signals raised."""
    spread = signals["8"]
    raised = _signal("8", signals) if spread.raises_question else "none"
    text = f"{TO_BE_CONFIRMED}; it counts neither way. Questions its signals raised: {raised}."
    if spread.status is SignalStatus.UNKNOWN:
        text += f" Unknown: {_signal('8', signals)}."
    return text


def _before_sharing(team: TeamLevel, signals: dict) -> str:
    """What's still to answer before a provisional Sharing can be confirmed: Comprehension first,
    then each unknown signal (METHODOLOGY.md, Unknowns and Sharing).
    """
    unknown = "; ".join(f"{k}. {signals[k].name}" for k in team.unknown)
    return f"Comprehension, then: {unknown}." if unknown else "Comprehension."


def _level_section(group: TeamGroup) -> list:
    team = group.level
    if team is None:
        return []
    signals = {s.key: s for s in group.signals}
    level = _level(team)
    if team.upper_limit:
        level += ": based on the signals built so far; signals not yet built could lower it"
    assessed = "; ".join(_signal(k, signals) for k in team.assessed) or "none"
    out = [
        f"### {group.name}",
        "",
        f"- **Level:** {level}.",
        f"- **Assessed on {len(team.assessed)} of {len(COUNTING_SIGNALS)} counting signals:** "
        f"{assessed}.",
    ]
    if team.unknown:
        unknown = "; ".join(_signal(k, signals) for k in team.unknown)
        out.append(f"- **Unknown, to ask about in the conversation:** {unknown}.")
    if team.not_built:
        names = "; ".join(f"{k}. {signals[k].name}" for k in team.not_built)
        out.append(f"- **Not yet checked by this version:** {names}.")
    if team.delegation_unknown_reason:
        reason = team.delegation_unknown_reason
        out.append(
            f"- **AI Delegation & Governance:** unknown, not low ({reason}). The level rests on "
            "Engineering Practices."
        )
    else:
        out.append(f"- **AI Delegation & Governance:** {_level_name(team.delegation)}.")
    out += [
        f"- **Engineering Practices:** {_level_name(team.engineering)}.",
        f"- **Comprehension:** {_comprehension(signals)}",
    ]
    if team.level is Level.SHARING:
        out.append(f"- **Before Sharing can be confirmed:** {_before_sharing(team, signals)}")
    out.append("")
    return out


def _areas_section(result: SkeletonAssessment) -> list:
    """Each team's areas, with the names of the people counted there (signal 8). No counts."""
    out = [
        "## People per area (signal 8)",
        "",
        "An area is a path named in CODEOWNERS, or a top-level folder where no CODEOWNERS rule "
        "names an owner; files at the root form one area. People are the authors of merged PRs "
        "that changed files there, and everyone who submitted a review on them. Agents, bots and "
        "deleted accounts never count. If an agent or other automation appears here, add it to "
        "the configuration.",
        "",
    ]
    for group in result.groups:
        if not group.areas:
            continue
        out += [f"### {group.name}", ""]
        out += [f"- {area_label(area)}: {area_people(area)}" for area in group.areas]
        out.append("")
    return out


def _agent_config_section(result: SkeletonAssessment) -> list:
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
    people = ", ".join(f"`{n}`" for n in reading.people) or "none"
    if reading.deleted:
        people += ", and a deleted account, not counted"
    if not reading.complete:
        people += " (reviews on some of these PRs couldn't be read)"
    return [
        "## How agent configuration was found (signal 4)",
        "",
        f"{SHARED_READING} Agent configuration is any file matching these patterns. A merged PR "
        "changed it if it added, changed or removed one. People are the authors of those PRs and "
        "everyone who approved one. Agents, bots and deleted accounts never count.",
        "",
        f"- **Built in:** {_patterns(patterns.builtin)}",
        f"- **Added by the configuration:** {_patterns(patterns.configured)}",
        f"- **Found in the repository (default branch, now):** {found}",
        f"- **Merged PRs that changed it:** {prs}",
        f"- **People who wrote or approved them:** {people}",
        "",
        "If your agents work from files at other paths, they read as never changed. Add the paths "
        "as `agent_config_patterns` in the configuration.",
        "",
    ]


def render(result: SkeletonAssessment) -> str:
    """The whole report as markdown."""
    lists = result.account_lists
    built_in = lists.agent_accounts - lists.configured_agent_accounts
    out = [
        f"# Aints v4 scan (preview): {result.repository}",
        "",
        f"Merged pull requests from {result.window_start.date()} to {result.window_end.date()}.",
        "",
        "**Every level in this report is provisional:** a hypothesis for the conversation with "
        "the team, and the scan never confirms one. Only part of the v4 design is built so far, "
        "so each level rests on the signals this version checks. See Levels below.",
        "",
        "Every finding below is a hypothesis to test with the team, not a verdict.",
        "",
        "## Who was counted",
        "",
        f"- **Counted as people:** {_names(result.people)}",
        f"- **Agent accounts:** {_names(result.agents)}",
        f"- **Other bots:** {_names(result.bots)}",
    ]
    if result.deleted_accounts:
        out.append("- **Deleted accounts, not counted as people:** a deleted account")
    out += [
        "",
        "People are the authors and reviewers of merged pull requests. Agents and bots are "
        "never counted as people. If an agent or other automation appears among the people, add "
        "it to the configuration.",
        "",
        f"Agent accounts from the configuration: {_names(lists.configured_agent_accounts)}. "
        f"Built in: {_names(built_in)}. Other machine accounts from the configuration: "
        f"{_names(lists.machine_accounts)}.",
        "",
        "## Teams",
        "",
        "| Owner (from CODEOWNERS) | Merged PRs | Enough data? | With declared AI involvement "
        "| AI Delegation & Governance | Comprehension | Level |",
        "|---|---|---|---|---|---|---|",
    ]
    for group in result.groups:
        enough = "yes" if group.enough_data else "not enough data"
        delegation = "unknown, not low"
        if group.level is not None and group.level.delegation is not None:
            delegation = _level_name(group.level.delegation)
        out.append(
            f"| {group.name} | {group.pr_count} | {enough} | {group.agent_involved_count} "
            f"| {delegation} | {TO_BE_CONFIRMED} | {_level(group.level)} |"
        )
    out.append("")
    if result.bot_pr_count:
        out += [f"Merged PRs from bots, left out of these counts: {result.bot_pr_count}.", ""]
    for group in result.groups:
        if group.involvement_counts:
            how = "; ".join(
                f"{_REASONS[key]}: {count}"
                for key, count in sorted(group.involvement_counts.items())
            )
            out += [f"How AI involvement was declared ({group.name}): {how}.", ""]

    out += [
        "## Levels",
        "",
        "Within each dimension, the lowest signal sets the level; the team's level is the lowest "
        "of AI Delegation & Governance, Engineering Practices and Comprehension. Comprehension is "
        "set only in conversation: in every scan it's to be confirmed, and counts neither way, so "
        "the level shown rests on the other two. Its signals only raise questions. Unknown "
        "signals count neither way. Sharing needs every Sharing condition, so while any counting "
        "signal is not yet checked by this version, the highest level shown is Practicing.",
        "",
    ]
    for group in result.groups:
        out += _level_section(group)

    patterns = result.test_patterns
    out += [
        "## How test files were found (signal 6)",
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
        "",
    ]
    out += _agent_config_section(result)
    out += _areas_section(result)

    out += ["## Findings", ""]
    for finding in result.findings:
        out += [
            f"### {finding.title}",
            "",
            f"- **Observation:** {finding.observation}",
            f"- **Hypothesis:** {finding.hypothesis}",
            f"- **What would prove it wrong:** {finding.would_prove_wrong}",
            f"- **Question for the conversation:** {finding.question}",
            "",
        ]

    out += ["## What this scan can't see", "", "Reported as unknown, never as absent.", ""]
    out += [f"- {item}" for item in result.cant_see]
    out += [
        "",
        "## Not yet checked by this version",
        "",
        "Part of the v4 design, but not built into the scanner yet. Not unknown: just not "
        "looked at.",
        "",
    ]
    out += [f"- {item}" for item in result.not_yet_checked]
    out.append("")
    return "\n".join(out)
