"""A team like this repository's own, and its conversation record filled in as the real one is:
signal 8 confirmed, signal 10 revised, signal 4 confirmed, signals 2 and 5a confirmed, signal 6
revised, and Comprehension and the level's outcome left blank. Shared by the tests of reading
records back.
"""

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from scanner.v4.assessment import assess
from scanner.v4.config import BUILTIN_AGENT_CONFIG_PATTERNS
from scanner.v4.models import AccountLists, AgentConfigPatterns, AgentConfigSource, CiResult
from scanner.v4.record import build_records, toml_string
from tests.v4_helpers import MERGED_AT, NO_CODEOWNERS, WINDOW, pr, review

REPOSITORY = "robpurdie/ai-native-team-scanner"
TEAM = "Whole repository"
LISTS = AccountLists(agent_accounts=frozenset({"agent-robpurdie"}), machine_accounts=frozenset())
CONFIG = AgentConfigSource(status="found", paths=("AGENTS.md",))
RAN_AT = datetime(2026, 12, 15, 9, 30, tzinfo=timezone(timedelta(hours=-5)))

REVIEW_EXPLANATION = (
    "The owner reviews behavior and tests; the agent's code isn't read line by line."
)
TESTS_EXPLANATION = "Docs-only changes touch code paths but need no tests."

# What the real record says, finding by finding: (outcome, explanation).
REAL_OUTCOMES = {
    "ownership_spread": ("confirmed", ""),
    "review_depth": ("revised", REVIEW_EXPLANATION),
    "signal-4": ("confirmed", ""),
    "signal-2": ("confirmed", ""),
    "signal-5a": ("confirmed", ""),
    "signal-6": ("revised", TESTS_EXPLANATION),
}


def agent_pr(number: int, tests: bool = True, quick: bool = False, config: bool = False):
    """An agent's PR, approved by the owner without comment. Checks ran and passed. Quick: its
    last change came two minutes before the approval; otherwise three hours.
    """
    files = ("src/app.py",) + (("tests/test_app.py",) if tests else ())
    files += ("AGENTS.md",) if config else ()
    changed = MERGED_AT - (timedelta(minutes=2) if quick else timedelta(hours=3))
    return pr(
        number,
        author="agent-robpurdie",
        files=files,
        file_lines=tuple((f, 150, 0) for f in files),
        ci_times=(changed,),
        ci_unread=(),
        ci_results=(CiResult("check runs", "ci", changed, changed, "success"),),
        reviews=(review("robpurdie"),),
        comments=(),
        head_committed_at=changed,
    )


def this_repo_pulls(extra_without_tests: int = 0) -> list:
    """Ten PRs: the first changes AGENTS.md, four are quick approvals, and four have no tests.
    Signal 6 reads 6 of 10, Practicing; signal 10 raises its question. extra_without_tests adds
    PRs without tests, so signal 6's counts change.
    """
    pulls = [agent_pr(1, config=True)]
    pulls += [agent_pr(n, quick=n in (2, 3, 4, 5)) for n in range(2, 7)]
    pulls += [agent_pr(n, tests=False) for n in range(7, 11 + extra_without_tests)]
    return pulls


def this_repo(extra_without_tests: int = 0, repository: str = REPOSITORY):
    return assess(
        repository,
        WINDOW,
        this_repo_pulls(extra_without_tests),
        NO_CODEOWNERS,
        LISTS,
        agent_config_patterns=AgentConfigPatterns(builtin=BUILTIN_AGENT_CONFIG_PATTERNS),
        agent_config=CONFIG,
    )


def blank_record(result=None, ran_at: datetime = RAN_AT) -> str:
    """The record the scan writes for the scenario's one team, as it writes it."""
    built = build_records(result or this_repo(), ran_at)
    assert len(built) == 1
    return built[0][1]


def section_bounds(lines: list, where: str) -> tuple:
    """(start, end) of a table: "ownership_spread" or "review_depth" for signals 8 and 10's
    tables, "level.delegation" or "level.engineering", "level" (in a format 1 record),
    "comprehension", a layer, or a finding's id.
    """
    if where in ("ownership_spread", "review_depth", "intent", "behavior", "implementation"):
        header = f"[comprehension.{where}]"
        starts = [i for i, line in enumerate(lines) if line.startswith(header)]
    elif where in ("level", "level.delegation", "level.engineering", "comprehension"):
        starts = [i for i, line in enumerate(lines) if line.split("  #")[0] == f"[{where}]"]
    else:
        starts = [
            i - 1
            for i, line in enumerate(lines)
            if line == f"id = {toml_string(where)}" and lines[i - 1] == "[[finding]]"
        ]
    assert len(starts) == 1, where
    start = starts[0]
    end = next(
        (i for i in range(start + 1, len(lines)) if lines[i].startswith("[")),
        len(lines),
    )
    return start, end


def set_field(text: str, where: str, field: str, value: str) -> str:
    """The record with one field of one table set to value, written as TOML (strings quoted)."""
    lines = text.split("\n")
    start, end = section_bounds(lines, where)
    pattern = re.compile(rf"^{re.escape(field)} = .*$")
    for i in range(start, end):
        if pattern.match(lines[i]):
            lines[i] = f"{field} = {value}"
            return "\n".join(lines)
    raise AssertionError(f"no {field} in {where}")


def fill(text: str, where: str, outcome: str, explanation: str = "") -> str:
    text = set_field(text, where, "outcome", toml_string(outcome))
    return set_field(text, where, "explanation", toml_string(explanation))


def real_record(result=None) -> str:
    """The scenario's record, filled in as the real one is."""
    text = blank_record(result)
    for where, (outcome, explanation) in REAL_OUTCOMES.items():
        text = fill(text, where, outcome, explanation)
    return text


def save(folder: Path, name: str, text: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return path
