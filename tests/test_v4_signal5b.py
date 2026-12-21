"""v4: signal 5b, checks required before merging (DECISIONS.md, decision 41). No network.

GitHub's settings require checks on the default branch if a ruleset requires status checks or
workflows, or branch protection requires status checks. One source showing a required check is
enough. "Not required" needs both sources read, neither requiring a check, and no rule that could
block a merge on an automated result but isn't counted yet; otherwise the reading is unknown, never
"not required". Required is Sharing; not required is Practicing (no Practicing condition); unknown
counts neither way. It's the repository's setting, shared by every team, on the day of the scan.
"""

from datetime import timedelta
from unittest.mock import Mock, patch

import pytest
from github import GithubException

from scanner.v4 import cli
from scanner.v4.assessment import NOT_BUILT_COUNTING, NOT_YET_CHECKED, WHOLE_REPOSITORY, assess
from scanner.v4.detectors import required_checks
from scanner.v4.github_source import RULES_PAGE, fetch_required_checks
from scanner.v4.models import (
    BranchRule,
    CiResult,
    Level,
    RequiredCheck,
    RequiredChecksSource,
    SignalStatus,
)
from scanner.v4.record import FORMAT_VERSION, build_records, can_overwrite
from scanner.v4.record_read import read_records
from scanner.v4.reporter import render
from scanner.v4.thresholds import CHECKS_REQUIRED
from tests.v4_helpers import (
    MERGED_AT,
    NO_CODEOWNERS,
    NO_LISTS,
    WINDOW,
    WINDOW_END,
    assess_teams,
    load_recorded,
    mock_repo,
    prs,
)
from tests.v4_old_records import filled_old_record
from tests.v4_record_scenario import REPOSITORY, fill, save

SHARED = (
    "This is the repository's setting, so every team working in it shares this reading: it "
    "isn't each team's own practice. It's the setting on the day of the scan, not over the 90 "
    "days."
)
TEAM_LINE = (
    "Practicing has no condition here; Sharing needs at least one check required before merging."
)
UNKNOWN_QUESTION = (
    "Does anything stop a change being merged into `main` when its checks fail or haven't run?"
)
SHARED_START = "This is the repository's setting, shared by every team in it."
CHECKED = MERGED_AT - timedelta(minutes=30)
WITH_TESTS = ("src/app.py", "tests/test_app.py")
PASSED = (CiResult("check runs", "tests", CHECKED, CHECKED, "success"),)

# Every rule type in GitHub's REST API description on December 21, 2026, by how 5b reads it.
COUNTED = ("required_status_checks", "workflows")
UNCOUNTED = ("code_scanning", "required_deployments", "license_compliance_scanning", "code_quality")
NOT_GATES = (
    "code_coverage",
    "merge_queue",
    "copilot_code_review",
    "pull_request",
    "creation",
    "update",
    "deletion",
    "required_linear_history",
    "required_signatures",
    "non_fast_forward",
    "commit_message_pattern",
    "commit_author_email_pattern",
    "committer_email_pattern",
    "branch_name_pattern",
    "tag_name_pattern",
    "file_path_restriction",
    "max_file_path_length",
    "file_extension_restriction",
    "max_file_size",
)


def check(name, workflow=False, other_repository=False):
    return RequiredCheck(name, workflow=workflow, other_repository=other_repository)


def rule(kind, *names, ruleset=1, workflow=False):
    return BranchRule(kind, ruleset, tuple(check(n, workflow=workflow) for n in names))


def checks_rule(*names, ruleset=1):
    return rule("required_status_checks", *names, ruleset=ruleset)


def source(
    rules=(),
    protection=(),
    admins_exempt=False,
    protected=False,
    rules_status="read",
    protection_status="read",
    complete=True,
    rules_error="",
    protection_error="",
):
    return RequiredChecksSource(
        branch="main",
        rules=tuple(rules),
        rules_status=rules_status,
        rules_complete=complete,
        rules_error=rules_error,
        protection_status=protection_status,
        protection_checks=tuple(check(n) for n in protection),
        admins_exempt=admins_exempt,
        protected=protected,
        protection_error=protection_error,
    )


REQUIRED = source(rules=[checks_rule("test (3.11)")], protected=True)
NOT_REQUIRED = source()


# ---------------------------------------------------------------------------- reading GitHub


def fake_repo(rules=None, branch=None, rules_error=None, branch_error=None, name="main"):
    """A Mock shaped like PyGithub's Repository, serving the two GETs 5b makes."""
    repo = Mock()
    repo.default_branch = name
    repo.id = 42
    repo.url = "https://api.github.com/repos/example-org/example-repo"

    def request(verb, url, parameters=None):
        assert verb == "GET"
        if rules_error is not None:
            raise rules_error
        return {}, list(rules or [])

    repo.requester.requestJsonAndCheck.side_effect = request
    if branch_error is not None:
        repo.get_branch.side_effect = branch_error
    else:
        repo.get_branch.return_value.raw_data = (
            branch if branch is not None else {"name": name, "protected": False, "protection": {}}
        )
    return repo


def status_rule(*contexts, ruleset=7):
    return {
        "type": "required_status_checks",
        "ruleset_id": ruleset,
        "ruleset_source_type": "Repository",
        "parameters": {
            "strict_required_status_checks_policy": False,
            "required_status_checks": [{"context": c, "integration_id": 15368} for c in contexts],
        },
    }


def classic(contexts=(), enabled=True, level="everyone", protected=True):
    return {
        "name": "main",
        "protected": protected,
        "protection": {
            "enabled": enabled,
            "required_status_checks": {
                "enforcement_level": level,
                "contexts": list(contexts),
                "checks": [{"context": c, "app_id": 15368} for c in contexts],
            },
        },
    }


def error(status):
    return GithubException(status, {"message": "nope"}, None)


class TestFetch:
    def test_reads_the_rules_for_the_default_branch(self):
        repo = fake_repo(rules=[status_rule("test (3.11)")])
        found = fetch_required_checks(repo)
        url = repo.requester.requestJsonAndCheck.call_args.args[1]
        assert url == "https://api.github.com/repos/example-org/example-repo/rules/branches/main"
        assert repo.requester.requestJsonAndCheck.call_args.kwargs["parameters"] == {
            "per_page": RULES_PAGE
        }
        assert found.branch == "main"
        assert found.rules_status == "read"
        assert found.rules == (BranchRule("required_status_checks", 7, (check("test (3.11)"),)),)

    def test_quotes_the_branch_name(self):
        repo = fake_repo(name="release/1.0")
        fetch_required_checks(repo)
        url = repo.requester.requestJsonAndCheck.call_args.args[1]
        assert url.endswith("/rules/branches/release%2F1.0")
        repo.get_branch.assert_called_once_with("release/1.0")

    def test_reads_required_workflows_by_path(self):
        rules = [
            {
                "type": "workflows",
                "ruleset_id": 9,
                "ruleset_source_type": "Organization",
                "parameters": {
                    "workflows": [
                        {"path": ".github/workflows/ci.yml", "repository_id": 42, "ref": "main"},
                        {"path": ".github/workflows/security.yml", "repository_id": 7},
                    ]
                },
            }
        ]
        found = fetch_required_checks(fake_repo(rules=rules))
        assert found.rules == (
            BranchRule(
                "workflows",
                9,
                (
                    check(".github/workflows/ci.yml", workflow=True),
                    check(".github/workflows/security.yml", workflow=True, other_repository=True),
                ),
            ),
        )

    def test_keeps_other_rules_by_type_with_no_checks(self):
        rules = [{"type": "code_scanning", "ruleset_id": 3, "parameters": {}}, {"type": "deletion"}]
        found = fetch_required_checks(fake_repo(rules=rules))
        assert found.rules == (BranchRule("code_scanning", 3), BranchRule("deletion", None))

    def test_reads_branch_protections_required_checks(self):
        found = fetch_required_checks(fake_repo(branch=classic(["lint", "tests"])))
        assert found.protection_status == "read"
        assert found.protection_checks == (check("lint"), check("tests"))
        assert found.admins_exempt is False
        assert found.protected is True

    def test_administrators_exempt(self):
        found = fetch_required_checks(fake_repo(branch=classic(["lint"], level="non_admins")))
        assert found.protection_checks == (check("lint"),)
        assert found.admins_exempt is True

    @pytest.mark.parametrize(
        "branch",
        [
            classic(["lint"], level="off"),
            classic(["lint"], enabled=False),
            classic([], level="everyone"),
            {"name": "main", "protected": False, "protection": {"enabled": False}},
        ],
    )
    def test_branch_protection_that_requires_no_check(self, branch):
        found = fetch_required_checks(fake_repo(branch=branch))
        assert found.protection_status == "read"
        assert found.protection_checks == ()
        assert found.admins_exempt is False

    def test_protected_with_no_checks(self):
        found = fetch_required_checks(fake_repo(branch=classic([], enabled=False, level="off")))
        assert found.protected is True

    def test_no_protection_in_the_answer_is_unreadable_not_none(self):
        found = fetch_required_checks(fake_repo(branch={"name": "main", "protected": True}))
        assert found.protection_status == "unreadable"
        assert found.protection_error

    @pytest.mark.parametrize("status", [401, 403, 404])
    def test_rules_that_cant_be_read(self, status):
        found = fetch_required_checks(fake_repo(rules_error=error(status), branch=classic()))
        assert found.rules_status == "unreadable"
        assert str(status) in found.rules_error
        assert found.protection_status == "read"

    @pytest.mark.parametrize("status", [401, 403, 404])
    def test_branch_that_cant_be_read(self, status):
        found = fetch_required_checks(fake_repo(branch_error=error(status)))
        assert found.protection_status == "unreadable"
        assert str(status) in found.protection_error
        assert found.rules_status == "read"

    def test_other_errors_are_raised(self):
        with pytest.raises(GithubException):
            fetch_required_checks(fake_repo(rules_error=error(500)))
        with pytest.raises(GithubException):
            fetch_required_checks(fake_repo(branch_error=error(500)))

    def test_a_full_page_of_rules_may_be_cut_short(self):
        rules = [{"type": "deletion"}] * RULES_PAGE
        assert fetch_required_checks(fake_repo(rules=rules)).rules_complete is False
        assert fetch_required_checks(fake_repo(rules=rules[:-1])).rules_complete is True


# ---------------------------------------------------------------------------- the combining rule


class TestCombining:
    def test_a_rulesets_status_check(self):
        reading = required_checks(REQUIRED)
        assert reading.status == "required"
        assert reading.checks == (check("test (3.11)"),)
        assert (reading.rulesets, reading.by_protection) == (1, False)

    def test_a_rulesets_workflow(self):
        reading = required_checks(
            source(rules=[rule("workflows", ".github/workflows/ci.yml", workflow=True)])
        )
        assert reading.status == "required"
        assert reading.checks == (check(".github/workflows/ci.yml", workflow=True),)

    def test_branch_protection(self):
        reading = required_checks(source(protection=["lint"]))
        assert reading.status == "required"
        assert (reading.rulesets, reading.by_protection) == (0, True)

    def test_both_with_each_check_once_branch_protections_first(self):
        reading = required_checks(source(rules=[checks_rule("b", "a")], protection=["a", "c"]))
        assert reading.checks == (check("a"), check("c"), check("b"))
        assert (reading.rulesets, reading.by_protection) == (1, True)

    def test_rulesets_are_counted_once_each(self):
        rules = [checks_rule("a"), checks_rule("b", ruleset=2), checks_rule("c", ruleset=2)]
        assert required_checks(source(rules=rules)).rulesets == 2

    def test_one_source_is_enough_when_the_other_cant_be_read(self):
        unread_rules = source(protection=["a"], rules_status="unreadable")
        unread_protection = source(rules=[checks_rule("a")], protection_status="unreadable")
        assert required_checks(unread_rules).status == "required"
        assert required_checks(unread_protection).status == "required"

    def test_neither_requires_one(self):
        reading = required_checks(NOT_REQUIRED)
        assert (reading.status, reading.checks) == ("not required", ())

    @pytest.mark.parametrize("kind", NOT_GATES)
    def test_rules_that_never_require_a_check(self, kind):
        assert required_checks(source(rules=[rule(kind)])).status == "not required"

    def test_an_empty_checks_rule_requires_nothing(self):
        assert required_checks(source(rules=[checks_rule()])).status == "not required"

    @pytest.mark.parametrize("kind", UNCOUNTED + ("a_rule_github_adds_later",))
    def test_rules_not_counted_yet_make_it_unknown(self, kind):
        reading = required_checks(source(rules=[rule(kind)]))
        assert reading.status == "unknown"
        assert reading.uncounted == (kind,)

    @pytest.mark.parametrize("kind", UNCOUNTED + ("a_rule_github_adds_later",))
    def test_a_counted_check_still_makes_it_required(self, kind):
        reading = required_checks(source(rules=[rule(kind), checks_rule("a")]))
        assert reading.status == "required"

    @pytest.mark.parametrize(
        "unread",
        [
            {"rules_status": "unreadable"},
            {"protection_status": "unreadable"},
            {"rules_status": "not read"},
            {"protection_status": "not read"},
            {"complete": False},
        ],
    )
    def test_anything_unread_makes_none_unknown(self, unread):
        assert required_checks(source(**unread)).status == "unknown"

    def test_a_list_cut_short_with_a_check_in_it_is_required(self):
        cut_short = source(rules=[checks_rule("a")], complete=False)
        assert required_checks(cut_short).status == "required"

    def test_nothing_read(self):
        assert required_checks(RequiredChecksSource()).status == "unknown"


# ---------------------------------------------------------------------------- the assessment


def healthy_prs(count=10, start=1, **kwargs):
    """PRs whose checks ran and passed, each arriving with tests: 5a and 6 meet Sharing."""
    kwargs.setdefault("files", WITH_TESTS)
    return prs(count, start=start, ci_times=(CHECKED,), ci_unread=(), ci_results=PASSED, **kwargs)


def run(checks=None, pulls=None, repository="example-org/example-repo"):
    return assess(
        repository,
        WINDOW,
        pulls if pulls is not None else healthy_prs(),
        NO_CODEOWNERS,
        NO_LISTS,
        required_checks=checks,
    )


def signal5b(result, name=WHOLE_REPOSITORY):
    group = next(g for g in result.groups if g.name == name)
    return next(s for s in group.signals if s.key == "5b")


def flat(text):
    return " ".join(text.split())


def block(text):
    part = text.split("### Checks required before merging (signal 5b)")[1]
    return flat(part.split("\n### ")[0].split("\n## ")[0])


def part(text, label):
    return block(text).split(f"**{label}:** ")[1].split(" **")[0].split(" 💬")[0]


def saw(text):
    return part(text, "What we saw")


def where_to_start(text):
    return flat(text.split("Where to start the conversation")[1].split("\n## ")[0])


class TestLevels:
    def test_required_is_sharing(self):
        signal = signal5b(run(REQUIRED))
        assert (signal.status, signal.level) == (SignalStatus.ASSESSED, Level.SHARING)

    def test_not_required_is_practicing_never_exploring(self):
        signal = signal5b(run(NOT_REQUIRED))
        assert (signal.status, signal.level) == (SignalStatus.ASSESSED, Level.PRACTICING)

    def test_unknown_counts_neither_way(self):
        signal = signal5b(run(source(rules_status="unreadable")))
        assert signal.status is SignalStatus.UNKNOWN
        assert signal.reason

    def test_without_a_source_it_is_unknown_never_not_required(self):
        signal = signal5b(run(None))
        assert signal.status is SignalStatus.UNKNOWN
        assert "weren't read" in signal.reason

    def test_thresholds(self):
        assert (CHECKS_REQUIRED.practicing, CHECKS_REQUIRED.sharing) == (0, 1)

    def test_no_teams_level_goes_down(self):
        for checks in (REQUIRED, NOT_REQUIRED, source(rules_status="unreadable"), None):
            assert run(checks).groups[0].level.engineering is Level.PRACTICING

    def test_held_back_only_while_5b_isnt_what_holds_it(self):
        assert run(REQUIRED).groups[0].level.engineering_held_back is True
        assert run(NOT_REQUIRED).groups[0].level.engineering_held_back is False

    def test_every_team_gets_the_same_reading(self):
        result = assess_teams(
            {"Search": healthy_prs(10), "Payments": healthy_prs(10, start=100)},
            required_checks=REQUIRED,
        )
        assert signal5b(result, "Search") == signal5b(result, "Payments")

    def test_no_longer_listed_as_not_yet_checked(self):
        assert "5b" not in NOT_BUILT_COUNTING
        assert not any(item.startswith("Signal 5b") for item in NOT_YET_CHECKED)
        section = render(run(REQUIRED)).split("## 🚧 Not yet checked by this version")[1]
        assert "(signal 5b)" not in section.split("\n## ")[0]


# ---------------------------------------------------------------------------- the report


class TestRequired:
    def test_one_check_from_a_ruleset(self):
        text = render(run(REQUIRED))
        assert "## ✨ What's working" in text.split("### Checks required before merging")[0]
        assert saw(text) == (
            "before a change can be merged into the main line of code (`main`), one automated "
            "check must pass: `test (3.11)`. A ruleset requires it. Aints can't see whether "
            "anyone is allowed to merge without it. Aints shows the check's name but can't tell "
            f"what it tests. {SHARED}"
        )
        assert part(text, "This team") == f"required. {TEAM_LINE}"
        assert part(text, "What it might mean") == (
            "no change reaches the main line of code without passing its checks."
        )
        assert part(text, "What would prove it wrong") == (
            "required checks that test little, or that admins routinely bypass."
        )
        assert "How does this practice help your team" in block(text)

    def test_several_from_branch_protection(self):
        text = render(run(source(protection=["a", "b", "c"])))
        assert saw(text) == (
            "before a change can be merged into the main line of code (`main`), 3 automated "
            "checks must pass: `a`, `b` and `c`. Branch protection requires them. Aints shows the "
            f"checks' names but can't tell what each one tests. {SHARED}"
        )

    def test_administrators_exempt_by_branch_protection_alone(self):
        text = render(run(source(protection=["a", "b"], admins_exempt=True)))
        assert (
            "Branch protection requires them. Branch protection lets administrators merge "
            "without them. Aints shows" in saw(text)
        )

    def test_administrators_exempt_and_a_ruleset_too(self):
        text = render(run(source(rules=[checks_rule("b")], protection=["a"], admins_exempt=True)))
        assert (
            "2 automated checks must pass: `a` and `b`. Branch protection and a ruleset require "
            "them. Branch protection exempts administrators. Aints can't see whether anyone is "
            "allowed to merge without the ruleset's checks. Aints shows" in saw(text)
        )
        assert "lets administrators" not in text
        assert "administrators merge" not in text

    def test_both_sources_with_nobody_exempt(self):
        text = render(run(source(rules=[checks_rule("b")], protection=["a"])))
        assert (
            "Branch protection and a ruleset require them. Aints can't see whether anyone is "
            "allowed to merge without them. Aints shows" in saw(text)
        )

    def test_one_check_from_both_sources(self):
        text = render(run(source(rules=[checks_rule("a")], protection=["a"])))
        assert (
            "one automated check must pass: `a`. Branch protection and a ruleset require it. "
            "Aints can't see whether anyone is allowed to merge without it." in saw(text)
        )

    def test_two_rulesets(self):
        text = render(run(source(rules=[checks_rule("a"), checks_rule("b", ruleset=2)])))
        assert "2 rulesets require them." in saw(text)

    def test_the_bypass_sentence_never_depends_on_whose_token(self):
        text = render(run(REQUIRED))
        assert "can bypass" not in text and "your token" not in text

    def test_workflows_are_named_by_path(self):
        rules = [
            checks_rule("lint"),
            BranchRule(
                "workflows",
                2,
                (
                    check(".github/workflows/ci.yml", workflow=True),
                    check(".github/workflows/security.yml", workflow=True, other_repository=True),
                ),
            ),
        ]
        text = render(run(source(rules=rules)))
        assert (
            "3 automated checks must pass: `lint`, the workflow `.github/workflows/ci.yml` and "
            "the workflow `.github/workflows/security.yml` (kept in another repository)."
            in saw(text)
        )

    def test_lists_ten_then_says_how_many_more(self):
        names = [f"c{n}" for n in range(1, 13)]
        text = render(run(source(protection=names)))
        listed = ", ".join(f"`c{n}`" for n in range(1, 11))
        assert f"12 automated checks must pass: {listed} and 2 more." in saw(text)


class TestNotRequired:
    def test_nothing_protected(self):
        text = render(run(NOT_REQUIRED))
        assert "## 🔍 Questions to explore" in text.split("### Checks required before merging")[0]
        assert saw(text) == (
            "nothing in GitHub's settings requires an automated check to pass before a change is "
            "merged into the main line of code (`main`): neither a ruleset nor branch protection "
            "does. A check enforced by another tool, such as a separate merge bot, wouldn't show "
            "here. Checks may still run on each change (signal 5a), but GitHub would let a change "
            f"be merged when they fail or haven't finished. {SHARED}"
        )
        assert part(text, "This team") == f"not required. {TEAM_LINE}"
        assert part(text, "What it might mean") == (
            "a team whose rules are enforced by tooling keeps them; a team whose rules live only "
            "in documents drifts from them, however good its intentions."
        )
        assert (
            "Which of your team's rules would stop a change, and which rely on people "
            "remembering?" in block(text)
        )

    def test_protected_without_a_check(self):
        text = render(run(source(protected=True)))
        assert saw(text).startswith(
            "`main` has protection rules in GitHub's settings, but nothing in them requires an "
            "automated check to pass before merging. A check enforced by another tool, such as a "
            "separate merge bot, wouldn't show here. Checks may still run"
        )


class TestUnknown:
    def test_neither_source_read(self):
        checks = source(
            rules_status="unreadable",
            protection_status="unreadable",
            rules_error="403 Forbidden",
            protection_error="404 Not Found",
        )
        text = render(run(checks))
        assert saw(text) == (
            "whether GitHub's settings require a check to pass before a change is merged into "
            "`main` is unknown, not absent: neither its rulesets nor its branch protection could "
            f"be read with this scan's access (403 Forbidden; 404 Not Found). {SHARED}"
        )
        assert part(text, "This team") == (
            f"unknown, so it counts neither for nor against the team. {TEAM_LINE}"
        )
        assert UNKNOWN_QUESTION in block(text)

    def test_branch_protection_unread_and_rulesets_none(self):
        checks = source(protection_status="unreadable", protection_error="404 Not Found")
        assert saw(render(run(checks))) == (
            "its rulesets require no check, but its branch protection couldn't be read with this "
            "scan's access (404 Not Found), so a check may be required there. That's unknown, not "
            f"absent. {SHARED}"
        )

    def test_rulesets_unread_and_branch_protection_none(self):
        checks = source(rules_status="unreadable", rules_error="403 Forbidden")
        assert saw(render(run(checks))) == (
            "its branch protection requires no check, but its rulesets couldn't be read with this "
            "scan's access (403 Forbidden), so a check may be required there. That's unknown, not "
            f"absent. {SHARED}"
        )

    def test_a_rule_not_counted_yet(self):
        checks = source(rules=[rule("code_scanning"), rule("code_quality")])
        assert saw(render(run(checks))) == (
            "a ruleset on `main` has a rule this version can't yet read as a required check "
            "(`code_quality` and `code_scanning`), so whether a check has to pass before merging "
            f"is unknown, not absent. {SHARED}"
        )

    def test_a_list_cut_short(self):
        assert saw(render(run(source(complete=False)))).startswith(
            "GitHub listed more ruleset rules on `main` than this scan reads at once, so whether "
            "a check has to pass before merging is unknown, not absent."
        )

    def test_causes_together(self):
        checks = source(
            rules=[rule("code_scanning")],
            protection_status="unreadable",
            protection_error="404 Not Found",
        )
        assert saw(render(run(checks))).startswith(
            "its branch protection couldn't be read with this scan's access (404 Not Found), and "
            "a ruleset on `main` has a rule this version can't yet read as a required check "
            "(`code_scanning`), so whether a check has to pass before merging is unknown, not "
            "absent."
        )

    def test_not_read(self):
        assert saw(render(run(None))).startswith(
            "the repository's settings weren't read, so whether a check has to pass before "
            "merging is unknown, not absent."
        )

    def test_listed_under_what_the_scan_cant_see(self):
        checks = source(rules_status="unreadable", rules_error="403 Forbidden")
        cant_see = " ".join(run(checks).cant_see)
        assert "(for signal 5b)" in cant_see
        assert "403 Forbidden" in cant_see

    def test_not_listed_when_it_could_be_read(self):
        assert "(for signal 5b)" not in " ".join(run(NOT_REQUIRED).cant_see)


class TestWhereToStart:
    def test_required_as_whats_working(self):
        # No CI read on these PRs, so 5a is unknown, and 5b is the first practice that's working.
        result = run(REQUIRED, pulls=prs(10))
        assert (
            "✨ **What's working.** One automated check must pass before any change is merged "
            "into `main`. 💬 How does this practice help" in where_to_start(render(result))
        )

    def test_not_required_as_the_one_to_explore(self):
        assert (
            "**Checks required before merging.** Nothing in GitHub's settings requires an "
            "automated check to pass before a change is merged into `main`. 💬 Which of your "
            "team's rules" in where_to_start(render(run(NOT_REQUIRED)))
        )

    def test_several_teams_are_told_its_the_repositorys_setting(self):
        result = assess_teams(
            {"Search": healthy_prs(10), "Payments": healthy_prs(10, start=100)},
            required_checks=NOT_REQUIRED,
        )
        text = where_to_start(render(result))
        assert (
            "Nothing in GitHub's settings requires an automated check to pass before a change is "
            f"merged into `main`. {SHARED_START} 💬" in text
        )

    def test_one_team_isnt(self):
        assert SHARED_START not in render(run(NOT_REQUIRED))
        assert SHARED_START not in render(run(REQUIRED, pulls=prs(10)))


# ---------------------------------------------------------------------------- the record


def record_block(result):
    text = build_records(result, MERGED_AT)[0][1]
    return text, text.split('id = "signal-5b"')[1].split("[[finding]]")[0]


class TestRecord:
    def test_writes_status_and_level_only(self):
        text, found = record_block(run(REQUIRED))
        assert 'status = "assessed"' in found
        assert 'level = "sharing"' in found
        assert "met = " not in found and "total = " not in found and "not_met" not in found
        assert f"format_version = {FORMAT_VERSION}" in text
        assert FORMAT_VERSION == 3

    def test_a_fresh_record_can_be_replaced(self):
        text, _ = record_block(run(REQUIRED))
        assert can_overwrite(text, text)

    def test_unknown_asks_whether_it_meets_sharing(self):
        _, found = record_block(run(source(rules_status="unreadable")))
        assert 'status = "unknown"' in found
        assert 'meets_sharing = ""' in found

    def test_a_rescan_shows_a_changed_setting(self, tmp_path):
        before = run(NOT_REQUIRED)
        text = fill(build_records(before, MERGED_AT)[0][1], "signal-5b", "confirmed", "")
        save(tmp_path / "records", "whole-repository.toml", text)
        recorded = read_records(tmp_path / "records", run(REQUIRED))
        outcome = recorded.teams[0].outcomes["5b"]
        assert outcome.then == {"status": "assessed", "level": "practicing"}
        assert outcome.now == {"status": "assessed", "level": "sharing"}
        assert outcome.changed is True

    @pytest.mark.parametrize("version", [1, 2])
    def test_older_records_still_read(self, tmp_path, version):
        result = run(REQUIRED, pulls=prs(10), repository=REPOSITORY)
        save(tmp_path / "records", "whole-repository.toml", filled_old_record(version))
        recorded = read_records(tmp_path / "records", result)
        assert "5b" not in recorded.teams[0].outcomes
        assert not any(found == "signal-5b" for _, _, found in recorded.unmatched_findings)


# ---------------------------------------------------------------------------- the command


def command_settings(tmp_path, monkeypatch, settings=None):
    """What the command passed to the assessment as signal 5b's settings, against a fake GitHub
    serving recorded data and, if given, settings; and the report's text.
    """
    monkeypatch.setenv("GH_TOKEN", "agent-token")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    recorded = load_recorded()
    if settings is not None:
        recorded["required_checks"] = settings
    client = Mock()
    client.get_repo.return_value = mock_repo(recorded)
    out = tmp_path / "report.md"
    with patch("scanner.v4.cli.assess", wraps=assess) as assessed:
        code = cli.main(
            ["example-org/example-repo", "--report", str(out)],
            client_factory=Mock(return_value=client),
            now=WINDOW_END,
        )
    assert code == 0
    return assessed.call_args.kwargs["required_checks"], out.read_text()


class TestCommand:
    def test_the_settings_reach_the_assessment(self, tmp_path, monkeypatch):
        settings = {"rules": [status_rule("test (3.11)")], "branch": classic()}
        passed, _ = command_settings(tmp_path, monkeypatch, settings)
        assert passed.rules == (BranchRule("required_status_checks", 7, (check("test (3.11)"),)),)
        assert (passed.rules_status, passed.protection_status) == ("read", "read")

    def test_settings_github_wont_show_are_unknown(self, tmp_path, monkeypatch):
        passed, text = command_settings(tmp_path, monkeypatch)
        assert (passed.rules_status, passed.protection_status) == ("unreadable", "unreadable")
        assert "(for signal 5b)" in text.split("What this scan can't see")[1]
