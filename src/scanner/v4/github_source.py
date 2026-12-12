"""The only v4 module that talks to GitHub: turns API objects into v4 model objects."""

from typing import Any

from github import GithubException, UnknownObjectException

from scanner.models import ObservationWindow
from scanner.v4.models import CodeownersSource, PullRequest

# The status GitHub returns when a token isn't allowed to read something.
FORBIDDEN = 403

# Where GitHub looks for CODEOWNERS, in the order it looks.
CODEOWNERS_PATHS = (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS")


def fetch_merged_prs(repo: Any, window: ObservationWindow) -> list:
    """Merged PRs whose merge falls in the window, newest activity first."""
    pulls = []
    for pull in repo.get_pulls(state="closed", sort="updated", direction="desc"):
        if pull.updated_at < window.start_date:
            break  # sorted by last update: nothing older can have merged in the window
        merged = pull.merged_at
        if merged is None or not window.start_date <= merged <= window.end_date:
            continue
        commits = list(pull.get_commits())
        ci_times, ci_unread = _fetch_ci(repo, pull, commits)
        pulls.append(
            PullRequest(
                number=pull.number,
                author=pull.user.login,
                author_is_bot=pull.user.type == "Bot",
                merged_at=merged,
                commit_messages=tuple(c.commit.message for c in commits),
                files=tuple(f.filename for f in pull.get_files()),
                ci_times=ci_times,
                ci_unread=ci_unread,
            )
        )
    return pulls


def _fetch_ci(repo: Any, pull: Any, commits: list) -> tuple:
    """When each check run started and each status was created on the PR's final commit, and
    which of the two couldn't be read. Every check run, not only the latest of each name, so a
    run repeated after the merge doesn't hide the one before it.
    """
    sha = pull.head.sha
    head = next((c for c in commits if c.sha == sha), None) or repo.get_commit(sha)
    times: list = []
    unread: list = []
    sources = (
        ("check runs", lambda: head.get_check_runs(filter="all"), "started_at"),
        ("commit statuses", head.get_statuses, "created_at"),
    )
    for name, fetch, attribute in sources:
        try:
            times.extend(getattr(item, attribute) for item in fetch())
        except GithubException as error:
            if error.status != FORBIDDEN:
                raise
            unread.append(name)
    return tuple(times), tuple(unread)


def fetch_codeowners(repo: Any) -> CodeownersSource:
    """The repository's CODEOWNERS file on its default branch, if it has one and it's readable."""
    for path in CODEOWNERS_PATHS:
        try:
            content = repo.get_contents(path)
        except UnknownObjectException:
            continue
        except GithubException as error:
            return CodeownersSource(status="unreadable", path=path, error=str(error))
        return CodeownersSource(
            status="found", path=path, text=content.decoded_content.decode("utf-8")
        )
    return CodeownersSource(status="missing")
