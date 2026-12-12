"""Guard the CI workflow's token: read-only, and passed to the checks that call GitHub.

scripts/check_label_approval.py calls the GitHub API. Without a token it is rate limited, so
CI passes the workflow's token to the "Run checks" step, and limits that token to reading.
The workflow is read as text, so this needs no YAML parser.
"""

import re
from pathlib import Path

import pytest

WORKFLOW_PATH = Path(__file__).parents[1] / ".github" / "workflows" / "ci.yml"

READ_PERMISSIONS = {"contents": "read", "issues": "read", "pull-requests": "read"}


@pytest.fixture(scope="module")
def workflow() -> str:
    return WORKFLOW_PATH.read_text(encoding="utf-8")


def top_level_block(text: str, key: str) -> list[str]:
    """Return the indented lines under an unindented `key:` line."""
    lines = text.splitlines()
    start = lines.index(f"{key}:")
    block = []
    for line in lines[start + 1 :]:
        if line and not line[0].isspace():
            break
        if line.strip():
            block.append(line.strip())
    return block


def step_block(text: str, name_prefix: str) -> str:
    """Return the text of the step whose name starts with `name_prefix`."""
    match = re.search(
        rf"^(\s*)- name: {re.escape(name_prefix)}.*?(?=^\1- |\Z)", text, re.MULTILINE | re.DOTALL
    )
    assert match, f"No step named '{name_prefix}...' in {WORKFLOW_PATH.name}"
    return match.group(0)


class TestPermissions:
    def test_token_permissions_are_set_before_jobs(self, workflow):
        lines = workflow.splitlines()
        assert "permissions:" in lines
        assert lines.index("permissions:") < lines.index("jobs:")

    def test_token_can_only_read(self, workflow):
        entries = dict(line.split(":", 1) for line in top_level_block(workflow, "permissions"))
        assert {k.strip(): v.strip() for k, v in entries.items()} == READ_PERMISSIONS


class TestRunChecksStep:
    def test_run_checks_step_gets_a_token(self, workflow):
        step = step_block(workflow, "Run checks")
        assert re.search(r"^\s+GH_TOKEN: \$\{\{ github\.token \}\}\s*$", step, re.MULTILINE)
