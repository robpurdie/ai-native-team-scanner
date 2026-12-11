# Maturity Model

> **Status:** This is the v4 model. It's designed, not yet built: the scanner still implements
> the v3 levels and signals. The reasoning behind each choice is in [DECISIONS.md](DECISIONS.md).

## Overview

Aints describes where each team is on the way to AI-native working: **speed with control and
comprehension**. It looks at two dimensions:

1. **AI Delegation & Governance:** how a team governs the work it delegates to agents
2. **Engineering Practices:** the discipline that makes delegation safe, including whether the
   team still understands and owns what it ships

Four rules decide a team's level:

- **The lower dimension sets the level.** AI amplifies whatever it lands on, so strong
  delegation on weak engineering is a red flag, not a strength.
- **Comprehension is a gate.** No team reaches Sharing without it, and it's confirmed in
  conversation, not by the scanner.
- **Missing AI signals mean unknown, not low.** Aints doesn't score a team on which tool it uses.
- **Levels describe a direction, not a status.** Every team is learning. A level says where a
  coach's help fits, never what a team is worth.

## The Two Dimensions

### AI Delegation & Governance

How a team hands work to agents, and how it governs what comes back. Whether agents run in a
developer's editor or on their own, the questions are the same:

- Is agent output reviewed, and by whom?
- Is it verified, with tests and checks that run on agent changes?
- **Can an agent weaken the checks on its own work?** It shouldn't be able to. Deleting or
  skipping tests, loosening assertions or lowering coverage thresholds should need explicit
  human approval, enforced by tooling: code owners on tests and CI configuration, a coverage
  ratchet, CI checks for removed or skipped tests, and agent permissions that stop edits to
  tests without asking. Tests sometimes need to change; agents never get to decide that alone.
- Is the agent configuration the team works from maintained, and by more than one human?

Declared AI involvement (agent-authored PRs, issues assigned to agents, co-author trailers,
AI tool names in commit subjects)
shows Aints where to look. It doesn't score the dimension by itself: how visible delegation is
depends partly on tooling the team may not control.

### Engineering Practices

The discipline that makes delegation safe:

- **Built into the tooling:** hooks, required checks, branch protection, and CI that runs on
  every agent PR, rather than rules that live only in documents
- **Verification:** new or changed behavior arrives with tests that cover it. Tests aren't
  weakened to make a change pass: deleted or skipped tests, loosened assertions and lowered
  coverage thresholds in the same PR as a code change are warning signs
- **Context:** the documentation, agent configuration and written intent that agents work from,
  kept current by the team
- **Reviewable change:** changes small enough to understand
- **Ownership:** more than one human who has changed or reviewed each area of the code
- **Comprehension:** the team still understands what it ships (see the gate below)

## The Comprehension Gate

A repository can't show understanding; that lives in people. It can show the conditions for
it, and the warning signs that it's missing: review depth relative to the size of a change,
how ownership is spread among humans, agent changes reverted or rewritten soon after merging,
and intent artifacts (specs, plans, decision records, PRs linked to an issue). An agent can
write a spec as easily as code, so a spec shows that intent was written down, not that the
team understands it.

So the gate works in two steps. Repo signals raise the question. The conversation answers it:
pick a recent agent-written change and ask the team to explain why it works the way it does.
A team that can, passes, whatever the proxies say. A team that can't doesn't reach Sharing,
however green its builds.

## The Three Levels

The levels are named for what teams are doing. They're listed in order, but they aren't
numbered: numbers turn roles into a ladder and invite averaging.

### Exploring

**The team is laying its foundations.**

- **Delegation:** little evidence of how agent work is governed, or none visible at all
  (reported as unknown, not low)
- **Engineering:** discipline lives mostly in intentions and documents rather than tooling;
  tests and checks are partial or optional
- **Where a coach's help fits:** support. Check the system first: teams often explore because
  something around them, such as tooling access, admin settings or release rules, holds
  them back.

### Practicing

**The team is putting delegation and discipline into practice on both dimensions.**

- **Delegation:** agent output is reviewed and verified, but not consistently across the team,
  over time, or across areas of the code
- **Engineering:** some discipline is enforced by tooling; tests usually accompany changes;
  context exists but isn't always kept current; ownership may sit with a few people
- **Where a coach's help fits:** making good practice consistent, and spreading ownership and
  understanding across the team

### Sharing

**The team delegates to agents with strong verification, and still understands and owns what
it ships.**

- **Delegation:** agent output is consistently reviewed and verified; tooling stops agents
  weakening tests or checks without human approval; agent configuration is maintained by the
  team
- **Engineering:** discipline is enforced by tooling; context is kept current; ownership is
  spread; changes are small enough to understand
- **Comprehension:** confirmed in conversation
- **Where a coach's help fits:** helping the team share its practices with others, if it wants
  to. No team is showcased without its agreement.

## How a Level Is Determined

1. Each dimension is assessed separately against the descriptions above. A level is a set of
   conditions a team meets, not a score: there is no weighted or composite score.
2. The team's level is the **lower** of the two.
3. A team can't reach **Sharing** until the comprehension gate is passed in conversation.
4. If Aints sees **no declared AI involvement**, delegation is reported as unknown. The level then
   rests on engineering practices alone, and the gap is raised in conversation.
5. Any signal Aints **can't see with its read access**, such as branch protection the token can't
   read or hooks that run only on developers' machines, is reported as unknown, not absent.
6. A team needs a minimum number of PRs in the window to be assessed. Contributor count isn't
   used.
7. Every level the scanner reports is **provisional**. It becomes **confirmed**, or changes, only
   after the conversation with the team (see Closing the Loop).

Each signal's starting threshold is in [SIGNALS.md](SIGNALS.md); how the signals combine into
a level, and how conversations are recorded, is in [METHODOLOGY.md](METHODOLOGY.md). Every threshold
starts as a labeled hypothesis, with what would prove it wrong, and is calibrated for each
organization.

## Closing the Loop

The scanner produces hypotheses; the conversation tests them. What's learned is recorded, so it
isn't lost and the model can improve.

**The report.** Every finding is shown as:
- **Observation:** what the repository shows
- **Interpretation:** what it might mean, labeled as a hypothesis
- **What would prove it wrong**
- **A question for the conversation,** starting from the observation

**The record.** After the conversation, the coach records each hypothesis as **confirmed**,
**revised** (with the team's explanation) or **disproved**, and the level as confirmed or
changed. The team sees the record and can correct it, under the same rules as the results.

**The next scan** reads the record. Findings the team has already explained are shown as
explained rather than flagged again, unless something has changed.

**Across teams,** the records calibrate Aints itself. When a signal's hypothesis is disproved
again and again, the signal is wrong, not the teams, and the model changes.

Records are about real teams, so they stay with the organization that made them, never in
this repository. They capture what the team explained, never who said it, and they should take
minutes, not hours, to write.

## Time and Trend

- **Window:** 90 days, recomputed monthly
- **Trend:** each team's direction over recent windows (rising, steady or falling) is shown
  alongside its level

Trajectory often says more than a snapshot, and it's one input into where a coach starts.
The rule for starting is the greatest value for the least effort, whichever team or system
change that turns out to be.

## Levels and the System

Most of what a level reflects is the system teams work in. When many teams share a level for
the same reason, such as no access to an agent capability, or a release window that doesn't
apply to them, that's a **system finding** first, reported to whoever can change the system.
Differences between teams working under the same constraints are **team findings**, for the
coach.

## What a Level Means

**A level is not a performance rating.** It's a starting point for a conversation.

- It describes where a coach's help fits, not a team's worth.
- It's never used for performance reviews, budgets or headcount.
- It's never turned into a ranking, a league table or a percentile.
- It's provisional until the people involved have discussed it, and the record shows what they
  confirmed, revised or disproved.

---

**Next:** See [Signals](SIGNALS.md) for what is observed.
