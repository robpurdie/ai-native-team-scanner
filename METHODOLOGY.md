# Methodology: How Signals Become a Level

> **Status:** This is the v4 design. The v4 preview (`python -m scanner.v4`) builds part of it;
> the main scanner still runs the v3 method. The reasoning behind each choice is in [DECISIONS.md](DECISIONS.md), cited below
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
  though, so ownership stays with people, and whether an agent's understanding holds up is a
  question for the conversation: one builder is fine; one owner isn't (decisions 12, 30 and 32).
- **A 90-day window,** recomputed every month (decision 20).

## From signals to a level

A level is a set of conditions a team meets. There is no score, and no strength in one signal
makes up for a weakness in another (decision 6). Three rules turn signals into a level:

1. **Within a dimension, the lowest signal sets the level.** Each signal that counts toward a level
   has a starting value for Practicing and for Sharing. A team that doesn't meet a signal's
   Practicing value is Exploring on that signal, and so Exploring on that dimension.
2. **Across dimensions, the lowest one sets the level.** The team's level is the lowest of AI
   Delegation & Governance, Engineering Practices and Comprehension (decision 32). AI amplifies
   whatever it lands on, so strong delegation on weak engineering practices, or on changes nobody
   understands, is a warning sign, not a strength.
3. **Comprehension is set only in conversation.** The scanner never sets it, so in every scan it's
   unknown, and the level the scanner reports rests on the other two dimensions (see
   [Comprehension](#comprehension)). The scanner never reports any level as confirmed, and Sharing
   is confirmed only when the conversation has set Comprehension at Sharing **and** answered every
   unknown signal (see [Unknowns and Sharing](#unknowns-and-sharing)).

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

These are the 9 counting signals. Comprehension has no counting signals: its level is set in
conversation (see [Comprehension](#comprehension)).

So, for each team:

- **Exploring:** the team doesn't meet one or more Practicing conditions, on either AI Delegation
  & Governance or Engineering Practices.
- **Practicing:** the team meets every Practicing condition on both, but not every Sharing
  condition.
- **Sharing (provisional):** the team meets every Sharing condition that Aints can see, on both.
  It becomes confirmed only after the conversation. If the conversation sets Comprehension lower,
  the level is recorded as that lower level. There's no separate "candidate" state: every level is
  provisional until the conversation (decision 23).

Some signals never count toward a level: signals 8 to 13, team grouping, and the system signals
S1 to S4. They only put questions into the conversation. Signals 8, 9, 10, 12 and 13 raise the
Comprehension questions.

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
| **Both AI Delegation & Governance and Engineering Practices are unknown** | No level. |
| **Comprehension is unknown,** as it is in every scan | It counts neither for nor against the team. The report shows it as "to be confirmed in conversation", with the questions its signals raised. It's the first thing to answer before any level is confirmed. |

### Unknowns and Sharing

**Rule: an unknown never stops a provisional Sharing, and Sharing is never confirmed while
anything is still unknown.**

- An unknown signal, or an unknown AI Delegation & Governance dimension, doesn't stop a team
  being reported as provisional Sharing. Unknown is not absent.
- Sharing can't be confirmed until Comprehension has been set in conversation, and every unknown
  has been answered there. That includes AI Delegation & Governance when it's unknown: the coach asks
  how the team reviews and verifies agent work.
- Each answer is recorded like any other finding (see
  [Closing the loop](#closing-the-loop-the-conversation-record)). If an answer shows that a Sharing
  condition isn't met, the level is recorded as the level the conditions support.
- Every provisional Sharing in a report lists what's still to be answered before it can be
  confirmed: Comprehension, then each unknown.

**What would prove this rule wrong:** teams reported as provisional Sharing on few visible signals
whose unknowns, once answered, regularly show conditions not met. If that happens, a provisional
Sharing that rests on unknowns isn't telling the coach much, and the rule should change.

## Comprehension

Comprehension is the third dimension: whether the team still understands and owns what it ships
(decisions 32 and 34). It has three layers:

- **Intent:** why the change was made: its goals, constraints and rationale.
- **Behavior:** what a change does, when it fails, and what its tests prove.
- **Implementation:** how the code does it.

A repository can't show understanding; that lives in people (decision 11). It can show the
conditions for it, and warning signs that it's missing: ownership spread (signal 8), changes
small enough to understand (signal 9), review depth relative to size (signal 10), rework of agent
changes (signal 12) and intent written down (signal 13). So those signals only raise questions,
and **the scanner never sets a Comprehension level.** It stays unknown until the conversation.

Instead, every scan raises one Comprehension finding for each team, anchored on a recent
agent-involved PR, with what signal 8 found as context:

- **Hypothesis:** A repository can't show understanding, only the conditions for it. Where agents
  write the code, whoever accepted a change may not understand why it was made or what it does,
  and nobody may understand how the code does it.
- **What would prove it wrong:** More than one person on the team, including whoever directed or
  approved the change, understands why it was made, what it does and when it fails, and how the
  code does it. Here, "the change" is the recent agent-involved PR the finding is anchored on, and
  the report names it.
- **Question for the conversation:** For each layer, does whoever directed or approved the change
  understand it, and how many people on the team do?

The report asks the question as a table, one row per layer, for the coach to fill in:

| Layer | Ask | Does whoever directed or approved it understand it? How many people on the team do? |
|---|---|---|
| Intent | Why was the change made? | |
| Behavior | What does it do, when does it fail, and what do its tests prove? | |
| Implementation | How does the code do it? | |

In the conversation, the coach takes a recent agent-written change and, for each layer, asks
whether whoever directed or approved it understands it, and how many people on the team do. Only
people's understanding counts: an AI's understanding belongs to how the team delegates and
verifies its work (decision 34). A person understands implementation when they can explain how
the code does what it does, and what would break if it changed; they needn't have written it or
read every line. The coach then records Comprehension's level against these conditions, which,
like every threshold, start as hypotheses (decision 21):

| Level | Comprehension |
|---|---|
| Exploring | Whoever directed or approved the change doesn't understand its intent or its behavior |
| Practicing | Whoever directed or approved the change understands its intent and behavior. Implementation may be understood by one person or by none |
| Sharing | More than one person on the team understands every layer, implementation included |

**Comprehension can cap a team's level, and that's intended.** Once the conversation sets it, it
counts like the other dimensions: a team whose Comprehension is Practicing is recorded as
Practicing, however strong its delegation and engineering practices. Under the earlier design,
comprehension was a pass/fail gate that only blocked Sharing. As a dimension, it carries as much
weight as the other two, because it's the part of the definition that matters most (decision 32).

## Where to start the conversation

Each team's report opens with where to start: at most three things to ask about, chosen by a
fixed rule, so the choice is the same for every team and anyone can check it.

1. **Comprehension, always first.** The report anchors it on the most recent agent-involved PR
   in the window, or on the most recent PR if none shows declared AI involvement, and asks:
   "Does whoever directed or approved it understand why the change was made, what it does and
   when it fails, and how the code does it? How many people on the team understand each of
   those?"
2. **Then one question about something to explore**, chosen this way:
   - From the counting signals below their Sharing value, take the dimension with the lowest
     level. If AI Delegation & Governance and Engineering Practices are at the same level,
     consider the signals from both.
   - From those, take the signal with the lowest level. Ties go to the lower signal number.
   - If no signal is below its Sharing value, take an unknown signal instead, the one with the
     lowest number. An unknown AI Delegation & Governance counts as an unknown, before any
     signal. If nothing is unknown either, this step adds nothing.
3. **Then one practice that's working:** the lowest-numbered signal that meets its Sharing value,
   if any does.

Signals not yet checked by the scanner are never chosen: they aren't unknown, just not looked at.
Each starting point asks its signal's own question, except a practice that's working: it asks the
spotlight question.

### The spotlight question

When a counting signal meets its Sharing value, its finding goes under "What's working", and asks
one shared question in place of the signal's own:

"How does this practice help your team, and what advice would you give a team just starting out
with it?"

A team already showing good practice is a source of examples for others (decision 2), and the
question asks how the practice works rather than praising it. The finding still says what would
prove it wrong: [SIGNALS.md](SIGNALS.md) gives each counting signal a way it could look healthy
without being healthy.

**What would prove this rule wrong:** coaches who still go to the detail first, or teams that
hear the spotlight question as praise rather than an invitation to share how the practice works.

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
Comprehension to be confirmed in conversation, as in every scan, and the delegation gap as a
question: "How does your team work with agents day to day, and how much of that shows up in the
repository?" The team may use agents heavily in their editors; the
report doesn't assume either way.

**A team reported as provisional Sharing.** A team meets every Sharing condition Aints can see on
AI Delegation & Governance and Engineering Practices. Aints can't read the team's branch
protection settings, so signal 5b is **unknown**. The team is reported as **Sharing,
provisional**, with two things to answer: Comprehension, and whether checks are required before
merging. The report also raises a question from signal 10: most large PRs were approved within
minutes, without comments.

In conversation, the coach takes a recent agent-written change and asks about each layer. Its
intent is in the linked issue, and two people can say why the change was made. Two people can say
what it does, when it fails and what its tests prove. The agent wrote the code, and a second
person read it before approving: both they and the person who directed the agent can explain how
it works and what would break if it changed. The team also shows that checks are required on its default
branch. The coach records Comprehension as Sharing, the unknown as answered, and the level as
**Sharing, confirmed**. Had no person understood the implementation, only the agent,
Comprehension would be Practicing, and so would the team: the people who directed and approved
the change understand its intent and behavior, so they own it, but nobody could fix or change the
code without the agent, or tell when it got something wrong that a behavior review missed
(decision 34). On the quick approvals, the team explains that it pairs on large changes, so the
review happens while the code is written. The coach records that hypothesis as **revised**, with
the team's explanation, which the next report shows alongside the finding.

## Closing the loop: the conversation record

The scanner produces hypotheses; the conversation tests them. What's learned is recorded, so it
isn't lost and the model can improve (decision 23).

### Where records live

Records are about real teams, so they stay with the organization that made them, **never in this
repository**. We recommend **one private repository in that organization, readable only by the
coaching team**. Records then live in the organization's GitHub, so no other system is needed.
The coach gives the next scan a local copy of them.

- **Each team sees its own record, through the coach,** and can correct it, under the same rules
  as its results (decision 27). Teams don't read each other's records, so the record can't become
  a comparison between teams.
- **Named team records reach leaders only after the team has seen them,** always with the system
  context that shapes them (decision 27).

A record is a TOML file, one per team, that the scanner writes pre-filled alongside each report
(decision 33). It holds what was observed, each finding's hypothesis and the Comprehension
questions. The coach records each hypothesis as **confirmed**, **revised** (with the team's
explanation) or **disproved**. For each Comprehension layer, the coach records who understands it
(people, agents, written artifacts), whether more than one person does, and whether the team's
review covered it. The coach also records Comprehension's level, answers to unknowns, and the
level as confirmed or changed. The record holds what the team explained, never who said it, so it
has no field for names. Comprehension can be left blank, and it then stays unknown. Writing a
record should take minutes, not hours. The format is a starting point, to be revised once coaches
have used it.

### How the next scan uses the record

The next scan reads the records from a path the coach gives it, and treats each finding by what
the conversation found:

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

For Comprehension, each record also says which layers the team's review of the anchored change
covered: intent, behavior, implementation. That's what lets signal 12 test decision 34: whether
changes approved on review of behavior alone are reworked more often than changes whose
implementation a person understood. GitHub can't tell which layer a review covered; the conversation
can.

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
