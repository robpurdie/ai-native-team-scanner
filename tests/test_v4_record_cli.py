"""v4: the command writes a conversation record for each team beside the report, and never
overwrites one a coach has filled in. Never the network.
"""

import tomllib
from unittest.mock import Mock

import pytest

from scanner.v4 import cli
from tests.v4_helpers import WINDOW_END, load_recorded, mock_repo


@pytest.fixture(autouse=True)
def token(monkeypatch):
    monkeypatch.setenv("GH_TOKEN", "agent-token")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)


def run(*args):
    client = Mock()
    client.get_repo.return_value = mock_repo(load_recorded())
    return cli.main(
        ["example-org/example-repo", *args],
        client_factory=Mock(return_value=client),
        now=WINDOW_END,
        commit_reader=lambda: ("494a8a2", False),
    )


def written(folder):
    return sorted(folder.glob("*.toml"))


class TestWritesRecords:
    def test_one_record_per_team_beside_the_report(self, tmp_path, capsys):
        report = tmp_path / "results" / "v4.md"
        assert run("--report", str(report)) == 0
        folder = tmp_path / "results" / "v4-records"
        files = written(folder)
        assert files
        for path in files:
            record = tomllib.loads(path.read_text(encoding="utf-8"))
            assert record["recorded_by"] == "coach"
            assert record["aints_commit"] == "494a8a2"
        out = capsys.readouterr().out
        assert f"Report saved to: {report}" in out
        assert f"Conversation records saved to: {folder}/ (one per team)" in out

    def test_without_report_no_records(self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        assert run() == 0
        assert not list(tmp_path.rglob("*.toml"))
        assert "Conversation records saved" not in capsys.readouterr().out

    def test_rerun_over_blank_records(self, tmp_path):
        report = tmp_path / "v4.md"
        assert run("--report", str(report)) == 0
        first = {p.name: p.read_text() for p in written(tmp_path / "v4-records")}
        assert run("--report", str(report)) == 0
        assert {p.name: p.read_text() for p in written(tmp_path / "v4-records")} == first

    def test_other_files_in_the_folder_are_left_alone(self, tmp_path):
        folder = tmp_path / "v4-records"
        folder.mkdir()
        other = folder / "old-team.toml"
        other.write_text('note = "filled in"\n')
        assert run("--report", str(tmp_path / "v4.md")) == 0
        assert other.read_text() == 'note = "filled in"\n'


class TestNeverOverwritesFilledInRecords:
    def setup_scan(self, tmp_path):
        report = tmp_path / "v4.md"
        assert run("--report", str(report)) == 0
        report.write_text("earlier report")
        return report, written(tmp_path / "v4-records")[0]

    @pytest.mark.parametrize(
        "change",
        [
            lambda text: text.replace('outcome = ""', 'outcome = "confirmed"', 1),
            lambda text: text + "\nthis = = isn't toml\n",
            lambda text: b"\xff\xfe not utf-8",
        ],
        ids=["filled-in", "invalid-toml", "unreadable"],
    )
    def test_stops_and_writes_nothing(self, tmp_path, capsys, change):
        report, record = self.setup_scan(tmp_path)
        changed = change(record.read_text(encoding="utf-8"))
        if isinstance(changed, bytes):
            record.write_bytes(changed)
        else:
            record.write_text(changed, encoding="utf-8")
        before = record.read_bytes()
        capsys.readouterr()
        assert run("--report", str(report)) == 1
        assert record.read_bytes() == before
        assert report.read_text() == "earlier report"
        err = capsys.readouterr().err
        assert str(record) in err
        assert "Nothing was written." in err
