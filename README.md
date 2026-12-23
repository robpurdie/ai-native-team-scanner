# Aints: an AI-Native Team Scanner

**Aints is a coaching tool that scans GitHub repos for signals of AI-native team behavior by assessing team-level delegation patterns, engineering discipline and comprehension.**

Aints is about Doing the Work Right: delivering quickly and with control, and continuing to understand and own what is delivered. It leads with comprehension, assessing a team's understanding of what it ships in its own right rather than inferring it from speed and stability ([what an engagement is for](VISION.md#what-an-engagement-is-for-doing-the-work-right)).

Aints helps a coach in a large organization read the system through the work of its teams, and decide where to focus their coaching. In our experience, people commit to greatness once they've seen it. Aints is designed to shine a spotlight on the teams that are already showing what good looks like with AI: delegating work to agents, building their engineering discipline into their tooling, and still understanding and owning what they ship. Those teams can be helped to become great, and then help others do the same.

> **Status:** v4 is in progress. The main scanner still runs v3; a v4 preview runs alongside it and reports each team as a profile, with no overall level. [What's changing in v4](#whats-changing-in-v4) says what's built.

## What we mean by AI-native

**AI-native means speed with control and comprehension.** Speed comes from delegating work to agents; control from engineering discipline built into the tooling; comprehension from a team that still understands and owns what it ships, with its intent written down where people and agents can read it. AI-native is a direction, not a status. See [VISION.md](VISION.md#what-we-mean-by-ai-native) for more.

## Why this exists

Nearly every software team now uses AI ([DORA 2025](https://services.google.com/fh/files/misc/2025_state_of_ai_assisted_software_development.pdf)), so using it no longer tells teams apart; we believe *how* they use it does. And one coach can't observe hundreds of teams to see where to start. [VISION.md](VISION.md#the-problem) makes the case, with the figures.

## What it looks at

Aints assesses each team on three dimensions: **AI Delegation & Governance** (how a team governs the work it delegates to agents), **Engineering Practices** (the discipline that makes delegation safe) and **Comprehension** (whether the team still understands and owns what it ships). The [Maturity Model](MATURITY_MODEL.md#the-three-dimensions) defines each.

There is **no overall level**: each team is reported as a profile, a level on each dimension, and weak Comprehension is the report's most prominent risk flag ([how a level is set](MATURITY_MODEL.md#how-a-level-is-determined)).

Where Aints sees no declared AI involvement, it reports delegation as **unknown**, not low ([when Aints can't see something](METHODOLOGY.md#when-aints-cant-see-something)).

Comprehension is **set only in conversation**. It looks at three layers, intent, behavior and implementation, and only people's understanding counts. A repository can't show understanding, only the conditions for it and the warning signs that it's missing, so the scanner's signals raise questions and never set a Comprehension level ([more](MATURITY_MODEL.md#comprehension)).

## Two kinds of findings

Aints reports **system findings**, patterns common across teams, to whoever can change the system, and **team findings**, differences between teams under the same constraints, to the coach ([why](VISION.md#reading-the-system-through-the-work-of-its-teams); [how they're reported](METHODOLOGY.md#system-findings-and-team-findings)).

A team is a group of people, not a repository or a code area. Aints takes teams from a roster the organization provides, then from GitHub team membership, and otherwise reports on the repository as a whole, saying which it used ([decision 38](DECISIONS.md)). CODEOWNERS files show who looks after which code.

## Three levels, named for what teams are doing

Each team gets a level on each dimension, **Exploring**, **Practicing** or **Sharing**, not one overall level, so a team can be Sharing on one dimension and Exploring on another. The [Maturity Model](MATURITY_MODEL.md#the-three-levels) says what each level means. Every team is learning; the levels describe where a coach's help fits, not a team's worth. Aints doesn't rank teams against each other. Its reports suggest where to start and which teams could share practices with which, with the evidence for each.

## Principles

- **Teams, not individuals.** No per-developer tracking, no telemetry on laptops. Aints reads repositories only.
- **Observe, interpret, discuss.** Observe only what teams and their tools declare; Aints never guesses at AI use from writing style. Label every interpretation as a hypothesis. Test hypotheses with the people involved, and change the model when they're wrong. ([More](VISION.md#observe-interpret-discuss))
- **One builder is fine; one owner isn't.** However many agents a team runs, every part of the system needs more than one human who understands it.
- **Transparent both ways.** Every team is assessed, the method is open, and each team sees its own results first ([the terms](METHODOLOGY.md#before-an-engagement-starts)).
- **Leaders see what they can act on:** system findings and aggregates, and a team's own results only with its agreement, with one stated exception for a serious risk to customers or safety ([what leaders see](METHODOLOGY.md#what-leaders-see)).
- **Access comes with the engagement.** The sponsor grants read access to every repository in scope before assessment begins ([the terms](METHODOLOGY.md#before-an-engagement-starts)).
- **Levels start conversations.** They are never used for performance reviews, budgets or headcount ([the terms](METHODOLOGY.md#before-an-engagement-starts)).
- **Nail it before you scale it.** Validate against a handful of teams you can talk to before running it across an organization. ([More](VISION.md#purpose))

## What Aints is not

- Not surveillance or performance management ([the terms](METHODOLOGY.md#before-an-engagement-starts))
- Not a dashboard for stack-ranking teams ([the terms](METHODOLOGY.md#before-an-engagement-starts))
- Not a complete picture: much agentic work happens outside the repo
- Not a substitute for outcome measures such as delivery performance, quality and satisfaction

## How this repo measures up

**By its own model, this repo is Practicing on all three dimensions, and its Comprehension is not confirmed.** Its discipline is largely built into tooling, and agent configuration is enforced only for Claude Code. By layer: the owner directs and approves every change and understands its intent and behavior, and from #24 on, every agent PR carries the owner's recorded approval. No second person understands any layer, and no person understands the implementation. By [decision 34](DECISIONS.md), that's Practicing on Comprehension. It's still not confirmed: Comprehension is set only in conversation, which this repo can't hold with itself ([decision 33](DECISIONS.md)), so the scan still shows it as unknown. Changing that takes a second human, one who reads code.

The full assessment, practice by practice, is in [SELF_ASSESSMENT.md](SELF_ASSESSMENT.md).

## What's changing in v4

| From (v3) | To (v4) | Status |
|-----------|---------|--------|
| "AI Adoption": how much a team uses AI | "AI Delegation & Governance": how a team delegates to agents and governs their output | Designed |
| AI commit rate as the main AI signal | Governance of agent work (review, verification, maintained configuration) as the main signal; declared AI involvement (agent-authored PRs, PRs an agent app opened for a person, issues assigned to agents, co-author trailers) shows where to look | Designed |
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
| Two dimensions; the lower one sets the level | Three dimensions: AI Delegation & Governance, Engineering Practices and Comprehension; each team reported as a profile, a level on each dimension, with no overall level ([decision 36](DECISIONS.md)) | Designed (the preview's report shows a profile, a level on each dimension, with no overall level, and the conversation record holds an outcome for each; the Comprehension risk flag isn't built yet) |
| *(new)* | Comprehension as a dimension, in three layers (intent, behavior, implementation), set only in conversation. Repo signals (ownership spread, changes small enough to understand, review depth relative to size, rework of agent changes, intent written down) raise questions; they never set its level | Designed (the preview shows Comprehension as to be confirmed in conversation, with signals 8 and 10 as questions; signals 9, 12 and 13 aren't built yet) |
| *(new)* | Bot accounts separated from human contributors | Built |
| One repository = one team | A team is a group of people: from a roster the organization provides, then GitHub team membership, otherwise the whole repository; each PR attributed to a team through its author or, for agent work, the person who directed or approved it ([decision 38](DECISIONS.md)) | Designed (the preview attributes PRs to a roster's teams, and without a roster reports the whole repository as one team; GitHub team membership ([#89](https://github.com/robpurdie/ai-native-team-scanner/issues/89)) isn't built yet) |
| *(new)* | Each report states which team source it used: roster, GitHub teams or whole repository | Designed (the preview's opening lines say which; a roster or the whole repository, until GitHub team membership ([#89](https://github.com/robpurdie/ai-native-team-scanner/issues/89)) is built) |
| *(new)* | System findings reported separately from team findings | Designed |
| *(new)* | Findings reported as labeled hypotheses; levels provisional until the conversation, recorded as confirmed, revised or disproved | Designed (the preview writes a pre-filled conversation record for each team, and with `--record` shows each recorded outcome beside its finding and each dimension's recorded level; records don't change levels yet) |
| *(new)* | A report that opens with each team's level and where to start the conversation, chosen by a fixed rule: Comprehension first, then one thing to explore, then one practice that's working, asked about with a spotlight question ([METHODOLOGY.md](METHODOLOGY.md#where-to-start-the-conversation)) | Built |

*Designed* means decided and documented, not yet in the scanner. *Built* means implemented and tested in the v4 preview (`python -m scanner.v4`); the main scanner still runs the v3 signals. Items move to *Built* only when they're fully implemented and tested.

The full reasoning is in [VISION.md](VISION.md).

## Where to read next

- **Deciding whether to look further:** this page, then [Vision](VISION.md) for the argument, then [Report Design](REPORT_DESIGN.md) for a sample report, then [How this repo measures up](SELF_ASSESSMENT.md), to see Aints held to its own model.
- **A coach:** the [Maturity Model](MATURITY_MODEL.md) for the dimensions and levels, then [Methodology](METHODOLOGY.md) for how an engagement runs, then [Signals](SIGNALS.md) for what each signal means and what would prove it wrong, then [Report Design](REPORT_DESIGN.md) for the report you'll take into the conversation.
- **Checking the thinking:** [Vision](VISION.md), then the [Maturity Model](MATURITY_MODEL.md) and [Signals](SIGNALS.md), then [Decisions](DECISIONS.md) for what was decided, why, and what was rejected. [How this repo measures up](SELF_ASSESSMENT.md) holds this repo to its own model.
- **Working on the code:** [Development](DEVELOPMENT.md), and [Agents](AGENTS.md) for the working agreement agents follow. The [Changelog](CHANGELOG.md) has the release history.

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

See [QUICKSTART.md](docs/v3/QUICKSTART.md) for details.

## Running the v4 preview

The v4 preview runs alongside v3, and its report, laid out in [REPORT_DESIGN.md](REPORT_DESIGN.md), opens with each team's profile at a glance and where to start the conversation; while any signal that counts toward a level isn't built, no level can be Sharing yet. As more are built, a level may go down, or rise from Practicing to Sharing.

```bash
export GITHUB_TOKEN=your_token_here   # or GH_TOKEN; v4 never reads .env
python3 -m scanner.v4 owner/repo --config aints.toml --report results/v4.md

# The next scan, reading the records filled in after the conversation
python3 -m scanner.v4 owner/repo --config aints.toml --report results/v4-next.md \
  --record path/to/your-private-records/
```

With `--report`, the scan also writes a pre-filled conversation record for each team, and `--record` shows the next scan what each conversation recorded ([how records work](METHODOLOGY.md#closing-the-loop-the-conversation-record)).

`aints.toml` lists the accounts that aren't people: `agent_accounts` (agents work under them, so their PRs count as agent-involved) and `machine_accounts` (other automation). `agent_apps` adds GitHub Apps that are agents to the five Aints recognizes, such as `copilot-swe-agent`: a pull request one of them opened for a person counts as agent-involved ([decision 43](DECISIONS.md#43-pull-requests-an-agent-app-opened-for-a-person)). It can also add `test_patterns`: gitignore-style patterns for test files the built-in ones miss, which signal 6 uses; and `agent_config_patterns`: paths of agent instructions and settings the built-in ones miss, which signal 4 uses. The report lists every pattern it looked for. The configuration can also hold [a team roster](METHODOLOGY.md#the-team-roster), which the preview checks but doesn't use yet. This repository's own [aints.toml](aints.toml) lists its agent account.

## Contributing

Calibrations, counter-examples and teams that prove the model wrong are all welcome.

## License

MIT

## Author

Rob Purdie
