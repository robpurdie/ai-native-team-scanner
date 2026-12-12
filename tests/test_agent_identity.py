"""Guard the files that let agents work under their own GitHub identity.

.env.agent holds the agent's names and git config only, never a token or a reference to a
secret store. scripts/agent.sh reads the token from a file outside the repo, refuses to start
unless that file is private, and starts Claude Code with the agent's identity.
See DEVELOPMENT.md, "Agents under their own identity".
"""

import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parents[1]
ENV_AGENT_PATH = REPO_ROOT / ".env.agent"
AGENT_SCRIPT_PATH = REPO_ROOT / "scripts" / "agent.sh"

AGENT_NAME = "agent-robpurdie"
AGENT_EMAIL = "368032873+agent-robpurdie@users.noreply.github.com"
TOKEN_PATTERN = re.compile(r"\b(ghp_|gho_|ghs_|ghu_|github_pat_)")
LINE_PATTERN = re.compile(r'^([A-Z_][A-Z0-9_]*)="([^"]*)"$')
HELPER_KEY = "credential.https://github.com.helper"


def parse_env_agent() -> dict[str, str]:
    values = {}
    for line in ENV_AGENT_PATH.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        match = LINE_PATTERN.match(line)
        assert match, f"unexpected line in .env.agent: {line}"
        values[match.group(1)] = match.group(2)
    return values


def git_config_entries(values: dict[str, str]) -> list[tuple[str, str]]:
    count = int(values["GIT_CONFIG_COUNT"])
    return [(values[f"GIT_CONFIG_KEY_{i}"], values[f"GIT_CONFIG_VALUE_{i}"]) for i in range(count)]


@pytest.fixture(scope="module")
def env_agent() -> dict[str, str]:
    return parse_env_agent()


class TestEnvAgentHoldsNoSecrets:
    @pytest.mark.parametrize("key", ["GH_TOKEN", "GITHUB_TOKEN"])
    def test_no_token_variable(self, env_agent, key):
        assert key not in env_agent

    def test_no_secret_store_reference(self):
        assert "op://" not in ENV_AGENT_PATH.read_text(encoding="utf-8")

    def test_no_literal_token(self):
        assert not TOKEN_PATTERN.search(ENV_AGENT_PATH.read_text(encoding="utf-8"))


class TestEnvAgentIdentity:
    @pytest.mark.parametrize("key", ["GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME"])
    def test_name_is_agent_account(self, env_agent, key):
        assert env_agent[key] == AGENT_NAME

    @pytest.mark.parametrize("key", ["GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"])
    def test_email_is_agent_noreply_address(self, env_agent, key):
        assert env_agent[key] == AGENT_EMAIL


class TestEnvAgentGitConfig:
    def test_count_matches_key_value_pairs(self, env_agent):
        count = int(env_agent["GIT_CONFIG_COUNT"])
        keys = [k for k in env_agent if k.startswith("GIT_CONFIG_KEY_")]
        values = [k for k in env_agent if k.startswith("GIT_CONFIG_VALUE_")]
        assert len(keys) == len(values) == count

    def test_ssh_remote_is_rewritten_to_https(self, env_agent):
        entries = git_config_entries(env_agent)
        assert ("url.https://github.com/.insteadOf", "git@github.com:") in entries

    def test_existing_helpers_are_cleared_before_gh_helper(self, env_agent):
        helpers = [value for key, value in git_config_entries(env_agent) if key == HELPER_KEY]
        assert helpers == ["", "!gh auth git-credential"]


@pytest.fixture
def sandbox(tmp_path):
    """A temporary HOME and a fake `claude` that records its environment and arguments."""
    home = tmp_path / "home"
    home.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    record = tmp_path / "record"
    fake_claude = bin_dir / "claude"
    fake_claude.write_text(
        f'#!/usr/bin/env bash\n{{ env; printf "ARG=%s\\n" "$@"; }} > "{record}"\n',
        encoding="utf-8",
    )
    fake_claude.chmod(0o755)
    token_file = home / ".config" / "aints-agent" / "token"
    return {"home": home, "bin": bin_dir, "record": record, "token_file": token_file}


def write_token(token_file: Path, content: str, mode: int) -> None:
    token_file.parent.mkdir(parents=True, exist_ok=True)
    token_file.write_text(content, encoding="utf-8")
    token_file.chmod(mode)


def run_agent(sandbox, *args: str) -> subprocess.CompletedProcess:
    env = {
        "HOME": str(sandbox["home"]),
        "PATH": f"{sandbox['bin']}{os.pathsep}{os.environ['PATH']}",
        "GITHUB_TOKEN": "owner-token-from-parent-shell",
    }
    return subprocess.run(  # nosec B603: fixed script path, test-controlled arguments
        [shutil.which("bash") or "bash", str(AGENT_SCRIPT_PATH), *args],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def recorded(sandbox) -> tuple[dict[str, str], list[str]]:
    env, args = {}, []
    for line in sandbox["record"].read_text(encoding="utf-8").splitlines():
        if line.startswith("ARG="):
            args.append(line[len("ARG=") :])
        elif "=" in line:
            key, _, value = line.partition("=")
            env[key] = value
    return env, args


class TestAgentScriptRefusesUnsafeToken:
    def test_missing_token_file(self, sandbox):
        result = run_agent(sandbox)
        assert result.returncode != 0
        assert "not found" in result.stderr
        assert not sandbox["record"].exists()

    def test_token_file_readable_by_others(self, sandbox):
        write_token(sandbox["token_file"], "agent-test-token\n", 0o644)
        result = run_agent(sandbox)
        assert result.returncode != 0
        assert "600" in result.stderr
        assert not sandbox["record"].exists()

    def test_empty_token_file(self, sandbox):
        write_token(sandbox["token_file"], "\n", 0o600)
        result = run_agent(sandbox)
        assert result.returncode != 0
        assert "empty" in result.stderr
        assert not sandbox["record"].exists()


class TestAgentScriptStartsClaudeAsAgent:
    @pytest.fixture
    def launched(self, sandbox):
        write_token(sandbox["token_file"], "agent-test-token\n", 0o600)
        result = run_agent(sandbox, "--model", "some model", "-p")
        assert result.returncode == 0, result.stderr
        return recorded(sandbox)

    def test_token_comes_from_token_file(self, launched):
        env, _ = launched
        assert env["GH_TOKEN"] == "agent-test-token"

    def test_parent_github_token_is_not_passed_on(self, launched):
        env, _ = launched
        assert "GITHUB_TOKEN" not in env

    def test_identity_and_git_config_come_from_env_agent(self, launched, env_agent):
        env, _ = launched
        for key, value in env_agent.items():
            assert env[key] == value

    def test_arguments_pass_through_unchanged(self, launched):
        _, args = launched
        assert args == ["--model", "some model", "-p"]


class TestAgentScriptFile:
    def test_is_executable(self):
        assert AGENT_SCRIPT_PATH.stat().st_mode & stat.S_IXUSR

    def test_does_not_call_password_manager(self):
        script = AGENT_SCRIPT_PATH.read_text(encoding="utf-8")
        assert not re.search(r"(^|[\s;|&(])op\s", script, re.M)
