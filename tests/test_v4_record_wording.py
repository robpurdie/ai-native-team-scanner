"""v4: the report says the conversation record is written but not yet read back."""

from scanner.v4.assessment import NOT_YET_CHECKED, NOT_YET_CHECKED_GROUPS, assess
from scanner.v4.reporter import render
from tests.v4_helpers import NO_CODEOWNERS, NO_LISTS, WINDOW, prs

NEW = (
    "Reading the conversation record back: the scan writes a record for each team, for the coach "
    "to fill in after the conversation, but doesn't read it yet, so no level is confirmed and "
    "Comprehension isn't set"
)
OLD = (
    "The record of the conversation, which is how a provisional level becomes confirmed and "
    "Comprehension is set"
)


class TestRecordWording:
    def test_also_not_yet_built_says_records_are_written_not_read(self):
        groups = dict(NOT_YET_CHECKED_GROUPS)
        assert NEW in groups["Also not yet built"]
        assert OLD not in groups["Also not yet built"]

    def test_the_report_shows_it(self):
        text = render(assess("o/r", WINDOW, prs(10), NO_CODEOWNERS, NO_LISTS))
        section = text.split("## 🚧 Not yet checked by this version")[1].split("\n## ")[0]
        assert f"- {NEW}" in section
        assert OLD not in text

    def test_the_list_says_records_are_written_not_read(self):
        item = next(i for i in NOT_YET_CHECKED if "record of the conversation" in i)
        assert item == (
            "Reading back the record of the conversation with the team, which is how a "
            "provisional level is confirmed or changed (records are written, not yet read)"
        )
