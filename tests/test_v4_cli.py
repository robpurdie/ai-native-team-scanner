"""v4: the command. Token only from the environment; never .env; never the network."""

import runpy
from pathlib import Path
from unittest.mock import Mock, patch

from scanner.v4 import cli
from tests.v4_helpers import WINDOW_END, load_recorded, mock_repo

V4_SOURCE = Path(__file__).parent.parent / "src" / "scanner" / "v4"


def fake_client():
    client = Mock()
    client.get_repo.return_value = mock_repo(load_recorded())
    return client


class TestToken:
    def test_github_token_first(self):
        assert cli.resolve_token({"GITHUB_TOKEN": "a", "GH_TOKEN": "b"}) == "a"

    def test_falls_back_to_gh_token(self):
        assert cli.resolve_token({"GH_TOKEN": "b"}) == "b"

    def test_none_when_neither(self):
        assert cli.resolve_token({}) is None

    def test_never_loads_dotenv(self, tmp_path, monkeypatch, capsys):
        (tmp_path / ".env").write_text("GITHUB_TOKEN=owner-token-from-dotenv\n")
        monkeypatch.chdir(tmp_path)
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
        monkeypatch.delenv("GH_TOKEN", raising=False)
        factory = Mock()
        code = cli.main(["example-org/example-repo"], client_factory=factory)
        assert code == 2
        factory.assert_not_called()
        assert "GITHUB_TOKEN" not in __import__("os").environ
        assert "No GitHub token" in capsys.readouterr().err

    def test_no_v4_module_imports_dotenv(self):
        for source in V4_SOURCE.glob("*.py"):
            assert "dotenv" not in source.read_text(), source.name


class TestMain:
    def test_writes_report(self, tmp_path, monkeypatch):
        monkeypatch.setenv("GH_TOKEN", "agent-token")
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
        out = tmp_path / "out" / "report.md"
        factory = Mock(return_value=fake_client())
        code = cli.main(
            ["example-org/example-repo", "--report", str(out)],
            client_factory=factory,
            now=WINDOW_END,
        )
        assert code == 0
        factory.assert_called_once_with("agent-token")
        text = out.read_text()
        assert "Everything here is provisional." in text
        assert "@example-org/payments" in text

    def test_report_says_when_it_ran_and_which_commit(self, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_TOKEN", "t")
        code = cli.main(
            ["example-org/example-repo"],
            client_factory=Mock(return_value=fake_client()),
            now=WINDOW_END,
            commit_reader=lambda: ("494a8a2", False),
        )
        assert code == 0
        local = WINDOW_END.astimezone()
        hour = local.hour % 12 or 12
        noon = "AM" if local.hour < 12 else "PM"
        assert (
            f"Run on {local:%B} {local.day}, {local.year} at {hour}:{local:%M} {noon} "
            f"{local:%Z}, by Aints v4 preview at commit 494a8a2."
        ) in capsys.readouterr().out

    def test_report_says_when_the_code_had_local_changes(self, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_TOKEN", "t")
        cli.main(
            ["example-org/example-repo"],
            client_factory=Mock(return_value=fake_client()),
            now=WINDOW_END,
            commit_reader=lambda: ("494a8a2", True),
        )
        assert ", by Aints v4 preview at commit 494a8a2, with local changes." in (
            capsys.readouterr().out
        )

    def test_without_a_commit_the_report_leaves_the_version_out(self, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_TOKEN", "t")
        cli.main(
            ["example-org/example-repo"],
            client_factory=Mock(return_value=fake_client()),
            now=WINDOW_END,
            commit_reader=lambda: None,
        )
        out = capsys.readouterr().out
        assert "Run on " in out
        assert "by Aints" not in out

    def test_prints_report_without_report_path(self, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_TOKEN", "t")
        code = cli.main(
            ["example-org/example-repo"], client_factory=Mock(return_value=fake_client())
        )
        assert code == 0
        assert "Everything here is provisional." in capsys.readouterr().out

    def test_config_marks_agent_accounts(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_TOKEN", "t")
        config = tmp_path / "aints.toml"
        config.write_text('agent_accounts = ["agent-example"]\n')
        cli.main(
            ["example-org/example-repo", "--config", str(config)],
            client_factory=Mock(return_value=fake_client()),
            now=WINDOW_END,
        )
        out = capsys.readouterr().out
        people = next(line for line in out.splitlines() if line.startswith("- People:"))
        assert "agent-example" not in people

    def test_bad_config_is_an_error(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_TOKEN", "t")
        config = tmp_path / "aints.toml"
        config.write_text("agent_accounts = 3\n")
        code = cli.main(["o/r", "--config", str(config)], client_factory=Mock())
        assert code == 2
        assert "agent_accounts" in capsys.readouterr().err

    def test_config_adds_test_patterns(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_TOKEN", "t")
        config = tmp_path / "aints.toml"
        config.write_text('test_patterns = ["*Check.scala"]\n')
        code = cli.main(
            ["example-org/example-repo", "--config", str(config)],
            client_factory=Mock(return_value=fake_client()),
            now=WINDOW_END,
        )
        assert code == 0
        out = capsys.readouterr().out
        line = next(line for line in out.splitlines() if "From the configuration" in line)
        assert "`*Check.scala`" in line

    def test_bad_test_patterns_are_an_error(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_TOKEN", "t")
        config = tmp_path / "aints.toml"
        config.write_text('test_patterns = "tests/"\n')
        code = cli.main(["o/r", "--config", str(config)], client_factory=Mock())
        assert code == 2
        assert "test_patterns" in capsys.readouterr().err

    def test_config_adds_agent_config_patterns(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_TOKEN", "t")
        config = tmp_path / "aints.toml"
        config.write_text('agent_config_patterns = ["ai/"]\n')
        code = cli.main(
            ["example-org/example-repo", "--config", str(config)],
            client_factory=Mock(return_value=fake_client()),
            now=WINDOW_END,
        )
        assert code == 0
        out = capsys.readouterr().out
        line = next(line for line in out.splitlines() if "Added by the configuration" in line)
        assert "`ai/`" in line

    def test_reads_agent_configuration_from_the_repository(self, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_TOKEN", "t")
        code = cli.main(
            ["example-org/example-repo"],
            client_factory=Mock(return_value=fake_client()),
            now=WINDOW_END,
        )
        assert code == 0
        out = capsys.readouterr().out
        line = next(line for line in out.splitlines() if "Found in the repository" in line)
        assert "`AGENTS.md`" in line

    def test_bad_agent_config_patterns_are_an_error(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_TOKEN", "t")
        config = tmp_path / "aints.toml"
        config.write_text("agent_config_patterns = 1\n")
        code = cli.main(["o/r", "--config", str(config)], client_factory=Mock())
        assert code == 2
        assert "agent_config_patterns" in capsys.readouterr().err

    def test_github_error_is_reported(self, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_TOKEN", "t")
        client = Mock()
        client.get_repo.side_effect = RuntimeError("boom")
        code = cli.main(["o/r"], client_factory=Mock(return_value=client))
        assert code == 1
        assert "boom" in capsys.readouterr().err

    def test_module_entry_point(self):
        with patch("scanner.v4.cli.main", return_value=0) as main:
            try:
                runpy.run_module("scanner.v4", run_name="__main__")
            except SystemExit as exit_:
                assert exit_.code == 0
        main.assert_called_once_with()


class TestRealClient:
    def test_builds_an_authenticated_client_without_calling_github(self):
        from github import Github

        assert isinstance(cli._github("a-token"), Github)
