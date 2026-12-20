"""Reading conversation records back (DECISIONS.md, decision 33). Record-reading only: building
records is record.py's, and what a record does to a level isn't built yet.

Every record in the folder is checked before any is used. A record that can't be used stops the
scan, naming the file and the problem. A record for a team this scan doesn't find, or a finding it
doesn't produce, isn't an error: it's listed in the report.

Records in earlier formats are read as they were written (decision 40): nothing in them is
converted, and the file is never changed.

What the scan observed when the record was written is compared with what it observes now, using
the record this scan would write, so both sides are the same plain values. Only what the scan
concludes is compared: a finding's status and level, and whether signal 8 or 10 raised its
question. Counts never are: the finding already gives the current ones, and a recorded finding is
raised again only when what Aints concludes changes (METHODOLOGY.md, "How the next scan uses the
record").
"""

import tomllib
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path

from scanner.v4.models import (
    DELEGATION,
    ENGINEERING,
    RecordedLayer,
    RecordedLevel,
    RecordedOutcome,
    RecordedTeam,
    RecordsRead,
    SkeletonAssessment,
)
from scanner.v4.record import LAYER_FIELDS, LEVEL_TABLES, READABLE_VERSIONS, build_records
from scanner.v4.reporter import team_name
from scanner.v4.thresholds import COMPREHENSION_LAYERS

FINDING_OUTCOMES = ("confirmed", "revised", "disproved")
LEVEL_OUTCOMES = ("confirmed", "changed")
LEVELS = ("exploring", "practicing", "sharing")
REPORTED = LEVELS + ("unknown", "none")
YES_NO = ("yes", "no")
PEOPLE_WHO_UNDERSTAND = ("none", "one", "more than one")
# What a layer's understood_by could hold before format 3.
UNDERSTOOD_BY = ("people", "agents", "written artifacts")

# The dimension each of [level]'s tables is for, and signals 8 and 10's tables by the report's key.
LEVEL_DIMENSIONS = dict(zip(LEVEL_TABLES, (DELEGATION, ENGINEERING)))
SIGNAL_TABLES = {"8": "ownership_spread", "10": "review_depth"}

# What's compared between then and now: what the scan concludes, never its counts.
_COMPARED = ("status", "level")
_COMPARED_8_10 = ("status", "raises_question")


class RecordError(ValueError):
    """A record, or the records folder, that can't be used. The message names it and says why."""


class _Problem(Exception):
    """A problem with one record, before the file's name is added."""


# ---------------------------------------------------------------------------- checking


def _shown(value: object) -> str:
    """A value as the coach wrote it in TOML."""
    if isinstance(value, str):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _or(values: tuple[str, ...]) -> str:
    return ", ".join(values[:-1]) + " or " + values[-1]


def _field(table: object, key: str, name: str) -> object:
    if not isinstance(table, dict) or key not in table:
        raise _Problem(f"it has no {name}")
    return table[key]


def _choice(table: object, key: str, name: str, allowed: tuple) -> str:
    """A coach field that's blank or one of its allowed values, lowercased and trimmed."""
    value = _field(table, key, name)
    if isinstance(value, str):
        cleaned = value.strip().lower()
        if cleaned == "" or cleaned in allowed:
            return cleaned
    raise _Problem(f"{name} is {_shown(value)}; it can be {_or(allowed)}, or blank")


def _understood_by(table: object, name: str) -> tuple:
    value = _field(table, "understood_by", f"{name}.understood_by")
    if isinstance(value, str):
        if value.strip() == "":
            return ()
        parts = [part.strip().lower() for part in value.split(",")]
        if all(part in UNDERSTOOD_BY for part in parts):
            return tuple(who for who in UNDERSTOOD_BY if who in parts)
    raise _Problem(
        f"{name}.understood_by is {_shown(value)}; it can be any of {_or(UNDERSTOOD_BY)}, "
        "separated by commas, or blank"
    )


def _explanation(table: object, name: str) -> str:
    value = _field(table, "explanation", name)
    if not isinstance(value, str):
        raise _Problem(f"{name} is {_shown(value)}; it must be text in quotes")
    return value


def _has_coach_fields(table: dict) -> bool:
    """Whether the scan wrote coach fields in signal 8 or 10's table: when it raised its
    question, or was unknown. A table without raises_question was written before they existed.
    """
    return table.get("raises_question") is True or table.get("status") == "unknown"


def _whole_team_level(record: dict, recorded_on: date) -> tuple:
    """Format 1's one outcome for the whole team, as recorded: it can't be told which dimension it
    was about, so it's never applied to one.
    """
    level = _field(record, "level", "level.outcome")
    outcome = _choice(level, "outcome", "level.outcome", LEVEL_OUTCOMES)
    changed_to = _choice(level, "changed_to", "level.changed_to", LEVELS)
    if not (outcome or changed_to):
        return ()
    overall = level.get("overall") if isinstance(level, dict) else None
    reported = overall if isinstance(overall, str) else ""
    return (RecordedLevel("", outcome, reported, changed_to, "", recorded_on),)


def _dimension_level(record: dict, table: str, recorded_on: date) -> RecordedLevel:
    """One dimension's outcome. A change needs the new level and why."""
    name = f"level.{table}"
    level = _field(_field(record, "level", f"{name}.outcome"), table, f"{name}.outcome")
    reported = _field(level, "reported", f"{name}.reported")
    if reported not in REPORTED:
        raise _Problem(
            f"{name}.reported is {_shown(reported)}; the scan writes {_or(REPORTED)} there"
        )
    outcome = _choice(level, "outcome", f"{name}.outcome", LEVEL_OUTCOMES)
    changed_to = _choice(level, "changed_to", f"{name}.changed_to", LEVELS)
    explanation = _explanation(level, f"{name}.explanation")
    if outcome == "changed":
        for field, value in (("changed_to", changed_to), ("explanation", explanation)):
            if not value.strip():
                raise _Problem(
                    f'{name}.{field} is blank; it\'s needed when {name}.outcome is "changed"'
                )
    elif changed_to:
        raise _Problem(
            f'{name}.changed_to is {_shown(changed_to)}, but {name}.outcome isn\'t "changed"'
        )
    return RecordedLevel(
        LEVEL_DIMENSIONS[table], outcome, str(reported), changed_to, explanation, recorded_on
    )


def _levels(record: dict, version: int, recorded_on: date) -> tuple:
    """Each level outcome the coach recorded, read in the record's own format."""
    if version == 1:
        return _whole_team_level(record, recorded_on)
    levels = [_dimension_level(record, table, recorded_on) for table in LEVEL_TABLES]
    return tuple(level for level in levels if level.outcome)


def _comprehension_level(record: dict) -> str:
    """Comprehension's level, or "" if the coach left it blank."""
    comprehension = _field(record, "comprehension", "comprehension.level")
    return _choice(comprehension, "level", "comprehension.level", LEVELS)


def _former_layer(fields: object, layer: str, name: str) -> tuple:
    """A layer before format 3: (the layer, whether the coach answered anything)."""
    understood_by = _understood_by(fields, name)
    more = _choice(fields, "more_than_one_person", f"{name}.more_than_one_person", YES_NO)
    covered = _choice(fields, "covered_in_review", f"{name}.covered_in_review", YES_NO)
    found = RecordedLayer(
        layer=layer,
        covered_in_review=covered,
        before_format_3=True,
        understood_by=understood_by,
        more_than_one_person=more,
    )
    return found, bool(understood_by or more or covered)


def _layer(fields: object, layer: str, name: str) -> tuple:
    """(the layer, whether the coach answered anything). Only people's understanding is asked."""
    director = "director_or_approver_understands"
    understands = _choice(fields, director, f"{name}.{director}", YES_NO)
    people = _choice(
        fields, "people_who_understand", f"{name}.people_who_understand", PEOPLE_WHO_UNDERSTAND
    )
    covered = _choice(fields, "covered_in_review", f"{name}.covered_in_review", YES_NO)
    found = RecordedLayer(layer, covered, director_or_approver=understands, people=people)
    return found, bool(understands or people or covered)


def _layers(record: dict, version: int) -> tuple:
    """Each Comprehension layer the coach answered, read in the record's own format. Nothing here
    sets Comprehension's level: the coach does.
    """
    read = _former_layer if version < 3 else _layer
    out = []
    for layer, _ in COMPREHENSION_LAYERS:
        name = f"comprehension.{layer.lower()}"
        fields = _field(
            record["comprehension"], layer.lower(), f"{name}.{LAYER_FIELDS[version][0]}"
        )
        found, answered = read(fields, layer, name)
        if answered:
            out.append(found)
    return tuple(out)


def _signal_tables(record: dict) -> dict:
    """Signals 8 and 10's outcomes: report key to (outcome, explanation, table, ""). Their tables
    never ask meets_sharing.
    """
    comprehension = record["comprehension"]
    out = {}
    for key, name in SIGNAL_TABLES.items():
        table = comprehension.get(name)
        if not isinstance(table, dict):
            continue
        full = f"comprehension.{name}"
        if _has_coach_fields(table) or "outcome" in table:
            outcome = _choice(table, "outcome", f"{full}.outcome", FINDING_OUTCOMES)
            explanation = _explanation(table, f"{full}.explanation")
            out[key] = (outcome, explanation, table, "")
    return out


def _findings(record: dict) -> dict:
    """Each finding's outcome: finding id to (outcome, explanation, table, meets_sharing)."""
    findings = record.get("finding", [])
    if not isinstance(findings, list):
        raise _Problem("its findings aren't [[finding]] tables")
    out: dict = {}
    for finding in findings:
        if not isinstance(finding, dict) or not isinstance(finding.get("id"), str):
            raise _Problem("a finding has no id")
        name = f'finding "{finding["id"]}"'
        if finding["id"] in out:
            raise _Problem(f'it has two findings with the id "{finding["id"]}"')
        outcome = _choice(finding, "outcome", f"outcome of {name}", FINDING_OUTCOMES)
        explanation = _explanation(finding, f"explanation of {name}")
        meets_sharing = ""
        if "meets_sharing" in finding or finding.get("status") == "unknown":
            meets_sharing = _choice(finding, "meets_sharing", f"meets_sharing of {name}", YES_NO)
        out[finding["id"]] = (outcome, explanation, finding, meets_sharing)
    return out


def _recorded_on(record: dict) -> date:
    ran_at = _field(record, "ran_at", "ran_at")
    if isinstance(ran_at, datetime):
        return ran_at.date()
    if isinstance(ran_at, date):
        return ran_at
    raise _Problem(f"ran_at is {_shown(ran_at)}; it must be a date and time")


class _Record:
    """One record, checked."""

    def __init__(self, path: Path, repository: str):
        self.path = path
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            raise _Problem("it isn't UTF-8 text") from None
        except OSError as error:
            raise _Problem(f"it can't be read ({error.strerror or error})") from None
        try:
            record = tomllib.loads(text)
        except tomllib.TOMLDecodeError as error:
            raise _Problem(f"it isn't valid TOML ({error})") from None
        version = _field(record, "format_version", "format_version")
        if not isinstance(version, int) or isinstance(version, bool):
            version = None
        if version not in READABLE_VERSIONS:
            raise _Problem(
                f"its format_version is {_shown(record['format_version'])}, and this version of "
                f"Aints reads format_version {_or(tuple(str(v) for v in READABLE_VERSIONS))}"
            )
        recorded_for = _field(record, "repository", "repository")
        if recorded_for != repository:
            raise _Problem(f"it's for {recorded_for}, but this scan is of {repository}")
        team = _field(record, "team", "team")
        if not isinstance(team, str):
            raise _Problem(f"team is {_shown(team)}; it must be text in quotes")
        self.team = team
        self.recorded_on = _recorded_on(record)
        self.levels = _levels(record, version, self.recorded_on)
        self.comprehension_level = _comprehension_level(record)
        self.layers = _layers(record, version)
        self.signals = _signal_tables(record)
        self.findings = _findings(record)


# ---------------------------------------------------------------------------- then and now


def _observed(key: str, table: dict) -> dict:
    """What the scan concluded, as compared: a finding's status and level, or signal 8 or 10's
    status and whether it raised its question. Never counts or lists of PRs.
    """
    compared = _COMPARED_8_10 if key in SIGNAL_TABLES else _COMPARED
    return {name: table[name] for name in compared if name in table}


def _changed(key: str, then: dict, now: dict) -> bool:
    """Whether what the scan concludes has changed. A signal 8 or 10 table written before
    raises_question existed is compared on its status only.
    """
    if key in SIGNAL_TABLES:
        if then.get("status") != now.get("status"):
            return True
        return "raises_question" in then and then["raises_question"] != now.get("raises_question")
    return any(then.get(name) != now.get(name) for name in _COMPARED)


def _key(finding_id: str) -> str:
    """A finding id as the report's key: "signal-6" is "6", "delegation-unknown" is
    "delegation"."""
    if finding_id == "delegation-unknown":
        return "delegation"
    return finding_id.removeprefix("signal-")


def _outcome(key: str, recorded_on: date, found: tuple, now: dict) -> RecordedOutcome:
    outcome, explanation, table, meets_sharing = found
    then_values, now_values = _observed(key, table), _observed(key, now)
    return RecordedOutcome(
        key=key,
        outcome=outcome,
        explanation=explanation,
        recorded_on=recorded_on,
        then=then_values,
        now=now_values,
        changed=_changed(key, then_values, now_values),
        meets_sharing=meets_sharing,
    )


def _match(record: _Record, fresh: dict) -> tuple:
    """(outcomes by report key, finding ids this scan doesn't produce). A finding is kept if the
    coach filled in its outcome or meets_sharing.
    """
    outcomes = {}
    tables = fresh["comprehension"]
    for key, found in record.signals.items():
        if found[0]:
            outcomes[key] = _outcome(key, record.recorded_on, found, tables[SIGNAL_TABLES[key]])
    now = {f["id"]: f for f in fresh.get("finding", [])}
    unmatched = []
    for finding_id, found in record.findings.items():
        outcome, _, _, meets_sharing = found
        if finding_id not in now:
            unmatched.append(finding_id)
        elif outcome or meets_sharing:
            outcomes[_key(finding_id)] = _outcome(
                _key(finding_id), record.recorded_on, found, now[finding_id]
            )
    return outcomes, unmatched


def _level_now(level: RecordedLevel, fresh: dict) -> RecordedLevel:
    """The recorded level with what the scan reports for its dimension now."""
    for table, dimension in LEVEL_DIMENSIONS.items():
        if level.dimension == dimension:
            return replace(level, now=fresh["level"][table]["reported"])
    return level


# ---------------------------------------------------------------------------- the folder


def read_records(folder: str | Path, result: SkeletonAssessment) -> RecordsRead:
    """Every .toml record in folder, checked, then matched to this scan's teams and findings.
    Raises RecordError, naming the file and the problem, if any record can't be used.
    """
    folder = Path(folder)
    if not folder.is_dir():
        raise RecordError(f"Can't read the records folder {folder}: it isn't a folder.")
    records = []
    first_with_team: dict = {}
    for path in sorted(folder.glob("*.toml")):
        try:
            record = _Record(path, result.repository)
        except _Problem as problem:
            raise RecordError(f"Can't use the record {path}: {problem}.") from None
        if record.team in first_with_team:
            raise RecordError(
                f"Can't use the record {path}: its team, {record.team}, is the same as in "
                f"{first_with_team[record.team].name}."
            )
        first_with_team[record.team] = path
        records.append(record)

    fresh_texts = build_records(result, result.window_end)
    fresh = {
        team_name(result, group): tomllib.loads(text)
        for group, (_, text) in zip(result.groups, fresh_texts)
    }
    teams, unmatched_teams, unmatched_findings = [], [], []
    for record in records:
        name = record.path.name
        if record.team not in fresh:
            unmatched_teams.append((name, record.team))
            continue
        outcomes, unmatched = _match(record, fresh[record.team])
        teams.append(
            RecordedTeam(
                file=name,
                team=record.team,
                recorded_on=record.recorded_on,
                outcomes=outcomes,
                levels=tuple(_level_now(level, fresh[record.team]) for level in record.levels),
                comprehension_level=record.comprehension_level,
                layers=record.layers,
            )
        )
        unmatched_findings += [(name, record.team, finding_id) for finding_id in unmatched]
    return RecordsRead(
        folder=str(folder),
        teams=tuple(teams),
        unmatched_teams=tuple(unmatched_teams),
        unmatched_findings=tuple(unmatched_findings),
        files=len(records),
    )
