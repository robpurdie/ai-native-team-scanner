"""v4: a level held at Practicing only because some counting signals aren't built yet.

Every signal checked in a dimension meets Sharing, but Sharing needs every Sharing condition, so
the level shown is Practicing. The scoring says so (levels.py), and the report marks the cell
with 🚧 and explains the mark once, under the At a glance table.
"""

from scanner.v4.assessment import assess
from scanner.v4.levels import COUNTING_SIGNALS, not_built, team_level
from scanner.v4.models import AccountLists, Level, SignalResult, SignalStatus, TeamLevel
from scanner.v4.reporter import render
from scanner.v4.thresholds import MIN_AGENT_INVOLVED_PRS
from tests.v4_helpers import MERGED_AT, NO_CODEOWNERS, WINDOW, pr, prs

E, P, S = Level.EXPLORING, Level.PRACTICING, Level.SHARING
KEYS = [key for key, _, _ in COUNTING_SIGNALS]
NAME = {key: name for key, name, _ in COUNTING_SIGNALS}
DIMENSION = {key: dimension for key, _, dimension in COUNTING_SIGNALS}

NOTE = (
    "🚧 Every signal checked meets Sharing. Shown as Practicing only because some signals "
    "aren't checked yet (see *Not yet checked*)."
)


def seen(key, level):
    return SignalResult(key, NAME[key], DIMENSION[key], SignalStatus.ASSESSED, level)


def level_of(levels: dict, unbuilt=(), agents=MIN_AGENT_INVOLVED_PRS.value) -> TeamLevel:
    """Each key in `levels` seen at its level, each in `unbuilt` not built."""
    results = [seen(key, level) for key, level in levels.items()]
    results += [not_built(key) for key in unbuilt]
    return team_level(results, enough_data=True, agent_involved_count=agents)


ALL_SHARING = {key: S for key in KEYS}


class TestScoring:
    def test_engineering_held_back_when_its_checked_signals_meet_sharing(self):
        levels = {k: v for k, v in ALL_SHARING.items() if k not in ("5b", "5c", "7")}
        levels["4"] = P
        result = level_of(levels, unbuilt=("5b", "5c", "7"))
        assert result.engineering is P
        assert result.engineering_held_back is True
        assert result.delegation_held_back is False
        assert result.held_back is False

    def test_delegation_held_back_when_its_checked_signals_meet_sharing(self):
        levels = {k: v for k, v in ALL_SHARING.items() if k != "3"}
        result = level_of(levels, unbuilt=("3",))
        assert (result.delegation, result.delegation_held_back) == (P, True)
        assert result.engineering_held_back is False

    def test_overall_held_back_when_every_known_dimension_would_be_sharing(self):
        levels = {k: v for k, v in ALL_SHARING.items() if k not in ("3", "7")}
        result = level_of(levels, unbuilt=("3", "7"))
        assert result.level is P
        assert result.held_back is True

    def test_overall_held_back_when_it_rests_on_engineering_alone(self):
        levels = {k: S for k in ("5a", "6")}
        unbuilt = [k for k in KEYS if k not in levels]
        result = level_of(levels, unbuilt=unbuilt, agents=0)
        assert result.delegation is None
        assert (result.engineering_held_back, result.held_back) == (True, True)

    def test_not_held_back_when_a_checked_signal_is_below_sharing(self):
        levels = {k: v for k, v in ALL_SHARING.items() if k != "7"}
        levels["6"] = P
        result = level_of(levels, unbuilt=("7",))
        assert result.engineering is P
        assert (result.engineering_held_back, result.held_back) == (False, False)

    def test_not_held_back_once_everything_is_built(self):
        result = level_of(ALL_SHARING)
        assert result.level is S
        assert not (result.delegation_held_back or result.engineering_held_back)
        assert result.held_back is False

    def test_a_dimension_with_nothing_checked_is_not_held_back(self):
        levels = {k: S for k in ("1", "2", "4")}
        unbuilt = [k for k in KEYS if k not in levels]
        result = level_of(levels, unbuilt=unbuilt)
        assert result.engineering is None
        assert result.engineering_held_back is False

    def test_by_default_nothing_is_held_back(self):
        level = TeamLevel(
            level=P,
            upper_limit=True,
            delegation=P,
            engineering=P,
            assessed=(),
            unknown=(),
            not_built=(),
        )
        assert not (level.held_back or level.delegation_held_back or level.engineering_held_back)


# ---------------------------------------------------------------------------- the report

LISTS = AccountLists(agent_accounts=frozenset({"agent-robpurdie"}), machine_accounts=frozenset())
CHECKED = (MERGED_AT,)
WITH_TESTS = ("src/app.py", "tests/test_app.py")


def checked(count, start=1, **kwargs):
    return [
        pr(n, files=WITH_TESTS, ci_times=CHECKED, ci_unread=(), **kwargs)
        for n in range(start, start + count)
    ]


def glance_row(text):
    lines = text.split("## At a glance")[1].split("\n## ")[0].splitlines()
    rows = [line for line in lines if line.startswith("| ")][1:]
    return [cell.strip() for cell in rows[0].strip().strip("|").split("|")]


def glance(text):
    return text.split("## At a glance")[1].split("\n## ")[0]


def report_with(level: TeamLevel):
    result = assess("example-org/example-repo", WINDOW, checked(10), NO_CODEOWNERS, LISTS)
    result.groups[0].level = level
    return render(result)


def team_level_set(**held):
    return TeamLevel(
        level=P,
        upper_limit=True,
        delegation=P,
        engineering=P,
        assessed=("2", "4", "5a", "6"),
        unknown=(),
        not_built=("1", "3", "5b", "5c", "7"),
        **held,
    )


class TestReport:
    def test_engineering_alone_is_marked(self):
        text = report_with(team_level_set(engineering_held_back=True))
        row = glance_row(text)
        assert row[1:4] == ["**Practicing** (provisional)", "Practicing", "Practicing 🚧"]

    def test_overall_and_delegation_are_marked_when_held_back(self):
        text = report_with(
            team_level_set(held_back=True, delegation_held_back=True, engineering_held_back=True)
        )
        row = glance_row(text)
        assert row[1:4] == ["**Practicing** 🚧 (provisional)", "Practicing 🚧", "Practicing 🚧"]

    def test_the_note_sits_under_the_table_only_when_a_mark_appears(self):
        text = report_with(team_level_set(engineering_held_back=True))
        lines = glance(text).splitlines()
        last_row = max(i for i, line in enumerate(lines) if line.startswith("| "))
        assert lines[last_row + 1 : last_row + 3] == ["", NOTE]
        assert text.count(NOTE) == 1

    def test_no_mark_no_note(self):
        text = report_with(team_level_set())
        assert "🚧" not in glance(text)
        assert NOTE not in text

    def test_from_a_scan_overall_is_marked_when_it_rests_on_engineering(self):
        # Nobody's agent work is declared, so delegation is unknown and the level rests on
        # signals 5a and 6, both at Sharing.
        result = assess("example-org/example-repo", WINDOW, checked(10), NO_CODEOWNERS, LISTS)
        row = glance_row(render(result))
        assert row[1] == "**Practicing** 🚧 (provisional)"
        assert row[2] == "Unknown, not low"
        assert row[3] == "Practicing 🚧"

    def test_from_a_scan_no_mark_below_sharing(self):
        result = assess("example-org/example-repo", WINDOW, prs(10), NO_CODEOWNERS, LISTS)
        assert "🚧" not in glance(render(result))
