"""The only v4 module that talks to GitHub: turns API objects into v4 model objects."""

from typing import Any

from github import GithubException, UnknownObjectException

from scanner.models import ObservationWindow
from scanner.v4.models import CodeownersSource, PullRequest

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
        pulls.append(
            PullRequest(
                number=pull.number,
                author=pull.user.login,
                author_is_bot=pull.user.type == "Bot",
                merged_at=merged,
                commit_messages=tuple(c.commit.message for c in pull.get_commits()),
                files=tuple(f.filename for f in pull.get_files()),
            )
        )
    return pulls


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
