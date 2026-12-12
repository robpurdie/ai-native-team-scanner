"""Tests for scripts/check_label_approval.py.

The 'approved: test changes' label lets a PR change tests in ways the integrity checks would
otherwise block. It only counts if a human applied it: CI fails when the most recent time it was
applied, it was applied by the agent account or a bot, and fails closed when it can't tell.
"""

import importlib.util
import io
import json
import sys
import urllib.error
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


label_check = _load("check_label_approval")

LABEL = "approved: test changes"
AGENT = "agent-robpurdie"


def labeled(login, type_="User", label=LABEL, event="labeled"):
    actor = None if login is None else {"login": login, "type": type_}
    return {"event": event, "actor": actor, "label": {"name": label}}


def unlabeled(login, type_="User", label=LABEL):
    return labeled(login, type_, label, event="unlabeled")


class TestDecide:
    def test_passes_when_a_human_applied_the_label(self):
        ok, message = label_check.decide([labeled("robpurdie")], LABEL, AGENT)
        assert ok
        assert "robpurdie" in message

    def test_fails_when_the_agent_applied_the_label(self):
        ok, message = label_check.decide([labeled(AGENT)], LABEL, AGENT)
        assert not ok
        assert AGENT in message

    def test_agent_login_is_compared_case_insensitively(self):
        ok, _ = label_check.decide([labeled("Agent-RobPurdie")], LABEL, AGENT)
        assert not ok

    def test_fails_when_a_bot_applied_the_label(self):
        ok, _ = label_check.decide([labeled("some-app", type_="Bot")], LABEL, AGENT)
        assert not ok

    def test_fails_when_the_login_is_a_bot_login(self):
        ok, _ = label_check.decide([labeled("some-app[bot]")], LABEL, AGENT)
        assert not ok

    def test_fails_when_the_actor_type_is_not_user(self):
        ok, _ = label_check.decide([labeled("some-org", type_="Organization")], LABEL, AGENT)
        assert not ok

    def test_fails_when_the_actor_is_missing(self):
        ok, _ = label_check.decide([labeled(None)], LABEL, AGENT)
        assert not ok

    def test_fails_when_the_label_was_never_applied(self):
        events = [labeled("robpurdie", label="documentation"), {"event": "merged"}]
        ok, message = label_check.decide(events, LABEL, AGENT)
        assert not ok
        assert "no record" in message.lower()

    def test_most_recent_application_counts_agent_last(self):
        events = [labeled("robpurdie"), unlabeled("robpurdie"), labeled(AGENT)]
        ok, _ = label_check.decide(events, LABEL, AGENT)
        assert not ok

    def test_most_recent_application_counts_human_last(self):
        events = [labeled(AGENT), unlabeled("robpurdie"), labeled("robpurdie")]
        ok, _ = label_check.decide(events, LABEL, AGENT)
        assert ok

    def test_other_labels_applied_later_are_ignored(self):
        events = [labeled("robpurdie"), labeled(AGENT, label="documentation")]
        ok, _ = label_check.decide(events, LABEL, AGENT)
        assert ok

    def test_fails_closed_when_the_agent_login_is_unknown(self):
        ok, _ = label_check.decide([labeled("robpurdie")], LABEL, "")
        assert not ok


class FakeResponse(io.BytesIO):
    def __init__(self, body, link=None):
        super().__init__(body if isinstance(body, bytes) else json.dumps(body).encode())
        self.headers = {"Link": link} if link else {}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def fake_opener(pages):
    """Return an opener serving each URL from `pages`, and the list of requests it saw."""
    seen = []

    def opener(request, timeout=None):
        seen.append(request)
        response = pages[request.full_url]
        if isinstance(response, Exception):
            raise response
        return response

    return opener, seen


BASE = "https://api.github.com/repos/o/r/issues/7/events?per_page=100"


class TestFetchEvents:
    def test_follows_pagination(self):
        page2 = "https://api.github.com/repositories/1/issues/7/events?per_page=100&page=2"
        opener, _ = fake_opener(
            {
                BASE: FakeResponse([labeled(AGENT)], link=f'<{page2}>; rel="next"'),
                page2: FakeResponse([labeled("robpurdie")]),
            }
        )
        events = label_check.fetch_events("o/r", 7, None, opener)
        assert [e["actor"]["login"] for e in events] == [AGENT, "robpurdie"]

    def test_sends_the_token_when_there_is_one(self):
        opener, seen = fake_opener({BASE: FakeResponse([])})
        label_check.fetch_events("o/r", 7, "tok", opener)
        assert seen[0].get_header("Authorization") == "Bearer tok"

    def test_works_without_a_token(self):
        opener, seen = fake_opener({BASE: FakeResponse([])})
        assert label_check.fetch_events("o/r", 7, None, opener) == []
        assert seen[0].get_header("Authorization") is None

    def test_http_error_raises(self):
        error = urllib.error.HTTPError(BASE, 403, "rate limited", {}, None)
        opener, _ = fake_opener({BASE: error})
        with pytest.raises(label_check.CheckError):
            label_check.fetch_events("o/r", 7, None, opener)

    def test_timeout_raises(self):
        opener, _ = fake_opener({BASE: TimeoutError("timed out")})
        with pytest.raises(label_check.CheckError):
            label_check.fetch_events("o/r", 7, None, opener)

    def test_bad_json_raises(self):
        opener, _ = fake_opener({BASE: FakeResponse(b"not json")})
        with pytest.raises(label_check.CheckError):
            label_check.fetch_events("o/r", 7, None, opener)

    def test_non_list_response_raises(self):
        opener, _ = fake_opener({BASE: FakeResponse({"message": "Not Found"})})
        with pytest.raises(label_check.CheckError):
            label_check.fetch_events("o/r", 7, None, opener)

    def test_too_many_pages_raises(self):
        def opener(request, timeout=None):
            return FakeResponse([], link=f'<{request.full_url}x>; rel="next"')

        with pytest.raises(label_check.CheckError):
            label_check.fetch_events("o/r", 7, None, opener)


class TestAgentLogin:
    def test_reads_the_agent_login_from_env_agent(self):
        assert label_check.agent_login(REPO / ".env.agent") == AGENT

    def test_fails_closed_when_the_file_is_missing(self, tmp_path):
        with pytest.raises(label_check.CheckError):
            label_check.agent_login(tmp_path / "missing")

    def test_fails_closed_when_the_name_is_missing(self, tmp_path):
        env_file = tmp_path / ".env.agent"
        env_file.write_text('GIT_AUTHOR_EMAIL="x@example.com"\nGIT_AUTHOR_NAME=""\n')
        with pytest.raises(label_check.CheckError):
            label_check.agent_login(env_file)


class TestMain:
    def run(self, monkeypatch, env, events=None):
        for key in ("PR_NUMBER", "GITHUB_EVENT_PATH", "GITHUB_REPOSITORY", "GH_TOKEN"):
            monkeypatch.delenv(key, raising=False)
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        seen = {}

        def fetch(repo, pr, token, opener=None):
            seen.update(repo=repo, pr=pr, token=token)
            return events if events is not None else []

        monkeypatch.setattr(label_check, "fetch_events", fetch)
        return label_check.main(), seen

    def test_passes_when_a_human_applied_the_label(self, monkeypatch):
        env = {"PR_NUMBER": "7", "GITHUB_REPOSITORY": "o/r", "GH_TOKEN": "tok"}
        code, seen = self.run(monkeypatch, env, [labeled("robpurdie")])
        assert code == 0
        assert seen == {"repo": "o/r", "pr": 7, "token": "tok"}

    def test_fails_when_the_agent_applied_the_label(self, monkeypatch):
        env = {"PR_NUMBER": "7", "GITHUB_REPOSITORY": "o/r"}
        code, _ = self.run(monkeypatch, env, [labeled(AGENT)])
        assert code == 1

    def test_reads_the_pr_number_from_the_event_file(self, monkeypatch, tmp_path):
        event_file = tmp_path / "event.json"
        event_file.write_text(json.dumps({"pull_request": {"number": 42}}))
        env = {"GITHUB_EVENT_PATH": str(event_file), "GITHUB_REPOSITORY": "o/r"}
        code, seen = self.run(monkeypatch, env, [labeled("robpurdie")])
        assert code == 0
        assert seen["pr"] == 42

    def test_fails_closed_without_a_pr_number(self, monkeypatch, capsys):
        code, seen = self.run(monkeypatch, {"GITHUB_REPOSITORY": "o/r"})
        assert code == 1
        assert seen == {}
        assert "pull request" in capsys.readouterr().err.lower()

    def test_fails_closed_when_the_event_is_not_a_pull_request(self, monkeypatch, tmp_path):
        event_file = tmp_path / "event.json"
        event_file.write_text(json.dumps({"ref": "refs/heads/main"}))
        env = {"GITHUB_EVENT_PATH": str(event_file), "GITHUB_REPOSITORY": "o/r"}
        code, seen = self.run(monkeypatch, env)
        assert code == 1
        assert seen == {}

    def test_fails_closed_without_a_repository(self, monkeypatch):
        code, seen = self.run(monkeypatch, {"PR_NUMBER": "7"})
        assert code == 1
        assert seen == {}

    def test_fails_closed_when_fetching_fails(self, monkeypatch, capsys):
        env = {"PR_NUMBER": "7", "GITHUB_REPOSITORY": "o/r"}
        for key, value in env.items():
            monkeypatch.setenv(key, value)

        def fetch(repo, pr, token, opener=None):
            raise label_check.CheckError("rate limited")

        monkeypatch.setattr(label_check, "fetch_events", fetch)
        assert label_check.main() == 1
        assert "rate limited" in capsys.readouterr().err
