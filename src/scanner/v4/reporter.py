"""Markdown for the v4 skeleton report. Formatting only, no assessment logic."""

from collections.abc import Iterable

from scanner.v4.models import SkeletonAssessment

_REASONS = {
    "agent_author": "authored by an agent account",
    "co_author_trailer": "AI co-author trailer",
    "tool_in_subject": "AI tool named in a commit subject",
}


def _names(names: Iterable[str]) -> str:
    return ", ".join(f"`{n}`" for n in sorted(names)) if names else "none"


def render(result: SkeletonAssessment) -> str:
    """The whole report as markdown."""
    lists = result.account_lists
    built_in = lists.agent_accounts - lists.configured_agent_accounts
    out = [
        f"# Aints v4 scan (preview): {result.repository}",
        "",
        f"Merged pull requests from {result.window_start.date()} to {result.window_end.date()}.",
        "",
        "**No level yet.** This version of the scanner reports who and what it counted, and "
        "the questions that raises. Levels come in a later version.",
        "",
        "Every finding below is a hypothesis to test with the team, not a verdict.",
        "",
        "## Who was counted",
        "",
        f"- **Counted as people:** {_names(result.people)}",
        f"- **Agent accounts:** {_names(result.agents)}",
        f"- **Other bots:** {_names(result.bots)}",
        "",
        "People are the authors of merged pull requests. Agents and bots are never counted as "
        "people. If an agent or other automation appears among the people, add it to the "
        "configuration.",
        "",
        f"Agent accounts from the configuration: {_names(lists.configured_agent_accounts)}. "
        f"Built in: {_names(built_in)}. Other machine accounts from the configuration: "
        f"{_names(lists.machine_accounts)}.",
        "",
        "## Teams",
        "",
        "| Owner (from CODEOWNERS) | Merged PRs | Enough data? | With declared AI involvement "
        "| AI Delegation & Governance |",
        "|---|---|---|---|---|",
    ]
    for group in result.groups:
        enough = "yes" if group.enough_data else "not enough data"
        delegation = (
            "unknown, not low"
            if group.delegation_unknown
            else "enough to assess; not yet checked by this version"
        )
        out.append(
            f"| {group.name} | {group.pr_count} | {enough} | {group.agent_involved_count} "
            f"| {delegation} |"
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
