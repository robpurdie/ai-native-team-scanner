"""Shared helpers for the v4 tests: fake PRs and recorded-API fixtures. Never the network."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from github import GithubException, UnknownObjectException

from scanner.models import ObservationWindow
from scanner.v4.assessment import assess
from scanner.v4.models import AccountLists, CodeownersSource, PullRequest, Review, TeamSource

FIXTURES = Path(__file__).parent / "fixtures" / "v4"
WINDOW_END = datetime(2026, 12, 12, tzinfo=timezone.utc)
WINDOW = ObservationWindow(start_date=WINDOW_END - timedelta(days=90), end_date=WINDOW_END)
NO_LISTS = AccountLists(agent_accounts=frozenset(), machine_accounts=frozenset())
NO_CODEOWNERS = CodeownersSource(status="missing")
MERGED_AT = WINDOW_END - timedelta(days=1)


def pr(
    number: int = 1,
    author: str = "alice",
    is_bot: bool = False,
    messages: tuple = ("Fix a bug",),
    files: tuple = ("app.py",),
    ci_times: tuple | None = None,
    ci_unread: tuple | None = None,
    ci_results: tuple | None = None,
    reviews: tuple | None = None,
    reviews_unread: bool | None = None,
    title: str = "",
    file_lines: tuple | None = None,
    files_complete: bool = True,
    head_committed_at=None,
    comments: tuple | None = None,
    comments_unread: bool | None = None,
    head_sha: str = "",
    assignees: tuple = (),
    merge_sha: str = "",
    base: str = "main",
    opened_by_app: str | None = "",
) -> PullRequest:
    """Build one merged PR inside the test window. Without CI data, its CI wasn't read; without
    review data, its reviews weren't read. Given reviews (even none), they were read. The same
    goes for line counts (file_lines, as (path, additions, deletions)) and comments. assignees are
    (login, is_bot) pairs. opened_by_app is the app that opened it for a person: "" for none, None
    if it couldn't be checked.
    """
    ci = {}
    if file_lines is not None:
        ci["file_lines"] = tuple(file_lines)
        ci["lines_unread"] = False
        ci["files_complete"] = files_complete
    if comments is not None:
        ci["comments"] = tuple(comments)
        ci["comments_unread"] = False
    if comments_unread is not None:
        ci["comments_unread"] = comments_unread
    if head_committed_at is not None:
        ci["head_committed_at"] = head_committed_at
    if ci_times is not None:
        ci["ci_times"] = tuple(ci_times)
    if ci_unread is not None:
        ci["ci_unread"] = tuple(ci_unread)
    if ci_results is not None:
        ci["ci_results"] = tuple(ci_results)
    if reviews is not None:
        ci["reviews"] = tuple(reviews)
        ci["reviews_unread"] = False
    if reviews_unread is not None:
        ci["reviews_unread"] = reviews_unread
    return PullRequest(
        number=number,
        author=author,
        author_is_bot=is_bot,
        merged_at=MERGED_AT,
        commit_messages=tuple(messages),
        files=tuple(files),
        title=title,
        head_sha=head_sha,
        assignees=tuple(assignees),
        merge_sha=merge_sha,
        base=base,
        opened_by_app=opened_by_app,
        **ci,
    )


def review(
    login: str,
    state: str = "APPROVED",
    is_bot: bool = False,
    submitted_at=MERGED_AT,
    commit_id: str | None = None,
    author_association: str = "",
) -> Review:
    """One review on a PR, submitted before the merge unless it's pending. Without commit_id,
    which commit it was made on isn't known. author_association is GitHub's word for the
    reviewer's access, such as COLLABORATOR or NONE; "" when it isn't known.
    """
    return Review(
        reviewer=login,
        reviewer_is_bot=is_bot,
        state=state,
        submitted_at=submitted_at,
        commit_id=commit_id,
        author_association=author_association,
    )


def prs(count: int, start: int = 1, **kwargs) -> list:
    """Build `count` merged PRs with consecutive numbers."""
    return [pr(number=start + i, **kwargs) for i in range(count)]


def codeowners(text: str, path: str = ".github/CODEOWNERS") -> CodeownersSource:
    """A CODEOWNERS file that was found and read."""
    return CodeownersSource(status="found", path=path, text=text)


def assess_teams(
    teams: dict,
    lists: AccountLists = NO_LISTS,
    repository: str = "example-org/example-repo",
    source: CodeownersSource = NO_CODEOWNERS,
    team_source: TeamSource = TeamSource.ROSTER,
    **kwargs,
):
    """An assessment of several teams, given each team's PRs by name; a PR can be in more than one.
    Nothing the scan reads names teams yet (a roster is #86, GitHub teams #89), so this stands in
    for them, to keep every part that handles several teams tested.
    """
    pulls = {pull.number: pull for team in teams.values() for pull in team}
    with patch("scanner.v4.assessment._teams", return_value=(team_source, teams)):
        return assess(repository, WINDOW, list(pulls.values()), source, lists, **kwargs)


def load_recorded() -> dict:
    """Load the recorded-shape fixture."""
    with open(FIXTURES / "recorded_prs.json", encoding="utf-8") as handle:
        return json.load(handle)


def _when(value):
    if value is None:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


_TIMES = ("started_at", "completed_at", "created_at", "submitted_at")


def _ci_list(value) -> Mock:
    """A paginated list of check runs or statuses, or a permission error if "forbidden".
    Every field in a recorded entry is set on its item; times are parsed.
    """
    if value == "forbidden":
        return Mock(side_effect=forbidden())
    items = []
    for entry in value or []:
        item = Mock()
        for key, field_value in entry.items():
            setattr(item, key, _when(field_value) if key in _TIMES else field_value)
        items.append(item)
    return Mock(return_value=items)


def _review_list(value) -> Mock:
    """A paginated list of a PR's reviews, or a permission error if "forbidden". A review whose
    user is null (as GitHub can return for a deleted account) gets user None.
    """
    if value == "forbidden":
        return Mock(side_effect=forbidden())
    items = []
    for entry in value or []:
        item = Mock()
        if entry["user"] is None:
            item.user = None
        else:
            item.user.login = entry["user"]["login"]
            item.user.type = entry["user"]["type"]
        item.state = entry["state"]
        item.submitted_at = _when(entry.get("submitted_at"))
        item.commit_id = entry.get("commit_id")
        item.author_association = entry.get("author_association")
        items.append(item)
    return Mock(return_value=items)


def _comment_list(value) -> Mock:
    """A paginated list of a PR's line or conversation comments, or a permission error if
    "forbidden". A comment whose user is null (a deleted account) gets user None.
    """
    if value == "forbidden":
        return Mock(side_effect=forbidden())
    items = []
    for entry in value or []:
        item = Mock()
        if entry["user"] is None:
            item.user = None
        else:
            item.user.login = entry["user"]["login"]
            item.user.type = entry["user"]["type"]
        item.created_at = _when(entry.get("created_at"))
        items.append(item)
    return Mock(return_value=items)


def _mock_commit(data: dict) -> Mock:
    """A Mock shaped like PyGithub's Commit for a PR's final commit, serving its CI."""
    commit = Mock()
    commit.get_check_runs = _ci_list(data.get("check_runs"))
    commit.get_statuses = _ci_list(data.get("statuses"))
    commit.commit.committer.date = _when(data.get("head", {}).get("committed_at"))
    return commit


def mock_pull(data: dict) -> Mock:
    """A Mock shaped like PyGithub's PullRequest, built from recorded-shape data."""
    pull = Mock()
    pull.number = data["number"]
    pull.title = data.get("title")
    pull.user.login = data["user"]["login"]
    pull.user.type = data["user"]["type"]
    pull.merged_at = _when(data["merged_at"])
    pull.updated_at = _when(data["updated_at"])
    pull.head.sha = data.get("head", {}).get("sha", "")
    pull.merge_commit_sha = data.get("merge_commit_sha", "")
    pull.base.ref = data.get("base", {}).get("ref", "main")
    pull.assignees = []
    for entry in data.get("assignees", []):
        person = Mock()
        person.login = entry["login"]
        person.type = entry["type"]
        pull.assignees.append(person)
    commits = []
    for entry in data["commits"]:
        commit = _mock_commit(data) if entry.get("sha") == pull.head.sha else Mock()
        commit.sha = entry.get("sha", "")
        commit.commit.message = entry["commit"]["message"]
        commit.commit.committer.date = _when(entry["commit"].get("committer", {}).get("date"))
        commits.append(commit)
    pull.get_commits.return_value = commits
    files = []
    for entry in data["files"]:
        changed = Mock()
        changed.filename = entry["filename"]
        changed.additions = entry.get("additions", 0)
        changed.deletions = entry.get("deletions", 0)
        files.append(changed)
    pull.get_files.return_value = files
    pull.get_reviews = _review_list(data.get("reviews"))
    pull.get_review_comments = _comment_list(data.get("review_comments"))
    pull.get_issue_comments = _comment_list(data.get("issue_comments"))
    return pull


def _mock_tree(recorded: dict, error: Exception | None) -> Mock:
    """get_git_tree, serving the recorded file list of the default branch, or raising `error`."""
    if error is not None:
        return Mock(side_effect=error)
    data = recorded.get("tree") or {"truncated": False, "entries": []}
    tree = Mock()
    tree.truncated = data["truncated"]
    entries = []
    for entry in data["entries"]:
        element = Mock()
        element.path = entry["path"]
        element.type = entry["type"]
        entries.append(element)
    tree.tree = entries
    return Mock(return_value=tree)


def _serve_required_checks(repo: Mock, recorded: dict) -> None:
    """The two GETs signal 5b makes. Without recorded "required_checks" ({"rules": [...],
    "branch": {...}}), both answer 404, as for a token that can't read them: 5b is then unknown,
    never required by default.
    """
    settings = recorded.get("required_checks")
    activity = recorded.get("activity")
    not_found = GithubException(404, {"message": "Not Found"}, None)

    def request(verb, url, parameters=None):
        if url.endswith("/activity"):
            # Signal 5c's record of changes to the branch: recorded "activity" entries, newest
            # first, on one page; without them, 404, so 5c is unknown.
            if activity is None:
                raise not_found
            if (parameters or {}).get("direction") == "asc":
                return {}, list(activity[-1:])
            return {}, list(activity)
        if settings is None:
            raise not_found
        return {}, list(settings.get("rules", []))

    repo.requester.requestJsonAndCheck.side_effect = request
    if settings is None:
        repo.get_branch.side_effect = not_found
    else:
        repo.get_branch.return_value.raw_data = settings.get("branch", {})


def mock_issue(number: int, updated_at, app: str | None = None) -> Mock:
    """A Mock shaped like PyGithub's Issue in GitHub's issues list: a PR, or an issue, with the
    slug of the app that opened it, if one did (performed_via_github_app).
    """
    issue = Mock()
    issue.number = number
    issue.updated_at = updated_at
    issue.performed_via_github_app = None if app is None else Mock(slug=app)
    return issue


def mock_repo(
    recorded: dict,
    codeowners_error: Exception | None = None,
    tree_error: Exception | None = None,
    issues_error: Exception | None = None,
) -> Mock:
    """A Mock shaped like PyGithub's Repository, serving recorded-shape data. Its issues list
    serves each recorded PR, with the app in its "performed_via_github_app", if any; or
    `issues_error`, if given.
    """
    repo = Mock()
    if issues_error is not None:
        repo.get_issues.side_effect = issues_error
    else:
        repo.get_issues.return_value = [
            mock_issue(p["number"], _when(p["updated_at"]), p.get("performed_via_github_app"))
            for p in recorded["pulls"]
        ]
    repo.full_name = recorded["repository"]
    repo.id = 1
    repo.url = f"https://api.github.com/repos/{recorded['repository']}"
    _serve_required_checks(repo, recorded)
    repo.default_branch = recorded.get("default_branch", "main")
    repo.get_git_tree = _mock_tree(recorded, tree_error)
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
    heads = {p["head"]["sha"]: p for p in recorded["pulls"] if "head" in p}
    repo.get_commit.side_effect = lambda sha: _mock_commit(heads[sha])
    return repo


def forbidden() -> GithubException:
    """The error GitHub raises when the token can't read something."""
    return GithubException(403, {"message": "Resource not accessible by integration"}, None)
