"""v4: reading CODEOWNERS (SIGNALS.md, Team grouping)."""

from scanner.v4.codeowners import owners_for, parse_codeowners, rule_for


def rules(text):
    parsed, _errors = parse_codeowners(text)
    return parsed


class TestParse:
    def test_reads_rules_and_skips_comments_and_blank_lines(self):
        parsed, errors = parse_codeowners("# comment\n\n*.py @alice\n/docs/ @org/writers\n")
        assert [(r.line, r.pattern, r.owners) for r in parsed] == [
            (3, "*.py", ("@alice",)),
            (4, "/docs/", ("@org/writers",)),
        ]
        assert errors == []

    def test_inline_comment_ends_the_owners(self):
        assert rules("*.py @alice # the Python owner\n")[0].owners == ("@alice",)

    def test_email_owner_is_valid(self):
        _parsed, errors = parse_codeowners("*.py dana@example.com\n")
        assert errors == []

    def test_pattern_with_no_owners_is_valid(self):
        parsed, errors = parse_codeowners("/vendor/\n")
        assert errors == [] and parsed[0].owners == ()

    def test_invalid_owner_is_reported_and_its_line_skipped(self):
        parsed, errors = parse_codeowners("*.py alice\n*.md @bob\n")
        assert [r.pattern for r in parsed] == ["*.md"]
        assert len(errors) == 1
        assert errors[0].line == 1
        assert "alice" in errors[0].reason

    def test_negation_is_reported(self):
        _parsed, errors = parse_codeowners("!secret.py @alice\n")
        assert errors[0].line == 1 and "!" in errors[0].reason

    def test_character_range_is_reported(self):
        _parsed, errors = parse_codeowners("file[0-9].py @alice\n")
        assert "[" in errors[0].reason

    def test_escaped_hash_is_reported(self):
        _parsed, errors = parse_codeowners("\\#notes.md @alice\n")
        assert errors[0].line == 1


class TestOwnersFor:
    def test_star_matches_everything(self):
        assert owners_for("deep/nested/file.py", rules("* @all\n")) == ("@all",)

    def test_extension_matches_at_any_depth(self):
        assert owners_for("src/app/main.js", rules("*.js @js\n")) == ("@js",)
        assert owners_for("src/app/main.py", rules("*.js @js\n")) is None

    def test_anchored_directory(self):
        parsed = rules("/docs/ @writers\n")
        assert owners_for("docs/a/b.md", parsed) == ("@writers",)
        assert owners_for("src/docs/b.md", parsed) is None

    def test_unanchored_directory_matches_anywhere(self):
        assert owners_for("src/apps/x.py", rules("apps/ @apps\n")) == ("@apps",)

    def test_single_star_after_directory_stays_one_level_deep(self):
        parsed = rules("docs/* @writers\n")
        assert owners_for("docs/getting-started.md", parsed) == ("@writers",)
        assert owners_for("docs/build-app/troubleshooting.md", parsed) is None

    def test_double_star(self):
        parsed = rules("**/logs @ops\n")
        assert owners_for("build/logs/a.txt", parsed) == ("@ops",)
        assert owners_for("logs/a.txt", parsed) == ("@ops",)

    def test_last_matching_rule_wins(self):
        parsed = rules("* @all\n/payments/ @payments\n")
        assert owners_for("payments/x.py", parsed) == ("@payments",)
        assert owners_for("other/x.py", parsed) == ("@all",)

    def test_rule_with_no_owners_leaves_file_unowned(self):
        assert owners_for("vendor/lib.js", rules("* @all\n/vendor/\n")) is None

    def test_exact_file(self):
        assert owners_for("README.md", rules("/README.md @docs\n")) == ("@docs",)

    def test_question_mark_matches_one_character(self):
        parsed = rules("/v?.txt @v\n")
        assert owners_for("v1.txt", parsed) == ("@v",)
        assert owners_for("v10.txt", parsed) is None

    def test_double_star_inside_a_pattern(self):
        parsed = rules("/docs/** @writers\n")
        assert owners_for("docs/a/b/c.md", parsed) == ("@writers",)


class TestRuleFor:
    def test_last_matching_rule_wins(self):
        parsed = rules("* @all\n/payments/ @payments\n")
        assert rule_for("payments/x.py", parsed).pattern == "/payments/"
        assert rule_for("other/x.py", parsed).pattern == "*"

    def test_no_match_is_none(self):
        assert rule_for("src/x.py", rules("/docs/ @writers\n")) is None

    def test_returns_a_matching_rule_with_no_owners(self):
        rule = rule_for("vendor/lib.js", rules("* @all\n/vendor/\n"))
        assert rule.pattern == "/vendor/" and rule.owners == ()
