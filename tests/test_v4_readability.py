"""v4: the report reads more easily. Each class is one of the readability fixes made alongside
decision 34: wording a reader can follow, findings that end with their question, thresholds as
percentages, and the scan's method laid out in short pieces.
"""

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from scanner.v4.assessment import assess
from scanner.v4.models import AccountLists, AgentConfigSource, RecordsRead
from scanner.v4.record import EXPLANATION_COMMENT, can_overwrite
from scanner.v4.reporter import render
from tests.v4_helpers import MERGED_AT, NO_CODEOWNERS, WINDOW, pr, prs, review
from tests.v4_record_scenario import blank_record

ROOT = Path(__file__).parent.parent
REPORT_DESIGN = (ROOT / "REPORT_DESIGN.md").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")

LISTS = AccountLists(agent_accounts=frozenset({"agent-robpurdie"}), machine_accounts=frozenset())
WITH_TESTS = ("src/app.py", "tests/test_app.py")
EST = timezone(timedelta(hours=-5), "EST")
RAN_AT = datetime(2026, 12, 14, 16, 31, tzinfo=EST)


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def checked(count, start=1, **kwargs):
    return [
        pr(n, files=WITH_TESTS, ci_times=(MERGED_AT,), ci_unread=(), **kwargs)
        for n in range(start, start + count)
    ]


def scan(pulls=None, **kwargs):
    result = assess(
        "example-org/example-repo",
        WINDOW,
        checked(10) if pulls is None else pulls,
        NO_CODEOWNERS,
        LISTS,
        **kwargs,
    )
    return result


def text_of(pulls=None, **render_kwargs):
    return render(scan(pulls), **render_kwargs)


def details(text: str, summary: str) -> str:
    return text.split(f"<summary>{summary}</summary>")[1].split("</details>")[0]


class TestFix0TheCallout:
    SENTENCE = (
        "This version checks 6 of the 9 signals that count toward a level, so no level can be "
        "Sharing yet. As more are built, a level may go down, or rise from Practicing to Sharing."
    )

    def test_the_report_says_a_level_may_rise_or_fall(self):
        text = flat(text_of())
        assert self.SENTENCE in text
        assert "can only stay the same or go down" not in text

    def test_report_design_and_readme_say_the_same(self):
        # The callout is a quote: leave out each line's "> ".
        assert self.SENTENCE in flat(REPORT_DESIGN.replace("\n> ", "\n"))
        readme = flat(README)
        assert "can only stay the same or go down" not in readme
        assert "As more are built, a level may go down, or rise from Practicing to Sharing." in (
            readme
        )


class TestFix1TheRunLine:
    def test_names_the_v4_preview(self):
        lines = text_of(ran_at=RAN_AT, commit="58ebc18").splitlines()
        assert (
            lines[2]
            == "Run on December 14, 2026 at 4:31 PM EST, by Aints v4 preview at commit 58ebc18."
        )

    def test_with_local_changes(self):
        text = text_of(ran_at=RAN_AT, commit="58ebc18", local_changes=True)
        assert ", by Aints v4 preview at commit 58ebc18, with local changes." in text


class TestFix2AboutThisReport:
    ABOUT = (
        "**About this report.** This report shows what this repository says about how its teams "
        "work with AI agents, as hypotheses to test with each team, so a coach can see where to "
        "focus their coaching. Read **At a glance** and **Where to start**, take the questions "
        "into the conversation, and record what the team says. It isn't a score, and it isn't "
        "for comparing teams."
    )

    def test_the_report(self):
        assert self.ABOUT in text_of()

    def test_report_design(self):
        assert self.ABOUT in flat(REPORT_DESIGN)


class TestFix3WhatAintsLookedAt:
    def test_names_aints(self):
        text = text_of()
        assert "**What Aints looked at:** the last 90 days of work in this repository" in text
        assert "**What it looked at:**" not in text
        assert "**What Aints looked at:**" in REPORT_DESIGN


class TestFix7Signal4AlongsideOtherWork:
    def test_all_alongside_other_work(self):
        config = AgentConfigSource(status="found", paths=("AGENTS.md",))
        pulls = [
            pr(1, files=("AGENTS.md", "src/a.py"), reviews=()),
            pr(2, files=("AGENTS.md", "src/b.py"), reviews=()),
        ]
        pulls += prs(10, start=100, files=WITH_TESTS, reviews=())
        text = render(scan(pulls, agent_config=config))
        assert "All 2 changed them alongside other work, never on their own." in text
        assert "also changed other work" not in text


def finding_lines(text: str, heading: str) -> list:
    part = text.split(heading)[1].split("\n## ")[0].split("\n### ")[0]
    return [line for line in part.splitlines() if line]


class TestFix8ThisTeamFollowsWhatWeSaw:
    def test_each_finding_ends_with_its_question(self):
        text = text_of()
        headings = re.findall(r"^#{3,4} .*\(signal \w+\)$", text, flags=re.MULTILINE)
        assert headings
        for heading in headings:
            lines = finding_lines(text, heading)
            starts = [line.split(":**")[0] for line in lines]
            assert starts == [
                "**What we saw",
                "**This team",
                "**What it might mean",
                "**What would prove it wrong",
                "💬 **Question",
            ], heading

    def test_report_design_findings_follow_the_same_order(self):
        for heading in re.findall(r"^### .*\(signal \w+\)$", REPORT_DESIGN, flags=re.MULTILINE):
            part = flat(REPORT_DESIGN.split(heading)[1].split("\n## ")[0].split("\n### ")[0])
            order = [
                part.index(label)
                for label in (
                    "**What we saw:**",
                    "**This team:**",
                    "**What it might mean:**",
                    "**What would prove it wrong:**",
                    "💬 **Question:**",
                )
            ]
            assert order == sorted(order), heading


class TestFix9ThresholdsAsPercentages:
    def test_signal_6(self):
        text = text_of()
        assert "Practicing needs 50%, Sharing needs 75%." in text
        assert "half" not in text and "three quarters" not in text

    def test_report_design(self):
        assert "three quarters" not in REPORT_DESIGN
        assert "Practicing needs 50%, Sharing needs 75%." in flat(REPORT_DESIGN)


OLD_EXPLANATION_COMMENT = "# the team's explanation, never who said it"


class TestFix10ExplanationsMakeSenseOnTheirOwn:
    def test_the_record_says_why(self):
        assert EXPLANATION_COMMENT.startswith(OLD_EXPLANATION_COMMENT)
        assert "make sense on its own" in EXPLANATION_COMMENT
        assert "beside its finding" in EXPLANATION_COMMENT
        assert EXPLANATION_COMMENT in blank_record()

    def test_a_blank_record_with_the_old_comment_can_still_be_overwritten(self):
        fresh = blank_record()
        old = fresh.replace(EXPLANATION_COMMENT, OLD_EXPLANATION_COMMENT)
        assert old != fresh
        assert can_overwrite(old, fresh)

    def test_a_comment_of_the_coachs_still_stops_it(self):
        fresh = blank_record()
        assert not can_overwrite(fresh + "# a note of the coach's\n", fresh)


class TestFix11UnknownHere:
    def test_the_report(self):
        section = text_of().split("## 🌫️ What this scan can't see")[1]
        assert section.lstrip().startswith("Unknown here, which isn't the same as absent.")
        assert "Unknown, never absent." not in text_of()

    def test_report_design(self):
        assert "Unknown here, which isn't the same as absent." in REPORT_DESIGN


class TestFix12APullRequestCanCountMoreThanOnce:
    def test_after_the_involvement_counts(self):
        pulls = checked(10, author="agent-robpurdie", messages=("Co-Authored-By: Claude <x>",))
        block = flat(details(text_of(pulls), "Who was counted"))
        assert re.search(
            r"How AI involvement was declared: [^.]*\(a pull request can count more than once\)\.",
            block,
        )

    def test_report_design(self):
        assert "(a pull request can count more than once)" in flat(REPORT_DESIGN)


LAST = MERGED_AT - timedelta(hours=2)
MINUTES = timedelta(minutes=1)


def quick(number, ci=True):
    """A 250-line PR approved two minutes after its last change, with no comments."""
    return pr(
        number,
        "agent-robpurdie",
        files=("src/app.py",),
        file_lines=(("src/app.py", 250, 0),),
        ci_times=(LAST,) if ci else (),
        ci_unread=(),
        head_committed_at=None if ci else LAST,
        reviews=(review("alice", submitted_at=LAST + 2 * MINUTES),),
        comments=(),
    )


def quick_approvals(pulls) -> str:
    return details(text_of(pulls), "Quick approvals (signal 10)")


class TestFix13TheDefinitionInBullets:
    LABELS = (
        "- **Which pull requests count:**",
        "- **What makes one quick:**",
        "- **What counts as a comment:**",
        "- **What the clock measures:**",
    )

    def test_four_bullets_in_order(self):
        block = quick_approvals([quick(1), quick(2)])
        places = [block.index(label) for label in self.LABELS]
        assert places == sorted(places)

    def test_every_rule_is_kept(self):
        # Case aside: a rule that follows a bullet's label starts with a small letter.
        block = flat(quick_approvals([quick(1), quick(2)])).lower()
        for rule in (
            "A pull request counts here if a person approved it after its last change.",
            "changed 200 lines or more (lines added plus lines removed, leaving out the files "
            'under "File patterns used")',
            "the latest approval by a person came within 10 minutes of its last change",
            "no person other than its author commented",
            "on lines of code, in the conversation, or in a review that commented or asked for "
            "changes",
            "The text of an approval doesn't count as a comment.",
            "The last change is when the first check started on the final commit, or, with no "
            "checks, the final commit's date.",
            "Agents, bots and deleted accounts never count.",
            "An approval of the final commit made before its first check started counts as 0 "
            "minutes.",
            "A pull request whose latest approval by a person was of an earlier commit is in "
            "neither count; where GitHub doesn't record which commit was approved, one approved "
            "before its last change is in neither count.",
        ):
            assert rule.lower() in block, rule

    def test_report_design(self):
        for label in self.LABELS:
            assert label in REPORT_DESIGN


class TestFix14TheClockOnce:
    def test_one_clock_is_stated_above_the_list(self):
        block = quick_approvals([quick(1), quick(2)])
        lines = block.splitlines()
        stated = lines.index(
            "Every time below is measured from the first check on the final commit."
        )
        assert lines[stated + 1] == ""
        assert lines[stated + 2].startswith("- Quick approvals (2):")
        assert "(clock:" not in block

    def test_an_entry_with_another_clock_shows_its_own(self):
        block = quick_approvals([quick(1), quick(2), quick(3, ci=False)])
        assert (
            "Times below are measured from the first check on the final commit, unless an entry "
            "names another clock."
        ) in block
        entries = [line for line in block.splitlines() if line.startswith("  - #")]
        assert [("(clock:" in line) for line in entries] == [False, False, True]
        assert entries[2].endswith("(clock: the final commit's date)")

    def test_no_timed_entries_no_clock_line(self):
        block = quick_approvals(checked(10))
        assert "measured from" not in block

    def test_report_design(self):
        assert "Every time below is measured from the first check on the final commit." in (
            flat(REPORT_DESIGN)
        )


class TestFix15RecordsFolderName:
    def test_shows_the_name_not_the_path(self):
        recorded = RecordsRead(folder="/Users/someone/records/2026-12-15-records")
        block = details(text_of(recorded=recorded), "Conversation records")
        assert "Read from the records folder 2026-12-15-records. It held no records." in block
        assert "/Users/someone" not in block
