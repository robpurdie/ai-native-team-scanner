# Signals: What Aints Looks For, and Why

> **Status:** This is the v4 design. The v4 preview (`python -m scanner.v4`) builds "Before any
> signal" and signals 1, 2, 4, 5a, 5b, 5c, 6, 8 and 10, with signals 8 and 10 raising
> Comprehension questions only; the other signals aren't built yet, and the main scanner still
> runs the v3 signals. The reasoning behind each choice is in [DECISIONS.md](DECISIONS.md), cited below by
> number (for example, "decision 9").

Aints reads the evidence teams leave in their GitHub repositories. This document lists every
signal it looks for, what each one might mean, and how that reading could be wrong.

A signal never settles anything on its own. Each one is an **observation** plus a **hypothesis**
about what it might mean. The hypothesis is tested in conversation with the team, and the model
changes when it's wrong (decision 22). How signals combine into a level, and how conversations
are recorded, is in [METHODOLOGY.md](METHODOLOGY.md). The levels themselves are described in the
[Maturity Model](MATURITY_MODEL.md).

## How to read a signal

Every signal below has a plain name and the same seven parts:

- **Plain name:** what the report calls the signal, in words a reader outside engineering can
  follow. The heading keeps the signal's original name, which the scanner cites
- **What Aints observes:** the fact it reads from the repository
- **Hypothesis:** what that fact might mean. It's a guess to be tested, not a conclusion
- **Why we think it's worth testing:** the reason the hypothesis is worth testing, and what kind of
  reason it is: a cited source, our experience, reasoning, or an assumption. A decision number is a
  cross-reference, not a reason
- **What would prove it wrong:** what a team could show that would disprove it
- **Question for the conversation:** where the conversation starts, with the observation, not the
  hypothesis
- **Starting threshold:** the value at which the signal counts toward a level, or raises a
  question. Every threshold is a starting hypothesis, untested against real teams, and calibrated
  for each organization (decision 21)
- **Can read access see it?** *Yes*, *Partly* or *No*. Anything Aints can't see with the access
  it has is reported as **unknown**, never as absent (decision 10)

Some signals count toward a level. Others only **raise a question**: they put something into the
conversation and never count for or against a team.

Each signal that counts toward a level has two more parts, for when a team meets its Sharing
value. Good news is a hypothesis too, and a practice can look healthy without being healthy:

- **When it meets Sharing:** what meeting the Sharing value might mean
- **What would prove it wrong, when it looks healthy:** how the practice could look healthy
  without being healthy

When a signal meets its Sharing value, the report asks the spotlight question in
[METHODOLOGY.md](METHODOLOGY.md#where-to-start-the-conversation) in place of the signal's own
question (decision 2).

Levels are **Exploring**, **Practicing** and **Sharing**. A threshold written "Practicing / Sharing"
gives the starting value for each. A team that doesn't meet the Practicing value on a signal is
Exploring on it.

### Terms used here

- **Pull request (PR):** a proposed change, opened for others to see and review before it joins
  the main line of code. Aints looks at PRs, not individual commits (decision 16).
- **Merged:** a PR whose change has been accepted into the main line of code.
- **Default branch:** that main line of code.
- **Review / approval:** a person reading a PR and recording on GitHub that they've reviewed or
  approved it.
- **CI (continuous integration) and checks:** automated jobs, such as running the tests, that run
  on every change and report pass or fail.
- **Required checks, branch protection and rulesets:** GitHub settings that stop a change from
  being merged until checks pass or someone approves it.
- **CODEOWNERS:** a file in the repository that names which people or teams own which parts of
  the code.
- **Bot:** an automated account, such as a dependency updater or an agent with its own account.
  Bots are never counted as people (decision 16).
- **Agent account:** an account that an AI agent works under, separate from any person's account.
- **Co-author trailer:** a line at the end of a commit message, often written by the AI tool
  itself, naming it as a co-author.
- **Agent-involved PR:** a merged PR with declared AI involvement: authored by an agent account,
  linked to an issue assigned to an agent, or containing a commit with an AI co-author trailer or
  an AI tool name in its subject (decision 8).
- **Window:** the 90 days Aints looks at, recomputed monthly (decision 20). Rates are over the
  team's merged PRs in the window.

---

## Before any signal: who and what is assessed

### Team grouping

- **What Aints observes:** which team each PR belongs to, and who looks after the code it
  changes. A team is a group of people, taken from a roster the organization provides, then from
  GitHub team membership, and otherwise the repository as a whole; each PR belongs to the team of
  its author or, for agent work, of the person who directed or approved it (decision 38). Who
  looks after the code comes from CODEOWNERS files, which show ownership, not who is on a team.
  One repository can hold many teams, and one team can work in many repositories.
- **Hypothesis:** where ownership isn't declared, or names a team that no longer works on that
  code, nobody is clearly responsible for it.
- **Why we think it's worth testing:** *In our experience,* in large organizations, ownership
  records drift as teams reorganize.
- **What would prove it wrong:** ownership is clear and agreed, and recorded somewhere other than
  GitHub.
- **Question for the conversation:** "Some of the code changed in the N days has no named owner.
  Who looks after it?" When the repository has no CODEOWNERS file, so none of the code has a
  named owner, it asks instead: "Who looks after the code changed in the N days?" N is the
  scan's window length. When a roster is used and an agent's PRs name no person whose team they
  could count toward, it asks: "Who directed this work, and who checked it before it was merged?"
- **Starting threshold:** raises a question (a finding about ownership) when more than 20% of the
  files changed in the window match no CODEOWNERS rule, or when no member of a named owning team
  wrote or reviewed a PR touching its code in the window.
- **Can read access see it?** *Partly.* CODEOWNERS files: yes. A roster: yes, when the
  organization provides one. GitHub team membership needs permission to read the organization's
  members; without it or a roster, Aints reports on the repository as a whole and says so. The
  person behind an agent's PR: only when a co-author credit that contains a GitHub login, an
  assignee or an approval names one (decision 39).

### People and bots

- **What Aints observes:** whether each account is a person or a bot. A bot is an account GitHub
  marks as a bot, or whose name ends in `[bot]`, plus any machine accounts the organization lists.
- **Hypothesis:** counting bots as people distorts every measure of who reviews and owns the work.
- **Why we think it's worth testing:** *Reasoning.* A bot isn't a person, and v3 counted bot
  accounts as people with no AI use (see decision 16).
- **What would prove it wrong:** nothing here is a judgment about a team; this is a definition.
  It's wrong if it misclassifies an account, which the team can correct.
- **Question for the conversation:** "Are there accounts here that are really automation?"
- **Starting threshold:** none; this is a definition.
- **Can read access see it?** *Yes* for accounts GitHub marks as bots. Machine accounts that look
  like people need the organization's list.
- **Agents and other automation:** the organization's list names two kinds of machine account.
  **Agent accounts** are accounts AI agents work under: never people, and their PRs are
  agent-involved. **Other machine accounts** are automation such as release tools: never people,
  and not agent work. Aints also recognizes a short built-in list of known agent accounts, such as
  GitHub's Copilot coding agent. An agent account missing from both lists is counted as a person,
  so every report lists who it counted as people, by name.
- **Agent apps:** some agents open a PR for the person who asked, who becomes its author, and GitHub
  records which app opened it. A PR a listed agent app opened is agent-involved, and its author
  still counts as a person (decision 43). Aints recognizes five agent apps by their GitHub slug,
  and the organization can list more. Any other app, such as a release or stacked-PR tool, isn't
  agent work. When Aints can't check which app opened a PR, the report says how many it couldn't
  check.
- **Copilot's PRs, observed December 21, 2026:** in public repositories, most Copilot coding agent
  PRs created since late October 2026 are authored by the person who asked, not by Copilot. On
  these PRs, the co-author trailer and the app that opened them (`copilot-swe-agent`) make them
  agent-involved, and their author counts as a person. Older PRs keep
  Copilot as their author, an agent account. The evidence is in
  [#36](https://github.com/robpurdie/ai-native-team-scanner/issues/36#issuecomment-7913528564).

### Enough data

- **What Aints observes:** the number of merged PRs owned by the team in the window.
- **Hypothesis:** below a minimum, there's too little work to read any pattern from.
- **Why we think it's worth testing:** *Reasoning.* PRs are the unit of analysis, so PR volume says
  whether there's enough to look at. The number of people doesn't: one person working with agents is
  a legitimate team (see decision 18).
- **What would prove it wrong:** teams below the threshold whose patterns turn out to be clear
  and stable, or teams above it whose readings keep being disproved in conversation.
- **Question for the conversation:** "Not much of your work shows up here. Where does it happen?"
- **Starting threshold:** at least **10 merged PRs** in the window. Fewer, and the team is
  reported as "not enough data", with no level.
- **Open question: pull requests from bots.** PRs opened by bots that aren't agents, such as
  dependency updates, are left out of the 10-PR minimum and out of every signal's rates, and the
  report gives their number separately. The docs didn't settle this; it's the starting choice,
  to be tested. It would be wrong if teams review and shape their bot PRs as closely as their own
  work, so that leaving them out hides real practice.
- **Can read access see it?** *Yes.*

### Declared AI involvement

- **What Aints observes:** PRs authored by agent accounts, PRs a listed agent app opened for a
  person, issues assigned to agents, AI co-author trailers, and AI tool names in commit subjects
  (decisions 8 and 43). Nothing else counts: Aints never
  guesses at AI use from writing style, such as long commit messages, bullet points or large
  changes.
- **Hypothesis:** where a team declares AI involvement, Aints knows which work to look at when
  asking how agent work is governed.
- **Why we think it's worth testing:** *Reasoning.* Each of these is a declaration by the team or
  its tools, not a guess.
- **What would prove it wrong:** declared involvement that doesn't match how the team actually
  works (for example, a trailer added to every commit by default).
- **Question for the conversation:** "How does your team work with agents day to day, and how
  much of that shows up in the repository?"
- **Starting threshold:** at least **5 agent-involved PRs** in the window, and Aints assesses the
  AI Delegation & Governance dimension. Fewer, and that dimension is reported as **unknown, not
  low**. The level then rests on Engineering Practices, is marked provisional, and the gap is
  raised in conversation (decision 9). Aints doesn't mark a team down for which tool it uses:
  agents used in an editor, under a person's own account, often leave no trace at all.
- **Can read access see it?** *Yes*, for what is declared. Agent work done under a person's
  account with no trailer can't be seen, which is why the fallback is unknown.

---

## AI Delegation & Governance

How a team governs the work it hands to agents: whether agent output is reviewed, verified and
protected from weakening its own checks, and whether the agent configuration is maintained
(decision 7). Declared AI involvement shows where to look; it doesn't count toward the level by
itself.

When this dimension is unknown, Aints still reports the controls and configuration it can see
(signals 3 and 4). The dimension's level stays unknown.

### 1. Human review of agent work

- **Plain name:** Human review of agent work
- **What Aints observes:** for agents' PRs, whether a person approved the PR before it was
  merged. Agents' PRs are those authored by an agent account, and those a listed agent app opened
  for a person, where someone else could approve them (decision 43). In detail:
  - **Whose approval counts:** a person's, never an agent's, a bot's or a deleted account's. It
    counts only if it still stood at the merge: a person who later asked for changes before the
    merge has withdrawn their approval, unless they approved again. A comment doesn't withdraw
    it, and one person's request for changes doesn't withdraw another person's approval. A
    dismissed approval doesn't count.
  - **Changed after the approval:** an approval counts even if the PR changed after it. The
    report says how many approved PRs changed after their last approval, and lists them. They
    still count because a routine update from the main line of code looks the same as a new
    change. This is a known limit, to revisit when the thresholds are calibrated with real teams.
    It's decided as signal 10 decides it: by the commit GitHub records the approval was made on,
    and only when GitHub doesn't record it, by the approval's time and the last change. When
    neither is known, the report says Aints can't tell.
  - **PRs an agent app opened for a person:** the person who asked can't approve them, so they
    count only where someone else could. With a roster, someone else is listed on the author's
    team. Without one, someone other than the author approved a merged PR in the window, and
    GitHub marks them as the repository's owner, a member of its organization or a collaborator:
    anyone can leave an approving review on a public repository. The report says which basis it
    used, and gives agent-account PRs and app PRs as separate counts.
- **Hypothesis:** agent output that a person approves before it's merged is being governed;
  agent output merged without a person's approval is not.
- **Why we think it's worth testing:** *Reasoning.* Agents can't be accountable for what they ship;
  people can (see decision 30). We also believe review is how understanding spreads across a team.
- **What would prove it wrong:** review happening in a way GitHub doesn't record, such as pairing
  on the change, or reviewing the agent's plan before it wrote any code.
- **Question for the conversation:** "Here are agent PRs that merged without a recorded approval.
  How did someone check them?" When the signal is unknown, there are no PRs to show, so it asks
  instead: "When an agent writes a change, what happens before it's merged?"
- **When it meets Sharing:** Agent work is read and approved by a person before it's merged.
- **What would prove it wrong, when it looks healthy:** Approvals recorded without anyone
  reading the change, given to unblock a merge.
- **Starting threshold:** Practicing **50%** / Sharing **90%** of agents' PRs approved by a
  person.
  - When agents work under a person's account (their involvement declared only by trailers or
    tool names), GitHub can't tell the agent's work from the person's approval. Those PRs are
    reported as **unknown, not low**. A person working with agents is a legitimate team
    (decision 18), and isn't marked down for it.
  - PRs an agent app opened for a person, where no one else could approve them, don't count
    either. The report says so, and a person working alone with agents stays **unknown, not
    low**.
  - With fewer than 5 agents' PRs in the window, agent-account and app PRs together, or reviews
    that can't be read on any of them, this signal is unknown. It counts agents' PRs, not every
    agent-involved PR, so it can be unknown while signal 2 is assessed. When Aints can't check
    which app opened some PRs, it counts the ones it could identify and says how many it couldn't
    check; that never makes the signal unknown by itself. The dimension rests on its other signals, is
    marked provisional, and the gap is raised in conversation.
  - Approvals by a second person on PRs opened under a person's account are reported as an
    observation, but don't count toward the threshold: the author may have checked the agent's
    work themselves, and GitHub can't show that.
- **Can read access see it?** *Yes* for PRs from agent accounts, and for PRs an agent app opened
  when GitHub's list of issues and pull requests can be read. *No* for other agent work under a
  person's account: reported as unknown.

### 2. Verification of agent work

- **Plain name:** Agent changes pass their checks
- **What Aints observes:** for agent-involved PRs, whether automated checks ran on the final
  version of the change and passed before it was merged.
- **Hypothesis:** agent output that passes automated checks before merging is being verified;
  output merged with checks failing or not run is not.
- **Why we think it's worth testing:** *We believe* agents produce changes faster than people can
  check every line by hand, so automated checks are how a team keeps up (see decision 13).
- **What would prove it wrong:** verification that happens outside GitHub, such as a separate
  test system that doesn't report back to the PR.
- **Question for the conversation:** "These agent PRs merged without checks passing. What
  happened there?"
- **When it meets Sharing:** Agent output is verified before it's merged.
- **What would prove it wrong, when it looks healthy:** Checks that pass without testing what
  matters.
- **Starting threshold:** Practicing **70%** / Sharing **95%** of agent-involved PRs.
- **Can read access see it?** *Yes*, with permission to read checks and commit statuses.
  Without it, unknown.

### 3. Controls that stop agents weakening checks

- **Plain name:** Controls that stop agents weakening checks
- **What Aints observes:** whether any of these controls are in place:
  - code owners named for the tests and the CI configuration, so changing them needs that owner's
    approval
  - a coverage threshold (the share of code the tests must exercise) in committed configuration,
    that wasn't lowered in the window
  - an automated check that fails when tests are removed or skipped
  - committed agent settings that make an agent ask before editing tests or CI configuration

  It also looks at what happened: PRs in the window that weakened tests (see signal 7), and
  whether a person approved each one.
- **Hypothesis:** where tooling stops agents from weakening tests without a person's approval,
  passing tests mean something. Where it doesn't, an agent asked to make a change pass can make
  the tests pass instead.
- **Why we think it's worth testing:** *Reasoning.* Verification only means something if the work
  being checked can't change the check (see decision 14). Tests sometimes need to change; agents
  never get to decide that alone.
- **What would prove it wrong:** tests weakened only with a person's explicit agreement, by a
  route Aints can't see, such as an agreement recorded outside GitHub.
- **Question for the conversation:** "If an agent deleted a failing test to get a change through,
  what would stop it?"
- **When it meets Sharing:** Passing tests mean something: agents can't weaken them without a
  person agreeing.
- **What would prove it wrong, when it looks healthy:** Controls in place but routinely
  bypassed, such as an owner who approves every change to tests without reading it.
- **Starting threshold:**
  - Practicing: **at least one** of the controls above is in place.
  - Sharing: changing tests or CI configuration **needs a person's explicit approval, enforced by
    tooling**, and **no PR in the window weakened tests without a person approving it**.
- **Can read access see it?** *Partly.* CODEOWNERS, coverage configuration and its history, CI
  configuration and committed agent settings: yes. Whether code-owner approval is *required*:
  yes if set by rulesets; branch protection settings need admin access, so otherwise unknown.
  Agent settings that aren't committed: unknown.

### 4. Agent configuration maintained

- **Plain name:** Agent instructions kept up to date
- **What Aints observes:** changes in the window to the configuration agents work from: instruction
  files (such as `AGENTS.md` or `CLAUDE.md`), agent settings and skills, and how many people wrote
  or approved those changes.
- **Hypothesis:** configuration the team keeps changing, together, is part of how it works.
  Configuration nobody has touched is likely drifting from how the team works now.
- **Why we think it's worth testing:** *Source and belief.* Having a configuration file says little:
  tools now generate one with a single command. For example, Claude Code's `/init` generates a
  starting `CLAUDE.md` ([Anthropic's Claude Code docs](https://code.claude.com/docs/en/memory), a
  vendor source). We believe keeping it current is the practice (see decisions 13 and 15).
- **What would prove it wrong:** configuration that is stable because it's still right, confirmed
  by the team.
- **Question for the conversation:** "When did your agent instructions last change, and who
  decides what goes in them?"
- **When one person keeps it:** where the configuration changed in the window, but one person
  wrote or approved every change.
  - **Hypothesis:** Instructions the team keeps changing, together, are part of how it works.
    Kept by one person, they reflect one person's view of how the team works.
  - **What would prove it wrong:** Others shape the instructions in ways GitHub doesn't record,
    such as agreeing changes before one person makes them.
- **When it meets Sharing:** The team keeps its agent instructions current, together, as part
  of how it works.
- **What would prove it wrong, when it looks healthy:** Changes that touch the files in
  passing, while the instructions that matter go stale.
- **Starting threshold:** Practicing: changed **at least once** in the window. Sharing: changed in
  the window, with **at least two people** writing or approving those changes.
- **Can read access see it?** *Partly.* Committed configuration: yes. Configuration kept outside
  the repository: unknown.

---

## Engineering Practices

The discipline that makes delegation safe. Signals 5 to 7 count toward a level. Signal 11 raises
questions only.

### 5. Discipline built into tooling

- **Plain name:** one for each of its three parts:
  - a: Checks run on every change
  - b: Checks required before merging
  - c: Changes arrive through pull requests
- **What Aints observes:** three things:
  - **a.** whether CI ran on each merged PR
  - **b.** whether GitHub's settings require checks to pass before a change is merged into the
    default branch: status checks or workflows a ruleset requires, or the checks branch protection
    requires. Any required check counts; Aints shows each one's name but can't tell what it tests
    (decision 41). This is the repository's setting, shared by every team in it, as it stands on
    the day of the scan
  - **c.** whether changes reach the default branch through PRs, rather than being pushed
    directly. Each update to the branch in the window counts once, a merged PR or a push,
    however many commits it holds, from GitHub's record of changes to the branch. Pushes by
    bots and other machine accounts are listed but not counted, and rewrites of the branch's
    history count neither way (decision 42). Like 5b, it's the repository's reading, shared by
    every team in it
- **Hypothesis:** a team whose rules are enforced by tooling keeps them; a team whose rules live
  only in documents drifts from them, however good its intentions.
- **Why we think it's worth testing:** *In our experience,* well-intentioned teams drift from their
  own working agreements, and agents often ignore them. Instruction files are requests, not rules;
  enforcement is how a team keeps its promises to itself (see decision 13).
- **What would prove it wrong:** a team that holds to its practices consistently with no enforcement
  in place.
- **Question for the conversation:** "Which of your team's rules would stop a change, and which
  rely on people remembering?"
- **When it meets Sharing:**
  - a: The team's rules are enforced by tooling, not left to memory.
  - b: No change reaches the main line of code without passing its checks.
  - c: Every change is open to review before it joins the main line of code.
- **What would prove it wrong, when it looks healthy:**
  - a: Checks that run but aren't required, so a change could merge without them.
  - b: Required checks that test little, or that admins routinely bypass.
  - c: Pull requests opened and merged at once, with nobody else looking.
- **Starting threshold:**
  - a: Practicing **80%** / Sharing **95%** of merged PRs had CI run.
  - b: Practicing: no condition, so a branch that requires no check is Practicing on 5b, never
    Exploring. Sharing: at least **one** check required (decision 41).
  - c: for Sharing, at least **95%** of changes on the default branch arrived through a merged PR.
- **Can read access see it?** a: *Yes*, with permission to read checks. b: *Partly*. In
  our observation on December 21, 2026, on public repositories, read access shows every ruleset's
  rules for the branch, including rulesets set for a whole organization or enterprise, and the
  checks branch protection requires, with whether it exempts administrators. It doesn't show who
  may merge without a ruleset's checks, or checks enforced by tools outside GitHub's settings.
  Private repositories weren't tested. Anything the scan can't read is unknown, and so is a
  ruleset rule that could block a merge on an automated result but isn't counted yet, such as code
  scanning (decision 41). c: *Partly*. In our observation on December 22, 2026, on public
  repositories, read access shows GitHub's record of each update to the branch, with when it
  happened and whether it was a PR merge or a push. Its oldest entries were from March 2023, so
  a window reaching further back, or a branch renamed in the window, reads as unknown. Whether a
  change pushed directly was reviewed somewhere else is unknown. Private repositories weren't
  tested. Committed hook configuration (checks that run on a
  developer's machine before a change is saved or shared) is visible; whether those hooks are
  installed on people's machines is unknown.

### 6. Changes arrive with tests

- **Plain name:** Changes arrive with tests
- **What Aints observes:** the share of merged PRs that change code and also add or change tests.
  PRs that change only documentation or configuration aren't counted.
- **Hypothesis:** a team whose changes arrive with tests is checking that new or changed behavior
  works.
- **Why we think it's worth testing:** *In our experience in this repository,* agents generate test
  files freely, so v3's count of how many files were test files stopped meaning much. *Reasoning:*
  whether each change arrives with tests is closer to the practice (see decision 16).
- **What would prove it wrong:** changes that legitimately need no new tests, such as restructuring
  code without changing what it does, while existing tests already cover it. Or test changes that
  don't actually test the change.
- **Question for the conversation:** "Here are changes that arrived without tests. How did you
  know they worked?"
- **When it meets Sharing:** The team checks that new or changed behavior works, even when
  agents write the code.
- **What would prove it wrong, when it looks healthy:** Test changes that don't actually test
  the change.
- **Starting threshold:** Practicing **50%** / Sharing **75%** of code-changing PRs.
- **Can read access see it?** *Yes*, that tests changed alongside code. Whether the tests
  actually *cover* the change isn't visible, unless a coverage report is posted to the PR as a
  check.

### 7. Tests weakened alongside code

- **Plain name:** Tests weakened alongside code
- **What Aints observes:** PRs that change code and, in the same PR, delete tests, mark tests to be
  skipped, remove assertions (the lines in a test that check a result), or lower a coverage
  threshold.
- **Hypothesis:** a change that weakens tests while changing code may have made the tests pass
  instead of making the code work. This is a warning sign, not a verdict.
- **Why we think it's worth testing:** *Reasoning.* An agent asked to make a change pass can make
  the tests pass instead, by weakening them (see decision 14).
- **What would prove it wrong:** a person decided the tests should change, and can say why, for
  example because the behavior they tested was intentionally removed.
- **Question for the conversation:** "This PR removed tests while changing the code they tested.
  Who decided that, and why?"
- **When it meets Sharing:** Tests change only when a person decides they should.
- **What would prove it wrong, when it looks healthy:** Tests weakened in ways the scan can't
  detect, such as loosened assertions, or approved without anyone asking why.
- **Starting threshold:** each occurrence raises a question. For Sharing, **none** in the window
  merged without a person approving it (shared with signal 3).
- **Can read access see it?** *Yes* for deleted and skipped tests, removed assertions and lowered
  thresholds. *Loosened* assertions, such as a check made less strict, mostly can't be detected,
  and Aints doesn't claim to.

### A signal that raises questions only

This one never counts toward a level. It puts a question into the conversation. The Sharing
level describes context kept current; whether a team keeps it current is confirmed in
conversation, not by this threshold.

### 11. Context kept current

- **Plain name:** Context kept current
- **What Aints observes:** changes in the window to the documentation people and agents work from:
  README files, other docs, architecture notes and decision records.
- **Hypothesis:** documentation nobody has updated while the code kept changing is likely out of
  date, and agents working from it will be misled.
- **Why we think it's worth testing:** *Source and belief.* Agents start most sessions with no
  memory and work only from what they're given ([Osmani](https://addyosmani.com/blog/intent-debt/)).
  We believe whether the team keeps that context current matters more than whether it exists (see
  decision 15).
- **What would prove it wrong:** documentation that's still accurate, or context kept outside the
  repository, such as in a wiki.
- **Question for the conversation:** "Your code changed a lot this quarter and your docs didn't.
  Where does the team keep what it knows?"
- **Starting threshold:** raises a question when **no** documentation changed in the window while
  code did.
- **Can read access see it?** *Yes* for documentation in the repository. Wikis and documents
  kept elsewhere: unknown.

---

## Comprehension

Comprehension is the third dimension: whether the team still understands and owns what it ships,
in three layers, intent, behavior and implementation, as the
[Maturity Model](MATURITY_MODEL.md#comprehension) describes (decisions 32 and 34). A repository
can't show understanding, only the conditions for it and warning signs that it's missing; the
signals below look for those. So **these signals never count toward a level, and the scanner never
sets a Comprehension level**: it stays unknown until the conversation. How the coach runs it and
records the level is in [METHODOLOGY.md](METHODOLOGY.md#comprehension).

### 8. Ownership spread

- **Plain name:** People per area
- **What Aints observes:** for each area of code changed in the window, how many different people
  wrote or reviewed changes there. An area is a path named in CODEOWNERS, or a top-level folder
  where there's no CODEOWNERS file. Agents and bots don't count.
- **Hypothesis:** an area that only one person has worked on depends on that person; if they
  leave, nobody understands it.
- **Why we think it's worth testing:** *Reasoning.* One person directing many agents can build a
  great deal; ownership with a single person is fragile (see decision 12: "one builder is fine; one
  owner isn't").
- **What would prove it wrong:** others understand the area through work GitHub doesn't record,
  such as pairing, walkthroughs or shared design sessions.
- **Question for the conversation:** "If the one person who's worked on this area in the N days
  were away, who would pick it up?" N is the scan's window length.
- **Starting threshold:** raises the question when fewer than **80%** of areas changed in the
  window have **two or more people**.
- **Can read access see it?** *Yes.*

### 9. Changes small enough to understand

- **Plain name:** Changes small enough to understand
- **What Aints observes:** how many lines each merged PR changes, leaving out generated files,
  dependency lock files and copied third-party code.
- **Hypothesis:** large changes are hard to review well, so problems and misunderstandings get
  through.
- **Why we think it's worth testing:** *Source (vendor).* A code review study by SmartBear, a vendor
  of code review tools, recommends reviewing no more than 200 to 400 lines at a time, finding that
  the ability to spot defects falls beyond 400
  ([SmartBear](https://smartbear.com/learn/code-review/best-practices-for-peer-code-review/)).
- **What would prove it wrong:** large changes that are mechanical (a rename across many files),
  or that were reviewed in smaller pieces before being combined.
- **Question for the conversation:** "Your typical change is large. How do reviewers get through
  them?"
- **Starting threshold:** raises a question when the median PR changes more than **400 lines**,
  or more than **20%** of PRs change more than 400 lines.
- **Can read access see it?** *Yes.*

### 10. Review depth relative to size

- **Plain name:** Review depth relative to size
- **What Aints observes:** "quick approvals": merged PRs of 200 lines or more, approved by a
  person within 10 minutes of their last change, with no comments from people. In detail:
  - **Reviewed PRs:** merged PRs with at least one approval from a person before the merge.
    Approvals from bots, agent accounts or deleted accounts don't count. The share of quick
    approvals is out of these.
  - **Approved before the last change:** a PR whose latest approval from a person came before
    its last change is neither a quick approval nor a reviewed PR, and is left out of both
    counts. Its final version had no fresh approval, which is signal 1's question. The report
    lists these PRs separately. GitHub records which commit each review was made on, and that
    decides it: an approval of an earlier commit came before the last change, and an approval
    of the PR's final commit is fresh. Only when GitHub doesn't record the review's commit are
    the approval's time and the last change compared.
  - **Which approval:** the latest approval from a person before the merge. Exactly 10 minutes
    after the last change still counts as within 10 minutes.
  - **Comments:** a comment counts only if a person other than the PR's author wrote it before
    the merge, never a bot or an agent account. It counts wherever it is: on a line of code
    (even one submitted with the approval), in the PR's conversation, or as a review that
    comments or asks for changes. The text attached to an approving review doesn't count: the
    approval is the sign-off, not the review. A dismissed review doesn't count either, because
    GitHub no longer shows what it was.
  - **The last change:** when the first check started on the PR's final commit, by GitHub's
    own clock. With no checks, the final commit's date, which the machine or agent that made
    it sets. The minutes to an approval are counted from there. An approval of the final
    commit made before its first check started (because the check waited in a queue, or the
    approval was very fast) counts as 0 minutes. A check that waited in a queue can still make
    a later approval look quicker than it was, and a commit made long before it was pushed
    makes it look slower. Updating a PR from the main line of code restarts the clock.
  - **Lines:** lines added plus lines removed, leaving out generated files, dependency lock
    files and copied third-party code (the report lists the patterns, and a team can add its
    own). Signal 9 counts lines the same way.
  - **Unknown, never "no comments":** a PR whose reviews, comments, line counts or last change
    couldn't be read, where it matters, makes the signal unknown.
- **Hypothesis:** a large change approved within minutes, without comment, may not have been
  read closely.
- **Why we think it's worth testing:** *In our experience in this repository,* once agents wrote the
  commit messages, v3's reading of well-formed commit messages as a sign that people were reviewing
  the work stopped being true (see decision 16). *Reasoning:* how long review takes, relative to the
  size of a change, is closer to the practice.
- **What would prove it wrong:** the change was reviewed another way. **Teams that pair or mob
  (work on a change together, live) can leave no review comments at all**, because the review
  happened while the code was written. That's why this signal is a question, never a condition.
- **Question for the conversation:** "Many of your large changes were approved within minutes
  of their last change, without comment. How were they reviewed?"
- **Starting threshold:** raises a question when more than **30%** of reviewed PRs are quick
  approvals.
- **Can read access see it?** *Partly.* Approvals, comments and line counts: yes. Review that
  happens live, such as pairing, mobbing or a walkthrough, leaves no trace.

### 12. Rework of agent changes

- **Plain name:** Rework of agent changes
- **What Aints observes:** agent-involved PRs that were reverted (undone), or had more than half of
  their changed lines rewritten by another PR, within 30 days of merging.
- **Hypothesis:** agent changes that are quickly undone or rewritten may not have been understood
  when they were accepted.
- **Why we think it's worth testing:** *Source and belief.* We believe agents produce code faster
  than people can understand it, and the gap can grow unnoticed. This gap is sometimes called
  *comprehension debt*. One study by researchers at Anthropic, an AI vendor, found developers
  learning a library with AI help scored lower on a quiz about it, but it covered one short
  session, not teams over time (see
  [VISION.md](VISION.md#comprehension-matters-most-so-it-should-be-most-visible)).
  Over time, this signal also tests decision 34: if changes approved on review of behavior alone are
  reworked no more often than changes whose implementation a person understood, requiring
  implementation for Sharing is stricter than ownership needs. GitHub can't tell which layer a
  review covered, so that comparison comes from the conversation records, which do (see
  [METHODOLOGY.md](METHODOLOGY.md#calibrating-the-model)).
- **What would prove it wrong:** rework that was planned, such as a quick first version replaced on
  purpose, or a change undone because what was needed changed.
- **Question for the conversation:** "These agent changes were rewritten within a month. What
  did you learn when you rewrote them?"
- **Starting threshold:** raises the question when more than **10%** of agent-involved PRs are
  reworked within 30 days.
- **Can read access see it?** *Yes.*

### 13. Intent written down

- **Plain name:** Intent written down
- **What Aints observes:** the share of merged PRs linked to an issue, or referring to a spec, plan
  or decision record.
- **Hypothesis:** a team that writes down what it intends before or alongside the change has the
  conditions for understanding it.
- **Why we think it's worth testing:** *We believe* written intent (goals, constraints, reasons) is
  how people and agents pick up the reasoning behind the code (see decision 4). *Reasoning:* an
  agent can write a spec as easily as code, so a spec shows that intent was written down, not that
  the team understands it (see decision 11).
- **What would prove it wrong:** intent recorded somewhere Aints can't see, such as a ticketing
  system the PR doesn't link to; or a team that can explain its changes without any of it.
- **Question for the conversation:** "Where does the reasoning behind a change get written down?"
- **Starting threshold:** raises the question when fewer than **50%** of merged PRs are linked to
  written intent.
- **Can read access see it?** *Yes* for links GitHub records or the PR states. Trackers outside
  GitHub: only if the PR links to them.

---

## System signals

Following Deming, we assume most of what Aints sees is the system teams work in, not the teams
themselves. Patterns common across teams are **system findings**, reported to whoever can change
the system, not to the coach as findings about teams (decisions 24 and 25). Here, "common" means
the pattern holds for at least **50%** of teams in scope.

### S1. Private by default

- **Plain name:** Private by default
- **What Aints observes:** the share of repositories in scope that are private, as opposed to
  visible across the organization or public.
- **Hypothesis:** a restriction that some code genuinely needs has become the default for all of
  it, which makes it harder for teams to see and share each other's practices.
- **Why we think it's worth testing:** *In our experience,* sensitive cases easily become a blanket
  reason (see decision 25 and [VISION.md](VISION.md#when-exceptions-become-defaults)).
- **What would prove it wrong:** most of the code genuinely needs restriction, for reasons of data,
  security or regulation.
- **Question for the conversation:** "Almost every repository here is private. Which ones need
  to be?"
- **Starting threshold:** raised as a system finding when at least **90%** of repositories in
  scope are private.
- **Can read access see it?** *Yes.*

### S2. Shared release windows and change freezes

- **Plain name:** Shared release windows and change freezes
- **What Aints observes:** when teams merge and deploy: periods when many teams merge nothing at
  the same time, and teams that deploy only in the same recurring windows.
- **Hypothesis:** teams are following a release window or change freeze that was set for others
  and doesn't apply to them. If so, whatever speed agents add waits in a queue.
- **Why we think it's worth testing:** *Reasoning,* from the theory of constraints (Goldratt, *The
  Goal*, 1984): if a team can release only monthly, work that agents finish sooner waits in a queue,
  so the window caps whatever speed AI adds (see decision 25).
- **What would prove it wrong:** the teams really do depend on the shared release, or their quiet
  periods have their own reasons, such as holidays.
- **Question for the conversation:** "You deploy monthly, but nothing you own depends on the shared
  release. What's the thinking there?"
- **Starting threshold:** raised as a system finding when it's common across teams for there to be
  no merges in the same period of at least **5 working days**, or deployments only in the same
  recurring window for at least **3 cycles**.
- **Can read access see it?** *Partly.* Merges, and deployments and releases recorded in GitHub:
  yes. Deployments run outside GitHub: unknown.

### S3. Where decisions sit

- **Plain name:** Where decisions sit
- **What Aints observes:** whether merges need approval from someone outside the owning team, and
  whether a team's CI or agent configuration is owned by a group outside the team.
- **Hypothesis:** decisions about a team's own work sit outside the team, which slows it down and
  limits what it can change about how it works.
- **Why we think it's worth testing:** *We assume* that when a group outside the team must approve
  its merges or owns its CI, the team's changes wait on that group, and the team can't change how it
  works on its own. Following Deming, we assume most of what we see is the system.
- **What would prove it wrong:** central approval that's needed and fast, such as for regulated
  code, or ownership that the team chose.
- **Question for the conversation:** "Who has to say yes before your change goes in, and can your
  team change its own CI?"
- **Starting threshold:** raised as a system finding when it's common across teams.
- **Can read access see it?** *Partly.* CODEOWNERS: yes. Which approvals are *required*: yes
  for rulesets; branch protection needs admin access, so otherwise unknown.

### S4. Agent capabilities switched on and off centrally

- **Plain name:** Agent capabilities switched on and off centrally
- **What Aints observes:** nothing directly. Which AI tools and agent features a team can use is
  can be set by organization-wide policies.
- **Hypothesis:** where teams show little declared AI involvement, the reason may be a central
  setting, not the teams.
- **Why we think it's worth testing:** *We assume* which agents a team can use can be decided for
  it.
- **What would prove it wrong:** teams have the capabilities and choose not to use them.
- **Question for the conversation:** "Which agent tools and features can your team use, and who
  decides?"
- **Starting threshold:** none; asked in conversation.
- **Can read access see it?** *No.* Organization-wide AI tool policies need organization admin
  access.

---

## What read access can't see

Anything here is reported as **unknown**, never as absent (decision 10).

| What | Why Aints can't see it | Affects |
|------|------------------------|---------|
| Agent work done under a person's own account, with no trailer | Nothing in the repository declares it | Declared AI involvement; signal 1 |
| Which app opened a PR, when GitHub's list of issues and pull requests can't be read or doesn't hold it | The pull request list doesn't say; the report counts how many PRs it couldn't check | Declared AI involvement |
| Whether a person reviewed agent work done under their own account | GitHub can't tell the agent's work from the person's approval | Signal 1 |
| Branch protection settings other than its required checks, such as required approvals | Need admin access. Rulesets, and the checks branch protection requires, are visible with read access (observed December 21, 2026, on public repositories) | Signal 3; S3 |
| Who may merge without the checks a ruleset requires | A ruleset's bypass list isn't shown with read access | Signal 5b |
| Checks enforced outside GitHub's settings, such as by a separate merge bot | Aints reads only GitHub's rulesets and branch protection | Signal 5b |
| Whether a change pushed directly was reviewed somewhere else, such as in a PR closed after its commits were pushed | GitHub records the push, not the review | Signal 5c |
| Changes to the default branch before GitHub's record of them starts (March 2023, in our observation), or before the branch was renamed | The record doesn't reach them | Signal 5c |
| Check results, without permission to read checks | Separate permission | Signals 2, 5a |
| Hooks installed only on people's machines | Not in the repository | Signal 5 |
| Agent settings that aren't committed | Not in the repository | Signals 3, 4 |
| GitHub team membership, without permission to read members | Separate permission | Team grouping, when there's no roster: the whole repository is reported |
| Whether tests cover a change | Needs the tests to be run, unless a coverage report is posted | Signal 6 |
| Loosened assertions | Not reliably detectable | Signal 7 |
| Review that happens live, such as pairing, mobbing or a walkthrough | It leaves no comments or timestamps | Signal 10 |
| Documentation, decisions and deployments kept outside GitHub | Not in the repository | Signals 11, 13; S2 |
| Organization-wide AI tool policies | Need organization admin access | S4 |

---

## Signals v4 no longer uses, and why

| v3 signal | Why it was dropped |
|-----------|--------------------|
| AI tool configuration file present | Tools now generate one in a single command (for example, Claude Code's `/init`; see signal 4). Replaced by whether configuration is maintained (signal 4) and whether discipline is enforced (signal 5). Decision 13 |
| AI-assisted commit rate | Adoption is near universal, so the rate stopped telling teams apart, and it measured which tool a team uses. Declared AI involvement now shows where to look; it doesn't count toward the level. Decisions 7 and 8 |
| Contributor AI coverage | Counted bot accounts as people, and measured tool choice rather than practice. Decisions 7 and 16 |
| Conventional commits as evidence of human review | In our experience in this repository, agents now write well-formed commit messages. Replaced by review depth relative to size (signal 10). Decision 16 |
| Test file ratio | In our experience in this repository, agents generate test files freely. Replaced by changes arriving with tests (signal 6) and checks on agent work (signals 2 and 3). Decision 16 |
| CI configuration present | Replaced by whether CI actually runs on PRs and is required (signal 5). Decision 13 |
| Documentation present | Replaced by whether it's kept current (signal 11). Decision 15 |
| Weighted composite scores | A level is a set of conditions a team meets, with no score, so no strength can make up for a weakness, and teams aren't compared within a level. Decision 6 |
| Two consecutive 90-day windows for the highest level | Lagged reality. A 90-day window recomputed monthly shows each team's trend instead. Decision 20 |

v3 also said that teams without co-author trailers would come out lower. That's no longer true:
missing AI signals mean unknown, not low (decision 9).

---

## Thresholds are hypotheses

No threshold in this document has yet been tested against real teams. Each is a starting value,
published so anyone can question it (decision 21). Every threshold is calibrated for each
organization, from the records of conversations with teams: when a signal's hypothesis is
disproved again and again, the signal is wrong, not the teams, and the model changes
(decision 23).

How signals combine into a level is in
[METHODOLOGY.md](METHODOLOGY.md#from-signals-to-a-level), and where conversation records are kept
is in [Closing the loop](METHODOLOGY.md#closing-the-loop-the-conversation-record).

---

**Next:** See the [Maturity Model](MATURITY_MODEL.md) for the levels these signals feed.
