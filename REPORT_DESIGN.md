# Aints report: robpurdie/ai-native-team-scanner

Run on December 14, 2026 at 4:31 PM EST, by Aints at commit 494a8a2.

**About this report.** A starting point for a coach's conversation with a team about how it
works with AI agents. Read **At a glance** and **Where to start**, take the questions into the
conversation, and record what the team says. It isn't a score, and it isn't for comparing
teams.

**What it looked at:** the last 90 days of work in this repository (September 13 to
December 12, 2026): merged pull requests, their reviews, comments and automated checks, and
the repository's ownership and agent instruction files.

> ⏳ **Everything here is provisional.** Each level and finding is a hypothesis to test with
> the team. The scan never confirms a level, and it never sets Comprehension: only the
> conversation can. This version checks 4 of the 9 signals that count toward a level, so
> levels can only stay the same or go down as more are built.

## At a glance

| Team | Overall | Delegation | Engineering | Comprehension |
|---|---|---|---|---|
| Whole repository (no owners named) | **Practicing** | Practicing | Practicing | To be confirmed in conversation |

Delegation is AI Delegation & Governance, and Engineering is Engineering Practices. The
overall level is the lowest of the three.

31 merged pull requests, 30 of them with declared AI involvement. One person (`robpurdie`)
wrote or reviewed all of them, working with one agent account (`agent-robpurdie`).

## 💬 Where to start the conversation

1. **Comprehension.** Take a recent change an agent helped write: pull request #51
   (Comprehension as a third dimension). 💬 Who understands why the change was made, what it
   does and when it fails, and how the code does it? Does more than one person understand
   each of those?
2. **Agent instructions.** The files the agents take their instructions from changed in 13
   pull requests, always written or approved by the same person. 💬 Who decides what goes in
   them?
3. ✨ **What's working.** Automated checks ran and passed before merging on 29 of the 30
   changes agents helped write. 💬 How does this practice help your team, and what advice
   would you give a team just starting out with it?

Chosen by a fixed rule: Comprehension always comes first, then the weakest area, then the
strongest practice.

## 🧠 Comprehension

To be confirmed in conversation. The scan never sets it, and until then it counts neither
for nor against the team.

**What we saw:** the most recent change an agent helped write is #51 (Comprehension as a
third dimension).

**People per area:** Every area of the code changed in the 90 days had one person working on
it: none of the 8 areas had two or more.

**Quick approvals:** Of the 18 pull requests a person approved, 9 were quick approvals: 200
lines or more, approved within 10 minutes of the last change, with no comments from people.

**What it might mean:** a repository can't show understanding, only the conditions for it.
Where agents write the code, part of a change may be understood by only one person, or only
by an AI.

**What would prove it wrong:** more than one person understands why #51 was made, what it
does and when it fails. And people, or an AI whose work someone checks, understand how the
code works.

💬 **Questions, using #51:**

| Layer | Ask | Who understands it? More than one person? |
|---|---|---|
| Intent | Why was the change made? | |
| Behavior | What does it do, when does it fail, and what do its tests prove? | |
| Implementation | How does the code do it? | |

**What each level needs:**
- Exploring: at least one layer isn't understood by anyone the team can point to.
- Practicing: every layer is understood, but at least one only by a single person, or only
  by an AI.
- Sharing: intent and behavior are each understood by more than one person, and
  implementation by people, or by an AI whose work is checked independently.

## 🔍 Questions to explore

Where the bar for Sharing isn't met yet.

### Agent instructions kept up to date (signal 4)

**What we saw:** the files the agents take their instructions and settings from
(`AGENTS.md`, `CLAUDE.md`, `.claude/settings.json`) changed in 13 pull requests. A few were
about the instructions themselves; most were other work that updated them along the way. One
person wrote or approved all of them.

**What it might mean:** instructions the team keeps changing, together, are part of how it
works. Kept by one person, they reflect one person's view of how the team works.

**What would prove it wrong:** others shape the instructions in ways GitHub doesn't record,
such as agreeing changes before one person makes them.

💬 **Question:** When did your agent instructions last change, and who decides what goes in
them?

**This team:** changed, by one person. Practicing needs a change in the 90 days. Sharing
needs a change, with two or more people writing or approving it.

## ✨ What's working

Where the bar for Sharing is met. Worth asking about too: practices that keep working are the
ones other teams can learn from.

### Agent changes pass their checks (signal 2)

**What we saw:** automated checks ran and passed before merging on 29 of the 30 pull
requests with declared AI involvement. The exception is #1 (v4 vision, README and decision
log), from before the checks existed.

**What it might mean:** agent output is verified before it's merged.

**What would prove it wrong:** checks that pass without testing what matters.

💬 **Question:** How does this practice help your team, and what advice would you give a team
just starting out with it?

**This team:** 29 of 30. Practicing needs 70%, Sharing needs 95%.

### Checks run on every change (signal 5a)

**What we saw:** automated checks ran before merging on 30 of 31 merged pull requests. The
exception is #1 (v4 vision, README and decision log).

**What it might mean:** the team's rules are enforced by tooling, not left to memory.

**What would prove it wrong:** checks that run but aren't required, so a change could merge
without them.

💬 **Question:** How does this practice help your team, and what advice would you give a team
just starting out with it?

**This team:** 30 of 31. Practicing needs 80%, Sharing needs 95%.

### Changes arrive with tests (signal 6)

**What we saw:** all 13 merged pull requests that changed code also added or changed tests.

**What it might mean:** the team checks that new or changed behavior works, even when agents
write the code.

**What would prove it wrong:** test changes that don't actually test the change.

💬 **Question:** How does this practice help your team, and what advice would you give a team
just starting out with it?

**This team:** all 13. Practicing needs half, Sharing needs three quarters.

## 🌫️ What this scan can't see

Unknown, never absent.

- Agent work under a person's own account, when nothing in the commit says an agent helped.
  Figures about agent work count only the work that's declared.
- Machine accounts that look like people, unless they're in the configuration.
- Agent instructions and settings kept outside the repository.
- Understanding itself: it lives in people, so Comprehension is set only in conversation.

## 🚧 Not yet checked by this version

Part of the design, but not built yet. Not unknown, just not looked at.

Signals that count toward a level:
- Human review of agent work (signal 1)
- Controls that stop agents weakening checks (signal 3)
- Checks required before merging (signal 5b)
- Changes arrive through pull requests (signal 5c)
- Tests weakened alongside code (signal 7)

Signals that raise Comprehension questions:
- Changes small enough to understand (signal 9)
- Rework of agent changes (signal 12)
- Intent written down (signal 13)

Other questions:
- Context kept current (signal 11)
- Patterns across many teams (system signals S1 to S4)

Also not yet built:
- Issues assigned to agents
- GitHub team membership
- Using the conversation record to change levels: the scan reads records back and shows each
  outcome beside its finding, but doesn't yet change a level or set Comprehension

## How this scan works

<details>
<summary>Who was counted</summary>

- People: `robpurdie` (authors and reviewers of merged pull requests)
- Agent accounts: `agent-robpurdie` (from the configuration); `copilot` and
  `copilot-swe-agent[bot]` (built in)
- Other bots: none

How AI involvement was declared: 11 pull requests came from an agent account, 30 had a
commit crediting an AI as co-author, and 2 named an AI tool in a commit's title.

💬 Are there accounts here that are really automation? If so, add them to the configuration.

</details>

<details>
<summary>How teams were found</summary>

Teams come from the repository's CODEOWNERS file, which names who owns each part of the code.
This repository has none, so all its work is read as one group: "Whole repository".

💬 Who looks after the code changed in the 90 days?

</details>

<details>
<summary>People per area (signal 8)</summary>

`.claude/`, `.github/`, `config/`, `results/`, `scripts/`, `src/`, `tests/` and files at the
root: `robpurdie` in each.

</details>

<details>
<summary>Quick approvals (signal 10)</summary>

A pull request counts here if a person approved it after its last change. It's a quick
approval if it changed 200 lines or more (lines added plus lines removed, leaving out the
files under "File patterns used"), the latest approval by a person came within 10 minutes of
its last change, and no person other than its author commented: on lines of code, in the
conversation, or in a review that commented or asked for changes. The text of an approval
doesn't count as a comment. The last change is when the first check started on the final
commit, or, with no checks, the final commit's date. Agents, bots and deleted accounts never
count. An approval of the final commit made before its first check started counts as 0
minutes. A pull request whose latest approval by a person was of an earlier commit is in
neither count; where GitHub doesn't record which commit was approved, one approved before its
last change is in neither count.

- Quick approvals (9):
  - #51 (Comprehension as a third dimension): 732 lines, approved 2 minutes after the last
    change (clock: the first check on the final commit)
  - and the others, one line each
- Approved before their last change, left out of both counts: none

</details>

<details>
<summary>How levels are determined</summary>

Within each dimension, the lowest signal sets the level. The team's overall level is the
lowest of the three dimensions. Comprehension is set only in conversation, so until then it
counts neither way. While any signal that counts toward a level isn't built yet, the highest
level shown is Practicing.

</details>

<details>
<summary>File patterns used</summary>

- Test files (signal 6): `test/`, `tests/`, `__tests__/`, `spec/`, `test_*.py`, and others
- Agent instructions and settings (signal 4): `AGENTS.md`, `CLAUDE.md`, `.claude/`, and others
- Not counted as code: documentation and configuration files
- Left out of the line count (signal 10): generated files, dependency lock files and copied
  third-party code, such as `*.lock`, `go.sum`, `vendor/` and `*.min.js`

Add your own as `test_patterns`, `agent_config_patterns` or `size_excluded_patterns` in the
configuration.

</details>

<details>
<summary>Conversation records</summary>

No conversation records were read. To show what a conversation recorded beside each finding,
give the scan an earlier scan's records folder with --record.

</details>
