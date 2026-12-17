# Maturity Model

> **Status:** This is the v4 model. The v4 preview (`python -m scanner.v4`) builds part of it,
> and the main scanner still runs v3. The README's
> [What's changing in v4](README.md#whats-changing-in-v4) table says which parts are built. The
> reasoning behind each choice is in [DECISIONS.md](DECISIONS.md).

## Overview

Aints describes where each team is on the way to AI-native working: **speed with control and
comprehension**. It looks at three dimensions:

1. **AI Delegation & Governance:** how a team governs the work it delegates to agents
2. **Engineering Practices:** the discipline that makes delegation safe
3. **Comprehension:** whether the team still understands and owns what it ships: who understands
   its intent, behavior and implementation, and whether that holds up

Four rules shape how a team is described:

- **A profile, not an overall level.** Each team is reported as a profile: a level on each of
  the three dimensions, with observations, hypotheses and questions (decision 36). AI amplifies
  whatever it lands on, so strong delegation on weak engineering, or on changes nobody
  understands, is a red flag, not a strength. Strong engineering can't make up for weak
  comprehension, so weak Comprehension is the report's most prominent risk flag, and
  Comprehension is never presented as a footnote to the other two dimensions.
- **Comprehension is set only in conversation.** The scanner never sets it. Its signals raise
  questions, and Comprehension stays unknown until the conversation with the team.
- **Missing AI signals mean unknown, not low.** Aints doesn't score a team on which tool it uses.
- **Levels describe a direction, not a status.** Every team is learning. A level says where a
  coach's help fits, never what a team is worth.

## The Three Dimensions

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

### Comprehension

Whether the team still understands and owns what it ships. Understanding code is no longer one
thing: people can understand why a change was made and what it does while only an AI
understands how the code does it. So Comprehension has three layers:

- **Intent:** why the change was made: its goals, constraints and rationale.
- **Behavior:** what a change does, when it fails, and what its tests prove.
- **Implementation:** how the code does it.

The question is no longer whether every person understands every line, a standard few teams met
before AI. It's whether whoever directed or approved a change understands why it was made and
what it does, and how many people on the team understand each layer. Only people's understanding
counts toward Comprehension. An AI's understanding is real, but it belongs to how the team
delegates and verifies its work (decision 34). A person understands implementation when they can
explain how the code does what it does, and what would break if it changed. That doesn't mean
they wrote it or read every line, and an AI can help them get there.

A repository can't show understanding; that lives in people. It can show the conditions for it,
and the warning signs that it's missing: how ownership is spread among people, changes small
enough to understand, review depth relative to the size of a change, agent changes reverted or
rewritten soon after merging, and intent written down (specs, plans, decision records, PRs
linked to an issue). An agent can write a spec as easily as code, so a spec shows that intent
was written down, not that the team understands it.

So **the scanner never sets a Comprehension level.** Its signals raise questions, and
Comprehension stays unknown until the conversation. The coach takes a recent agent-written
change and, for each layer, asks:

- **Does whoever directed or approved it understand it?**
- **How many people on the team do?**

## The Three Levels

The levels are named for what teams are doing. They're listed in order, but they aren't
numbered: numbers turn roles into a ladder and invite averaging. A team has a level on each
dimension, not one overall, so each description below says what that level looks like on each
dimension.

### Exploring

**The team is laying its foundations on this dimension.**

- **Delegation:** little evidence of how agent work is governed, or none visible at all
  (reported as unknown, not low)
- **Engineering:** discipline lives mostly in intentions and documents rather than tooling;
  tests and checks are partial or optional
- **Comprehension:** whoever directed or approved the change doesn't understand its intent or
  its behavior
- **Where a coach's help fits:** support. Check the system first: teams often explore because
  something around them, such as tooling access, admin settings or release rules, holds
  them back.

### Practicing

**The team has this dimension's practices in place, but they're not yet consistent, or they
rest on one person.**

- **Delegation:** agent output is reviewed and verified, but not consistently across the team,
  over time, or across areas of the code
- **Engineering:** some discipline is enforced by tooling; tests usually accompany changes;
  context exists but isn't always kept current
- **Comprehension:** whoever directed or approved the change understands its intent and
  behavior. Implementation may be understood by one person or by none
- **Where a coach's help fits:** making good practice consistent, and spreading ownership and
  understanding across the team

### Sharing

**The team's practices on this dimension are consistent and don't rest on one person.**

- **Delegation:** agent output is consistently reviewed and verified; tooling stops agents
  weakening tests or checks without human approval; agent configuration is maintained by the
  team
- **Engineering:** discipline is enforced by tooling; context is kept current
- **Comprehension:** more than one person on the team understands every layer, implementation
  included. Confirmed in conversation
- **Where a coach's help fits:** helping the team share its practices with others, if it wants
  to. No team is showcased without its agreement, and a practice is put forward for other teams
  to learn from only once Comprehension has been set in conversation and isn't Exploring
  (decision 37).

## How a Level Is Determined

1. Each dimension is assessed separately against the descriptions above. A level is a set of
   conditions a team meets, not a score: there is no weighted or composite score.
2. There is **no overall level**. The team's profile shows each dimension's level side by side
   (decision 36).
3. **Comprehension is set only in conversation.** Until then the profile shows it as to be
   confirmed in conversation. Once set, it's the profile's most prominent risk flag where it's
   weak, but it never lowers the other two dimensions (decisions 36 and 37).
4. If Aints sees **no declared AI involvement**, delegation is reported as unknown in the
   profile, and the gap is raised in conversation.
5. Any signal Aints **can't see with its read access**, such as branch protection the token can't
   read or hooks that run only on developers' machines, is reported as unknown, not absent.
6. A team needs a minimum number of PRs in the window to be assessed. Contributor count isn't
   used.
7. Every level the scanner reports is **provisional**. It becomes **confirmed**, or changes, only
   after the conversation with the team (see Closing the Loop). Each dimension's Sharing is
   confirmed once the conversation answers that dimension's own unknowns; Comprehension doesn't
   gate it (decision 37).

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
- **Trend:** each dimension's direction over recent windows (rising, steady or falling) is
  shown alongside its level. Comprehension's trend comes only from conversation records, since
  the scan never sets it; without a record from both windows, it's unknown. This follows from
  decisions 20 and 36.

Trajectory often says more than a snapshot, and it's one input into where a coach starts.
The rule for starting is the greatest value for the least effort, whichever team or system
change that turns out to be.

## Levels and the System

Most of what a level reflects is the system teams work in. When many teams share a level for
the same reason, such as no access to an agent capability, or a release window that doesn't
apply to them, that's a **system finding** first, reported to whoever can change the system.
Differences between teams working under the same constraints are **team findings**, for the
coach.

## What Leaders See

Leaders see system findings and aggregates (decision 36):

- A pattern is reported to leaders only when enough teams show it that no single team can be
  identified.
- Each team decides what of its own results leaders see. The coach brings a named result to
  leaders only with the team's agreement. Teams that agree can be named in a showcase; teams
  that are struggling are never named.
- Leaders see how many teams chose to share, never which.
- One exception, stated before the engagement starts: where a team's results show a serious risk
  to customers or safety, the coach raises that risk with leaders, naming the team. The coach
  goes to the team first and tells them what will be raised and why, and raises the risk, not
  the team's whole results.

What an engagement is for, and what's agreed before it starts, is in
[METHODOLOGY.md](METHODOLOGY.md#before-an-engagement-starts) (decision 35).

## What a Level Means

**A level is not a performance rating.** It's a starting point for a conversation.

- It describes where a coach's help fits, not a team's worth.
- It's never used for performance reviews, budgets or headcount.
- It's never turned into a ranking, a league table or a percentile.
- It's provisional until the people involved have discussed it, and the record shows what they
  confirmed, revised or disproved.

---

**Next:** See [Signals](SIGNALS.md) for what is observed.
