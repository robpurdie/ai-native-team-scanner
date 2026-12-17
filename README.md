# Aints: an AI-Native Team Scanner

**Aints is a coaching tool that scans GitHub repos for signals of AI-native team behavior by assessing team-level delegation patterns, engineering discipline and comprehension.**

Aints helps a coach in a large organization read the system through the work of its teams, and decide where to focus their coaching. In our experience, people commit to greatness once they've seen it. Aints is designed to shine a spotlight on the teams that are already showing what good looks like with AI: delegating work to agents, building their engineering discipline into their tooling, and still understanding and owning what they ship. Those teams can be helped to become great, and then help others do the same.

> **Status:** v4 is in progress. The thinking in these docs has been revised for how teams work with AI agents in late 2026. The main scanner still implements the v3 signals. A v4 preview runs alongside it: it groups work by team, separates people from bots, checks there's enough data, counts declared AI involvement, and reports a provisional level on each of AI Delegation & Governance and Engineering Practices, with no overall level, from the counting signals built so far (signal 2, verification of agent work; signal 4, agent configuration maintained; signal 5a, CI ran on merged PRs; signal 6, changes arrive with tests). It shows Comprehension beside the other two dimensions, always as to be confirmed in conversation, with one Comprehension finding per team; signal 8, ownership spread, and signal 10, review depth relative to size, raise Comprehension questions and count toward no level. See [What's changing in v4](#whats-changing-in-v4).

## What we mean by AI-native

**AI-native means speed with control and comprehension.** Speed comes from delegating work to agents; control from engineering discipline built into the tooling; comprehension from a team that still understands and owns what it ships, with its intent written down where people and agents can read it. AI-native is a direction, not a status. See [VISION.md](VISION.md#what-we-mean-by-ai-native) for more.

## Why this exists

Nearly every software team now uses AI ([DORA 2025](https://services.google.com/fh/files/misc/2025_state_of_ai_assisted_software_development.pdf); [DX](https://www.atlassian.com/blog/ai-at-work/measuring-and-orchestrating-ai-across-the-full-engineering-lifecycle), a vendor of developer-productivity measurement, reported on Atlassian's blog). Using it no longer tells teams apart. We believe *how* they use it does: how work is delegated to agents, whether discipline is enforced by tooling or left to good intentions, and whether the team still understands the system it is shipping.

We believe engineers have a responsibility to share better ways of working with each other. But one coach can't work with hundreds of teams at once, and can't observe them all to decide where to start. Aints reads the evidence teams leave in their GitHub repositories and suggests where a coach's time will do the most good for the whole organization: sometimes with a team whose practices, once strengthened, can spread to others; often, we assume, with something in the system that holds every team back.

The conversation is the point. **Aints informs the coach's decision; it doesn't make it. It suggests where to look, and talking with the teams settles where to start.**

## What it looks at

Aints assesses each team on three dimensions:

1. **AI Delegation & Governance:** how a team governs the work it delegates to agents. Is agent output reviewed, and by whom? Is it verified? Is agent configuration maintained? These look the same however a team works with agents, in an editor or on their own.
2. **Engineering Practices:** the discipline that makes delegation safe. Is it built into the tooling (hooks, required checks, CI on every agent PR)? Do changes arrive with tests? Does the team maintain the context agents work from?
3. **Comprehension:** does the team still understand and own what it ships? Aints looks at three layers: **intent** (why the change was made), **behavior** (what it does, when it fails, and what its tests prove) and **implementation** (how the code does it). For each, does whoever directed or approved the change understand it, and how many people on the team do? Only people's understanding counts ([decision 34](DECISIONS.md)).

There is **no overall level**. Each team is reported as a profile: a level on each of the three dimensions, with observations, hypotheses and questions ([decision 36](DECISIONS.md)). AI amplifies whatever it lands on: strong delegation on weak engineering, or on changes nobody understands, is a red flag, not a strength. Strong engineering can't make up for weak comprehension, so weak Comprehension is the report's most prominent risk flag (for example, strong delegation with weak comprehension), and Comprehension is never presented as a footnote to the other two dimensions.

Where Aints sees no declared AI involvement, it reports delegation as **unknown**, not low. A team working with agents in their editors may leave few traces, and which agents a team can use can be decided for it. Delegation then shows as unknown in the team's profile, and the gap is raised in the conversation.

Comprehension is **set only in conversation**. Green tests and CI can't make up for a team that no longer understands its own code. A repository can't show understanding, only the conditions for it and the warning signs that it's missing, so the scanner never sets a Comprehension level: its signals raise questions, and Comprehension stays unknown until the team answers them.

## Two kinds of findings

Whatever Aints finds is shaped by the system people work in: tools, admin settings, policies, how work is organized. So it reports two kinds of findings:

- **System findings:** patterns common across teams. If no team can use an agent capability because an admin setting is off, every merge needs a central group's approval, repositories are private by default whether they need to be or not, or teams with no dependencies follow another team's monthly release window, that's the system, not the teams. Where decisions sit is one of the most important things Aints can show. These go to whoever can change the system.
- **Team findings:** differences between teams working under the same constraints. Those differences are practice that can be learned and shared. These go to the coach.

Aints groups work by owning team, using declared ownership (CODEOWNERS files and GitHub team membership), not by repository. In large organizations one repo rarely equals one team.

## Three levels, named for what teams are doing

Each team gets a level on each of the three dimensions, not one overall level. A team can be Sharing on one dimension and Exploring on another.

| Level | What it means on a dimension |
|-------|---------------|
| **Exploring** | The team is laying its foundations on this dimension. Coaching here is about support. |
| **Practicing** | The team has this dimension's practices in place, but they're not yet consistent, or they rest on one person. |
| **Sharing** | The team's practices on this dimension are consistent and don't rest on one person. A candidate to share them with others, if the team wants to, once its Comprehension has been set in conversation and isn't Exploring ([decision 37](DECISIONS.md)). |

Every team is learning; the levels describe where a coach's help fits, not a team's worth. Aints doesn't rank teams against each other. Its reports suggest where to start and which teams could share practices with which, with the evidence for each.

## Principles

- **Teams, not individuals.** No per-developer tracking, no telemetry on laptops. Aints reads repositories only.
- **Observe, interpret, discuss.** Observe only what teams and their tools declare; Aints never guesses at AI use from writing style. Label every interpretation as a hypothesis. Test hypotheses with the people involved, and change the model when they're wrong. ([More](VISION.md#observe-interpret-discuss))
- **One builder is fine; one owner isn't.** However many agents a team runs, every part of the system needs more than one human who understands it.
- **Transparent both ways.** Every team is assessed, and the method is open. Each team sees its own results first and can challenge them. No team is showcased to others without its agreement.
- **Leaders see what they can act on.** System findings and aggregates. A pattern is reported to leaders only when enough teams show it that no single team can be identified. Each team decides what of its own results leaders see: the coach brings a named result to leaders only with the team's agreement, and teams that are struggling are never named. Leaders see how many teams chose to share, never which. One exception is stated before the engagement starts: where a team's results show a serious risk to customers or safety, the coach raises that risk with leaders, naming the team. The coach goes to the team first and tells them what will be raised and why, and raises the risk, not the team's whole results.
- **Access comes with the engagement.** The sponsor grants read access to every repository in scope before assessment begins.
- **Levels start conversations.** They are never used for performance reviews, budgets or headcount, and that is agreed with leaders before any assessment begins.
- **Nail it before you scale it.** Validate against a handful of teams you can talk to before running it across an organization.

## What Aints is not

- Not surveillance or performance management
- Not a dashboard for stack-ranking teams
- Not a complete picture: much agentic work happens outside the repo
- Not a substitute for outcome measures such as delivery performance, quality and satisfaction

## How this repo measures up

Aints should practice what it assesses ([DECISIONS.md](DECISIONS.md), "Practice what Aints assesses"). So here is this repository, assessed honestly against its own [Maturity Model](MATURITY_MODEL.md). This is a self-assessment as of December 2026, not scanner output: the scanner still implements v3.

| Practice | Status | Notes |
|----------|--------|-------|
| Discipline built into tooling | Met | `main` is protected: changes need a PR, passing CI and an approval from someone other than whoever pushed last. Pre-commit and pre-push hooks run the same checks as CI (`scripts/check.sh`). On weakened tests the pre-push hook only warns, and CI blocks until a human approves. |
| Agents can't silently weaken tests | Met, with known gaps | CI blocks deleted or skipped tests, removed assertions, lowered thresholds and coverage drops. A human must approve exceptions with a PR label, and CI fails unless a human, not the agent account or a bot, applied it most recently. Gaps: the owner can bypass the rules, agent work started outside `scripts/agent.sh` goes up as the owner, and the check counts assertions without reading them, so a loosened assertion or one that can't fail passes unflagged. It's caught only if the PR says so or a reviewer reads the test diff, and the owner reviews behavior, not code (#56). See [DEVELOPMENT.md](DEVELOPMENT.md#protecting-tests). |
| Agent output reviewed | Met from #24 on | From PR #24 on, agent PRs are authored by the agent's own account (`agent-robpurdie`) and approved by the owner before merging, and the "Protect main" ruleset requires that approval. Earlier agent work went up under the owner's identity, so by its own [signals](SIGNALS.md#1-human-review-of-agent-work) Aints can't tell it from human work: unknown. Gaps: the owner can bypass the ruleset, and agent work started outside `scripts/agent.sh` still goes up as the owner. The owner's approval reviews what a change does, not its code: see the next row. |
| Comprehension | Practicing by its own model, not confirmed | By layer: **intent** is written down ([DECISIONS.md](DECISIONS.md), [AGENTS.md](AGENTS.md)) and understood by the owner, who directs and approves every change. **Behavior** is understood by the owner, who reviews what each change does, when it fails and what the tests prove. **Implementation** isn't understood by any person: the agent writes the code, and no human reads it. No second person understands any layer. By [decision 34](DECISIONS.md), that's Practicing: whoever directed and approved each change understands its intent and behavior. It's still not confirmed, because Comprehension is set only in conversation and this repo can't hold one with itself ([decision 33](DECISIONS.md)), and the scan still shows Comprehension as unknown. The remedy is a second human who reads code. |
| Small, reviewable changes | Met | Trunk-based development with short-lived branches. |
| Context kept current | Met | [AGENTS.md](AGENTS.md) is the working agreement for every agent; [DECISIONS.md](DECISIONS.md) records what was decided and why. |
| Declared AI involvement | Met | Commits carry co-author trailers naming the agent. From #24 on, agent PRs are also authored by the agent's own account. |
| Agent configuration enforced, not just written | Partly met | For Claude Code only: [`.claude/settings.json`](.claude/settings.json) makes it ask before editing tests, CI, scripts, `pyproject.toml` or the pre-commit hooks, keeps it from reading `.env`, and keeps links to AI tools out of its commits and PRs. The ask rule is tested and holds in default and Auto modes. A test fails CI if the rules are removed. Other agents still follow AGENTS.md as written rules only. The rules cover Claude Code's file tools, not shell commands it runs: Auto mode's own classifier has caught two shell writes to test files, but it isn't on in every session, so CI and the human-applied label remain the gate. We didn't add a hook to inspect shell commands, because a heuristic would prompt on every `pytest tests/` and give false comfort. |
| Every interpretation labeled as a hypothesis | Met | Every signal in [SIGNALS.md](SIGNALS.md) is labeled as a hypothesis, with what would prove it wrong, and [METHODOLOGY.md](METHODOLOGY.md) treats every level as provisional until the conversation. |
| More than one human owns each area | Not met | Now a Comprehension question (signal 8), not a condition. This is a solo project, so the bus factor is one. That can't be fixed alone, and it's the clearest example of "one builder is fine; one owner isn't." For the same reason there's no CODEOWNERS file: naming one owner for tests and CI adds no second approval. |
| Intent written down | Partly met | [DECISIONS.md](DECISIONS.md) records the reasoning behind v4, but most PRs so far haven't been linked to an issue. |
| Adapting as tools change | Partly met | A monthly review of these docs against new developments is scheduled from January 2027, but it hasn't run yet. It runs from the owner's account, so the bus-factor note below applies. See [DEVELOPMENT.md](DEVELOPMENT.md#keeping-aints-thinking-current). |

**By its own model, this repo is Practicing on all three dimensions, and its Comprehension is not confirmed.** Its discipline is largely built into tooling, and agent configuration is enforced only for Claude Code. By layer: the owner directs and approves every change and understands its intent and behavior, and from #24 on, every agent PR carries the owner's recorded approval. No second person understands any layer, and no person understands the implementation. By [decision 34](DECISIONS.md), that's Practicing on Comprehension. It's still not confirmed: Comprehension is set only in conversation, which this repo can't hold with itself ([decision 33](DECISIONS.md)), so the scan still shows it as unknown. Changing that takes a second human, one who reads code.

## What's changing in v4

| From (v3) | To (v4) | Status |
|-----------|---------|--------|
| "AI Adoption": how much a team uses AI | "AI Delegation & Governance": how a team delegates to agents and governs their output | Designed |
| AI commit rate as the main AI signal | Governance of agent work (review, verification, maintained configuration) as the main signal; declared AI involvement (agent-authored PRs, issues assigned to agents, co-author trailers) shows where to look | Designed |
| *(new)* | Missing AI signals reported as unknown, not low | Built |
| Conventional commits as evidence of human review | Dropped as evidence of review; replaced by review depth relative to PR size (signal 10, a Comprehension question) | Built |
| Test file ratio | New or changed behavior arrives with tests that cover it, and CI test gates; weakened tests are warning signs | Designed |
| Config file presence | Whether agent configuration is maintained, and whether discipline is enforced by tooling | Designed |
| Documentation presence | Context engineering: whether the context agents work from is kept current by the team | Designed |
| *(new)* | Controls that stop agents weakening tests or checks without human approval, looked for as part of governance | Designed |
| Commits as the unit of analysis | Pull requests as the unit of analysis | Built |
| A minimum number of commits per repository | A minimum number of PRs per team; contributor count still isn't used | Built |
| Weighted composite scores | A level is a set of conditions a team meets, with no score | Designed |
| Fixed thresholds | Thresholds start as labeled hypotheses, calibrated for each organization | Designed |
| *(new)* | Signals that read access can't see reported as unknown, not absent | Designed |
| Two consecutive 90-day windows to reach the highest level | A 90-day window recomputed monthly, showing the trend | Designed |
| Not Yet / Integrating / AI-Native | Exploring / Practicing / Sharing | Built |
| Two dimensions; the lower one sets the level | Three dimensions: AI Delegation & Governance, Engineering Practices and Comprehension; each team reported as a profile, a level on each dimension, with no overall level ([decision 36](DECISIONS.md)) | Designed (the preview's report shows a profile, a level on each dimension, with no overall level; the conversation record still holds one ([#74](https://github.com/robpurdie/ai-native-team-scanner/issues/74)), and the Comprehension risk flag isn't built yet) |
| *(new)* | Comprehension as a dimension, in three layers (intent, behavior, implementation), set only in conversation. Repo signals (ownership spread, changes small enough to understand, review depth relative to size, rework of agent changes, intent written down) raise questions; they never set its level | Designed (the preview shows Comprehension as to be confirmed in conversation, with signals 8 and 10 as questions; signals 9, 12 and 13 aren't built yet) |
| *(new)* | Bot accounts separated from human contributors | Built |
| One repository = one team | Work grouped by owning team, from CODEOWNERS | Built |
| *(new)* | Work grouped by GitHub team membership | Designed |
| *(new)* | System findings reported separately from team findings | Designed |
| *(new)* | Findings reported as labeled hypotheses; levels provisional until the conversation, recorded as confirmed, revised or disproved | Designed (the preview writes a pre-filled conversation record for each team, and with `--record` shows each recorded outcome beside its finding; records don't change levels yet) |
| *(new)* | A report that opens with each team's level and where to start the conversation, chosen by a fixed rule: Comprehension first, then one thing to explore, then one practice that's working, asked about with a spotlight question ([METHODOLOGY.md](METHODOLOGY.md#where-to-start-the-conversation)) | Built |

*Designed* means decided and documented, not yet in the scanner. *Built* means implemented and tested in the v4 preview (`python -m scanner.v4`); the main scanner still runs the v3 signals. Items move to *Built* only when they're fully implemented and tested.

The full reasoning is in [VISION.md](VISION.md).

## Documentation

- **[Vision](VISION.md):** why this matters and what Aints believes
- **[Decisions](DECISIONS.md):** what was decided for v4, why, and what was rejected
- **[Maturity Model](MATURITY_MODEL.md):** the dimensions, levels and how a level is determined
- **[Signals](SIGNALS.md):** what Aints looks for, what it might mean, and what would prove it wrong
- **[Methodology](METHODOLOGY.md):** how signals become a level, what happens when Aints can't see something, and where conversation records live
- **[Report Design](REPORT_DESIGN.md):** the report's specification, with a sample
- **[Development](DEVELOPMENT.md):** how to work on the code: setup, workflow, testing, CI and protecting tests
- **[Agents](AGENTS.md):** the working agreement for AI agents on this repo
- **[Changelog](CHANGELOG.md):** what changed in each release

## Running the scanner (v3)

```bash
git clone https://github.com/robpurdie/ai-native-team-scanner.git
cd ai-native-team-scanner
python3 -m venv venv && source venv/bin/activate
pip install -e .
echo "GITHUB_TOKEN=your_token_here" > .env

# Scan one repository, with a markdown report
python3 -m scanner.cli owner/repo --output results/scan.json --report results/report.md

# Scan a list of repositories
python3 -m scanner.cli --batch repos.txt --output results/batch.json --report results/batch_report.md
```

See [QUICKSTART.md](QUICKSTART.md) for details.

## Running the v4 preview

The v4 preview runs alongside v3. Its report, laid out in [REPORT_DESIGN.md](REPORT_DESIGN.md), opens with each team's profile at a glance, a provisional level on each dimension with no overall level, and where to start the conversation: Comprehension first, then one thing to explore, then one practice that's working. Each finding follows, under "Questions to explore" or "What's working", and how the scan counted, grouped and matched files comes last, folded away. The levels rest on the counting signals built so far, and the report says how many: "This version checks N of the 9 signals that count toward a level". Comprehension appears beside the other two dimensions, always as to be confirmed in conversation, never as a level. While any counting signal isn't built, the highest level shown is Practicing, so no level can be Sharing yet. As more are built, a level may go down, or rise from Practicing to Sharing. A dimension held at Practicing only because some of its signals aren't checked yet is marked 🚧.

```bash
export GITHUB_TOKEN=your_token_here   # or GH_TOKEN; v4 never reads .env
python3 -m scanner.v4 owner/repo --config aints.toml --report results/v4.md

# The next scan, reading the records filled in after the conversation
python3 -m scanner.v4 owner/repo --config aints.toml --report results/v4-next.md \
  --record path/to/your-private-records/
```

With `--report`, the scan also writes a pre-filled conversation record for each team, one TOML file per team in a folder named after the report (`results/v4-records/` for `results/v4.md`). After the conversation, the coach fills in each finding's outcome, the Comprehension questions and whether the level is confirmed or changed ([METHODOLOGY.md](METHODOLOGY.md#closing-the-loop-the-conversation-record)). Records are about real teams, so keep them in your organization's private repository, never in this one. The scan won't overwrite a record that's been filled in, or that holds anything it didn't write, such as a coach's own comments or notes. Give the next scan `--record <folder>` to show what each conversation recorded beside its finding; records don't change levels or set Comprehension yet. Give it your copy from the private repository, not the folder the new report's records go to: the scan stops if the two are the same, and it stops on any record it can't use, naming the file and the problem.

`aints.toml` lists the accounts that aren't people: `agent_accounts` (agents work under them, so their PRs count as agent-involved) and `machine_accounts` (other automation). It can also add `test_patterns`: gitignore-style patterns for test files the built-in ones miss, which signal 6 uses; and `agent_config_patterns`: paths of agent instructions and settings the built-in ones miss, which signal 4 uses. The report lists every pattern it looked for. This repository's own [aints.toml](aints.toml) lists its agent account.

## Contributing

Calibrations, counter-examples and teams that prove the model wrong are all welcome.

## License

MIT

## Author

Rob Purdie
