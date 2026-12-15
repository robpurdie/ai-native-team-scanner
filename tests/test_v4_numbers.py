"""v4: counts are written with commas in one place only, numbers.with_commas."""

from pathlib import Path

from scanner.v4 import reporter
from scanner.v4.numbers import with_commas

V4_SOURCE = Path(__file__).parent.parent / "src" / "scanner" / "v4"


class TestOneCommaFormatter:
    def test_with_commas(self):
        assert with_commas(999) == "999"
        assert with_commas(1000) == "1,000"
        assert with_commas(1234567) == "1,234,567"

    def test_no_other_v4_module_formats_commas(self):
        for source in V4_SOURCE.glob("*.py"):
            if source.name != "numbers.py":
                assert ":,}" not in source.read_text(encoding="utf-8"), source.name

    def test_reporter_has_no_formatter_of_its_own(self):
        assert not hasattr(reporter, "_n")
        assert reporter.with_commas is with_commas
