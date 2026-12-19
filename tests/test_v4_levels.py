"""v4: the level rules. Lowest signal within a dimension, and no overall level (decision 36).

Comprehension is set only in conversation, so in a scan it's always unknown and counts neither way.
Unknown signals count neither way. Signals not built yet cap their dimension's level at
Practicing. The scanner never confirms a level.
"""

import inspect
from dataclasses import fields

from scanner.v4.levels import (
    COUNTING_SIGNALS,
    QUESTION_SIGNALS,
    dimension_level,
    not_built,
    question_signal,
    rate_signal,
    signal_level,
    team_level,
)
from scanner.v4.models import (
    COMPREHENSION,
    DELEGATION,
    ENGINEERING,
    Level,
    SignalResult,
    SignalStatus,
    TeamLevel,
)
from scanner.v4.thresholds import CHANGES_WITH_TESTS, MIN_AGENT_INVOLVED_PRS, OWNERSHIP_SPREAD

E, P, S = Level.EXPLORING, Level.PRACTICING, Level.SHARING
KEYS = [key for key, _, _ in COUNTING_SIGNALS]
NAME = {key: name for key, name, _ in COUNTING_SIGNALS}
DIMENSION = {key: dimension for key, _, dimension in COUNTING_SIGNALS}


def seen(key, level):
    return SignalResult(key, NAME[key], DIMENSION[key], SignalStatus.ASSESSED, level)


def unknown(key):
    return SignalResult(key, NAME[key], DIMENSION[key], SignalStatus.UNKNOWN, reason="can't see")


def every(level, **overrides):
    """All nine counting signals seen at `level`, except those overridden as s<key>=..."""
    out = []
    for key in KEYS:
        override = overrides.get("s" + key)
        if override is None:
            out.append(seen(key, level))
        elif isinstance(override, Level):
            out.append(seen(key, override))
        else:
            out.append(override(key))
    return out


def level_of(results, enough_data=True, agents=MIN_AGENT_INVOLVED_PRS.value):
    return team_level(results, enough_data=enough_data, agent_involved_count=agents)


class TestCountingSignals:
    def test_nine_counting_signals_in_two_scored_dimensions(self):
        assert KEYS == ["1", "2", "3", "4", "5a", "5b", "5c", "6", "7"]
        assert [k for k in KEYS if DIMENSION[k] == DELEGATION] == ["1", "2", "3", "4"]
        assert all(DIMENSION[k] == ENGINEERING for k in KEYS[4:])

    def test_signal_8_is_a_comprehension_question_not_a_counting_signal(self):
        assert "8" not in KEYS
        assert QUESTION_SIGNALS == (
            ("8", "Ownership spread", COMPREHENSION),
            ("10", "Review depth relative to size", COMPREHENSION),
        )
        assert not any(dimension == COMPREHENSION for _, _, dimension in COUNTING_SIGNALS)


class TestComprehensionInTheLevelRules:
    """Comprehension is set only in conversation (decision 32): nothing here can supply it."""

    def test_signal_8_at_0_and_100_percent_gives_the_same_level(self):
        low = question_signal("8", 0, 10, OWNERSHIP_SPREAD)
        high = question_signal("8", 10, 10, OWNERSHIP_SPREAD)
        assert level_of(every(S, s7=not_built) + [low]) == level_of(every(S, s7=not_built) + [high])
        assert level_of(every(P) + [low]) == level_of(every(P))

    def test_a_signal_8_reading_is_never_assessed_as_counting(self):
        result = level_of(every(P) + [question_signal("8", 0, 10, OWNERSHIP_SPREAD)])
        assert "8" not in result.assessed + result.unknown + result.not_built

    def test_team_level_takes_no_comprehension_level(self):
        params = inspect.signature(team_level).parameters
        assert not any("comprehension" in name for name in params)

    def test_a_team_level_has_no_comprehension_field(self):
        assert not any("comprehension" in f.name for f in fields(TeamLevel))


class TestQuestionSignal:
    def test_below_the_value_raises_the_question(self):
        result = question_signal("8", 79, 100, OWNERSHIP_SPREAD)
        assert result.status is SignalStatus.ASSESSED
        assert (result.met, result.total, result.raises_question) == (79, 100, True)

    def test_at_the_value_raises_no_question(self):
        assert question_signal("8", 80, 100, OWNERSHIP_SPREAD).raises_question is False

    def test_has_no_level_and_belongs_to_comprehension(self):
        result = question_signal("8", 0, 10, OWNERSHIP_SPREAD)
        assert result.level is None
        assert (result.name, result.dimension) == ("Ownership spread", COMPREHENSION)

    def test_nothing_to_read_is_unknown(self):
        result = question_signal("8", 0, 0, OWNERSHIP_SPREAD)
        assert result.status is SignalStatus.UNKNOWN
        assert result.raises_question is False

    def test_counting_signals_never_raise_a_question(self):
        assert rate_signal("6", 0, 10, CHANGES_WITH_TESTS).raises_question is False


class TestSignal6Threshold:
    def test_values_live_in_thresholds(self):
        assert CHANGES_WITH_TESTS.practicing == 0.50
        assert CHANGES_WITH_TESTS.sharing == 0.75

    def test_carries_its_hypothesis_from_signals_md(self):
        t = CHANGES_WITH_TESTS
        assert t.source.startswith("SIGNALS.md")
        assert "checking that new or changed behavior works" in t.hypothesis
        assert t.would_prove_wrong
        assert "How did you know they worked?" in t.question

    def test_boundaries(self):
        assert signal_level(0.49, CHANGES_WITH_TESTS) is E
        assert signal_level(0.50, CHANGES_WITH_TESTS) is P
        assert signal_level(0.74, CHANGES_WITH_TESTS) is P
        assert signal_level(0.75, CHANGES_WITH_TESTS) is S


class TestRateSignal:
    def test_counts_and_level(self):
        result = rate_signal("6", 49, 100, CHANGES_WITH_TESTS, without=(3, 4))
        assert result.status is SignalStatus.ASSESSED
        assert result.level is E
        assert (result.met, result.total, result.without) == (49, 100, (3, 4))

    def test_nothing_to_read_is_unknown_not_low(self):
        result = rate_signal("6", 0, 0, CHANGES_WITH_TESTS)
        assert result.status is SignalStatus.UNKNOWN
        assert result.level is None
        assert result.reason

    def test_not_built(self):
        result = not_built("7")
        assert result.status is SignalStatus.NOT_BUILT
        assert result.level is None
        assert result.name == "Tests weakened alongside code"


class TestWithinADimension:
    def test_lowest_signal_sets_the_level(self):
        assert dimension_level([seen("5a", S), seen("6", P), seen("7", S)]) is P

    def test_one_exploring_signal_makes_the_dimension_exploring(self):
        assert dimension_level([seen("5a", S), seen("6", E), seen("7", S)]) is E

    def test_unknown_and_not_built_count_neither_way(self):
        assert dimension_level([seen("6", S), unknown("5a"), not_built("7")]) is S

    def test_nothing_seen_is_unknown(self):
        assert dimension_level([unknown("5a"), not_built("6")]) is None


class TestAcrossDimensions:
    """Decision 36: neither dimension's level changes the other's, and there's no overall level."""

    def test_a_lower_delegation_leaves_engineering_as_it_is(self):
        result = level_of(every(S, s1=E))
        assert (result.delegation, result.engineering) == (E, S)

    def test_a_lower_engineering_leaves_delegation_as_it_is(self):
        result = level_of(every(S, s6=P))
        assert (result.delegation, result.engineering) == (S, P)

    def test_one_exploring_signal_makes_only_its_dimension_exploring(self):
        result = level_of(every(S, s5b=E))
        assert (result.delegation, result.engineering) == (S, E)

    def test_a_team_level_has_no_overall_level(self):
        names = {f.name for f in fields(TeamLevel)}
        assert not names & {"level", "overall", "held_back", "upper_limit"}


class TestUnknown:
    def test_an_unknown_signal_does_not_lower_the_level(self):
        result = level_of(every(S, s5b=unknown))
        assert (result.delegation, result.engineering) == (S, S)
        assert result.unknown == ("5b",)

    def test_unknown_never_blocks_provisional_sharing(self):
        result = level_of(every(S, s1=unknown, s5a=unknown))
        assert result.delegation is S
        assert result.engineering is S

    def test_too_few_agent_involved_prs_makes_delegation_unknown(self):
        result = level_of(every(S, s1=E), agents=MIN_AGENT_INVOLVED_PRS.value - 1)
        assert result.delegation is None
        assert result.engineering is S
        assert str(MIN_AGENT_INVOLVED_PRS.value) in result.delegation_unknown_reason

    def test_neither_signal_1_nor_2_seen_makes_delegation_unknown(self):
        result = level_of(every(S, s1=unknown, s2=unknown, s3=E))
        assert result.delegation is None
        assert result.engineering is S
        assert "neither signal 1 nor signal 2" in result.delegation_unknown_reason

    def test_one_of_signals_1_and_2_seen_is_enough(self):
        result = level_of(every(S, s1=unknown, s3=E))
        assert result.delegation is E
        assert result.engineering is S

    def test_signals_1_and_2_not_built_says_so(self):
        result = level_of(every(S, s1=not_built, s2=not_built, s3=not_built, s4=not_built))
        assert result.delegation is None
        assert "not yet checked by this version" in result.delegation_unknown_reason

    def test_engineering_unknown_means_no_level(self):
        overrides = {f"s{k}": unknown for k in KEYS if DIMENSION[k] == ENGINEERING}
        result = level_of(every(S, **overrides))
        assert result.engineering is None
        assert "Engineering Practices unknown" in result.no_level_reason

    def test_not_enough_data_means_no_level(self):
        # The record and the report show no level for such a team: test_v4_record_levels.py and
        # test_v4_reporter.py.
        result = level_of(every(S), enough_data=False)
        assert result.no_level_reason == "not enough data"
        assert level_of(every(S)).no_level_reason == ""


class TestNotBuiltYet:
    def test_caps_sharing_at_practicing(self):
        result = level_of(every(S, s7=not_built))
        assert result.engineering is P
        assert result.not_built == ("7",)

    def test_caps_a_dimension_with_an_unbuilt_signal_too(self):
        result = level_of(every(S, s7=not_built))
        assert result.engineering is P
        assert result.delegation is S

    def test_caps_only_the_dimension_with_the_unbuilt_signal(self):
        result = level_of(every(S, s4=not_built))
        assert (result.delegation, result.engineering) == (P, S)

    def test_exploring_stays_exploring(self):
        result = level_of(every(S, s6=E, s7=not_built))
        assert result.engineering is E
        assert result.engineering_held_back is False

    def test_this_version_only_signal_6(self):
        results = [seen("6", S) if k == "6" else not_built(k) for k in KEYS]
        result = level_of(results)
        assert result.engineering is P
        assert result.engineering_held_back is True
        assert result.assessed == ("6",)
        assert result.not_built == tuple(k for k in KEYS if k != "6")

    def test_missing_signals_count_as_not_built(self):
        result = level_of([seen("6", P)])
        assert result.not_built == tuple(k for k in KEYS if k != "6")


class TestNeverConfirmed:
    def test_a_team_level_has_no_way_to_be_confirmed(self):
        assert not any("confirm" in f.name for f in fields(TeamLevel))
        assert not any("confirm" in f.name for f in fields(SignalResult))
