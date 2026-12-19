"""v4: a record is overwritten on a rerun only if it's exactly as a scan would write it: every
coach field blank, no key the scan doesn't write, and no full-line comment that isn't in the
record the scan is about to write for that team. Anything else is the coach's, and is kept.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest

from scanner.v4 import cli
from scanner.v4.assessment import assess
from scanner.v4.record import build_records, can_overwrite
from tests.v4_helpers import (
    NO_CODEOWNERS,
    NO_LISTS,
    WINDOW,
    WINDOW_END,
    load_recorded,
    mock_repo,
    prs,
)

RAN_AT = datetime(2026, 12, 14, 16, 31, tzinfo=timezone(timedelta(hours=-5)))


def record(pulls, commit="494a8a2"):
    result = assess("o/r", WINDOW, pulls, NO_CODEOWNERS, NO_LISTS)
    ((_, text),) = build_records(result, RAN_AT, commit=commit)
    return text


FRESH = record(prs(10))


def insert_after(text, line, new):
    """text with `new` added as a line after the first line equal to `line`."""
    lines = text.splitlines()
    index = lines.index(line)
    return "\n".join(lines[: index + 1] + [new] + lines[index + 1 :]) + "\n"


class TestUnchangedRecords:
    def test_exactly_as_written(self):
        assert can_overwrite(FRESH, FRESH)

    def test_written_by_an_earlier_scan(self):
        earlier = record(prs(12), commit="1111111")
        assert earlier != FRESH
        assert can_overwrite(earlier, FRESH)

    def test_without_an_anchor_then_with_one(self):
        assert can_overwrite(record([]), FRESH)

    @pytest.mark.parametrize(
        "pulls",
        [prs(10), prs(3), [], prs(10, files=("src/a.py", "tests/test_a.py"))],
        ids=["delegation-unknown", "not-enough-data", "no-prs", "with-tests"],
    )
    def test_every_record_the_scan_writes_passes_its_own_check(self, pulls):
        text = record(pulls)
        assert can_overwrite(text, text)
        assert can_overwrite(record(pulls, commit=None), record(pulls, commit=None))


class TestCoachComments:
    @pytest.mark.parametrize(
        "after",
        [
            'recorded_by = "coach"',
            "[level.delegation]",
            'changed_to = ""',
            "[comprehension.behavior]",
        ],
    )
    def test_a_comment_line_anywhere(self, after):
        changed = insert_after(
            FRESH,
            next(line for line in FRESH.splitlines() if line.startswith(after)),
            "# Follow up in January",
        )
        assert not can_overwrite(changed, FRESH)

    def test_a_comment_at_the_top_or_the_end(self):
        assert not can_overwrite("# Follow up in January\n" + FRESH, FRESH)
        assert not can_overwrite(FRESH + "# Follow up in January\n", FRESH)

    def test_an_indented_comment(self):
        assert not can_overwrite(FRESH + "    # Follow up in January\n", FRESH)

    def test_removing_a_comment_the_scan_wrote_is_not_a_note(self):
        header = FRESH.splitlines()[0]
        assert header.startswith("#")
        assert can_overwrite(FRESH.replace(header + "\n", "", 1), FRESH)


class TestCoachKeys:
    def test_a_top_level_key(self):
        changed = insert_after(FRESH, 'recorded_by = "coach"', 'notes = "Follow up in January"')
        assert not can_overwrite(changed, FRESH)

    def test_a_key_in_a_table(self):
        changed = insert_after(FRESH, "[level.delegation]", 'notes = "Follow up in January"')
        assert not can_overwrite(changed, FRESH)

    def test_a_key_in_a_finding(self):
        assert not can_overwrite(FRESH + 'notes = "Follow up in January"\n', FRESH)

    def test_a_new_table(self):
        assert not can_overwrite(FRESH + '\n[notes]\ntext = "Follow up in January"\n', FRESH)

    def test_a_table_where_the_scan_writes_a_value(self):
        changed = FRESH.replace('changed_to = ""', 'changed_to = { note = "" }', 1)
        assert not can_overwrite(changed, FRESH)

    def test_filled_in_or_invalid_still_counts(self):
        assert not can_overwrite(FRESH.replace('explanation = ""', 'explanation = "x"', 1), FRESH)
        assert not can_overwrite(FRESH + "= = =\n", FRESH)


# ---------------------------------------------------------------------------- the command


@pytest.fixture(autouse=True)
def token(monkeypatch):
    monkeypatch.setenv("GH_TOKEN", "agent-token")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)


def run(report, commit="494a8a2"):
    client = Mock()
    client.get_repo.return_value = mock_repo(load_recorded())
    return cli.main(
        ["example-org/example-repo", "--report", str(report)],
        client_factory=Mock(return_value=client),
        now=WINDOW_END,
        commit_reader=lambda: (commit, False),
    )


def the_record(tmp_path):
    """The first team's record: the recorded fixture has more than one team."""
    paths = sorted((tmp_path / "v4-records").glob("*.toml"))
    assert paths
    return paths[0]


class TestTheCommand:
    def test_a_record_as_the_scan_wrote_it_is_overwritten(self, tmp_path):
        report = tmp_path / "v4.md"
        assert run(report, commit="1111111") == 0
        assert 'aints_commit = "1111111"' in the_record(tmp_path).read_text()
        assert run(report, commit="2222222") == 0
        assert 'aints_commit = "2222222"' in the_record(tmp_path).read_text()

    @pytest.mark.parametrize(
        "note",
        ["# Follow up in January", 'notes = "Follow up in January"'],
        ids=["comment", "key"],
    )
    def test_a_coach_note_stops_the_run(self, tmp_path, capsys, note):
        report = tmp_path / "v4.md"
        assert run(report) == 0
        path = the_record(tmp_path)
        path.write_text(path.read_text(encoding="utf-8") + note + "\n", encoding="utf-8")
        before, report_before = path.read_bytes(), report.read_bytes()
        capsys.readouterr()
        assert run(report, commit="2222222") == 1
        assert path.read_bytes() == before
        assert report.read_bytes() == report_before
        err = capsys.readouterr().err
        assert str(path) in err and "Nothing was written." in err
