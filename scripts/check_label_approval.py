#!/usr/bin/env python3
"""Fail unless a human applied the `approved: test changes` label.

The label lets a PR change tests in ways the integrity checks would otherwise block, so it only
counts if a person applied it. This reads the PR's issue events and looks at the most recent
time the label was applied. It passes only if a human account applied it: not the agent account
(GIT_AUTHOR_NAME in .env.agent, which is the agent's GitHub login) and not a bot. If it can't
tell, it fails.

CI runs it from scripts/check.sh when the label is on the PR. It takes the PR number from
PR_NUMBER or the Actions event file (GITHUB_EVENT_PATH), the repository from GITHUB_REPOSITORY,
and uses GH_TOKEN or GITHUB_TOKEN if set. Without a token it calls the API unauthenticated,
which works for a public repository but is rate limited.
"""

import json
import os
import re
import sys
import urllib.request
from pathlib import Path

LABEL = "approved: test changes"
ENV_AGENT = Path(__file__).resolve().parent.parent / ".env.agent"
API = "https://api.github.com"
MAX_PAGES = 10
NEXT_LINK = re.compile(r'<([^>]+)>;\s*rel="next"')


class CheckError(Exception):
    """The check couldn't find out who applied the label."""


def decide(events, label, agent_login):
    """Return (ok, message) for the most recent time `label` was applied in `events`."""
    if not agent_login:
        return False, "The agent's login is unknown, so the label's author can't be checked."
    applied = [
        e
        for e in events
        if e.get("event") == "labeled" and (e.get("label") or {}).get("name") == label
    ]
    if not applied:
        return False, f"There's no record of who applied the '{label}' label."
    actor = applied[-1].get("actor") or {}
    login = actor.get("login") or ""
    kind = actor.get("type")
    if not login:
        return False, f"The account that applied the '{label}' label is unknown."
    if login.lower() == agent_login.lower():
        return False, (
            f"The '{label}' label was last applied by the agent account ({login}). "
            "Only a human can approve test changes."
        )
    if kind != "User" or login.lower().endswith("[bot]"):
        return False, (
            f"The '{label}' label was last applied by {login} (type: {kind}), not a human."
        )
    return True, f"The '{label}' label was last applied by {login}, a human."


def fetch_events(repo, pr, token, opener=urllib.request.urlopen):
    """Return every issue event on PR `pr` in `repo`, following pagination."""
    url = f"{API}/repos/{repo}/issues/{pr}/events?per_page=100"
    events = []
    for _ in range(MAX_PAGES):
        request = urllib.request.Request(url)
        request.add_header("Accept", "application/vnd.github+json")
        if token:
            request.add_header("Authorization", f"Bearer {token}")
        try:
            with opener(request, timeout=30) as response:
                page = json.loads(response.read())
                link = response.headers.get("Link") or ""
        except OSError as error:  # URLError, HTTPError and timeouts are all OSErrors
            raise CheckError(f"Couldn't read the PR's events from GitHub: {error}") from error
        except ValueError as error:
            raise CheckError(f"GitHub returned something that isn't JSON: {error}") from error
        if not isinstance(page, list):
            raise CheckError(f"GitHub returned an unexpected response: {page!r:.200}")
        events.extend(page)
        match = NEXT_LINK.search(link)
        if not match:
            return events
        url = match.group(1)
    raise CheckError(f"The PR has more than {MAX_PAGES} pages of events; not checking further.")


def agent_login(env_file=ENV_AGENT):
    """Return the agent's GitHub login: GIT_AUTHOR_NAME in .env.agent."""
    try:
        text = Path(env_file).read_text()
    except OSError as error:
        raise CheckError(f"Couldn't read {env_file}: {error}") from error
    match = re.search(r'^GIT_AUTHOR_NAME="([^"]*)"\s*$', text, re.MULTILINE)
    if not match or not match.group(1):
        raise CheckError(f"{env_file} doesn't name the agent (GIT_AUTHOR_NAME).")
    return match.group(1)


def _pr_number():
    if os.environ.get("PR_NUMBER"):
        return int(os.environ["PR_NUMBER"])
    event_path = os.environ.get("GITHUB_EVENT_PATH")
    if event_path:
        try:
            event = json.loads(Path(event_path).read_text())
            return int(event["pull_request"]["number"])
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise CheckError(f"The CI event isn't a pull request: {error!r}") from error
    raise CheckError("No pull request to check: set PR_NUMBER, or run this in CI on a PR.")


def main():
    try:
        pr = _pr_number()
        repo = os.environ.get("GITHUB_REPOSITORY")
        if not repo:
            raise CheckError("No repository to check: set GITHUB_REPOSITORY.")
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        login = agent_login()
        events = fetch_events(repo, pr, token)
    except CheckError as error:
        print(f"Label check failed closed: {error}", file=sys.stderr)
        return 1
    ok, message = decide(events, LABEL, login)
    print(message, file=sys.stdout if ok else sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
