# Methodology: How Signals Become a Level

> **Status:** This is the v4 design. It's documented, not yet built: the scanner still runs the
> v3 method. The reasoning behind each choice is in [DECISIONS.md](DECISIONS.md), cited below
> by number (for example, "decision 9").

[SIGNALS.md](SIGNALS.md) lists what Aints looks for in a repository, and what each signal might
mean. This document explains how those signals combine into a team's level, what happens when
Aints can't see something, and how the conversation with a team is recorded so that the next scan,
and the model itself, can learn from it. The levels are described in the
[Maturity Model](MATURITY_MODEL.md).

## The method: observe, interpret, discuss

Aints **observes** only what teams and their tools declare. It never guesses at AI use from
writing style. It then **interprets** what it sees, openly: every interpretation is labeled as a
hypothesis, with the evidence for it and what would prove it wrong. Finally, the coach
**discusses** those hypotheses with the team, starting from what was observed, and the model
changes when it's wrong (decision 22).

So everything the scanner reports is provisional, including the level. A level becomes confirmed,
or changes, only after the conversation with the team (decision 23).

## What is assessed

- **Teams, not repositories.** Work is grouped by the team that owns it, from CODEOWNERS files and
  GitHub team membership. One repository can hold many teams, and one team can own many
  repositories (decision 17).
- **Pull requests (PRs), not commits.** A PR is a proposed change that others can see and review
  before it joins the main line of code. Aints looks at merged PRs (decision 16).
- **People, not bots.** Automated accounts are never counted as people (decision 16).
- **Enough data.** A team needs at least **10 merged PRs** in the window to be assessed. With
  fewer, it's reported as "not enough data", with no level (decision 18).
- **Any number of people.** One person working with agents is a legitimate team, so the number of
  people on a team isn't used (decision 18). Agents can't be accountable for what they ship,
  though, so understanding and ownership stay with people: one builder is fine; one owner isn't
  (decisions 12 and 30).
- **A 90-day window,** recomputed every month (decision 20).

## From signals to a level

A level is a set of conditions a team meets. There is no score, and no strength in one signal
makes up for a weakness in another (decision 6). Three rules turn signals into a level:

1. **Within a dimension, the lowest signal sets the level.** Each signal that counts toward a level
   has a starting value for Practicing and for Sharing. A team that doesn't meet a signal's
   Practicing value is Exploring on that signal, and so Exploring on that dimension.
2. **Across dimensions, the lower one sets the level.** The team's level is the lower of AI
   Delegation & Governance and Engineering Practices (decision 5). AI amplifies whatever it lands
   on, so strong delegation on weak engineering practices is a warning sign about the practices,
   not a strength.
3. **Sharing is always provisional until the conversation.** The scanner never reports Sharing as
   confirmed. It's confirmed only when the team passes the
   [comprehension gate](#the-comprehension-gate) **and** every unknown signal has been answered in
   conversation (see [Unknowns and Sharing](#unknowns-and-sharing)).

### The conditions

These are the conditions for each level, with their starting values. Each value is a hypothesis,
untested against real teams, and calibrated for each organization (decision 21).
[SIGNALS.md](SIGNALS.md) is the source for each value, and explains what each signal observes and
what would prove it wrong.

| Dimension | Signal | Practicing needs | Sharing needs |
|---|---|---|---|
| AI Delegation & Governance | 1. Human review of agent work | At least 50% of PRs from agent accounts approved by a person | At least 90% |
| | 2. Verification of agent work | At least 70% of agent-involved PRs merged with checks run and passing | At least 95% |
| | 3. Controls that stop agents weakening checks | At least one control in place | Changing tests or CI configuration needs a person's approval, enforced by tooling; and no PR in the window weakened tests without a person approving it |
| | 4. Agent configuration maintained | Changed at least once in the window | Changed in the window, with at least two people writing or approving the changes |
| Engineering Practices | 5a. CI ran on merged PRs | At least 80% of merged PRs | At least 95% |
| | 5b. Checks required before merging | No condition | Required on the default branch |
| | 5c. Changes arrive through PRs | No condition | At least 95% of changes on the default branch |
| | 6. Changes arrive with tests | At least 50% of PRs that change code | At least 75% |
| | 7. Tests weakened alongside code | No condition; each one raises a question | None merged without a person approving it |
| | 8. Ownership spread | No condition; reported only | At least 80% of areas of code have two or more people |

So, for each team:

- **Exploring:** the team doesn't meet one or more Practicing conditions, on either dimension.
- **Practicing:** the team meets every Practicing condition on both dimensions, but not every
  Sharing condition.
- **Sharing (provisional):** the team meets every Sharing condition that Aints can see, on both
  dimensions. It becomes confirmed only after the conversation. If the team can't explain a recent
  agent-written change, the level is recorded as Practicing. There's no separate "candidate"
  state: every level is provisional until the conversation (decision 23).

Some signals never count toward a level: signals 9 to 13, team grouping, and the system signals
S1 to S4. They only put questions into the conversation. Signals 8, 10, 12 and 13 also raise the
comprehension question.

## When Aints can't see something

Anything Aints can't see with the access it has is reported as **unknown**, never as absent
(decision 10). A team isn't marked down for which AI tool it uses, or for what the scanner's
access doesn't reach (decision 9). [SIGNALS.md](SIGNALS.md#what-read-access-cant-see) lists what
read access can't see.

| Situation | What happens |
|---|---|
| **AI Delegation & Governance is unknown:** fewer than 5 agent-involved PRs in the window, or neither signal 1 nor signal 2 can be seen | The level rests on Engineering Practices alone and is marked provisional. The gap is raised in conversation: how does the team review and verify agent work? Signals 3 and 4 are still reported, but don't set a level. |
| **One signal is unknown,** for example signal 1 when agents work under people's own accounts, signal 5b without admin access, or signals 2 and 5a without permission to read checks | The signal counts neither for nor against the team. The dimension's level comes from the signals Aints can see, is marked provisional, and every unknown signal is listed as a question for the conversation. |
| **Engineering Practices is unknown,** because none of its signals can be seen | No level. Reported as "not enough data", with what's missing. |
| **Both dimensions are unknown** | No level. |

### Unknowns and Sharing

**Rule: an unknown never stops a provisional Sharing, and Sharing is never confirmed while
anything is still unknown.**

- An unknown signal, or an unknown AI Delegation & Governance dimension, doesn't stop a team
  being reported as provisional Sharing. Unknown is not absent.
- Sharing can't be confirmed until every unknown has been answered in conversation, as well as the
  comprehension gate. That includes AI Delegation & Governance when it's unknown: the coach asks
  how the team reviews and verifies agent work.
- Each answer is recorded like any other finding (see
  [Closing the loop](#closing-the-loop-the-conversation-record)). If an answer shows that a Sharing
  condition isn't met, the level is recorded as the level the conditions support.
- Every provisional Sharing in a report lists what's still to be answered before it can be
  confirmed: the comprehension gate, then each unknown.

**What would prove this rule wrong:** teams reported as provisional Sharing on few visible signals
whose unknowns, once answered, regularly show conditions not met. If that happens, a provisional
Sharing that rests on unknowns isn't telling the coach much, and the rule should change.

## The comprehension gate

No team reaches Sharing without **comprehension**: the team still understands what it ships
(decision 11). A repository can't show understanding; that lives in people. It can show the
conditions for it, and warning signs that it's missing: ownership spread (signal 8), review depth
relative to size (signal 10), rework of agent changes (signal 12) and intent written down
(signal 13).

So those signals raise the question, and the conversation answers it. The coach picks a recent
agent-written change and asks the team to explain why it works the way it does. A team that can,
passes, whatever the signals say. A team that can't doesn't reach Sharing, however green its
builds.

## Provisional levels and trend

Every level the scanner reports is provisional, and it says so. Alongside it, the report shows:

- **Trend:** whether the team's level is **rising, steady or falling**, compared with the windows
  before it. The window is recomputed monthly, so a change shows up within a month or two, rather
  than waiting for two full 90-day windows as v3 did (decision 20).
- **Each counting signal next to its value in the previous window,** so the team and the coach can
  see what moved.

No number summarizes a team. A trend describes one team's own direction; it's never used to
compare teams.

## Two examples

These teams are made up, to show the rules at work.

**A team with no declared AI involvement.** A team merged 40 PRs in the window. None was authored
by an agent account, linked to an issue assigned to an agent, or carried an AI co-author trailer
or tool name, so AI Delegation & Governance is **unknown**. On Engineering Practices, CI ran on
92% of merged PRs and 60% of code-changing PRs arrived with tests: every Practicing condition is
met, but not every Sharing condition. The team is reported as **Practicing, provisional**, with
the delegation gap as the first question: "How does your team work with agents day to day, and
how much of that shows up in the repository?" The team may use agents heavily in their editors; the
report doesn't assume either way.

**A team reported as provisional Sharing.** A team meets every Sharing condition Aints can see.
Aints can't read the team's branch protection settings, so signal 5b is **unknown**. The team is
reported as **Sharing, provisional**, with two things to answer: the comprehension gate, and
whether checks are required before merging. The report also raises a question from signal 10:
most large PRs were approved within minutes, without comments.

In conversation, the team walks the coach through a recent agent-written change and explains why
it works the way it does, and shows that checks are required on its default branch. The coach
records the comprehension gate as passed, the unknown as answered, and the level as **Sharing,
confirmed**. On the quick approvals, the team explains that it pairs on large changes, so the
review happens while the code is written. The coach records that hypothesis as **revised**, with
the team's explanation, which the next report shows alongside the finding.

## Closing the loop: the conversation record

The scanner produces hypotheses; the conversation tests them. What's learned is recorded, so it
isn't lost and the model can improve (decision 23).

### Where records live

Records are about real teams, so they stay with the organization that made them, **never in this
repository**. We recommend **one private repository in that organization, readable only by the
coaching team**. Aints already has read access to the organization's GitHub, so the next scan
can read the record without another system.

- **Each team sees its own record, through the coach,** and can correct it, under the same rules
  as its results (decision 27). Teams don't read each other's records, so the record can't become
  a comparison between teams.
- **Named team records reach leaders only after the team has seen them,** always with the system
  context that shapes them (decision 27).

This document says where records live, not what format they take. A record captures each
hypothesis as **confirmed**, **revised** (with the team's explanation) or **disproved**, and the
level as confirmed or changed. It records what the team explained, never who said it. Writing one
should take minutes, not hours.

### How the next scan uses the record

The next scan reads the record, and treats each finding by what the conversation found:

- **Confirmed:** the hypothesis held. The finding and its condition stand.
- **Revised:** the hypothesis is recorded with the team's explanation, and the report shows that
  explanation next to the finding. **The condition still applies** to the level.
- **Disproved:** the hypothesis didn't hold for this team. This is the only outcome that stops a
  finding counting against the level. The report shows it as disproved, with the team's
  explanation.

A finding already recorded isn't raised as a new question unless what Aints observes changes, for
example when a signal crosses a threshold it hadn't crossed when the finding was recorded. That
rule is a starting hypothesis too. Unknowns answered in conversation are recorded the same way;
that's how a provisional Sharing becomes confirmed.

### Calibrating the model

Across teams, the records calibrate Aints itself. When a signal's hypothesis is disproved again and
again, the signal is wrong, not the teams: its threshold or the signal itself changes
(decision 21).

## System findings and team findings

Following Deming, we assume most of what Aints sees is the system teams work in, not the teams
themselves. Patterns common across teams are **system findings**, reported to whoever can change
the system. Differences between teams working under the same constraints are **team findings**,
for the coach (decision 24). The system signals S1 to S4 in
[SIGNALS.md](SIGNALS.md#system-signals) never count toward any team's level.

Aints never ranks teams, puts them in order or compares one team's results with another's
(decisions 6 and 27). Leaders see system findings in full and an aggregate picture of teams.

## Limitations

- **A GitHub-only view.** Work done elsewhere, such as in ticketing systems, wikis, design tools or
  editors, isn't visible unless it's linked from GitHub. Aints is strongest for teams that build
  software in GitHub, and it's never a complete picture.
- **Declared involvement only.** Aints sees AI involvement only where the team or its tools declare
  it. Where it sees none, delegation is reported as unknown, not low (decision 9), and the gap is
  raised in conversation.
- **Signals are proxies.** Each one observes a condition for good practice, or a warning sign that
  it's missing, not the practice itself. That's why every signal is a hypothesis, with what would
  prove it wrong, and why levels are provisional until the conversation.
- **Signals can be gamed.** A team could, for example, add tests that don't test anything. The
  conversation and the record are the check: a level is confirmed by people, not by the scanner.
- **Tool coverage.** Aints recognizes the agent accounts, co-author trailers and tool names it
  knows about. New tools are added as their conventions settle; until then, their work is unknown,
  not absent.

This repository is assessed against its own model in the README's
[How this repo measures up](README.md#how-this-repo-measures-up), including what Aints can't see
in it.

## Thresholds are hypotheses

No threshold here has yet been tested against real teams. Each is a starting value, published so
anyone can question it, and calibrated for each organization from the conversation records
(decision 21). Before running Aints across an organization, validate it against a handful of teams
you can talk to: nail it before you scale it.

**A level is not a performance rating.** It describes where a coach's help fits, never a team's
worth, and it's never used for performance reviews, budgets or headcount (decision 27).

---

**Next:** See [Signals](SIGNALS.md) for what each signal observes, and the
[Maturity Model](MATURITY_MODEL.md) for what each level means.
