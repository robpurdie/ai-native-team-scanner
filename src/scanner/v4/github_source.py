"""The only v4 module that talks to GitHub: turns API objects into v4 model objects."""

from dataclasses import replace
from datetime import datetime
from typing import Any
from urllib.parse import parse_qs, quote, urlparse

from github import GithubException, UnknownObjectException

from scanner.models import ObservationWindow
from scanner.v4.detectors import DELETED_ACCOUNT
from scanner.v4.models import (
    AgentConfigPatterns,
    AgentConfigSource,
    BranchActivitySource,
    BranchRule,
    BranchUpdate,
    CiResult,
    CodeownersSource,
    Comment,
    PullRequest,
    RequiredCheck,
    RequiredChecksSource,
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

# What GitHub returns when a token can't read a setting: not signed in, not allowed, or not shown.
CANT_READ = (401, 403, 404)

# How many of a branch's rules one request asks for. A list this long may have been cut short.
RULES_PAGE = 100

# How many updates to a branch one request asks GitHub's record of changes for, its most.
ACTIVITY_PAGE = 100

# What GitHub returns for a commit it can't show: not allowed, not found, or no longer there.
NO_COMMIT = CANT_READ + (422,)

# What GitHub returns when its issues list can't be read: not allowed, not found, or gone.
NO_ISSUES = CANT_READ + (410,)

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
                merge_sha=pull.merge_commit_sha or "",
                base=pull.base.ref or "",
            )
        )
    return pulls


def fetch_opening_apps(repo: Any, window: ObservationWindow) -> dict | None:
    """The app that opened each closed issue and PR updated since the window began, by number: its
    slug, or "" when no app did. None when GitHub's issues list can't be read. Only the issues list
    carries performed_via_github_app, at one call per page, not the pull request list (decision 43).
    It lists PRs even where issues are switched off.
    """
    apps = {}
    try:
        for issue in repo.get_issues(
            state="closed", sort="updated", direction="desc", since=window.start_date
        ):
            if issue.updated_at < window.start_date:
                break  # sorted by last update: nothing older can have merged in the window
            app = issue.performed_via_github_app
            apps[issue.number] = (app.slug or "") if app is not None else ""
    except GithubException as error:
        if error.status not in NO_ISSUES:
            raise
        return None
    return apps


def with_opening_apps(pulls: list, apps: dict | None) -> list:
    """Each PR with the app that opened it: its slug, "" for none, or None when it couldn't be
    checked, because the list couldn't be read or didn't hold the PR. Never left as it was built.
    """
    found = apps or {}
    return [replace(pull, opened_by_app=found.get(pull.number)) for pull in pulls]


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
        author_association=review.author_association or "",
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


def fetch_required_checks(repo: Any) -> RequiredChecksSource:
    """GitHub's settings for the default branch now, for signal 5b: the rules every ruleset sets on
    it, organization and enterprise rulesets included, and the checks branch protection requires.
    Two calls, both open to read access; never the admin-only branch protection endpoint.
    """
    branch = repo.default_branch
    rules: tuple = ()
    rules_status, rules_error, complete = "read", "", True
    try:
        _, data = repo.requester.requestJsonAndCheck(
            "GET",
            f"{repo.url}/rules/branches/{quote(branch, safe='')}",
            parameters={"per_page": RULES_PAGE},
        )
        rules = tuple(_branch_rule(item, repo.id) for item in data)
        complete = len(data) < RULES_PAGE
    except GithubException as error:
        if error.status not in CANT_READ:
            raise
        rules_status, rules_error = "unreadable", str(error)
    protection = _protection(repo, branch)
    return RequiredChecksSource(
        branch=branch,
        rules=rules,
        rules_status=rules_status,
        rules_complete=complete,
        rules_error=rules_error,
        **protection,
    )


def _branch_rule(item: dict, repo_id: Any) -> BranchRule:
    """One rule as GitHub returned it, with the checks it names: status checks by name, workflows
    by their file's path.
    """
    kind = item.get("type", "")
    parameters = item.get("parameters") or {}
    checks: tuple = ()
    if kind == "required_status_checks":
        checks = tuple(
            RequiredCheck(entry["context"])
            for entry in parameters.get("required_status_checks", [])
        )
    elif kind == "workflows":
        checks = tuple(
            RequiredCheck(
                entry["path"],
                workflow=True,
                other_repository=entry.get("repository_id", repo_id) != repo_id,
            )
            for entry in parameters.get("workflows", [])
        )
    return BranchRule(kind, item.get("ruleset_id"), checks)


def _protection(repo: Any, branch: str) -> dict:
    """What the branch's own page says of branch protection. Without a protection part, it's
    unreadable, not none. Its checks count only when it's on and enforced for someone.
    """
    try:
        data = repo.get_branch(branch).raw_data
    except GithubException as error:
        if error.status not in CANT_READ:
            raise
        return {"protection_status": "unreadable", "protection_error": str(error)}
    protection = data.get("protection")
    if protection is None:
        return {
            "protection_status": "unreadable",
            "protection_error": "GitHub didn't show branch protection for this branch",
            "protected": bool(data.get("protected")),
        }
    status = protection.get("required_status_checks") or {}
    level = status.get("enforcement_level", "off")
    names = list(status.get("contexts") or [])
    names += [c["context"] for c in status.get("checks") or [] if c["context"] not in names]
    enforced = bool(protection.get("enabled")) and level != "off" and bool(names)
    return {
        "protection_status": "read",
        "protection_checks": tuple(RequiredCheck(n) for n in names) if enforced else (),
        "admins_exempt": enforced and level == "non_admins",
        "protected": bool(data.get("protected")),
    }


def fetch_branch_activity(repo: Any, window: ObservationWindow) -> BranchActivitySource:
    """GitHub's record of changes to the default branch, for signal 5c (decision 42): one call
    for the record's oldest entry, then one per 100 updates, newest first, back to the window's
    start. Updates after the window are left out. A record that can't be read is unreadable.
    """
    branch = repo.default_branch
    url = f"{repo.url}/activity"
    ref = f"refs/heads/{branch}"
    updates: list = []
    try:
        _, oldest = repo.requester.requestJsonAndCheck(
            "GET", url, parameters={"ref": ref, "direction": "asc", "per_page": 1}
        )
        parameters: dict = {"ref": ref, "per_page": ACTIVITY_PAGE}
        while True:
            headers, data = repo.requester.requestJsonAndCheck("GET", url, parameters=parameters)
            page = [_branch_update(item) for item in data]
            updates += [u for u in page if window.start_date <= u.at <= window.end_date]
            cursor = _next_cursor(headers)
            if cursor is None or any(u.at < window.start_date for u in page):
                break
            parameters = {**parameters, "after": cursor}
    except GithubException as error:
        if error.status not in CANT_READ:
            raise
        return BranchActivitySource(branch=branch, status="unreadable", error=str(error))
    first: dict = oldest[0] if oldest else {}
    return BranchActivitySource(
        branch=branch,
        status="read",
        updates=tuple(updates),
        starts_at=_activity_time(first) if first else None,
        starts_with_creation=first.get("activity_type") == "branch_creation",
    )


def _activity_time(item: dict) -> datetime:
    return datetime.fromisoformat(item["timestamp"])


def _branch_update(item: dict) -> BranchUpdate:
    """One entry of GitHub's record of changes to a branch. With no actor, GitHub didn't say."""
    actor = item.get("actor") or {}
    return BranchUpdate(
        kind=item.get("activity_type", ""),
        at=_activity_time(item),
        actor=actor.get("login", ""),
        actor_is_bot=actor.get("type") == "Bot",
        before=item.get("before", ""),
        after=item.get("after", ""),
    )


def _next_cursor(headers: dict) -> str | None:
    """The cursor for the next page, from the Link header, or None on the last page."""
    for part in (headers.get("link") or "").split(","):
        if 'rel="next"' in part:
            query = parse_qs(urlparse(part.split(";")[0].strip(" <>")).query)
            return query.get("after", [None])[0]
    return None


def fetch_commit_subjects(repo: Any, shas: tuple) -> tuple:
    """(commit, the first line of its message) for each commit, one call each; "" for a commit
    GitHub can't show.
    """
    subjects = []
    for sha in shas:
        try:
            message = repo.get_commit(sha).commit.message or ""
        except GithubException as error:
            if error.status not in NO_COMMIT:
                raise
            message = ""
        subjects.append((sha, message.splitlines()[0] if message else ""))
    return tuple(subjects)
