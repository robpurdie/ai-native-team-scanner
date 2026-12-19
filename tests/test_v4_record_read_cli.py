"""v4: `--record FOLDER` reads an earlier scan's conversation records and shows each outcome beside
its finding. A record that can't be used stops the scan, and nothing is written. The records this
scan writes stay blank. Never the network.
"""

import tomllib
from unittest.mock import Mock

import pytest

from scanner.v4 import cli
from scanner.v4.record import is_blank
from scanner.v4.reporter import plain
from tests.v4_helpers import WINDOW_END, load_recorded, mock_repo
from tests.v4_record_scenario import fill, save, set_field

REPOSITORY = "example-org/example-repo"
RECORDED = "**Recorded in conversation"


@pytest.fixture(autouse=True)
def token(monkeypatch):
    monkeypatch.setenv("GH_TOKEN", "agent-token")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)


def run(*args):
    client = Mock()
    client.get_repo.return_value = mock_repo(load_recorded())
    return cli.main(
        [REPOSITORY, *args],
        client_factory=Mock(return_value=client),
        now=WINDOW_END,
        commit_reader=lambda: ("494a8a2", False),
    )


@pytest.fixture
def earlier(tmp_path):
    """An earlier scan's records, moved to the coach's own copy, one of them filled in."""
    assert run("--report", str(tmp_path / "first" / "v4.md")) == 0
    folder = tmp_path / "coach-copy"
    for path in sorted((tmp_path / "first" / "v4-records").glob("*.toml")):
        text = path.read_text(encoding="utf-8")
        if path.name == "whole-repository.toml":
            text = fill(text, "enough-data", "revised", "Most of its work is in another repo.")
        save(folder, path.name, text)
    return folder


def recorded_day(path) -> str:
    """The day a record says it was written, from its own ran_at, as the report spells it. The
    scan writes ran_at in the machine's time zone, so the day depends on where the test runs.
    """
    day = tomllib.loads(path.read_text(encoding="utf-8"))["ran_at"].date()
    return f"{day:%B} {day.day}, {day.year}"


def files(folder):
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(folder.rglob("*")) if p.is_file()}


class TestReadsRecords:
    def test_shows_outcomes_in_the_printed_report(self, earlier, capsys):
        assert run("--record", str(earlier)) == 0
        out = capsys.readouterr().out
        assert (
            f"{RECORDED} ({recorded_day(earlier / 'whole-repository.toml')}):** revised. "
            "Most of its work is in another repo."
        ) in out
        assert f"Read from the records folder {plain(earlier.name)}." in out
        assert str(earlier.parent) not in out

    def test_shows_outcomes_in_the_saved_report(self, earlier, tmp_path):
        report = tmp_path / "second" / "v4.md"
        assert run("--report", str(report), "--record", str(earlier)) == 0
        assert "revised. Most of its work is in another repo." in report.read_text("utf-8")

    def test_the_records_written_stay_blank(self, earlier, tmp_path):
        report = tmp_path / "second" / "v4.md"
        assert run("--report", str(report), "--record", str(earlier)) == 0
        written = sorted((tmp_path / "second" / "v4-records").glob("*.toml"))
        assert written
        assert all(is_blank(p.read_text("utf-8")) for p in written)

    def test_reading_leaves_the_records_as_they_were(self, earlier, tmp_path):
        before = files(earlier)
        assert run("--report", str(tmp_path / "second" / "v4.md"), "--record", str(earlier)) == 0
        assert files(earlier) == before

    def test_without_record_the_report_says_none_were_read(self, capsys):
        assert run() == 0
        assert "No conversation records were read." in capsys.readouterr().out


class TestStopsOnABadRecord:
    def test_names_the_file_and_the_problem_and_writes_nothing(self, earlier, tmp_path, capsys):
        bad = earlier / "whole-repository.toml"
        text = set_field(bad.read_text("utf-8"), "level.delegation", "outcome", '"maybe"')
        bad.write_text(text, "utf-8")
        report = tmp_path / "second" / "v4.md"
        assert run("--report", str(report), "--record", str(earlier)) == 2
        captured = capsys.readouterr()
        assert captured.err.startswith(
            f'Can\'t use the record {bad}: level.delegation.outcome is "maybe"'
        )
        assert captured.err.rstrip().endswith("Nothing was written.")
        assert not (tmp_path / "second").exists()
        assert captured.out == ""

    def test_a_record_for_another_repository(self, earlier, tmp_path, capsys):
        path = earlier / "whole-repository.toml"
        text = path.read_text("utf-8").replace(REPOSITORY, "example-org/other")
        path.write_text(text, "utf-8")
        assert run("--report", str(tmp_path / "second" / "v4.md"), "--record", str(earlier)) == 2
        assert "it's for example-org/other" in capsys.readouterr().err
        assert not (tmp_path / "second").exists()

    def test_a_missing_folder(self, tmp_path, capsys):
        missing = tmp_path / "nowhere"
        assert run("--report", str(tmp_path / "v4.md"), "--record", str(missing)) == 2
        assert (
            f"Can't read the records folder {missing}: it isn't a folder."
            in capsys.readouterr().err
        )
        assert not (tmp_path / "v4.md").exists()


class TestSameFolder:
    def test_record_and_report_pointing_to_the_same_folder_stops(self, earlier, tmp_path, capsys):
        target = earlier.parent / "v4.md"
        (earlier.parent / "v4-records").mkdir()
        before = files(tmp_path)
        assert run("--report", str(target), "--record", str(earlier.parent / "v4-records")) == 2
        err = capsys.readouterr().err
        assert err.strip() == (
            "--record and --report point to the same records folder. Give --report a new name. "
            "Nothing was written."
        )
        assert files(tmp_path) == before

    def test_the_same_folder_written_differently(self, earlier, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        (tmp_path / "results" / "v4-records").mkdir(parents=True)
        assert run("--report", "results/v4.md", "--record", "./results/../results/v4-records/") == 2
        assert "point to the same records folder" in capsys.readouterr().err
        assert not (tmp_path / "results" / "v4.md").exists()

    def test_checked_before_github_is_read(self, tmp_path):
        (tmp_path / "v4-records").mkdir()
        factory = Mock()
        code = cli.main(
            [
                REPOSITORY,
                "--report",
                str(tmp_path / "v4.md"),
                "--record",
                str(tmp_path / "v4-records"),
            ],
            client_factory=factory,
            now=WINDOW_END,
            commit_reader=lambda: None,
        )
        assert code == 2
        factory.assert_not_called()
