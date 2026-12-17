"""The v4 level rules. Scoring only: no detection, no reporting.

Within a dimension the lowest signal sets the level (METHODOLOGY.md, "From signals to a
level"). Each team gets a level on each dimension, with no overall level (decision 36): the
overall level computed here is kept only for the conversation record until #74 replaces it, and
the report never shows it. The dimensions are AI Delegation & Governance,
Engineering Practices and Comprehension. Comprehension is set only in conversation (decision 32),
so in a scan it's always unknown and counts neither way: nothing here takes a Comprehension level,
and its signals only raise questions. Unknown signals count neither way. Signals not built
yet also count neither way, except that they cap the level at Practicing: Sharing needs every
Sharing condition, and one that isn't checked yet isn't met. Every level is provisional; nothing
here can confirm one.
"""

from scanner.v4.models import (
    COMPREHENSION,
    DELEGATION,
    ENGINEERING,
    Level,
    LevelThreshold,
    SignalResult,
    SignalStatus,
    TeamLevel,
    Threshold,
)
from scanner.v4.numbers import with_commas
from scanner.v4.thresholds import MIN_AGENT_INVOLVED_PRS

# The nine signals that count toward a level, from METHODOLOGY.md's table of conditions.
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
)
_COUNTING_KEYS = frozenset(key for key, _, _ in COUNTING_SIGNALS)

# Signals built so far that only raise questions, and never count toward a level.
QUESTION_SIGNALS = (
    ("8", "Ownership spread", COMPREHENSION),
    ("10", "Review depth relative to size", COMPREHENSION),
)
_SIGNALS = {key: (name, dimension) for key, name, dimension in COUNTING_SIGNALS + QUESTION_SIGNALS}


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


def question_signal(
    key: str, met: int, total: int, threshold: Threshold, raises_above: bool = False
) -> SignalResult:
    """A question-only signal read as a share: it has no level, and raises its question below the
    threshold's value, or above it with raises_above (signal 10). At the value exactly, it raises
    none. With nothing to read it from, it's unknown, not low.
    """
    name, dimension = _SIGNALS[key]
    if total == 0:
        return SignalResult(
            key, name, dimension, SignalStatus.UNKNOWN, reason="no merged PRs to read it from"
        )
    return SignalResult(
        key,
        name,
        dimension,
        SignalStatus.ASSESSED,
        met=met,
        total=total,
        raises_question=(
            met / total > threshold.value if raises_above else met / total < threshold.value
        ),
    )


def dimension_level(results: list) -> Level | None:
    """The lowest assessed signal's level, or None if no signal was assessed."""
    levels = [r.level for r in results if r.status is SignalStatus.ASSESSED]
    return min(levels, key=lambda level: level.value) if levels else None


def _capped(level: Level | None, unbuilt: bool) -> Level | None:
    """Sharing needs every Sharing condition: with one not built yet, the most is Practicing."""
    return Level.PRACTICING if level is Level.SHARING and unbuilt else level


def _dimension(by_key: dict, dimension: str) -> tuple:
    """(the dimension's level, whether it's held at Practicing only by signals not built yet)."""
    results = [r for r in by_key.values() if r.dimension == dimension]
    unbuilt = any(r.status is SignalStatus.NOT_BUILT for r in results)
    uncapped = dimension_level(results)
    level = _capped(uncapped, unbuilt)
    return level, level is not uncapped


def _keys(results: dict, status: SignalStatus) -> tuple:
    return tuple(key for key, r in results.items() if r.status is status)


def _delegation_unknown_reason(results: dict, agent_involved_count: int) -> str:
    if agent_involved_count < MIN_AGENT_INVOLVED_PRS.value:
        return (
            f"{with_commas(agent_involved_count)} merged PRs show declared AI involvement, fewer "
            f"than the "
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
    """A team's provisional level on each dimension from its counting signals, and the lowest of
    the dimensions that are known, which only the conversation record still uses (#74).
    Comprehension is always unknown in a scan, so it counts neither way. Missing counting signals
    count as not built; question-only signals among `results` are ignored.
    """
    by_key = {key: not_built(key) for key, _, _ in COUNTING_SIGNALS}
    by_key.update({r.key: r for r in results if r.key in _COUNTING_KEYS})

    reason = _delegation_unknown_reason(by_key, agent_involved_count)
    delegation, delegation_held = None, False
    if not reason:
        delegation, delegation_held = _dimension(by_key, DELEGATION)
    engineering, engineering_held = _dimension(by_key, ENGINEERING)
    unbuilt = _keys(by_key, SignalStatus.NOT_BUILT)

    no_level = ""
    if not enough_data:
        no_level = "not enough data"
    elif engineering is None:
        no_level = "Engineering Practices unknown: none of its signals could be read"

    level, held = None, False
    if not no_level:
        known = [d for d in (delegation, engineering) if d is not None]
        level = _capped(min(known, key=lambda lv: lv.value), bool(unbuilt))
        # Held back when every known dimension is Sharing on the signals it checks.
        pairs = [(delegation, delegation_held), (engineering, engineering_held)]
        held = level is Level.PRACTICING and all(
            d is Level.SHARING or was_held for d, was_held in pairs if d is not None
        )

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
        held_back=held,
        delegation_held_back=delegation_held,
        engineering_held_back=engineering_held,
    )
