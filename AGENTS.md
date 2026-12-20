# AGENTS.md — Working Agreement for AI Agents

This file defines how AI agents collaborate on this project, whatever tool they run in.
It's the team's shared agent configuration, committed so that every contributor, human or
agent, works from the same agreement.
Read DECISIONS.md for what was decided for v4 and why, and DEVELOPMENT.md for workflow details.

## What We're Building

Aints is a coaching tool that scans GitHub repositories for signals of AI-native team
behavior. It helps a coach in a large organization read the system through the work of its
teams, and decide where to focus their coaching. See README.md and VISION.md.

## Where Things Stand

- **The GitHub repository is `robpurdie/ai-native-team-scanner`.** The local folder is named
  `Aints`; use the repository name for `gh` commands and scans.
- **The docs describe v4; the v4 preview builds part of it.** README.md, VISION.md,
  DECISIONS.md, MATURITY_MODEL.md, SIGNALS.md, METHODOLOGY.md and REPORT_DESIGN.md are v4.
  The v4 preview (`python -m scanner.v4`) is built and tested, and the README's "What's
  changing in v4" table says which parts. The main scanner, docs/v3/QUICKSTART.md and
  docs/v3/ARCHITECTURE.md still reflect v3.
- **v4 is being built alongside v3** in `src/scanner/v4/` (`python -m scanner.v4`), one small
  issue at a time under #14. Don't change or delete v3 code or tests while doing it. v4
  thresholds live only in `src/scanner/v4/thresholds.py`.
- When changing code, implement the **v4 design in DECISIONS.md**, not the v3 behavior
  you find in the code or the older docs. If the two conflict, DECISIONS.md wins.
- Mark v4 items as *Built* in the README's "What's changing in v4" table only once they
  are implemented and tested.

## Decisions to Preserve

DECISIONS.md is the source of truth. The ones most often relevant when writing code:

- **A profile, not an overall level:** each team gets a level on each of the three dimensions,
  with no overall level (decision 36). Comprehension is the report's most prominent risk flag,
  never a footnote to the other two, but it can't lower them.
- **Declared signals only:** never infer AI use from writing style.
- **Missing AI signals mean unknown, not low.** Don't penalize a team for which tool it uses.
- **Comprehension is a third dimension, set only in conversation:** the scan never sets a
  Comprehension level. Its signals raise questions about who understands each layer (intent,
  behavior, implementation); they don't answer them. Only people's understanding counts, and
  the layers set the level as decision 34 describes.
- **Teams are groups of people** (decision 38): from a roster, then GitHub team membership, else
  the whole repository. CODEOWNERS shows who looks after code, not who is on a team.
- **Bot accounts are not human contributors.**
- **A minimum number of PRs per team, not contributors:** a human working with agents is a
  legitimate team; PR volume signals enough data to assess, contributor count does not. (The
  v3 code still uses `min_commits`.)
- **Levels are Exploring, Practicing, Sharing**, with no numbers. Never output percentile
  rankings or league tables.
- **Every interpretation is a labeled hypothesis**, with evidence and what would prove it wrong.

A proposal that reopens a rejected option in DECISIONS.md must bring new evidence.

## Working Style

- **Practice what Aints assesses.** This repo should meet the standard its own docs describe
  for Sharing. When a change to the docs names a good practice, either the repo adopts it in
  the same piece of work, or the gap is recorded openly. No "do as I say, not as I do."
- **No claim without support (decision 29).** Every statement about the world, such as about
  teams, AI, tools, organizations or research, either cites a source, with vendor and sponsored
  sources labeled, or is marked as belief, assumption or the owner's experience ("we believe",
  "we assume", "in our experience"). A decision in DECISIONS.md records a choice, not evidence:
  don't cite one as proof that something is true. Quote figures from the primary source, not
  from a summary of it. If a claim can't be supported, mark it or cut it; never invent or guess a
  source. This applies to the report text the scanner generates, too.
- When the docs don't settle a choice that changes what users see or how Aints judges a team,
  ask the owner rather than deciding. Lay out the options and their tradeoffs, with a
  recommendation.
- TDD always: write tests before implementation, no exceptions
- Done means working software, not design artifacts or documentation
- Never lower coverage thresholds to make tests pass; write proper tests
- **Never weaken tests, and never apply the `approved: test changes` label.** CI blocks PRs
  that delete or skip tests, remove assertions, lower coverage thresholds or reduce coverage.
  If a test genuinely needs to change, say so in the PR and let a human decide. Agents work
  under their own GitHub account through `scripts/agent.sh`. `main` needs an approval of the
  latest push from someone other than its author. CI fails if the label was last applied by
  the agent account or a bot. Gaps remain: the owner can bypass, and agent work started
  outside `scripts/agent.sh` goes up as the owner. See DEVELOPMENT.md, "Protecting Tests"
- **Never approve a PR.** Approving is a human's job, even when the agent account is
  technically able to
- Before saying who authored a PR or pushed a commit, check with
  `gh pr view N --json author,commits`; don't infer it from local settings.
- Start agent sessions with `scripts/agent.sh`, so the work goes up under the agent's account
- For Claude Code, `.claude/settings.json` enforces some of these rules: it must ask before
  editing tests, CI, scripts, `pyproject.toml`, `.env.agent`, `.claude/`,
  `.pre-commit-config.yaml`, or its own instructions (`AGENTS.md`, `CLAUDE.md`), it can't
  read `.env`, and it can't run the 1Password CLI. It covers file tools, not shell commands,
  so never write those paths from the shell. Other agents follow them as written
- Before an edit that triggers an approval prompt, say in plain language what the change does,
  why, and which part of the approved plan it carries out. If it changes or removes an existing
  test, say what that test protected and what protects it now. The owner approves against the
  plan and the explanation, not by reading the code
- Never commit without local pre-commit checks passing first; if you can't run them,
  say so in the PR
- Trunk-based: work on a short-lived branch off `main` and open a PR into `main`. Keep
  each PR small, and aim to merge within a day or two. `main` is protected: it requires a
  PR and passing CI, and it must always be releasable

## Documentation: one job per document, one home per idea

Each document has one job (agreed in #76):

| Document | Its one job | Reader |
|---|---|---|
| README | The front door: what Aints is, who it's for, the status, how to run it, and where to read next. States ideas in a sentence and links to their homes. | A visitor, such as an interviewer or a coach deciding whether to look further |
| VISION | The argument: what we believe about doing the work right with AI, and why | Anyone who wants the thinking |
| MATURITY_MODEL | The model: the three dimensions, the comprehension layers, the levels, and how a level is set | A coach, or anyone checking the model |
| METHODOLOGY | The practice: how a coach runs an engagement with Aints, from agreeing terms to recording the conversation | A coach |
| SIGNALS | The reference: each signal, its hypothesis, threshold and what would prove it wrong | A coach, or anyone checking a signal |
| REPORT_DESIGN | The report's specification, with a sample | Whoever builds or reads the report |
| DECISIONS | The record of reasoning: what was decided, why, and what was rejected | Anyone asking "why is it like this?" |
| AGENTS | The working agreement for agents on this repo | Agents |
| DEVELOPMENT | How to work on the code: setup, workflow, testing, CI, protecting tests | A contributor |
| SELF_ASSESSMENT | How this repo measures up against its own model | Anyone checking whether Aints practices what it assesses |
| CHANGELOG | The release history: what changed in each version | Anyone tracking what changed |
| docs/v3/ARCHITECTURE, docs/v3/QUICKSTART | v3 only | Kept as history |

**The rule:** each idea is stated in full in one place, its home. Elsewhere it gets a sentence
at most, with a link to the home. When a change touches an idea, change it at its home, and
change the short mentions elsewhere only if they no longer hold.

Two exceptions:
- **DECISIONS.md** records the reasoning as it was at the time, so it restates ideas and
  isn't deduplicated.
- **AGENTS.md** may repeat a rule in one line where an agent needs it at hand, but points to
  the home instead of explaining it.

## GitHub Hygiene

- **Never put agent session links, or similar links to AI tools, anywhere in GitHub:**
  commits, PR descriptions, comments or docs. A `Co-Authored-By` trailer naming the agent
  is fine.
- Never name a specific employer or client in the repo.
- Use US spelling.

## Python Conventions

- Python 3.11+ (`requires-python = ">=3.11"`), the version CI and local development use.
  Modern syntax such as `X | None` is fine in new code; don't rewrite existing code just
  to change it.
- Line length 100 (not 88), configured in `.flake8`

## Architecture (keep these single-responsibility)

v4 (`src/scanner/v4/`), where new work goes:

- `models.py`: data models only, no logic
- `github_source.py`: the only module that talks to GitHub
- `codeowners.py`, `paths.py`, `areas.py`: reading CODEOWNERS and matching paths; no grouping
  or reporting
- `config.py`: reading the configuration
- `attribution.py`: which team each PR counts toward, through one person; nothing counted per
  person
- `detectors.py`: signal detection only, no scoring
- `thresholds.py`: every threshold and its hypothesis text, and nowhere else
- `levels.py`: level rules only; no detection or reporting
- `assessment.py`: builds the assessment from the above
- `conversation.py`: which findings go where, and where to start the conversation; no wording
- `reporter.py`: markdown only, no scoring logic
- `record.py`, `record_read.py`: writing and reading conversation records
- `numbers.py`, `version.py`: small helpers for count formatting and the running commit
- `cli.py`: thin orchestration, no business logic

v3 (`src/scanner/`, kept unchanged): `models.py`, `detectors.py`, `scoring.py`,
`gap_analysis.py`, `reporter.py`, `cli.py`, with the same rules.

## Report Quality Standards

- Language must be meaningful to non-technical readers
- Reports separate system findings from team findings (in v4, the system signals aren't built
  yet: #47)
- Findings give concrete counts, not just percentages (v3: gap analysis; v4: each finding's
  counts and the pull requests behind them)
- Reports describe where a coach's help fits, never a team's worth
