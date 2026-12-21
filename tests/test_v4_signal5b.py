"""v4: signal 5b, checks required before merging (DECISIONS.md, decision 41). No network.

GitHub's settings require checks on the default branch if a ruleset requires status checks or
workflows, or branch protection requires status checks. One source showing a required check is
enough. "Not required" needs both sources read, neither requiring a check, and no rule that could
block a merge on an automated result but isn't counted yet; otherwise the reading is unknown, never
"not required". Required is Sharing; not required is Practicing (no Practicing condition); unknown
counts neither way. It's the repository's setting, shared by every team, on the day of the scan.
"""

from unittest.mock import Mock

import pytest
from github import GithubException

from scanner.v4.detectors import required_checks
from scanner.v4.github_source import RULES_PAGE, fetch_required_checks
from scanner.v4.models import BranchRule, RequiredCheck, RequiredChecksSource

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
