# Aints report: robpurdie/ai-native-team-scanner

Run on December 14, 2026 at 4:31 PM EST, by Aints v4 preview at commit 494a8a2.

**About this report.** This report shows what this repository says about how its teams work
with AI agents, as hypotheses to test with each team, so a coach can see where to focus their
coaching. Read **At a glance** and **Where to start**, take the questions into the
conversation, and record what the team says. It isn't a score, and it isn't for comparing
teams.

**What Aints looked at:** the last 90 days of work in this repository (September 13 to
December 12, 2026): merged pull requests, their reviews, comments and automated checks; the
repository's ownership and agent instruction files; and the settings for its main line of code
and GitHub's record of changes to it.

**Where the teams came from:** no team roster was provided and GitHub team membership wasn't
read, so the whole repository is reported as one team.

> ⏳ **Everything here is provisional.** Each level and finding is a hypothesis to test with
> the team. The scan never confirms a level, and it never sets Comprehension: only the
> conversation can. This version checks 7 of the 9 signals that count toward a level, so no
> level can be Sharing yet. As more are built, a level may go down, or rise from Practicing to
> Sharing.

## At a glance

| Team | Delegation | Engineering | Comprehension |
|---|---|---|---|
| Whole repository | Practicing (provisional) | Practicing 🚧 (provisional) | To be confirmed in conversation |

🚧 Every signal checked on this dimension meets Sharing. Shown as Practicing only because some
of its signals aren't checked yet (see *Not yet checked*).

The whole repository may include several teams' work, so its levels may not describe any one of
them.

Delegation is AI Delegation & Governance, and Engineering is Engineering Practices. Each team
gets a level on each dimension; there's no overall level.

31 merged pull requests, 30 of them with declared AI involvement. One person (`robpurdie`)
wrote or reviewed all of them, working with one agent account (`agent-robpurdie`).

## 💬 Where to start the conversation

1. **Comprehension.** Take a recent change an agent helped write: pull request #51
   (Comprehension as a third dimension). 💬 Does whoever directed or approved it understand
   why the change was made, what it does and when it fails, and how the code does it? How many
   people on the team understand each of those?
2. **Agent instructions.** The files the agents take their instructions from changed in 13
   pull requests, always written or approved by the same person. 💬 Who decides what goes in
   them?
3. ✨ **What's working.** A person approved all 11 pull requests from agent accounts before
   they were merged. 💬 How does this practice help your team, and what advice would you give a
   team just starting out with it?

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
Where agents write the code, whoever accepted a change may not understand why it was made or
what it does, and nobody may understand how the code does it.

**What would prove it wrong:** more than one person on the team, including whoever directed or
approved #51 (Comprehension as a third dimension), understands why it was made, what it does
and when it fails, and how the code does it.

💬 **Questions, using #51 (Comprehension as a third dimension):**

| Layer | Ask | Does whoever directed or approved it understand it? How many people on the team do? |
|---|---|---|
| Intent | Why was the change made? | |
| Behavior | What does it do, when does it fail, and what do its tests prove? | |
| Implementation | How does the code do it? | |

**What each level needs:**
- Exploring: whoever directed or approved the change doesn't understand its intent or its
  behavior.
- Practicing: whoever directed or approved the change understands its intent and behavior.
  Implementation may be understood by one person or by none.
- Sharing: more than one person on the team understands every layer, implementation included.

## 🔍 Questions to explore

Where the bar for Sharing isn't met yet.

### Agent instructions kept up to date (signal 4)

**What we saw:** the files the agents take their instructions and settings from
(`.claude/settings.json`, `AGENTS.md`, `CLAUDE.md`) changed in 13 pull requests. All 13
changed them alongside other work, never on their own. One person wrote or approved all of
them.

**This team:** changed, by one person. Practicing needs a change in the 90 days. Sharing
needs a change, with two or more people writing or approving it.

**What it might mean:** instructions the team keeps changing, together, are part of how it
works. Kept by one person, they reflect one person's view of how the team works.

**What would prove it wrong:** others shape the instructions in ways GitHub doesn't record,
such as agreeing changes before one person makes them.

💬 **Question:** When did your agent instructions last change, and who decides what goes in
them?

## ✨ What's working

Where the bar for Sharing is met. Worth asking how each practice works. A practice is put
forward for other teams to learn from only once Comprehension has been set in conversation and
isn't Exploring.

### Human review of agent work (signal 1)

**What we saw:** a person approved all 11 pull requests from agent accounts before they were
merged. People also opened 19 pull requests that declare an agent's help, through a co-author
credit or a tool name. No one other than the author approved any of them before they were
merged. None of the 19 count for or against the team here: the author may have checked the
agent's work themselves, and GitHub can't show that.

**This team:** all 11. Practicing needs 50%, Sharing needs 90%.

**What it might mean:** agent work is read and approved by a person before it's merged.

**What would prove it wrong:** approvals recorded without anyone reading the change, given to
unblock a merge.

💬 **Question:** How does this practice help your team, and what advice would you give a team
just starting out with it?

### Agent changes pass their checks (signal 2)

**What we saw:** automated checks ran and passed before merging on 29 of the 30 pull
requests with declared AI involvement. The exception is #1 (v4 vision, README and decision
log), from before the checks existed.

**This team:** 29 of 30. Practicing needs 70%, Sharing needs 95%.

**What it might mean:** agent output is verified before it's merged.

**What would prove it wrong:** checks that pass without testing what matters.

💬 **Question:** How does this practice help your team, and what advice would you give a team
just starting out with it?

### Checks run on every change (signal 5a)

**What we saw:** automated checks ran before merging on 30 of 31 merged pull requests. The
exception is #1 (v4 vision, README and decision log).

**This team:** 30 of 31. Practicing needs 80%, Sharing needs 95%.

**What it might mean:** the team's rules are enforced by tooling, not left to memory.

**What would prove it wrong:** checks that run but aren't required, so a change could merge
without them.

💬 **Question:** How does this practice help your team, and what advice would you give a team
just starting out with it?

### Checks required before merging (signal 5b)

**What we saw:** before a change can be merged into the main line of code (`main`), one
automated check must pass: `test (3.11)`. A ruleset requires it. Aints can't see whether anyone
is allowed to merge without it. Aints shows the check's name but can't tell what it tests. This
is the repository's setting, so every team working in it shares this reading: it isn't each
team's own practice. It's the setting on the day of the scan, not over the 90 days.

**This team:** required. Practicing has no condition here; Sharing needs at least one check
required before merging.

**What it might mean:** no change reaches the main line of code without passing its checks.

**What would prove it wrong:** required checks that test little, or that admins routinely
bypass.

💬 **Question:** How does this practice help your team, and what advice would you give a team
just starting out with it?

### Changes arrive through pull requests (signal 5c)

**What we saw:** all 31 changes to the main line of code (`main`) in the 90 days arrived
through merged pull requests; none was pushed directly. Aints counts each update to `main` once,
a merged pull request or a push, however many commits it holds. This is the repository's
reading, so every team working in it shares it: it isn't each team's own practice.

**This team:** all 31. Practicing has no condition here; Sharing needs 95%.

**What it might mean:** every change is open to review before it joins the main line of code.

**What would prove it wrong:** pull requests opened and merged at once, with nobody else
looking.

💬 **Question:** How does this practice help your team, and what advice would you give a team
just starting out with it?

When changes were pushed directly, What we saw says how many, and the finding lists each one by
its last commit, never by who pushed:

> **Pushed directly, without a pull request:**
> - `1a2b3c4` Fix the release notes (December 3, 2026)
>
> If an account that pushed here is really automation, such as a release tool, list it as a
> machine account (`machine_accounts`) in the configuration. Its pushes are then shown
> separately and not counted.

Pushes by bots and other machine accounts are listed under their own heading, "Pushed by
automation, not counted". When the branch's history was rewritten, What we saw says when, and
the finding asks a neutral question. For example, for `jqlang/jq`'s force push: "💬 The main
line's history was rewritten on December 19. What was the rewrite for, and did anyone check
what it changed?"

### Changes arrive with tests (signal 6)

**What we saw:** all 13 merged pull requests that changed code also added or changed tests.

**This team:** all 13. Practicing needs 50%, Sharing needs 75%.

**What it might mean:** the team checks that new or changed behavior works, even when agents
write the code.

**What would prove it wrong:** test changes that don't actually test the change.

💬 **Question:** How does this practice help your team, and what advice would you give a team
just starting out with it?

## 🌫️ What this scan can't see

Unknown here, which isn't the same as absent.

- Agent work under a person's own account, when nothing in the commit says an agent helped.
  Figures about agent work count only the work that's declared.
- Machine accounts that look like people, unless they're in the configuration.
- Agent instructions and settings kept outside the repository.
- Understanding itself: it lives in people, so Comprehension is set only in conversation.

## 🚧 Not yet checked by this version

Part of the design, but not built yet. Not unknown, just not looked at.

Signals that count toward a level:
- Controls that stop agents weakening checks (signal 3)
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
- Agent apps: `chatgpt-codex-connector`, `claude`, `copilot-swe-agent`, `cursor` and
  `devin-ai-integration` (built in)
- Other bots: none

How AI involvement was declared: 11 pull requests came from an agent account, 30 had a
commit crediting an AI as co-author, and 2 named an AI tool in a commit's title (a pull
request can count more than once).

💬 Are there accounts here that are really automation? If so, add them to the configuration.

</details>

<details>
<summary>How teams were found</summary>

Aints takes teams from a roster the organization provides, then from GitHub team membership,
and otherwise reads the whole repository as one team.

CODEOWNERS shows who looks after which code, not who is on a team. This repository has no
CODEOWNERS file, so no owners are named.

💬 Who looks after the code changed in the 90 days?

</details>

<details>
<summary>People per area (signal 8)</summary>

`.claude/`, `.github/`, `config/`, `results/`, `scripts/`, `src/`, `tests/` and files at the
root: `robpurdie` in each.

</details>

<details>
<summary>Quick approvals (signal 10)</summary>

- **Which pull requests count:** a pull request counts here if a person approved it after its
  last change. A pull request whose latest approval by a person was of an earlier commit is in
  neither count; where GitHub doesn't record which commit was approved, one approved before
  its last change is in neither count. Agents, bots and deleted accounts never count.
- **What makes one quick:** it's a quick approval if it changed 200 lines or more (lines added
  plus lines removed, leaving out the files under "File patterns used"), the latest approval
  by a person came within 10 minutes of its last change, and no person other than its author
  commented. An approval of the final commit made before its first check started counts as 0
  minutes.
- **What counts as a comment:** one on lines of code, in the conversation, or in a review that
  commented or asked for changes. The text of an approval doesn't count as a comment.
- **What the clock measures:** the last change. The last change is when the first check
  started on the final commit, or, with no checks, the final commit's date.

Every time below is measured from the first check on the final commit.

- Quick approvals (9):
  - #51 (Comprehension as a third dimension): 732 lines, approved 2 minutes after the last
    change
  - and the others, one line each
- Approved before their last change, left out of both counts: none

</details>

<details>
<summary>How levels are determined</summary>

Each team gets a level on each of three dimensions: AI Delegation & Governance, Engineering
Practices and Comprehension. There's no overall level. Within each dimension, the lowest signal
sets the level. Comprehension is set only in conversation, and it never lowers the other two.
Unknown signals count neither way. While any signal that counts toward a dimension isn't built
yet, the highest level it shows is Practicing.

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

---

**Not part of the sample: when a conversation recorded levels.** With `--record`, each dimension's
recorded level is shown once, after the Comprehension section and before the findings. A changed
level always comes with the explanation recorded for it. What the scan reads now is added only when
it differs from what it read when the record was written:

> **Levels recorded in conversation (December 15, 2026):**
>
> - **AI Delegation & Governance:** changed from Practicing to Exploring. Agent changes are merged
>   before anyone on the team reviews them.
> - **Engineering Practices:** confirmed as Practicing. The scan now reads it as Exploring.

Comprehension's recorded level ends the Comprehension section:

> **Recorded in conversation (December 15, 2026):** Comprehension is Practicing. This version shows
> what was recorded, but doesn't use it to set the level.

What was recorded for each layer follows, leaving out anything left blank:

> **Layers recorded in conversation (December 15, 2026):**
>
> - **Intent:** whoever directed or approved the change understands it; more than one person on the
>   team understands it; the team's review covered it.
> - **Implementation:** whoever directed or approved the change doesn't understand it; nobody on the
>   team understands it; the team's review didn't cover it.

A record from before the layers asked only about people is shown as it was recorded, with a note:

> - **Implementation:** recorded as understood by agents; no more than one person understands it;
>   the team's review didn't cover it.
>
> Recorded before the record asked about whoever directed or approved the change, so whether they
> understand it isn't known. Only people's understanding counts toward Comprehension, not that of
> agents or written artifacts.

A record from before each dimension had its own level holds one outcome for the whole team, shown as
it was recorded
([decision 40](DECISIONS.md#40-a-level-outcome-for-each-dimension-and-how-older-records-are-read)):

> - **The team's level as a whole:** confirmed as Practicing. Recorded before each dimension had its
>   own level, so it isn't applied to either one.

---

**Not part of the sample: when a conversation answered an unknown.** For anything the scan couldn't
assess, the record asks whether the team meets the bar for Sharing (`meets_sharing`). With
`--record`, the answer is shown after the finding's question, as what the team said. It doesn't
change a level:

> **Recorded in conversation (December 15, 2026):** the team says it meets the bar for Sharing here.

> **Recorded in conversation (December 15, 2026):** the team says it doesn't meet the bar for Sharing
> here.

The finding's outcome comes first and the explanation after, if they were filled in. If the scan can
now assess what it couldn't, the line ends by saying so. A blank answer shows nothing:

> **Recorded in conversation (December 15, 2026):** confirmed. The team says it meets the bar for
> Sharing here. Every change runs the full test suite. Recorded when the scan couldn't assess this;
> it now reads it as Practicing.

---

**Not part of the sample: when a roster is provided.** The report then covers each of the roster's
teams that has merged pull requests
([decision 39](DECISIONS.md#39-how-a-roster-attributes-pull-requests-to-teams)). The opening line
becomes:

> **Where the teams came from:** a roster the organization provided.

Under the At a glance table, one line counts the pull requests in no team, and one names the teams
with none. Each appears only when there's something to say:

> **Not on the roster:** 7 merged pull requests whose person isn't on the roster, and 2 agent pull
> requests where no person could be found.
>
> On the roster, with no merged pull requests here: Search.

After the teams, a section gives the details. It has no levels or findings, and it never gives a
count for one person:

> ## Not on the roster
>
> These merged pull requests aren't part of any team in this report, so they have no levels or
> findings.
>
> **People who aren't on the roster.** 7 merged pull requests came through people not on it. To
> count this work toward a team, add these logins to the roster: `octo-dee`, `octo-eli`.
>
> **Agent pull requests where no person could be found.** 2 agent pull requests: #40 (Add search),
> #41. No co-author, assignee or approval pointed to one team. Reviews couldn't be read on 1 of
> them, so who approved those is unknown. 💬 Who directed this work, and who checked it before it
> was merged?
