"""The v4 level rules. Scoring only: no detection, no reporting.

Within a dimension the lowest signal sets the level; across dimensions the lower one does
(METHODOLOGY.md, "From signals to a level"). Unknown signals count neither way. Signals not built
yet also count neither way, except that they cap the level at Practicing: Sharing needs every
Sharing condition, and one that isn't checked yet isn't met. Every level is provisional; nothing
here can confirm one.
"""

from scanner.v4.models import (
    DELEGATION,
    ENGINEERING,
    Level,
    LevelThreshold,
    SignalResult,
    SignalStatus,
    TeamLevel,
)
from scanner.v4.thresholds import MIN_AGENT_INVOLVED_PRS

# The ten signals that count toward a level, from METHODOLOGY.md's table of conditions.
COUNTING_SIGNALS = (
    ("1", "Human review of agent work", DELEGATION),
    ("2", "Verification of agent work", DELEGATION),
    ("3", "Controls that stop agents weakening checks", DELEGATION),
    ("4", "Agent configuration maintained", DELEGATION),
    ("5a", "CI ran on merged PRs", ENGINEERING),
    ("5b", "Checks required before merging", ENGINEERING),
    ("5c", "Changes arrive through PRs", ENGINEERING),
    ("6", "Changes arrive with tests", ENGINEERING),
    ("7", "Tests weakened alongside code", ENGINEERING),
    ("8", "Ownership spread", ENGINEERING),
)
_SIGNALS = {key: (name, dimension) for key, name, dimension in COUNTING_SIGNALS}


def signal_level(rate: float, threshold: LevelThreshold) -> Level:
    """The level a rate meets: below the Practicing value is Exploring."""
    if rate >= threshold.sharing:
        return Level.SHARING
    if rate >= threshold.practicing:
        return Level.PRACTICING
    return Level.EXPLORING


def not_built(key: str) -> SignalResult:
    """A counting signal this version doesn't check yet."""
    name, dimension = _SIGNALS[key]
    return SignalResult(key, name, dimension, SignalStatus.NOT_BUILT)


def unknown_signal(key: str, reason: str) -> SignalResult:
    """A built signal the scan couldn't read: it counts neither for nor against the team."""
    name, dimension = _SIGNALS[key]
    return SignalResult(key, name, dimension, SignalStatus.UNKNOWN, reason=reason)


def assessed_signal(key: str, level: Level, detail: str) -> SignalResult:
    """A built signal read as a level, not as a share of PRs (signal 4)."""
    name, dimension = _SIGNALS[key]
    return SignalResult(key, name, dimension, SignalStatus.ASSESSED, level, detail=detail)


def rate_signal(
    key: str, met: int, total: int, threshold: LevelThreshold, without: tuple = ()
) -> SignalResult:
    """A signal read as a share of PRs. With no PRs to read it from, it's unknown, not low."""
    name, dimension = _SIGNALS[key]
    if total == 0:
        return SignalResult(
            key, name, dimension, SignalStatus.UNKNOWN, reason="no merged PRs to read it from"
        )
    level = signal_level(met / total, threshold)
    return SignalResult(
        key, name, dimension, SignalStatus.ASSESSED, level, met, total, tuple(without)
    )


def dimension_level(results: list) -> Level | None:
    """The lowest assessed signal's level, or None if no signal was assessed."""
    levels = [r.level for r in results if r.status is SignalStatus.ASSESSED]
    return min(levels, key=lambda level: level.value) if levels else None


def _capped(level: Level | None, unbuilt: bool) -> Level | None:
    """Sharing needs every Sharing condition: with one not built yet, the most is Practicing."""
    return Level.PRACTICING if level is Level.SHARING and unbuilt else level


def _dimension(by_key: dict, dimension: str) -> Level | None:
    results = [r for r in by_key.values() if r.dimension == dimension]
    unbuilt = any(r.status is SignalStatus.NOT_BUILT for r in results)
    return _capped(dimension_level(results), unbuilt)


def _keys(results: dict, status: SignalStatus) -> tuple:
    return tuple(key for key, r in results.items() if r.status is status)


def _delegation_unknown_reason(results: dict, agent_involved_count: int) -> str:
    if agent_involved_count < MIN_AGENT_INVOLVED_PRS.value:
        return (
            f"{agent_involved_count} merged PRs show declared AI involvement, fewer than the "
            f"{MIN_AGENT_INVOLVED_PRS.value} needed"
        )
    review, verification = results["1"].status, results["2"].status
    if SignalStatus.ASSESSED in (review, verification):
        return ""
    if review is SignalStatus.NOT_BUILT and verification is SignalStatus.NOT_BUILT:
        return "signals 1 and 2 are not yet checked by this version"
    if review is SignalStatus.NOT_BUILT:
        return "signal 2 can't be seen, and signal 1 is not yet checked by this version"
    return "neither signal 1 nor signal 2 can be seen"


def team_level(results: list, enough_data: bool, agent_involved_count: int) -> TeamLevel:
    """A team's provisional level from its counting signals. Missing signals count as not built."""
    by_key = {key: not_built(key) for key, _, _ in COUNTING_SIGNALS}
    by_key.update({r.key: r for r in results})

    reason = _delegation_unknown_reason(by_key, agent_involved_count)
    delegation = None
    if not reason:
        delegation = _dimension(by_key, DELEGATION)
    engineering = _dimension(by_key, ENGINEERING)
    unbuilt = _keys(by_key, SignalStatus.NOT_BUILT)

    no_level = ""
    if not enough_data:
        no_level = "not enough data"
    elif engineering is None:
        no_level = "Engineering Practices unknown: none of its signals could be read"

    level = None
    if not no_level:
        known = [d for d in (delegation, engineering) if d is not None]
        level = _capped(min(known, key=lambda lv: lv.value), bool(unbuilt))

    return TeamLevel(
        level=level,
        upper_limit=level is not None and level is not Level.EXPLORING and bool(unbuilt),
        delegation=delegation,
        engineering=engineering,
        assessed=_keys(by_key, SignalStatus.ASSESSED),
        unknown=_keys(by_key, SignalStatus.UNKNOWN),
        not_built=unbuilt,
        delegation_unknown_reason=reason,
        no_level_reason=no_level,
    )
