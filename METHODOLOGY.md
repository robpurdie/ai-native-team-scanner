# Methodology: How Signals Become a Level

> **Status:** This is the v4 design. The v4 preview (`python -m scanner.v4`) builds part of it;
> the main scanner still runs the v3 method. The reasoning behind each choice is in [DECISIONS.md](DECISIONS.md), cited below
> by number (for example, "decision 9").

[SIGNALS.md](SIGNALS.md) lists what Aints looks for in a repository, and what each signal might
mean. This document explains how those signals combine into a level on each dimension, what an
engagement agrees before it starts, what happens when Aints can't see something, and how the conversation with a team is recorded so that the next scan,
and the model itself, can learn from it. The levels are described in the
[Maturity Model](MATURITY_MODEL.md).

## The method: observe, interpret, discuss

Aints **observes** only what teams and their tools declare. It never guesses at AI use from
writing style. It then **interprets** what it sees, openly: every interpretation is labeled as a
hypothesis, with the evidence for it and what would prove it wrong. Finally, the coach
**discusses** those hypotheses with the team. The coach shares the observation first and asks what
the team makes of it ("most of your PRs merge within minutes of opening; what's going on there?")
before offering a hypothesis, and the model changes when it's wrong (decision 22).

So everything the scanner reports is provisional, including each level. A level becomes
confirmed, or changes, only after the conversation with the team (decision 23).

## Before an engagement starts

Aints is about Doing the Work Right: delivering quickly and with control, recovering when the
unexpected happens, and continuing to understand and own what is delivered. Whether the
organization is doing the right work, maximizing the flow of value to its customers, is a separate
question that Aints doesn't answer (decision 35;
[why](VISION.md#what-an-engagement-is-for-doing-the-work-right)).

**The expected return is stated first.** An engagement that uses Aints states its expected return
before it starts. We believe the return is some combination of:

- **Better delivery, with speed and control reported together:** higher throughput and shorter
  cycle time, with a lower change failure rate and a lower time to restore service.
- **Sustained comprehension:** the team keeps understanding and owning what it ships as it
  delegates more to agents.
- **Systemic blockers found and acted on:** the constraints that stop those measures improving.

One caveat always goes with these: faster delivery of the wrong things just delivers the wrong
things faster.

**A delivery baseline.** Delivery measures come from the organization's own tooling; Aints explains
what may be driving them, and doesn't produce or replace them. They are baselined before the
engagement starts. Where there is no baseline, setting one up is the engagement's first phase, and
the expected return is measured from the baseline. Each team is compared with its own past, never
with other teams.

**Leaders commit to act on system findings.** Systemic blockers count as a return only if leaders
commit, before the engagement starts, to act on or respond to what is found.

**The terms are agreed with leaders before any assessment begins** (decisions 27, 28 and 36):

- Every team is assessed; teams can't opt out. Assessment follows local law and any works-council
  or union agreements.
- The sponsor grants read access to every repository in scope before assessment begins.
- The method is open: every signal, threshold and rule is published. Teams see their results
  first and can challenge them.
- No team is held up as an example to other teams without agreeing first, and only once its
  Comprehension has been set in conversation and isn't Exploring (decision 37).
- **A level is not a performance rating.** It describes where a coach's help fits, never a team's
  worth. Results are never used for performance reviews, budgets or headcount, and never turned
  into a ranking, a league table or a percentile.
- What leaders see, including the one exception for a serious risk to customers or safety, is as
  described in [What leaders see](#what-leaders-see).
- A sponsor can still ask the coach to work with a particular team (decision 28).

## What is assessed

- **Teams, not repositories.** A team is a group of people. Aints takes teams from a roster the
  organization provides, then from GitHub team membership, and otherwise reports on the
  repository as a whole, saying which it used. Each PR counts toward the team of the person who
  wrote it or, for agent work, who directed or approved it. One repository can hold many teams,
  and one team can work in many repositories (decision 38). Individuals are used only to work out
  which team did the work; no figure is reported per person.
- **Pull requests (PRs), not commits.** A PR is a proposed change that others can see and review
  before it joins the main line of code. Aints looks at merged PRs (decision 16).
- **People, not bots.** Automated accounts are never counted as people (decision 16).
- **Enough data.** A team needs at least **10 merged PRs** in the window to be assessed. With
  fewer, it's reported as "not enough data", with no level (decision 18).
- **Any number of people.** One person working with agents is a legitimate team, so the number of
  people on a team isn't used (decision 18). Agents can't be accountable for what they ship,
  though, so ownership stays with people, and whether an agent's understanding holds up is a
  question for the conversation: one builder is fine; one owner isn't (decisions 12, 30 and 32).
- **A 90-day window,** recomputed every month (decision 20;
  [time and trend](MATURITY_MODEL.md#time-and-trend)).

### The team roster

The roster is the most direct way to tell Aints who is on which team. The organization provides
it, and it goes in the TOML configuration file given to the scan with `--config`:

```toml
# Settings for the whole scan go above the teams.
agent_accounts = ["agent-example"]

[[teams]]
name = "Payments"
members = ["octo-ana", "octo-ben"]

[[teams]]
name = "Search"
members = ["octo-ben", "octo-cy"]

# Anyone on two or more teams: the one team their work counts toward.
[primary_teams]
octo-ben = "Payments"
```

Members are GitHub logins, without the @. Anyone on two or more teams needs a primary team, and the
scan uses only that one, so each person's work counts toward one team.

The scan checks the roster before it reads anything from GitHub. It stops, says what to fix and
writes nothing if:

- a team has no members
- two teams share a name
- someone is on two or more teams with no primary team named
- a primary team is one the person isn't on
- the roster lists an agent or machine account: teams are people
- the roster isn't written as above, for example when a setting for the whole scan is below the
  teams, where it would be read as part of one

With a roster, each merged PR counts toward the team of the person who wrote it. For a PR from an
agent account, the scan looks for a person credited as co-author, then a person assigned to the PR,
then the last person to approve it before the merge
([decision 39](DECISIONS.md#39-how-a-roster-attributes-pull-requests-to-teams)).

PRs that reach no team are listed under **Not on the roster**, in two kinds:

- **People who aren't on the roster:** the report gives the logins to add. Add each person to their
  team and scan again. Some may belong to no team in scope, such as outside contributors.
- **Agent PRs where no person could be found:** ask the team who directed the work and who checked
  it. Crediting or assigning that person on the PR lets the next scan find them.

A roster is the organization's data about people. Keep the configuration file that holds it in the
organization's private repository, with the [conversation records](#where-records-live), and never
in Aints' own repository.

## From signals to a level

A level is a set of conditions a team meets. There is no score, and no strength in one signal
makes up for a weakness in another (decision 6). Three rules turn signals into a team's profile:

1. **Within a dimension, the lowest signal sets the level.** Each signal that counts toward a level
   has a starting value for Practicing and for Sharing. A team that doesn't meet a signal's
   Practicing value is Exploring on that signal, and so Exploring on that dimension.
2. **No overall level: a profile.** Each team gets a level on each of AI Delegation & Governance,
   Engineering Practices and Comprehension, with observations, hypotheses and questions, and weak
   Comprehension is the profile's most prominent risk flag. The
   [Maturity Model](MATURITY_MODEL.md#overview) explains why (decision 36).
3. **Comprehension is set only in conversation.** The scanner never sets it, so in every scan it's
   unknown (see [Comprehension](#comprehension)). The scanner never reports any level as
   confirmed. A dimension's Sharing is confirmed only when the conversation has answered that
   dimension's own unknown signals; Comprehension doesn't gate it (decision 37; see
   [Unknowns and Sharing](#unknowns-and-sharing)).

### The conditions

These are the conditions for each level, with their starting values. Each value is a hypothesis,
untested against real teams, and calibrated for each organization (decision 21).
[SIGNALS.md](SIGNALS.md) is the source for each value, and explains what each signal observes and
what would prove it wrong.

| Dimension | Signal | Practicing needs | Sharing needs |
|---|---|---|---|
| AI Delegation & Governance | 1. Human review of agent work | At least 50% of agents' PRs (from agent accounts, or opened by an agent app where someone else could approve them) approved by a person | At least 90% |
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

So, for each of AI Delegation & Governance and Engineering Practices:

- **Exploring:** the team doesn't meet one or more of the dimension's Practicing conditions.
- **Practicing:** the team meets every Practicing condition on the dimension, but not every
  Sharing condition.
- **Sharing (provisional):** the team meets every Sharing condition on the dimension that Aints can
  see. It becomes confirmed only after the conversation. There's no separate "candidate" state:
  every level is provisional until the conversation (decision 23).

Some signals never count toward a level: signals 8 to 13, team grouping, and the system signals
S1 to S4. They only put questions into the conversation. Signals 8, 9, 10, 12 and 13 raise the
Comprehension questions.

## When Aints can't see something

Anything Aints can't see with the access it has is reported as **unknown**, never as absent
(decision 10). A team isn't marked down for which AI tool it uses, or for what the scanner's
access doesn't reach (decision 9): teams working with agents in their editors leave few traces,
and which agents a team can use can be decided for it.
[SIGNALS.md](SIGNALS.md#what-read-access-cant-see) lists what read access can't see.

| Situation | What happens |
|---|---|
| **AI Delegation & Governance is unknown:** fewer than 5 agent-involved PRs in the window, or neither signal 1 nor signal 2 can be seen | The profile shows AI Delegation & Governance as unknown; Engineering Practices' level stands on its own, marked provisional. The gap is raised in conversation: how does the team review and verify agent work? Signals 3 and 4 are still reported, but don't set a level. |
| **One signal is unknown,** for example signal 1 when agents work under people's own accounts, signal 5b when the scan's token can't read the repository's rulesets or branch protection, or signals 2 and 5a without permission to read checks | The signal counts neither for nor against the team. The dimension's level comes from the signals Aints can see, is marked provisional, and every unknown signal is listed as a question for the conversation. |
| **Engineering Practices is unknown,** because none of its signals can be seen | No level on Engineering Practices. Reported as "not enough data", with what's missing. |
| **Both AI Delegation & Governance and Engineering Practices are unknown** | No level on either. |
| **Comprehension is unknown,** as it is in every scan | It counts neither for nor against the team. The report shows it as "to be confirmed in conversation", with the questions its signals raised, and it's the first thing the conversation asks about. |

### Unknowns and Sharing

**Rule: an unknown never stops a provisional Sharing, and a dimension's Sharing is never
confirmed while any of its own signals is still unknown.**

- An unknown signal doesn't stop a dimension being reported as provisional Sharing. Unknown is not
  absent.
- A dimension's Sharing can't be confirmed until every unknown on that dimension has been answered
  in conversation. Comprehension doesn't gate it (decision 37).
- Each answer is recorded like any other finding (see
  [Closing the loop](#closing-the-loop-the-conversation-record)). If an answer shows that a Sharing
  condition isn't met, the dimension's level is recorded as the level the conditions support.
- Every provisional Sharing in a report lists what's still to be answered on that dimension
  before it can be confirmed.

**What would prove this rule wrong:** teams reported as provisional Sharing on few visible signals
whose unknowns, once answered, regularly show conditions not met. If that happens, a provisional
Sharing that rests on unknowns isn't telling the coach much, and the rule should change.

## Comprehension

Comprehension is the third dimension (decisions 32 and 34). Its three layers, and why a repository
can't show understanding, are in the [Maturity Model](MATURITY_MODEL.md#comprehension). Its
signals look for the conditions for understanding and the warning signs that it's missing:
ownership spread (signal 8), changes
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
people's understanding counts, including what it means to understand implementation, as the
[Maturity Model](MATURITY_MODEL.md#comprehension) describes (decision 34). The coach then records
Comprehension's level against these conditions, which, like every threshold, start as hypotheses
(decision 21):

| Level | Comprehension |
|---|---|
| Exploring | Whoever directed or approved the change doesn't understand its intent or its behavior |
| Practicing | Whoever directed or approved the change understands its intent and behavior. Implementation may be understood by one person or by none |
| Sharing | More than one person on the team understands every layer, implementation included |

**Comprehension keeps its weight without the veto.** It doesn't lower the other dimensions; it's
the report's most prominent risk flag, never a footnote to the other two
([the model](MATURITY_MODEL.md#how-a-level-is-determined), decision 36).
It also decides what is shared with other teams: a practice is put forward for other teams to
learn from only once Comprehension has been set in conversation and isn't Exploring (decision 37).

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
question asks how the practice works rather than praising it. Asking the team is not the same as
putting the practice forward: it's put forward for other teams to learn from only once
Comprehension has been set in conversation and isn't Exploring (decision 37). The finding still says what would
prove it wrong: [SIGNALS.md](SIGNALS.md) gives each counting signal a way it could look healthy
without being healthy.

**What would prove this rule wrong:** coaches who still go to the detail first, or teams that
hear the spotlight question as praise rather than an invitation to share how the practice works.

## Provisional levels and trend

Every level the scanner reports is provisional, and it says so. Alongside each, the report shows
each dimension's trend, rising, steady or falling, as the
[Maturity Model](MATURITY_MODEL.md#time-and-trend) describes, and each counting signal next to its
value in the previous window, so the team and the coach can see what moved. No number summarizes a
team.

## Two examples

These teams are made up, to show the rules at work.

**A team with no declared AI involvement.** A team merged 40 PRs in the window. None was authored
by an agent account, opened by an agent app, linked to an issue assigned to an agent, or carried
an AI co-author trailer or tool name, so AI Delegation & Governance is **unknown**. On Engineering Practices, CI ran on
92% of merged PRs and 60% of code-changing PRs arrived with tests: every Practicing condition is
met, but not every Sharing condition. The team's profile shows AI Delegation & Governance as
**unknown**, Engineering Practices as **Practicing, provisional**, and Comprehension as to be
confirmed in conversation, as in every scan, with the delegation gap as a question: "How does your team work with agents day to day, and how much of that shows up in the
repository?" The team may use agents heavily in their editors; the
report doesn't assume either way.

**A team with provisional Sharing on two dimensions.** A team meets every Sharing condition Aints
can see on AI Delegation & Governance and Engineering Practices. Aints can't read the repository's
rulesets and branch protection with the access it has, so signal 5b is **unknown**. The profile shows both dimensions as **Sharing,
provisional**, with one thing to answer before Engineering Practices can be confirmed: whether
checks are required before merging. Comprehension is to be confirmed in conversation. The report also raises a question from signal 10: most large PRs were approved within
minutes, without comments.

In conversation, the coach takes a recent agent-written change and asks about each layer. Its
intent is in the linked issue, and two people can say why the change was made. Two people can say
what it does, when it fails and what its tests prove. The agent wrote the code, and a second
person read it before approving: both they and the person who directed the agent can explain how
it works and what would break if it changed. The team also shows that checks are required on its default
branch. The coach records Comprehension as Sharing, the unknown as answered, and both other
dimensions as **Sharing, confirmed**. Had no person understood the implementation, only the agent,
Comprehension would be Practicing, and the other two dimensions would still be Sharing: the
profile's most prominent risk flag would be strong delegation with weaker comprehension. The people
who directed and approved the change understand its intent and behavior, so they own it, but
nobody could fix or change the code without the agent, or tell when it got something wrong that a
behavior review missed (decision 34). On the quick approvals, the team explains that it pairs on large changes, so the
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
- **A named team's results reach leaders only as [What leaders see](#what-leaders-see)
  describes.**

A record is a TOML file, one per team, that the scanner writes pre-filled alongside each report
(decision 33). It holds what was observed, each finding's hypothesis and the Comprehension
questions. The coach records each hypothesis as **confirmed**, **revised** (with the team's
explanation) or **disproved**. For each Comprehension layer, the record asks whether whoever
directed or approved the change understands it, how many people on the team do (none, one or more
than one), and whether the team's review covered it. Only people's understanding counts
(decision 34): what an agent understands, or what's written down, belongs to how the team delegates
and verifies its work, so the record has no place for it. The coach sets the level from the layers, as
[MATURITY_MODEL.md](MATURITY_MODEL.md#comprehension) describes. The coach also records answers to
unknowns and, for each of AI Delegation & Governance and Engineering Practices, whether its level
is **confirmed** or **changed**. A change needs the new level and a short explanation; an
explanation is optional when the level is confirmed. The record holds what the team explained, never who said it, so it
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

**In the v4 preview.** With `--report`, the scan writes the record for each team, one TOML file
per team in a folder named after the report (`results/v4-records/` for `results/v4.md`). The
scan won't overwrite a record that's been filled in, or that holds anything it didn't write,
such as a coach's own comments or notes. Give the next scan `--record <folder>` to show what
each conversation recorded beside its finding, including the team's answer about anything the scan
couldn't assess. Each dimension's recorded level is shown once,
after the Comprehension section, with the explanation and what the scan reads now if that differs;
Comprehension's recorded level and layers are shown in its own section. Records don't change levels or set
Comprehension yet. Give it your copy from the private repository, not the folder the new
report's records go to: the scan stops if the two are the same, and it stops on any record it
can't use, naming the file and the problem.

**Records from earlier versions.** The record's fields have changed since the first version, and its
`format_version` says which it uses. The scan reads an earlier record as it was written, without
converting it or changing the file
([decision 40](DECISIONS.md#40-a-level-outcome-for-each-dimension-and-how-older-records-are-read)).
Format 1 held one outcome for the team's level as a whole. The report shows it as recorded and
doesn't apply it to either dimension, because the record doesn't say which one it was about.
Formats 1 and 2 also asked who understood each Comprehension layer, agents and written artifacts
included, but not whether whoever directed or approved the change did. The report shows those
answers as recorded, says which don't count toward Comprehension, and assumes nothing about what
wasn't asked.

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
(decisions 6 and 27).

### What leaders see

Leaders see system findings and aggregates (decision 36):

- **Aggregates that can't point to a team.** A pattern is reported to leaders only when enough
  teams show it that no single team can be identified. In a small organization, aggregates may
  still point to a team.
- **Each team decides what of its own results leaders see.** The coach brings a named result to
  leaders only with the team's agreement. Teams that agree can be named in a showcase (decision
  27); teams that are struggling are never named.
- **How many teams chose to share, never which.** For example, "9 of 14 teams shared their
  results." We assume this number says something about trust in the engagement; it is never a
  target for teams.
- **One exception, stated before the engagement starts:** where a team's results show a serious
  risk to customers or safety, the coach raises that risk with leaders, naming the team. The coach
  goes to the team first and tells them what will be raised and why, and raises the risk, not the
  team's whole results.

These terms are part of the engagement agreement (see
[Before an engagement starts](#before-an-engagement-starts)).

## Limitations

- **A GitHub-only view.** Work done elsewhere, such as in agent sessions, chat threads, ticketing
  systems, wikis, design tools or editors, isn't visible unless it's linked from GitHub. Aints is
  strongest for teams that build software in GitHub, and it's never a complete picture.
- **Declared involvement only.** Aints sees AI involvement only where the team or its tools declare
  it. Where it sees none, delegation is reported as unknown, not low (decision 9), and the gap is
  raised in conversation.
- **Signals are proxies.** Each one observes a condition for good practice, or a warning sign that
  it's missing, not the practice itself. That's why every signal is a hypothesis, with what would
  prove it wrong, and why levels are provisional until the conversation.
- **Signals can be gamed.** A team could, for example, add tests that don't test anything. The
  conversation and the record are the check: a level is confirmed by people, not by the scanner.
- **Tool coverage.** Aints recognizes the agent accounts, agent apps, co-author trailers and tool
  names it knows about. New tools are added as their conventions settle; until then, their work is unknown,
  not absent.

This repository is assessed against its own model in
[How this repo measures up](SELF_ASSESSMENT.md), including what Aints can't see in it.

## Thresholds are hypotheses

No threshold here has yet been tested against real teams. Each is a starting value, published so
anyone can question it, and calibrated for each organization from the conversation records
(decision 21). Validate Aints against a handful of teams before running it across an organization
([nail it before you scale it](VISION.md#purpose)).

---

**Next:** See [Signals](SIGNALS.md) for what each signal observes, and the
[Maturity Model](MATURITY_MODEL.md) for what each level means.
