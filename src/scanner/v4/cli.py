"""The v4 command: `python -m scanner.v4 owner/repo`. Thin orchestration only.

The GitHub token comes only from the environment, GITHUB_TOKEN then GH_TOKEN. v4 never loads a
.env file: under scripts/agent.sh the environment holds the agent's token, and .env may hold the
owner's.
"""

import argparse
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from github import Auth, Github

from scanner.models import ObservationWindow
from scanner.v4.assessment import assess
from scanner.v4.config import (
    load_account_lists,
    load_agent_config_patterns,
    load_roster,
    load_size_excluded_patterns,
    load_test_patterns,
)
from scanner.v4.detectors import changes_through_prs, pushes_to_list
from scanner.v4.github_source import (
    fetch_agent_config,
    fetch_branch_activity,
    fetch_codeowners,
    fetch_commit_subjects,
    fetch_merged_prs,
    fetch_opening_apps,
    fetch_required_checks,
    with_opening_apps,
)
from scanner.v4.record import build_records, can_overwrite, records_folder
from scanner.v4.record_read import RecordError, read_records
from scanner.v4.reporter import render
from scanner.v4.version import aints_commit

WINDOW_DAYS = 90


def resolve_token(environ: Mapping[str, str]) -> str | None:
    """GITHUB_TOKEN, falling back to GH_TOKEN. Never read from a file."""
    return environ.get("GITHUB_TOKEN") or environ.get("GH_TOKEN") or None


def _github(token: str) -> Any:
    return Github(auth=Auth.Token(token))


def main(
    argv: Sequence[str] | None = None,
    client_factory: Callable[[str], Any] = _github,
    now: datetime | None = None,
    commit_reader: Callable[[], tuple[str, bool] | None] = aints_commit,
) -> int:
    """Run a v4 scan of one repository. Returns the exit code.

    The clock and Aints' own commit are each read once, here, and passed to the report.
    """
    parser = argparse.ArgumentParser(
        prog="python -m scanner.v4",
        description="Aints v4 preview: scan one repository. Every level it reports is provisional.",
    )
    parser.add_argument("repo", help="Repository to scan, as owner/repo")
    parser.add_argument("--report", "-r", help="Write the markdown report here (default: print)")
    parser.add_argument(
        "--config",
        "-c",
        help=(
            "TOML file listing agent_accounts, machine_accounts, test_patterns, "
            "agent_config_patterns and size_excluded_patterns, and a team roster (teams and "
            "primary_teams)"
        ),
    )
    parser.add_argument(
        "--record",
        metavar="FOLDER",
        help=(
            "An earlier scan's conversation records folder, filled in after the conversation: "
            "the report shows what each one recorded beside its finding"
        ),
    )
    args = parser.parse_args(argv)
    if args.record and args.report and _same_folder(args.record, records_folder(args.report)):
        print(
            "--record and --report point to the same records folder. Give --report a new name. "
            "Nothing was written.",
            file=sys.stderr,
        )
        return 2

    token = resolve_token(os.environ)
    if not token:
        print(
            "No GitHub token: set GITHUB_TOKEN or GH_TOKEN in the environment. "
            "v4 doesn't read .env files.",
            file=sys.stderr,
        )
        return 2
    try:
        lists = load_account_lists(args.config)
        roster = load_roster(args.config, lists)
        test_patterns = load_test_patterns(args.config)
        config_patterns = load_agent_config_patterns(args.config)
        size_patterns = load_size_excluded_patterns(args.config)
    except (OSError, ValueError) as error:
        print(f"Can't read the configuration: {error}", file=sys.stderr)
        return 2

    end = now or datetime.now(timezone.utc)
    window = ObservationWindow(start_date=end - timedelta(days=WINDOW_DAYS), end_date=end)
    try:
        repo = client_factory(token).get_repo(args.repo)
        pulls = with_opening_apps(fetch_merged_prs(repo, window), fetch_opening_apps(repo, window))
        source = fetch_codeowners(repo)
        agent_config = fetch_agent_config(repo, config_patterns)
        required_checks = fetch_required_checks(repo)
        branch_activity = fetch_branch_activity(repo, window)
        listed = pushes_to_list(changes_through_prs(branch_activity, pulls, lists, window))
        branch_activity = replace(branch_activity, subjects=fetch_commit_subjects(repo, listed))
    except Exception as error:  # report any GitHub failure plainly, then stop
        print(f"Error reading {args.repo} from GitHub: {error}", file=sys.stderr)
        return 1

    result = assess(
        repo.full_name,
        window,
        pulls,
        source,
        lists,
        test_patterns,
        agent_config_patterns=config_patterns,
        agent_config=agent_config,
        size_patterns=size_patterns,
        roster=roster,
        required_checks=required_checks,
        branch_activity=branch_activity,
    )
    version = commit_reader()
    commit, local_changes = version if version else (None, False)
    recorded = None
    if args.record:
        try:
            recorded = read_records(args.record, result)
        except RecordError as error:
            print(f"{error} Nothing was written.", file=sys.stderr)
            return 2
    ran_at = end.astimezone()
    text = render(
        result, ran_at=ran_at, commit=commit, local_changes=local_changes, recorded=recorded
    )
    if not args.report:
        print(text)
        return 0
    folder = records_folder(args.report)
    records = build_records(result, ran_at, commit=commit, local_changes=local_changes)
    for name, record in records:
        existing = folder / name
        if existing.exists() and not can_overwrite(_read(existing), record):
            print(
                "A conversation record that's been filled in, or can't be read, is already at "
                f"{existing}. Move it somewhere safe, or give --report a different path. Nothing "
                "was written.",
                file=sys.stderr,
            )
            return 1
    path = Path(args.report)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    folder.mkdir(parents=True, exist_ok=True)
    for name, record in records:
        (folder / name).write_text(record, encoding="utf-8")
    print(f"Report saved to: {args.report}")
    print(f"Conversation records saved to: {folder}/ (one per team)")
    return 0


def _same_folder(first: str | Path, second: str | Path) -> bool:
    return Path(first).resolve() == Path(second).resolve()


def _read(path: Path) -> str:
    """A file's text, or "" (never overwritten by can_overwrite) if it can't be read as UTF-8."""
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""
