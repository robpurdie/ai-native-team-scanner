"""Guard the committed Claude Code settings that enforce parts of AGENTS.md.

These tests fail if the rules are removed or weakened, so the enforcement can't
disappear silently. See SELF_ASSESSMENT.md.
"""

import json
import re
from pathlib import Path

import pytest

SETTINGS_PATH = Path(__file__).parents[1] / ".claude" / "settings.json"

PROTECTED_EDIT_RULES = [
    "Edit(/tests/**)",
    "Edit(/.github/workflows/**)",
    "Edit(/scripts/**)",
    "Edit(/pyproject.toml)",
    "Edit(/.env.agent)",
    "Edit(/.claude/**)",
    "Edit(/.pre-commit-config.yaml)",
    "Edit(/AGENTS.md)",
    "Edit(/CLAUDE.md)",
]

DENIED_PASSWORD_MANAGER_RULES = ["Bash(op)", "Bash(op *)"]

LINK_PATTERN = re.compile(r"https?://|claude\.com|claude\.ai|anthropic\.com/", re.IGNORECASE)


@pytest.fixture(scope="module")
def settings() -> dict:
    return json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))


class TestPermissions:
    @pytest.mark.parametrize("rule", PROTECTED_EDIT_RULES)
    def test_editing_protected_paths_requires_approval(self, settings, rule):
        assert rule in settings["permissions"]["ask"]

    def test_reading_env_file_is_denied(self, settings):
        assert "Read(/.env)" in settings["permissions"]["deny"]

    @pytest.mark.parametrize("rule", DENIED_PASSWORD_MANAGER_RULES)
    def test_password_manager_cli_is_denied(self, settings, rule):
        assert rule in settings["permissions"]["deny"]

    @pytest.mark.parametrize(
        "path",
        ["tests", ".github/workflows", "scripts/", "pyproject.toml", ".env", ".pre-commit-config"],
    )
    def test_protected_paths_are_never_pre_approved(self, settings, path):
        allowed = settings["permissions"].get("allow", [])
        assert not [rule for rule in allowed if not rule.startswith("Bash(") and path in rule]

    def test_checks_and_tests_run_without_approval(self, settings):
        allowed = settings["permissions"]["allow"]
        assert "Bash(./scripts/check.sh)" in allowed
        assert "Bash(pytest *)" in allowed


class TestAttribution:
    def test_commits_carry_co_author_trailer(self, settings):
        assert re.search(r"^Co-Authored-By: Claude\b", settings["attribution"]["commit"], re.M)

    @pytest.mark.parametrize("field", ["commit", "pr"])
    def test_attribution_contains_no_links(self, settings, field):
        assert not LINK_PATTERN.search(settings["attribution"][field])
