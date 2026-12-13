"""v4: which findings go where, and where to start the conversation (METHODOLOGY.md, "Where to
start the conversation"). Selection only: no wording.
"""

from scanner.v4.conversation import sort_signals, where_to_start
from scanner.v4.levels import COUNTING_SIGNALS, not_built
from scanner.v4.models import Level, SignalResult, SignalStatus, StartingPoint, TeamGroup, TeamLevel

E, P, S = Level.EXPLORING, Level.PRACTICING, Level.SHARING
DIMENSION = {key: dimension for key, _, dimension in COUNTING_SIGNALS}


def signal(key, level=None, unknown=False):
    if unknown:
        return SignalResult(key, key, DIMENSION[key], SignalStatus.UNKNOWN, reason="why")
    return SignalResult(key, key, DIMENSION[key], SignalStatus.ASSESSED, level)


def team(*signals, delegation=P, engineering=P, delegation_unknown=False, level=P, enough=True):
    by_key = {key: not_built(key) for key, _, _ in COUNTING_SIGNALS}
    by_key.update({s.key: s for s in signals})
    group = TeamGroup(name="@org/a", enough_data=enough, delegation_unknown=delegation_unknown)
    group.signals = list(by_key.values())
    group.level = TeamLevel(
        level=level if enough else None,
        upper_limit=False,
        delegation=None if delegation_unknown else delegation,
        engineering=engineering,
        assessed=(),
        unknown=(),
        not_built=(),
        delegation_unknown_reason="too few" if delegation_unknown else "",
        no_level_reason="" if enough else "not enough data",
    )
    return group


def keys(points):
    return [(p.kind, p.key) for p in points]


class TestSortSignals:
    def test_below_sharing_and_unknown_explore_sharing_works(self):
        group = team(signal("2", S), signal("4", P), signal("5a", unknown=True), signal("6", E))
        explore, working = sort_signals(group)
        assert [s.key for s in explore] == ["4", "5a", "6"]
        assert [s.key for s in working] == ["2"]

    def test_signals_not_built_go_nowhere(self):
        explore, working = sort_signals(team(signal("6", S)))
        assert explore == [] and [s.key for s in working] == ["6"]

    def test_signal_2_unknown_for_too_few_agent_prs_is_left_to_the_delegation_question(self):
        group = team(signal("2", unknown=True), signal("6", P), delegation_unknown=True)
        explore, _ = sort_signals(group)
        assert [s.key for s in explore] == ["6"]

    def test_a_team_without_enough_data_has_no_signal_findings(self):
        group = team(signal("2", S), signal("6", E), enough=False)
        assert sort_signals(group) == ([], [])


class TestWhereToStart:
    def test_comprehension_always_comes_first(self):
        points = where_to_start(team())
        assert points == [StartingPoint("comprehension")]

    def test_the_design_example(self):
        group = team(signal("2", S), signal("4", P), signal("5a", S), signal("6", S))
        assert keys(where_to_start(group)) == [
            ("comprehension", ""),
            ("explore", "4"),
            ("working", "2"),
        ]

    def test_takes_from_the_lowest_dimension(self):
        group = team(
            signal("2", P), signal("6", E), signal("5a", P), delegation=P, engineering=E, level=E
        )
        assert ("explore", "6") in keys(where_to_start(group))

    def test_lowest_dimension_wins_even_over_a_lower_numbered_signal(self):
        group = team(signal("2", P), signal("5a", P), delegation=P, engineering=E, level=E)
        assert ("explore", "5a") in keys(where_to_start(group))

    def test_dimensions_tied_consider_the_signals_from_both(self):
        group = team(signal("4", P), signal("6", E), delegation=E, engineering=E, level=E)
        assert ("explore", "6") in keys(where_to_start(group))

    def test_signals_tied_go_to_the_lower_number(self):
        group = team(signal("6", P), signal("5a", P), engineering=P)
        assert ("explore", "5a") in keys(where_to_start(group))

    def test_exactly_one_question_from_the_explore_step(self):
        group = team(signal("2", E), signal("4", E), signal("5a", E), signal("6", E), level=E)
        explore = [p for p in where_to_start(group) if p.kind in ("explore", "unknown")]
        assert len(explore) == 1

    def test_unknown_dimension_is_left_out_of_the_comparison(self):
        group = team(signal("4", E), signal("6", P), delegation_unknown=True, engineering=P)
        assert ("explore", "6") in keys(where_to_start(group))

    def test_with_nothing_below_sharing_an_unknown_signal(self):
        group = team(signal("2", S), signal("5a", unknown=True), signal("6", unknown=True))
        assert keys(where_to_start(group))[1] == ("unknown", "5a")

    def test_unknown_delegation_comes_before_any_unknown_signal(self):
        group = team(signal("2", unknown=True), signal("5a", unknown=True), delegation_unknown=True)
        assert keys(where_to_start(group))[1] == ("unknown", "delegation")

    def test_nothing_below_sharing_and_nothing_unknown_adds_nothing(self):
        group = team(signal("2", S), signal("6", S))
        assert keys(where_to_start(group)) == [("comprehension", ""), ("working", "2")]

    def test_working_is_the_lowest_numbered_at_sharing(self):
        group = team(signal("6", S), signal("5a", S), signal("4", P))
        assert keys(where_to_start(group))[-1] == ("working", "5a")

    def test_at_most_three(self):
        group = team(signal("2", S), signal("4", E), signal("5a", S), signal("6", E), level=E)
        assert len(where_to_start(group)) == 3

    def test_a_team_without_enough_data_starts_with_comprehension_then_the_data_gap(self):
        group = team(signal("2", S), signal("6", E), enough=False)
        assert keys(where_to_start(group)) == [("comprehension", ""), ("enough-data", "")]
