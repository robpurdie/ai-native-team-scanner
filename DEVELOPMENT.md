# Development Guide

## Engineering Principles

### Core Values
1. **Done means working software** - Not design artifacts or documentation
2. **Never lower coverage thresholds** - Write proper tests instead
3. **Never commit without local tests passing** - Pre-commit hooks enforce this
4. **Trunk-based development** - Short-lived branches off `main`, merged through PRs; `main` is always releasable

### Quality Standards
- **Code coverage:** Minimum 80%, target >85%
- **Type safety:** All functions must have type annotations (`-> None` for void functions)
- **Line length:** Maximum 100 characters (flake8)
- **Security:** All code scanned with bandit and detect-secrets

---

## Setup

### 1. Clone and Navigate
```bash
git clone https://github.com/robpurdie/ai-native-team-scanner.git
cd ai-native-team-scanner
```

### 2. Create Virtual Environment
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install Dependencies
```bash
pip install -r requirements-dev.txt
pip install -e .
```

### 4. Install Pre-commit Hooks (Critical!)
```bash
pre-commit install
```

This installs three hooks:
- **On commit:** fast checks on the files you changed (formatting, linting, secrets)
- **On commit message:** the conventional commit format
- **On push:** the full CI checks, by running `scripts/check.sh --local`. If anything fails, the push stops and nothing reaches GitHub. The one exception is the test-integrity check: it warns instead of stopping the push (see [Protecting Tests](#protecting-tests)).

CI runs the same `scripts/check.sh`, without `--local`, so a push that passes locally should pass on GitHub, unless it weakens tests without a human's approval. Run the checks in a Python 3.11 environment, the version CI uses. Activate the project's virtualenv before committing or pushing: `scripts/check.sh` stops with a message if none is active, so it never checks the wrong Python by mistake. CI is exempt (it sets `CI=true`).

### 5. Set Up Environment Variables
```bash
cp .env.example .env
# Edit .env and add your GitHub token
```

### 6. Verify Setup
```bash
# Run the same checks CI runs
./scripts/check.sh
```

---

## Development Workflow

### The Simple Workflow (Recommended)

```bash
# 1. Start a short-lived branch from main
git checkout main && git pull
git checkout -b feat/short-description

# 2. Make your changes, then stage them
git add .

# 3. Commit (pre-commit hooks run automatically!)
git commit -m "feat: add new feature"
# ← Pre-commit auto-fixes formatting or blocks if issues found

# 4. Push (the pre-push hook runs the full checks first)
git push -u origin feat/short-description

# 5. Open a PR into main; CI runs, review, merge
```

**That's it!** Pre-commit handles all quality checks automatically.

### What Pre-commit Does Automatically

On every `git commit`, these checks run:
1. ✅ **trim trailing whitespace** - Auto-fixes
2. ✅ **fix end of files** - Auto-fixes newlines
3. ✅ **check yaml** - Validates config files
4. ✅ **check for added large files** - Prevents accidents
5. ✅ **check for merge conflicts** - Catches conflict markers
6. ✅ **detect private key** - Security check
7. ✅ **black** - Auto-formats code
8. ✅ **isort** - Auto-sorts imports
9. ✅ **flake8** - Enforces code quality (100 char line limit)
10. ✅ **bandit** - Security scanning (src/ only)
11. ✅ **detect-secrets** - Prevents committing secrets

If any check fails, the commit is **blocked**. Fix the issues and try again.

### Manual Quality Checks (Optional)

Pre-commit handles formatting/linting, but doesn't run the full test suite (too slow for every commit). Run these manually:

```bash
# Quick local workflow (what pre-commit runs)
black src tests
isort src tests
flake8 src tests
mypy src

# Full test suite
pytest
```

### TDD Cycle (Red-Green-Refactor)

**1. Write a failing test first:**
```bash
# Edit tests/test_something.py
pytest tests/test_something.py -v  # Should fail (RED)
```

**2. Write minimal code to pass:**
```bash
# Edit src/scanner/something.py
pytest tests/test_something.py -v  # Should pass (GREEN)
```

**3. Refactor if needed:**
```bash
# Clean up code
pytest  # Should still pass
```

**4. Commit (pre-commit runs automatically):**
```bash
git add .
git commit -m "feat: add something"
```

---

## Branch Strategy

This project uses **trunk-based development**: `main` is the trunk, and there are no
long-lived branches.

- **`main`:** always releasable. Protected by a ruleset: changes need a PR, and CI
  (`test (3.11)`) must pass. No force pushes or deletion.
- **Work branches:** short-lived, branched from `main`, merged back through a PR. Keep each PR
  small and aim to merge within a day or two. A branch that lives for a week is a sign the
  work should be split.
- **Unfinished work** stays on its branch, or in a draft PR, until it's ready.
- **Agents** follow the same flow: a branch per change, a PR into `main`, and human review
  before merge.

---

## Testing

### Running Tests

```bash
# All tests with coverage
pytest

# Single test file
pytest tests/test_detectors.py

# Single test function
pytest tests/test_detectors.py::test_detects_copilot -v

# Watch mode (runs on file changes)
pytest-watch

# Coverage report
pytest --cov=src --cov-report=html
open htmlcov/index.html
```

### Test Organization

```
tests/
├── test_analyzer.py          # Commit analysis tests
├── test_cli.py              # CLI interface tests
├── test_detectors.py        # Original detector tests
├── test_detectors_new.py    # Enhanced detector tests
├── test_github_client.py    # GitHub API tests
├── test_scanner.py          # Integration tests
└── test_scoring.py          # Scoring logic tests
```

### Writing Tests

All test functions must have type annotations:
```python
def test_something(self) -> None:  # ← Note the -> None
    """Test description."""
    assert something == expected
```

---

## Code Quality Tools

### Black (Code Formatter)
```bash
# Format all code
black src tests

# Check without changes
black --check src tests
```

### isort (Import Sorter)
```bash
# Sort imports
isort src tests

# Check without changes
isort --check src tests
```

### Flake8 (Linter)
```bash
# Check code quality
flake8 src tests

# Configuration in .flake8
# - Max line length: 100
# - Ignore specific errors as needed
```

### MyPy (Type Checker)
```bash
# Check types
mypy src

# Check specific file
mypy src/scanner/detectors.py
```

### Bandit (Security Scanner)
```bash
# Scan for security issues
bandit -r src -ll
```

---

## CI/CD

### GitHub Actions Pipeline

Runs on every push to `main` and on every pull request into `main`:

**Checks (in order):**
1. Set up Python (3.11)
2. Install dependencies
3. Check formatting (black)
4. Check imports (isort)
5. Lint (flake8)
6. Type check (mypy)
7. Security scan (bandit)
8. Dependency audit (pip-audit)
9. Test integrity check (see below)
10. Run tests with coverage (minimum 80%)
11. Coverage ratchet, on pull requests (see below)

**All checks must pass** before merging to `main`.

### Agents Under Their Own Identity

Agents commit and open PRs under their own GitHub account, not the owner's, so an agent's PR is
authored by the agent and approved by a human, and that review is on the record. The "Protect
main" ruleset requires that approval, from someone other than whoever pushed last. PR #24 was
the first agent-authored PR approved this way.

**How it works:** `scripts/agent.sh` reads the agent's token from
`~/.config/aints-agent/token`, which is outside the repo and must be mode 600. It loads the
agent's name, email and git config from [`.env.agent`](.env.agent), which holds names and
settings only, never a token. Then it starts Claude Code. Everything is set through environment
variables, so your global and repo git config are untouched, and only that session is affected.
The session rewrites the SSH remote to HTTPS, so pushes use the agent's token through `gh`, not
your SSH key.

**Start a session as the agent:**
```bash
./scripts/agent.sh            # any arguments pass through to claude
```
To check it worked, ask the agent to run `gh api user --jq .login`. It should print the agent's
account name.

**Install the Claude Code command-line tool:** the script runs `claude`, so the command-line
tool must be installed and on your `PATH`. The VS Code extension carries its own copy, which
isn't on `PATH`, so having the extension isn't enough. To check, run `claude --version` in a
terminal. If the command isn't found, the usual fix is to add `~/.local/bin`, where the
installer puts it, to your `PATH` in `~/.zshrc`:
```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc
source ~/.zshrc
```

**Set up the token:** keep the token in your password manager as the record, then copy it into
the token file yourself:
```bash
mkdir -p ~/.config/aints-agent
pbpaste > ~/.config/aints-agent/token    # or paste it in with an editor
chmod 600 ~/.config/aints-agent/token
```
The script refuses to start if the file is missing, empty or readable by anyone but you. Give
the token an expiry. To rotate it, update both copies.

**Why the session gets no access to the password manager:** a session that can call a
password manager's CLI can read any item that CLI can reach, not just this token. Permission
rules can't fully close that, because they match the commands an agent runs directly, not the
ones a script runs for it. A file holding one token limits what the session can reach to that
token. The token is a classic token with `repo` scope only, and no `workflow` scope, so the
agent can't change CI. As defense in depth, `.claude/settings.json` denies Claude Code the `op`
command, and asks before `.env.agent` or anything under `.claude/` is edited, so an agent can't
change its own identity or remove its own guard rails. The trade-off: the token sits on disk in
plain text, protected only by file permissions.

**Adapt it for yourself:** create your own machine account on GitHub and add it to the repo as
a collaborator. Make a classic token for it with `repo` scope only, store it in your password
manager, and copy it to the token file as above. Then change the names and email in
`.env.agent` to your account's. `GIT_AUTHOR_NAME` must be the account's GitHub login, because
the label check reads it to recognize the agent. The email is the account's noreply address,
`ID+login@users.noreply.github.com`, shown in its GitHub email settings.

### Protecting Tests

Agents sometimes get a change to pass by weakening the tests that check it. Two checks stop
that from happening silently:

- **Test integrity** (`scripts/check_test_integrity.py`) compares the branch with `main` and
  fails if it deletes a test file or test function, adds a skip or xfail marker, removes more
  assertions than it adds, or lowers a coverage threshold. It runs in CI, where it blocks, and
  before every push, where it only warns.
- **Coverage ratchet** (`scripts/coverage_ratchet.py`) runs on pull requests. It measures
  coverage on `main` and on the PR, and fails if the PR's coverage is lower.

Tests sometimes legitimately need to change. When they do, a human adds the
**`approved: test changes`** label to the PR, and both checks pass while still listing what
changed. Agents must never apply this label.

**Before a push, the check warns; in CI, it blocks.** The label can only go on a PR, and a PR
needs a pushed branch, so a blocking pre-push check would stop every legitimate test change. So
the pre-push hook runs `scripts/check.sh --local`, which lists the weakened tests and says plainly
that CI will block the PR until a human applies the label, then lets the push go ahead. Every
other check in the hook still stops the push. Don't use `git push --no-verify` to get past the
hook: it skips every check, not just this one.

Warn mode can't reach CI. `scripts/check.sh` blocks unless it's given `--local`, and both it and
`scripts/check_test_integrity.py` ignore warn mode when `CI` or `GITHUB_ACTIONS` is `true`.
`tests/test_ci_workflow.py` fails if the workflow ever passes `--local` or `--warn`, calls
`scripts/check.sh` with arguments, or overrides `CI` or `GITHUB_ACTIONS`.

**What's enforced:**
- **Agent identity:** agent sessions started with `scripts/agent.sh` commit and open PRs as the
  agent's own account (see [Agents Under Their Own Identity](#agents-under-their-own-identity)).
- **Required approval:** the "Protect main" ruleset requires one approval. Approvals go stale
  when new commits are pushed, and someone other than whoever pushed last must approve.
- **The label check** (`scripts/check_label_approval.py`): when the label is on a PR, CI reads
  the PR's history and fails unless a human applied it the most recent time. A label applied by
  the agent account or a bot fails. If the check can't tell, because the history is missing or
  GitHub doesn't answer, it fails too.

**What still isn't enforced:**
- The owner, as repository admin, can bypass the ruleset for PRs.
- Agent work started outside `scripts/agent.sh` goes up under the owner's account. It looks
  like human work, and the label check can't tell it apart.
- If the owner pushes the last commit to an agent's PR, the agent account could give the
  approval the ruleset requires. AGENTS.md forbids that, but nothing technical stops it.
- The test-integrity check counts assertions but doesn't read them. An assertion that's
  loosened (`assert result == "x"` becoming `assert result`) or one that can't fail
  (`assert True`) passes unflagged. It's caught only if the PR says so, or if a reviewer reads
  the test diff, and the owner reviews behavior, not code. #56 evaluates mutation testing to
  close it.

**Claude Code settings:** `.claude/settings.json` makes Claude Code ask before editing `tests/`,
the CI workflow, `scripts/`, `pyproject.toml`, `.env.agent`, `.claude/`,
`.pre-commit-config.yaml`, or the agent instructions (`AGENTS.md`, `CLAUDE.md`), keeps it
from reading `.env`, and denies it the 1Password CLI (`op`).
The ask rule is tested and holds in default and Auto modes, and `tests/test_agent_settings.py`
fails if the rules are removed. It doesn't bind other agents.

**Known gap: shell writes.** Apart from the `op` rule, the settings cover Claude Code's file
tools, not shell commands it runs. A command such as `cat >>`, `sed -i`, `tee`, `cp` or
`git checkout -- tests/` can change a protected path without a prompt. Auto mode's own classifier
has caught two such attempts on test files, but that's a separate check, and it isn't on in every
session. The gate that holds is CI's test-integrity check and the `approved: test changes` label,
which only a human can apply (see "Protecting Tests"). We chose not to add a hook that inspects
shell commands: a heuristic that matched protected paths would prompt on every `pytest tests/`,
still miss a determined command, and give false comfort (#41).
Personal overrides go in `.claude/settings.local.json`, which isn't committed.

### Local Verification

The pre-push hook runs this automatically. To run it yourself:
```bash
./scripts/check.sh
```

This is the same script CI runs. Run without `--local`, it blocks on weakened tests, as CI does.

---

## Keeping Aints' thinking current

A monthly scheduled review looks for developments in the industry, technological or
intellectual, that might warrant changing what Aints believes or how it assesses teams. It
runs from the owner's Claude account, not from this repo.

- **What it checks:** it compares each development with [DECISIONS.md](DECISIONS.md),
  following the rule that reopening a rejected option needs new evidence.
- **Who acts on it:** it reports proposed changes to the owner, who decides. The review
  changes nothing on GitHub itself; approved changes go through the normal PR process.
- **Known gap:** if the owner's account or the schedule changes, the review stops. The
  bus-factor note in [SELF_ASSESSMENT.md](SELF_ASSESSMENT.md) applies here too.

---

## Project Structure

```
ai-native-team-scanner/
├── .github/workflows/ci.yml    # CI pipeline
├── src/scanner/
│   ├── analyzer.py             # Commit analysis
│   ├── batch.py                # Batch scanning
│   ├── cli.py                  # Command-line interface
│   ├── detectors.py            # Signal detection
│   ├── gap_analysis.py         # Gap calculations
│   ├── github_client.py        # GitHub API client
│   ├── models.py               # Data models
│   ├── reporter.py             # Markdown reports
│   └── scoring.py              # Maturity scoring
├── tests/                      # pytest suite and fixtures
├── .claude/settings.json       # Claude Code permissions enforcing parts of AGENTS.md
├── .env.agent                  # Agent identity and git config (no secrets)
├── AGENTS.md                   # Working agreement for AI agents
├── CLAUDE.md                   # Points Claude Code to AGENTS.md
├── README.md                   # Overview
├── SELF_ASSESSMENT.md          # This repo assessed against its own model
├── VISION.md                   # Why, and what Aints believes
├── DECISIONS.md                # v4 decisions, reasons and rejected options
├── MATURITY_MODEL.md           # Levels and dimensions (v4)
├── SIGNALS.md                  # Signals, hypotheses and thresholds (v4)
├── METHODOLOGY.md              # How signals become a level (v4)
├── docs/v3/                    # v3 docs, kept as history
│   ├── ARCHITECTURE.md         # Code architecture (v3)
│   └── QUICKSTART.md           # Getting started
├── DEVELOPMENT.md              # This file
├── CHANGELOG.md                # Version history
├── pyproject.toml              # Project config
├── requirements.txt            # Runtime dependencies
└── requirements-dev.txt        # Dev dependencies
```

---

## Troubleshooting

### Pre-commit Hook Failures

If pre-commit blocks your commit:

```bash
# See what failed
pre-commit run --all-files

# Common fixes:
black src tests          # Fix formatting
isort src tests          # Fix imports
flake8 src tests         # See linting errors

# Then try commit again
git commit -m "fix: whatever"
```

### Import Errors

```bash
# Ensure you're in virtual environment
source venv/bin/activate

# Reinstall in editable mode
pip install -e .
```

### Type Check Failures

```bash
# See detailed errors
mypy src

# Common fix: add type annotations
def my_function() -> None:  # ← Add this
    pass
```

### Coverage Below 80%

```bash
# See which lines aren't covered
pytest --cov=src --cov-report=term-missing

# Write tests for uncovered lines
# Never lower the threshold!
```

---

## Release Process

### Semantic Versioning

- **MAJOR** (v3.0.0): Breaking changes
- **MINOR** (v2.1.0): New features, backward compatible
- **PATCH** (v2.0.1): Bug fixes only

### Creating a Release

Releases are tags on `main`; there's no separate release branch.

```bash
# 1. Update CHANGELOG.md on a branch, and merge it through a PR
git checkout main && git pull
git checkout -b docs/changelog-vX.Y.Z
# ... add the new version section at the top of CHANGELOG.md ...
git commit -am "docs: update CHANGELOG for vX.Y.Z"
git push -u origin docs/changelog-vX.Y.Z
# Open a PR into main and merge it once CI passes

# 2. Tag the release on main
git checkout main && git pull
git tag -a vX.Y.Z -m "Release vX.Y.Z - Summary"
git push origin vX.Y.Z

# 3. Create a GitHub Release from the tag
# Go to: https://github.com/robpurdie/ai-native-team-scanner/releases/new?tag=vX.Y.Z
# Add release notes from CHANGELOG
```

---

## Tips & Best Practices

### 1. Let Pre-commit Fix Things
Don't manually run black/isort before committing - let pre-commit do it automatically.

### 2. Commit Often
Small, focused commits are easier to review and debug.

### 3. Write Tests First
TDD helps catch issues early and documents expected behavior.

### 4. Use Type Hints
They catch bugs before runtime and improve IDE support.

### 5. Keep Coverage High
If coverage drops, write more tests - don't lower the threshold.

### 6. Read CI Logs
When CI fails, read the error messages carefully - they tell you exactly what to fix.

---

## Getting Help

- **CI failures:** Check `.github/workflows/ci.yml` to see what's running
- **Pre-commit issues:** Check `.pre-commit-config.yaml` for hook config
- **Test failures:** Run `pytest -v` for detailed output
- **Coverage issues:** Run `pytest --cov=src --cov-report=term-missing`

---

## Next Steps for New Contributors

1. Fork the repository
2. Clone your fork
3. Run through setup steps above
4. Make a small change
5. Let pre-commit catch any issues
6. Submit a pull request

Pre-commit hooks ensure code quality automatically - you don't need to memorize all the rules!
