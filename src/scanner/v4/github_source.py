"""The only v4 module that talks to GitHub: turns API objects into v4 model objects."""

from typing import Any

from github import GithubException, UnknownObjectException

from scanner.models import ObservationWindow
from scanner.v4.detectors import DELETED_ACCOUNT
from scanner.v4.models import (
    AgentConfigPatterns,
    AgentConfigSource,
    CiResult,
    CodeownersSource,
    Comment,
    PullRequest,
    Review,
)
from scanner.v4.paths import path_matches
from scanner.v4.thresholds import QUICK_APPROVAL_MIN_LINES

# The status GitHub returns when a token isn't allowed to read something.
FORBIDDEN = 403

# What GitHub returns for the file list of a repository with no commits, or no default branch.
NO_FILES = (404, 409)

# GitHub lists at most this many files of a PR. A list this long may have been cut short.
FILE_LIST_LIMIT = 3000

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
        head = _head(repo, pull, commits)
        ci_times, ci_unread, ci_results = _fetch_ci(head)
        reviews, reviews_unread = _fetch_reviews(pull)
        files = list(pull.get_files())
        file_lines = tuple((f.filename, f.additions, f.deletions) for f in files)
        comments, comments_unread = (), True
        if sum(added + removed for _, added, removed in file_lines) >= QUICK_APPROVAL_MIN_LINES:
            # Leaving files out of the count only lowers it: a smaller PR can't be a quick
            # approval (signal 10), so its comments aren't needed.
            comments, comments_unread = _fetch_comments(pull)
        pulls.append(
            PullRequest(
                number=pull.number,
                author=pull.user.login,
                author_is_bot=pull.user.type == "Bot",
                merged_at=merged,
                commit_messages=tuple(c.commit.message for c in commits),
                files=tuple(f.filename for f in files),
                ci_times=ci_times,
                ci_unread=ci_unread,
                ci_results=ci_results,
                reviews=reviews,
                reviews_unread=reviews_unread,
                title=pull.title or "",
                file_lines=file_lines,
                lines_unread=False,
                files_complete=len(files) < FILE_LIST_LIMIT,
                head_committed_at=_committed_at(head),
                comments=comments,
                comments_unread=comments_unread,
                head_sha=pull.head.sha or "",
                assignees=tuple((a.login, a.type == "Bot") for a in pull.assignees),
            )
        )
    return pulls


def _head(repo: Any, pull: Any, commits: list) -> Any:
    """The PR's final commit, from its commits if it's there."""
    sha = pull.head.sha
    return next((c for c in commits if c.sha == sha), None) or repo.get_commit(sha)


def _committed_at(head: Any) -> Any:
    """The final commit's committer date, which a rebase rewrites; None if it has none."""
    committer = head.commit.committer
    return committer.date if committer is not None else None


def _fetch_ci(head: Any) -> tuple:
    """When each check run started and each status was created on the PR's final commit, which of
    the two couldn't be read, and each one as a CiResult. Every check run, not only the latest of
    each name, so a run repeated after the merge doesn't hide the one before it.
    """
    results: list = []
    unread: list = []
    sources = (
        ("check runs", lambda: head.get_check_runs(filter="all"), _check_run),
        ("commit statuses", head.get_statuses, _status),
    )
    for name, fetch, convert in sources:
        try:
            results.extend(convert(item) for item in fetch())
        except GithubException as error:
            if error.status != FORBIDDEN:
                raise
            unread.append(name)
    return tuple(r.started_at for r in results), tuple(unread), tuple(results)


def _fetch_reviews(pull: Any) -> tuple:
    """The PR's reviews, and whether they couldn't be read. One call per page of reviews."""
    try:
        return tuple(_review(review) for review in pull.get_reviews()), False
    except GithubException as error:
        if error.status != FORBIDDEN:
            raise
        return (), True


def _fetch_comments(pull: Any) -> tuple:
    """The PR's line comments and conversation comments, and whether either couldn't be read. One
    call per page of each.
    """
    comments: list = []
    unread = False
    for kind, fetch in (
        ("line", pull.get_review_comments),
        ("conversation", pull.get_issue_comments),
    ):
        try:
            comments.extend(_comment(item, kind) for item in fetch())
        except GithubException as error:
            if error.status != FORBIDDEN:
                raise
            unread = True
    return tuple(comments), unread


def _comment(item: Any, kind: str) -> Comment:
    """A comment as GitHub returned it. With no user, the account was deleted."""
    user = item.user
    return Comment(
        author=user.login if user is not None else DELETED_ACCOUNT,
        author_is_bot=user is not None and user.type == "Bot",
        created_at=item.created_at,
        kind=kind,
    )


def _review(review: Any) -> Review:
    """A review as GitHub returned it. With no user, the account was deleted."""
    user = review.user
    return Review(
        reviewer=user.login if user is not None else DELETED_ACCOUNT,
        reviewer_is_bot=user is not None and user.type == "Bot",
        state=review.state,
        submitted_at=review.submitted_at,
        commit_id=review.commit_id or None,
    )


def _check_run(run: Any) -> CiResult:
    """A check run, by name. One that hasn't completed has no completion time or outcome."""
    done = run.status == "completed"
    return CiResult(
        source="check runs",
        name=run.name,
        started_at=run.started_at,
        completed_at=run.completed_at if done else None,
        outcome=(run.conclusion or "") if done else "",
    )


def _status(status: Any) -> CiResult:
    """A commit status, by context. A pending status is still running; others finish at once."""
    pending = status.state == "pending"
    return CiResult(
        source="commit statuses",
        name=status.context,
        started_at=status.created_at,
        completed_at=None if pending else status.created_at,
        outcome=status.state,
    )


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


def fetch_agent_config(repo: Any, patterns: AgentConfigPatterns) -> AgentConfigSource:
    """Agent configuration on the default branch now: one call for its whole file list. A list
    GitHub cut short, with nothing found in it, is unreadable, not missing.
    """
    try:
        tree = repo.get_git_tree(repo.default_branch, recursive=True)
    except GithubException as error:
        if error.status in NO_FILES:
            return AgentConfigSource(status="missing")
        if error.status != FORBIDDEN:
            raise
        return AgentConfigSource(status="unreadable", error=str(error))
    paths = tuple(
        sorted(
            entry.path
            for entry in tree.tree
            if entry.type == "blob"
            and any(path_matches(pattern, entry.path) for pattern in patterns.all)
        )
    )
    if paths:
        return AgentConfigSource(status="found", paths=paths)
    if tree.truncated:
        return AgentConfigSource(
            status="unreadable", error="the file list was too large to read whole"
        )
    return AgentConfigSource(status="missing")
