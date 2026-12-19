"""Records in older formats, exactly as earlier versions of the scan wrote them for the scenario in
v4_record_scenario.py. They're files, not built by record.py, so that a change to what the scan
writes now can't change what these hold.
"""

from tests.v4_helpers import FIXTURES
from tests.v4_record_scenario import REAL_OUTCOMES, fill


def blank_old_record(version: int) -> str:
    return (FIXTURES / f"record_format_{version}.toml").read_text(encoding="utf-8")


def filled_old_record(version: int) -> str:
    """The older record with every finding's outcome filled in as the real record's is."""
    text = blank_old_record(version)
    for where, (outcome, explanation) in REAL_OUTCOMES.items():
        text = fill(text, where, outcome, explanation)
    return text
