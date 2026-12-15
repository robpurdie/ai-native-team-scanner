"""v4: when a recorded outcome counts as changed (decision 33; METHODOLOGY.md, "How the next scan
uses the record"). A recorded finding is raised again only when what the scan concludes changes:
a finding's status or level, or whether signal 8 or 10 raised its question. Counts alone never
count as a change, since the finding already gives the current counts.
"""

from scanner.v4.assessment import assess
from scanner.v4.record import build_records
from scanner.v4.record_read import read_records
from tests.v4_helpers import NO_CODEOWNERS, NO_LISTS, WINDOW, prs
from tests.v4_record_scenario import (
    RAN_AT,
    REPOSITORY,
    fill,
    real_record,
    save,
    set_field,
    this_repo,
)


def outcomes(folder, result=None):
    recorded = read_records(folder, result or this_repo())
    assert len(recorded.teams) == 1
    return recorded.teams[0].outcomes


def without_line(text: str, where: str, field: str) -> str:
    """The record with one field's line taken out of one table."""
    marker = "\x00"
    marked = set_field(text, where, field, marker)
    return "\n".join(line for line in marked.split("\n") if line != f"{field} = {marker}")


class TestCountsAloneAreNoChange:
    def test_new_counts_for_a_finding(self, tmp_path):
        save(tmp_path, "r.toml", real_record())
        found = outcomes(tmp_path, this_repo(extra_without_tests=2))["6"]
        assert not found.changed

    def test_new_counts_with_the_same_level(self, tmp_path):
        save(tmp_path, "r.toml", set_field(real_record(), "signal-2", "met", "9"))
        assert not outcomes(tmp_path)["2"].changed

    def test_signal_4s_pull_requests_and_people(self, tmp_path):
        text = set_field(real_record(), "signal-4", "prs", "[1, 42]")
        save(tmp_path, "r.toml", set_field(text, "signal-4", "people", "2"))
        assert not outcomes(tmp_path)["4"].changed

    def test_signals_8_and_10s_counts(self, tmp_path):
        text = set_field(real_record(), "review_depth", "quick_approvals", "2")
        save(tmp_path, "r.toml", set_field(text, "ownership_spread", "areas", "4"))
        found = outcomes(tmp_path)
        assert not found["8"].changed
        assert not found["10"].changed

    def test_the_delegation_finding(self, tmp_path):
        result = assess(REPOSITORY, WINDOW, prs(10), NO_CODEOWNERS, NO_LISTS)
        text = fill(build_records(result, RAN_AT)[0][1], "delegation-unknown", "confirmed")
        text = set_field(text, "delegation-unknown", "agent_involved", "2")
        save(tmp_path, "r.toml", set_field(text, "delegation-unknown", "merged", "8"))
        assert not outcomes(tmp_path, result)["delegation"].changed

    def test_the_enough_data_finding(self, tmp_path):
        result = assess(REPOSITORY, WINDOW, prs(2), NO_CODEOWNERS, NO_LISTS)
        text = fill(build_records(result, RAN_AT)[0][1], "enough-data", "revised", "Elsewhere.")
        save(tmp_path, "r.toml", set_field(text, "enough-data", "merged", "1"))
        assert not outcomes(tmp_path, result)["enough-data"].changed


class TestWhatCountsAsAChange:
    def test_a_new_level(self, tmp_path):
        save(tmp_path, "r.toml", set_field(real_record(), "signal-6", "level", '"sharing"'))
        found = outcomes(tmp_path)["6"]
        assert found.changed
        assert (found.then["level"], found.now["level"]) == ("sharing", "practicing")

    def test_a_new_status(self, tmp_path):
        text = set_field(real_record(), "signal-6", "status", '"unknown"\nmeets_sharing = ""')
        save(tmp_path, "r.toml", text)
        found = outcomes(tmp_path)["6"]
        assert found.changed
        assert (found.then["status"], found.now["status"]) == ("unknown", "assessed")

    def test_signal_10_newly_raising_its_question(self, tmp_path):
        text = set_field(real_record(), "review_depth", "raises_question", "false")
        save(tmp_path, "r.toml", text)
        found = outcomes(tmp_path)["10"]
        assert found.changed
        assert (found.then["raises_question"], found.now["raises_question"]) == (False, True)

    def test_signal_8s_status(self, tmp_path):
        text = set_field(real_record(), "ownership_spread", "status", '"unknown"')
        save(tmp_path, "r.toml", text)
        found = outcomes(tmp_path)["8"]
        assert found.changed
        assert (found.then["status"], found.now["status"]) == ("unknown", "assessed")

    def test_a_record_written_before_raises_question_compares_status_only(self, tmp_path):
        save(tmp_path, "r.toml", without_line(real_record(), "review_depth", "raises_question"))
        assert not outcomes(tmp_path)["10"].changed


class TestThenAndNowHoldWhatsCompared:
    def test_a_finding_keeps_status_and_level(self, tmp_path):
        save(tmp_path, "r.toml", real_record())
        found = outcomes(tmp_path)["6"]
        assert found.then == found.now == {"status": "assessed", "level": "practicing"}

    def test_signals_8_and_10_keep_status_and_whether_they_raised_their_question(self, tmp_path):
        save(tmp_path, "r.toml", real_record())
        found = outcomes(tmp_path)
        assert found["8"].then == {"status": "assessed", "raises_question": True}
        assert found["10"].now == {"status": "assessed", "raises_question": True}
