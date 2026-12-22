"""The conversation record (DECISIONS.md, decision 33): one pre-filled TOML file per team, written
alongside the report, for the coach to fill in after the conversation. Record-building only: no
detection, no scoring. Every reading comes from the assessment, and each finding's wording from the
report, so the coach answers the same words the team saw. Signals 8 and 10 have no finding of their
own in the report, so their wording comes from thresholds.py, as SIGNALS.md gives it.

A record holds what the team explained, never who said it: what was observed is kept as plain
values (statuses, levels, counts and PR numbers), never the report's text, which names people.
Only `repository` and `team` can name an account, because they say which team the record is for.

The TOML is written by hand so that every field the coach fills in carries a comment listing its
allowed values. Reading records back is record_read.py's.
"""

import re
import tomllib
import unicodedata
from datetime import datetime
from pathlib import Path

from scanner.v4.models import (
    Level,
    SignalResult,
    SignalStatus,
    SkeletonAssessment,
    TeamGroup,
    Threshold,
)
from scanner.v4.reporter import team_findings, team_name
from scanner.v4.thresholds import COMPREHENSION_LAYERS, OWNERSHIP_SPREAD, REVIEW_DEPTH

# The record's format. Each change to its fields gets a new number, and earlier ones are still read
# as they were written (decision 40): 1 held one level outcome for the whole team; 2 holds one for
# each dimension; 3's Comprehension layers ask only about people's understanding.
FORMAT_VERSION = 3
READABLE_VERSIONS = (1, 2, 3)
RECORDED_BY = "coach"

# The tables under [level], one for each dimension the scan gives a level.
LEVEL_TABLES = ("delegation", "engineering")

# The fields each Comprehension layer has, in each format. Until format 3 a layer asked who
# understood it, agents and written artifacts included; only people's understanding counts
# (decision 34).
_FORMER_LAYER_FIELDS = ("understood_by", "more_than_one_person", "covered_in_review")
LAYER_FIELDS = {
    1: _FORMER_LAYER_FIELDS,
    2: _FORMER_LAYER_FIELDS,
    3: ("director_or_approver_understands", "people_who_understand", "covered_in_review"),
}

# The longest a file name gets, before ".toml" and any suffix that tells two teams apart.
MAX_FILE_NAME = 80

EXPLANATION_COMMENT = (
    "# the team's explanation, never who said it. Write it to make sense on its own: the report "
    "shows it beside its finding"
)
# Comments earlier versions of the scan wrote, which a blank record may still carry: they don't
# stop the scan replacing it.
_FORMER_COMMENTS = frozenset({"# the team's explanation, never who said it"})
OUTCOME_LINE = 'outcome = ""      # confirmed, revised or disproved'

_HEADER = (
    "# Aints conversation record, written by the scan before the conversation.",
    '# Fill in the fields marked "For the coach" after talking with the team. "" means not filled '
    "in yet.",
    "# A record holds what the team explained, never who said it: it has no field for names.",
    "# Only `repository` and `team` can name an account, because they say which team the record "
    "is for.",
    "# Keep records in your organization's private repository, never in Aints' own.",
    "# Give this folder to the next scan with --record.",
)

# The control characters TOML has a short escape for; every other one is written as \uXXXX.
_SHORT_ESCAPES = {"\b": "\\b", "\t": "\\t", "\n": "\\n", "\f": "\\f", "\r": "\\r"}


# ---------------------------------------------------------------------------- TOML values


def toml_string(text: str) -> str:
    """A TOML basic string. Non-ASCII is written as it is: records are UTF-8."""
    out = []
    for char in text:
        if char in ('"', "\\"):
            out.append("\\" + char)
        elif char in _SHORT_ESCAPES:
            out.append(_SHORT_ESCAPES[char])
        elif ord(char) < 0x20 or ord(char) == 0x7F:
            out.append(f"\\u{ord(char):04X}")
        else:
            out.append(char)
    return '"' + "".join(out) + '"'


def _numbers(numbers: tuple) -> str:
    return "[" + ", ".join(str(n) for n in numbers) + "]"


def _level(level: Level | None) -> str:
    return level.name.lower() if level is not None else "unknown"


# ---------------------------------------------------------------------------- file names


def _slug(name: str) -> str:
    """A team name as a safe file name, without ".toml"."""
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii").lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:MAX_FILE_NAME].strip("-") or "team"


def file_names(names: list) -> list:
    """A safe file name for each team, in the order given. The first team to reach a name keeps
    it; later ones get the lowest suffix ("-2", "-3", ...) that no other team's name uses.
    """
    bases = [_slug(name) for name in names]
    taken = set(bases)
    seen: set = set()
    out = []
    for base in bases:
        if base not in seen:
            seen.add(base)
            out.append(base)
            continue
        number = 2
        while f"{base}-{number}" in taken:
            number += 1
        name = f"{base}-{number}"
        taken.add(name)
        out.append(name)
    return [f"{name}.toml" for name in out]


def records_folder(report_path: str | Path) -> Path:
    """The folder beside the report, named after it: results/v4.md gives results/v4-records."""
    path = Path(report_path)
    return path.with_name(f"{path.stem}-records")


# ---------------------------------------------------------------------------- one record


def _header(
    result: SkeletonAssessment,
    group: TeamGroup,
    ran_at: datetime,
    commit: str | None,
    local_changes: bool,
) -> list:
    lines = list(_HEADER) + [
        "",
        f"format_version = {FORMAT_VERSION}",
        f"recorded_by = {toml_string(RECORDED_BY)}",
        f"repository = {toml_string(result.repository)}",
        f"team = {toml_string(team_name(result, group))}",
        f"window_start = {result.window_start.date().isoformat()}",
        f"window_end = {result.window_end.date().isoformat()}",
        f"ran_at = {ran_at.isoformat(timespec='seconds')}",
    ]
    if commit:
        lines += [
            f"aints_commit = {toml_string(commit)}",
            f"aints_local_changes = {'true' if local_changes else 'false'}",
        ]
    return lines


def _scan_levels(group: TeamGroup) -> tuple:
    """(delegation, engineering) as the scan reported them."""
    team = group.level
    if team is None or not group.enough_data:
        return "none", "none"
    delegation = "unknown" if team.delegation_unknown_reason else _level(team.delegation)
    return delegation, _level(team.engineering)


def _level_tables(group: TeamGroup) -> list:
    """A table for each dimension the scan gives a level (decision 36). Comprehension's level is
    the coach's alone, in its own table.
    """
    lines = []
    for name, reported in zip(LEVEL_TABLES, _scan_levels(group)):
        lines += [
            "",
            f"[level.{name}]",
            "# What the scan reported. Leave as is.",
            f"reported = {toml_string(reported)}",
            "# For the coach:",
            'outcome = ""      # confirmed or changed',
            'changed_to = ""   # exploring, practicing or sharing; only when outcome is changed',
            'explanation = ""  # why, never who said it; needed when outcome is changed',
        ]
    return lines


def _signal(group: TeamGroup, key: str) -> SignalResult:
    """A signal the assessment always reads for every team."""
    signal: SignalResult = next(s for s in group.signals if s.key == key)
    return signal


def _question_table(
    name: str, signal: SignalResult, observed: list, threshold: Threshold, question: str
) -> list:
    """Signal 8 or 10's table: what was observed, then, when the report asks the signal's
    question (it raised it, or the signal is unknown), its hypothesis and the coach's outcome.
    """
    lines = [
        "",
        f"[comprehension.{name}]  # signal {signal.key}",
        "# What the scan observed. Leave as is.",
        f"status = {toml_string(signal.status.value)}",
        *observed,
        f"raises_question = {'true' if signal.raises_question else 'false'}",
    ]
    if signal.raises_question or signal.status is SignalStatus.UNKNOWN:
        lines += [
            f"hypothesis = {toml_string(threshold.hypothesis)}",
            f"would_prove_wrong = {toml_string(threshold.would_prove_wrong)}",
            f"question = {toml_string(question)}",
            "# For the coach:",
            OUTCOME_LINE,
            EXPLANATION_COMMENT,
            'explanation = ""',
        ]
    return lines


def _ownership_spread(group: TeamGroup, days: int) -> list:
    """Signal 8, each count named for what it counts."""
    signal = _signal(group, "8")
    observed = []
    if signal.status is SignalStatus.ASSESSED:
        observed = [
            f"areas_with_two_or_more_people = {signal.met}",
            f"areas = {signal.total}",
        ]
    question = OWNERSHIP_SPREAD.question.format(days=days)
    return _question_table("ownership_spread", signal, observed, OWNERSHIP_SPREAD, question)


def _review_depth(group: TeamGroup) -> list:
    """Signal 10, each count named for what it counts: quick approvals are the warning sign."""
    signal = _signal(group, "10")
    observed = []
    if signal.status is SignalStatus.ASSESSED:
        quick = tuple(r.number for r in group.review_depth.quick) if group.review_depth else ()
        observed = [
            f"quick_approvals = {signal.met}",
            f"reviewed_prs = {signal.total}",
            f"quick = {_numbers(quick)}",
        ]
    return _question_table("review_depth", signal, observed, REVIEW_DEPTH, REVIEW_DEPTH.question)


def _comprehension(group: TeamGroup, days: int) -> list:
    anchor = group.anchor
    lines = ["", "[comprehension]"]
    if anchor is not None:
        lines += [
            f"anchor_pr = {anchor.number}",
            f"anchor_agent_involved = {'true' if group.anchor_agent else 'false'}",
        ]
        reviewed = f"#{anchor.number}"
    else:
        # On the table's own line, not a line of its own: a full-line comment the scan stops
        # writing would read as the coach's note on the next run (can_overwrite).
        lines[-1] += "  # no merged pull request in the window to anchor the conversation"
        reviewed = "the change discussed"
    lines += [
        "# For the coach:",
        'level = ""  # exploring, practicing or sharing; leave blank if the conversation didn\'t '
        "set it",
    ]
    for layer, ask in COMPREHENSION_LAYERS:
        lines += [
            "",
            f"[comprehension.{layer.lower()}]",
            f"# {ask}",
            'director_or_approver_understands = ""  # yes or no: does whoever directed or approved '
            f"{reviewed} understand this layer?",
            'people_who_understand = ""             # none, one or more than one: people on the '
            "team, not agents or documents",
            f'covered_in_review = ""                 # yes or no: did the team\'s '
            f"review of {reviewed} cover this layer?",
        ]
    return lines + _ownership_spread(group, days) + _review_depth(group)


def _finding_id(key: str) -> str:
    if key == "delegation":
        return "delegation-unknown"
    if key == "enough-data":
        return key
    return f"signal-{key}"


def _observed(result: SkeletonAssessment, group: TeamGroup, key: str) -> tuple:
    """(lines, unknown): what the scan observed for one finding, as plain values only."""
    if key == "enough-data":
        return [f"merged = {group.pr_count}"], False
    if key == "delegation":
        return [
            f"status = {toml_string(SignalStatus.UNKNOWN.value)}",
            f"agent_involved = {group.agent_involved_count}",
            f"merged = {group.pr_count}",
        ], True
    signal = _signal(group, key)
    lines = [f"status = {toml_string(signal.status.value)}"]
    if signal.status is not SignalStatus.ASSESSED:
        return lines, True
    if signal.level is not None:
        lines.append(f"level = {toml_string(_level(signal.level))}")
    reading = result.agent_config
    if key == "4" and reading is not None:
        lines += [f"prs = {_numbers(reading.pr_numbers)}", f"people = {len(reading.people)}"]
    elif key == "5c":  # what a rescan compares: the pushes themselves stay in the report
        lines += [f"met = {signal.met}", f"total = {signal.total}"]
    elif key != "5b":  # signal 5b is a setting: its status and level say it all
        lines += [
            f"met = {signal.met}",
            f"total = {signal.total}",
            f"not_met = {_numbers(signal.without)}",
        ]
    return lines, False


def _findings(result: SkeletonAssessment, group: TeamGroup) -> list:
    lines = []
    for finding in team_findings(result, group):
        observed, unknown = _observed(result, group, finding.key)
        lines += [
            "",
            "[[finding]]",
            f"id = {toml_string(_finding_id(finding.key))}",
            f"section = {toml_string(finding.section)}",
            f"title = {toml_string(finding.title)}",
            f"hypothesis = {toml_string(finding.hypothesis)}",
            f"would_prove_wrong = {toml_string(finding.would_prove_wrong)}",
            f"question = {toml_string(finding.question)}",
            "# What the scan observed. Leave as is.",
            *observed,
            "# For the coach:",
            OUTCOME_LINE,
        ]
        if unknown:
            lines.append(
                'meets_sharing = ""  # yes or no: what the conversation found about this unknown'
            )
        lines += [EXPLANATION_COMMENT, 'explanation = ""']
    return lines


def _record_text(
    result: SkeletonAssessment,
    group: TeamGroup,
    ran_at: datetime,
    commit: str | None,
    local_changes: bool,
) -> str:
    lines = _header(result, group, ran_at, commit, local_changes)
    lines += _level_tables(group)
    lines += _comprehension(group, (result.window_end - result.window_start).days)
    lines += _findings(result, group)
    return "\n".join(lines) + "\n"


def build_records(
    result: SkeletonAssessment,
    ran_at: datetime,
    commit: str | None = None,
    local_changes: bool = False,
) -> list:
    """(file name, TOML text) for each team, in the report's order. ran_at, commit and
    local_changes are the report's "Run on" line.
    """
    names = file_names([team_name(result, group) for group in result.groups])
    return [
        (name, _record_text(result, group, ran_at, commit, local_changes))
        for name, group in zip(names, result.groups)
    ]


# ---------------------------------------------------------------------------- blank or filled in


# Signals 8 and 10's tables. A record without raises_question in both was written before they had
# coach fields, so it can't be told apart from one the coach filled in: it counts as filled in.
_QUESTION_TABLES = ("ownership_spread", "review_depth")
_QUESTION_KEYS = (
    "raises_question",
    "hypothesis",
    "would_prove_wrong",
    "question",
    "outcome",
    "explanation",
)


def _level_coach_values(record: dict) -> list:
    """The level fields the coach fills in, in the record's own format. Raises KeyError for a
    format this version doesn't know.
    """
    level = record["level"]
    if _LEVEL_KEYS[record["format_version"]] is _WHOLE_TEAM_LEVEL_KEYS:
        return [level["outcome"], level["changed_to"]]
    return [
        level[name][field]
        for name in LEVEL_TABLES
        for field in ("outcome", "changed_to", "explanation")
    ]


def _coach_values(record: dict) -> list:
    """Every field the coach fills in. Raises KeyError, TypeError or AttributeError when the
    record isn't shaped like one.
    """
    values = _level_coach_values(record)
    comprehension = record["comprehension"]
    values.append(comprehension["level"])
    for layer, _ in COMPREHENSION_LAYERS:
        fields = comprehension[layer.lower()]
        values += [fields[name] for name in LAYER_FIELDS[record["format_version"]]]
    for name in _QUESTION_TABLES:
        table = comprehension[name]
        raised = table["raises_question"]
        if not isinstance(raised, bool):
            raise TypeError(f"raises_question in {name} isn't true or false")
        if raised or table["status"] == "unknown":
            values += [table["outcome"], table["explanation"]]
    for finding in record.get("finding", []):
        values += [finding["outcome"], finding["explanation"]]
        if "meets_sharing" in finding or finding.get("status") == "unknown":
            values.append(finding["meets_sharing"])
    return values


def is_blank(text: str) -> bool:
    """Whether a record is still as the scan wrote it: every coach field present, a string, and
    empty. Anything else, including text that isn't valid TOML, counts as filled in.
    """
    try:
        values = _coach_values(tomllib.loads(text))
    except (tomllib.TOMLDecodeError, KeyError, TypeError, AttributeError):
        return False
    return all(isinstance(value, str) and value == "" for value in values)


# The [level] table's keys in each format.
_WHOLE_TEAM_LEVEL_KEYS: dict = dict.fromkeys(
    ("overall", "delegation", "engineering", "outcome", "changed_to")
)
_DIMENSION_LEVEL_KEYS: dict = {
    name: dict.fromkeys(("reported", "outcome", "changed_to", "explanation"))
    for name in LEVEL_TABLES
}
_LEVEL_KEYS = {1: _WHOLE_TEAM_LEVEL_KEYS, 2: _DIMENSION_LEVEL_KEYS, 3: _DIMENSION_LEVEL_KEYS}

# Every key a scan can write, except those that differ by format ([level]'s and the Comprehension
# layers': see _schema), table by table, so that any other key is the coach's. A table is
# a dict of its keys; "finding" is a list of tables, each with the keys below.
_SCHEMA: dict = {
    "format_version": None,
    "recorded_by": None,
    "repository": None,
    "team": None,
    "window_start": None,
    "window_end": None,
    "ran_at": None,
    "aints_commit": None,
    "aints_local_changes": None,
    "comprehension": {
        "anchor_pr": None,
        "anchor_agent_involved": None,
        "level": None,
        "ownership_spread": dict.fromkeys(
            ("status", "areas_with_two_or_more_people", "areas", *_QUESTION_KEYS)
        ),
        "review_depth": dict.fromkeys(
            ("status", "quick_approvals", "reviewed_prs", "quick", *_QUESTION_KEYS)
        ),
    },
    "finding": [
        dict.fromkeys(
            (
                "id",
                "section",
                "title",
                "hypothesis",
                "would_prove_wrong",
                "question",
                "status",
                "level",
                "met",
                "total",
                "not_met",
                "prs",
                "people",
                "agent_involved",
                "merged",
                "outcome",
                "meets_sharing",
                "explanation",
            )
        )
    ],
}


def _schema(version: int) -> dict:
    """Every key a scan writing this format can write."""
    layers = {
        layer.lower(): dict.fromkeys(LAYER_FIELDS[version]) for layer, _ in COMPREHENSION_LAYERS
    }
    return {
        **_SCHEMA,
        "level": _LEVEL_KEYS[version],
        "comprehension": {**_SCHEMA["comprehension"], **layers},
    }


def _only_known_keys(data: object, schema: object) -> bool:
    """Whether data holds only keys the scan writes, each shaped as the scan writes it."""
    if isinstance(schema, dict):
        return isinstance(data, dict) and all(
            key in schema and _only_known_keys(value, schema[key]) for key, value in data.items()
        )
    if isinstance(schema, list):
        return isinstance(data, list) and all(_only_known_keys(item, schema[0]) for item in data)
    return not isinstance(data, (dict, list)) or all(
        not isinstance(item, (dict, list)) for item in data
    )


def _comment_lines(text: str) -> set:
    return {line.strip() for line in text.splitlines() if line.strip().startswith("#")}


def can_overwrite(existing: str, fresh: str) -> bool:
    """Whether a record already on disk may be replaced by the one the scan is about to write for
    the same team. Only if nothing in it is the coach's: every coach field blank (is_blank), no
    key the scan doesn't write, and no full-line comment that isn't in the fresh record or one an
    earlier version of the scan wrote.
    """
    if not is_blank(existing):
        return False
    if not _comment_lines(existing) <= _comment_lines(fresh) | _FORMER_COMMENTS:
        return False
    record = tomllib.loads(existing)
    return _only_known_keys(record, _schema(record["format_version"]))
