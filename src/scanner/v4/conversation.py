"""Which findings go where in a team's report, and where to start the conversation
(METHODOLOGY.md, "Where to start the conversation"). Selection only: no detection, no scoring,
no wording.
"""

from scanner.v4.levels import COUNTING_SIGNALS
from scanner.v4.models import (
    DELEGATION,
    ENGINEERING,
    Level,
    SignalResult,
    SignalStatus,
    StartingPoint,
    TeamGroup,
)

_ORDER = {key: index for index, (key, _, _) in enumerate(COUNTING_SIGNALS)}


def _counting(group: TeamGroup) -> list:
    """The team's counting signals, in signal order."""
    signals = [s for s in group.signals if s.key in _ORDER]
    return sorted(signals, key=lambda s: _ORDER[s.key])


def delegation_unknown(group: TeamGroup) -> bool:
    """Whether the team has too few agent-involved PRs to read AI Delegation & Governance, so
    that the report asks about the dimension itself.
    """
    team = group.level
    return group.delegation_unknown and (team is None or bool(team.delegation_unknown_reason))


def _covered_by_delegation(group: TeamGroup, result: SignalResult) -> bool:
    """Signals 1 and 2 are unknown when there are too few agent-involved PRs: the question about
    the unknown AI Delegation & Governance asks them instead.
    """
    return delegation_unknown(group) and result.key in ("1", "2")


def sort_signals(group: TeamGroup) -> tuple:
    """(to explore, working): counting signals below their Sharing value or unknown, and those
    at it, each in signal order. A team without enough data has neither: its pattern can't be
    read.
    """
    if not group.enough_data:
        return [], []
    explore: list = []
    working: list = []
    for result in _counting(group):
        if result.status is SignalStatus.ASSESSED:
            (working if result.level is Level.SHARING else explore).append(result)
        elif result.status is SignalStatus.UNKNOWN and not _covered_by_delegation(group, result):
            explore.append(result)
    return explore, working


def _below_sharing(group: TeamGroup) -> SignalResult | None:
    """The lowest signal below its Sharing value, from the lowest dimension. With the dimensions
    tied, the signals from both are considered. Ties go to the lower signal number.
    """
    below = [
        s
        for s in _counting(group)
        if s.status is SignalStatus.ASSESSED and s.level is not Level.SHARING
    ]
    if not below:
        return None
    team = group.level
    levels = {}
    if team is not None:
        levels = {DELEGATION: team.delegation, ENGINEERING: team.engineering}
    known = {dimension: level for dimension, level in levels.items() if level is not None}
    if known:
        lowest = min(level.value for level in known.values())
        candidates = [s for s in below if s.dimension in known]
        candidates = [s for s in candidates if known[s.dimension].value == lowest]
        below = candidates or below
    chosen: SignalResult = min(below, key=_lowest_first)
    return chosen


def _lowest_first(result: SignalResult) -> tuple:
    """Lowest level first; ties to the lower signal number."""
    level = result.level.value if result.level is not None else 0
    return level, _ORDER[result.key]


def where_to_start(group: TeamGroup) -> list:
    """At most three starting points: Comprehension; then one thing to explore (or an unknown);
    then one practice that's working. A team without enough data: Comprehension, then the gap.
    """
    points = [StartingPoint("comprehension")]
    if not group.enough_data:
        return points + [StartingPoint("enough-data")]
    explore, working = sort_signals(group)
    chosen = _below_sharing(group)
    if chosen is not None:
        points.append(StartingPoint("explore", chosen.key))
    elif delegation_unknown(group):
        points.append(StartingPoint("unknown", "delegation"))
    else:
        unknown = [s for s in explore if s.status is SignalStatus.UNKNOWN]
        if unknown:
            points.append(StartingPoint("unknown", unknown[0].key))
    if working:
        points.append(StartingPoint("working", working[0].key))
    return points
