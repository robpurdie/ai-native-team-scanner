"""Shared helpers for the v4 tests: fake PRs and recorded-API fixtures. Never the network."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock

from github import GithubException, UnknownObjectException

from scanner.models import ObservationWindow
from scanner.v4.models import AccountLists, CodeownersSource, PullRequest

FIXTURES = Path(__file__).parent / "fixtures" / "v4"
WINDOW_END = datetime(2026, 12, 12, tzinfo=timezone.utc)
WINDOW = ObservationWindow(start_date=WINDOW_END - timedelta(days=90), end_date=WINDOW_END)
NO_LISTS = AccountLists(agent_accounts=frozenset(), machine_accounts=frozenset())
NO_CODEOWNERS = CodeownersSource(status="missing")


def pr(
    number: int = 1,
    author: str = "alice",
    is_bot: bool = False,
    messages: tuple = ("Fix a bug",),
    files: tuple = ("app.py",),
) -> PullRequest:
    """Build one merged PR inside the test window."""
    return PullRequest(
        number=number,
        author=author,
        author_is_bot=is_bot,
        merged_at=WINDOW_END - timedelta(days=1),
        commit_messages=tuple(messages),
        files=tuple(files),
    )


def prs(count: int, start: int = 1, **kwargs) -> list:
    """Build `count` merged PRs with consecutive numbers."""
    return [pr(number=start + i, **kwargs) for i in range(count)]


def codeowners(text: str, path: str = ".github/CODEOWNERS") -> CodeownersSource:
    """A CODEOWNERS file that was found and read."""
    return CodeownersSource(status="found", path=path, text=text)


def load_recorded() -> dict:
    """Load the recorded-shape fixture."""
    with open(FIXTURES / "recorded_prs.json", encoding="utf-8") as handle:
        return json.load(handle)


def _when(value):
    if value is None:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def mock_pull(data: dict) -> Mock:
    """A Mock shaped like PyGithub's PullRequest, built from recorded-shape data."""
    pull = Mock()
    pull.number = data["number"]
    pull.user.login = data["user"]["login"]
    pull.user.type = data["user"]["type"]
    pull.merged_at = _when(data["merged_at"])
    pull.updated_at = _when(data["updated_at"])
    commits = []
    for entry in data["commits"]:
        commit = Mock()
        commit.commit.message = entry["commit"]["message"]
        commits.append(commit)
    pull.get_commits.return_value = commits
    files = []
    for entry in data["files"]:
        changed = Mock()
        changed.filename = entry["filename"]
        files.append(changed)
    pull.get_files.return_value = files
    return pull


def mock_repo(recorded: dict, codeowners_error: Exception | None = None) -> Mock:
    """A Mock shaped like PyGithub's Repository, serving recorded-shape data."""
    repo = Mock()
    repo.full_name = recorded["repository"]
    repo.get_pulls.return_value = [mock_pull(p) for p in recorded["pulls"]]
    owners = recorded.get("codeowners")

    def get_contents(path):
        if codeowners_error is not None:
            raise codeowners_error
        if owners and path == owners["path"]:
            content = Mock()
            content.decoded_content = owners["text"].encode("utf-8")
            return content
        raise UnknownObjectException(404, {"message": "Not Found"}, None)

    repo.get_contents.side_effect = get_contents
    return repo


def forbidden() -> GithubException:
    """The error GitHub raises when the token can't read something."""
    return GithubException(403, {"message": "Resource not accessible by integration"}, None)
