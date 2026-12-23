# Decisions

This log records the decisions behind Aints v4: what was decided, why, and what was considered and rejected. It exists so that people and agents reviewing Aints later can understand the reasoning, not just the result.

Decision numbers never change. A new decision takes the next unused number, even when it sits in a section out of numeric order, and a removed decision's number isn't reused. That way a number always means the same decision, wherever it's cited. A decision that is replaced or refined keeps its number and text, with a note pointing to the newer decision.

**For anyone proposing changes:** a proposal that reopens a rejected option should bring new evidence, not just restate the option. "Nothing here changes a decision" is a valid outcome of any review.

Decisions were made in December 2026 unless noted.

---

## Purpose and scope

### 1. Aints is a coaching tool
**Decision:** Aints helps a coach in a large organization read the system through the work of its teams, and decide where to focus their coaching.
**Why:** One coach can't observe hundreds of teams. The tool's job is to inform the coach's decision, not make it.
**Rejected:** A dashboard for leaders to compare teams. Framing Aints as finding "teams worth learning from," which implies other teams are less than.

### 2. Spotlighting greatness
*Claims marked in the other docs (#68): "people commit to greatness once they've seen it" is
marked as the owner's experience. The decision is unchanged, and its text below stands as
written.*

**Decision:** Aints is designed to shine a spotlight on teams already showing what good looks like, because people commit to greatness once they've seen it.
**Why:** In practice, people ask for examples as proof that greatness is achievable before they commit.
**Rejected:** "To get great, we need examples of greatness," which read as a point about learning rather than commitment.

### 3. What stays out of Aints
**Decision:** Claims Aints can't detect in a repository stay out of the Aints docs.
**Why:** The docs should only promise what the method can observe or test.
**Rejected:** Including "different work" (people taking on different, higher-level decisions) and decision rights in the AI-native definition. These belong to a broader thesis about organizations and AI, not to Aints. Where decisions sit (merge approvals, control of CI and agent configuration) remains a system finding, because it is partly visible in repositories.

### 35. What an engagement is for: Doing the Work Right
**Decision:** Aints is about Doing the Work Right: delivering quickly and with control, recovering
when the unexpected happens, and continuing to understand and own what is delivered. Aints leads
with comprehension: it treats a team's understanding of what it ships as a subject to assess in
its own right, not something to infer from speed and stability. Whether the organization is doing
the right work, maximizing the flow of value to its customers, is a separate question that Aints
doesn't answer.

An engagement that uses Aints states its expected return before it starts. We believe the return
is some combination of:
- **Better delivery, with speed and control reported together:** higher throughput and shorter
  cycle time, with a lower change failure rate and a lower time to restore service.
- **Sustained comprehension:** the team keeps understanding and owning what it ships as it
  delegates more to agents.
- **Systemic blockers found and acted on:** the constraints that stop those measures improving.
  This counts only if leaders commit, before the engagement starts, to act on or respond to what is
  found.

For leaders who want the link from these measures to value made explicit, we reason that shorter
cycle time gets work to customers, and learning back, sooner (if a capability is worth a certain
amount per week, each week saved is worth that amount); a lower change failure rate frees capacity
now spent on rework; a shorter time to restore service lowers what incidents cost; higher
throughput explores more options for the same spend; and we believe sustained comprehension
protects how fast a team can deliver later, not just how fast it delivers now. One caveat always
goes with these: faster delivery of the wrong things just delivers the wrong things faster. Better
delivery becomes value only when the organization is aiming at the right work.

Delivery measures come from the organization's own tooling; Aints explains what may be driving
them, and doesn't produce or replace them. They are baselined before the engagement starts. Where
there is no baseline, setting one up is the engagement's first phase, and the expected return is
measured from the baseline. Each team is compared with its own past, never with other teams.

**Why:** Aints never said what an engagement returns. Without a stated return, leaders who sponsor
the work could reasonably conclude that its point is to find the best and worst teams. An
independent review (December 2026) warned that any ordinal classification invites ranking.

Speed, control and comprehension are named together because of what the evidence so far suggests.
DORA's 2024 research found that, as AI adoption rose, delivery stability fell
([DORA 2024](https://dora.dev/research/2024/dora-report/2024-dora-accelerate-state-of-devops-report.pdf)).
Its 2025 research found AI adoption associated with higher throughput, while the association with
instability remained
([DORA 2025](https://services.google.com/fh/files/misc/2025_state_of_ai_assisted_software_development.pdf)).
Both are surveys, so they show association, not cause. On comprehension, one study by researchers
at Anthropic, an AI vendor, found that developers learning an unfamiliar library with AI help scored
4.15 points lower on a 27-point quiz about it, 15.4% of the maximum score
([Shen and Tamkin, 2026](https://arxiv.org/abs/2601.20245v3)); it covered 52 developers in one
session, not established teams over time. We believe a team can stay
fast and stable for a while as its understanding erodes, and that the cost arrives later, as slower
and riskier change and harder incidents. That belief is why comprehension is its own dimension
(decision 32).

We reason that comparing teams on delivery measures gives wrong answers, not just unwelcome ones:
different codebases, risk profiles and dependencies make the same number mean different things.

**What would prove it wrong:** we assume capability on Aints's three dimensions leads, and the
delivery measures follow. If engagements raise capability and the measures don't move once known
confounds are accounted for, the assumption is wrong. Known confounds: system constraints, such as
a monthly release window, can cap outcomes however much a team improves (decision 25), and
reorganizations, tooling changes and staffing all move the measures. We expect comprehension's
payoff to come later than the other dimensions', so control measures are watched over a longer
window.

**Rejected:** Making Aints produce delivery measures (organizations have their own tooling, and a
team-by-team table of them invites the ranking this decision exists to avoid). Promising a return
without naming its confounds.

---

## Definition

### 4. AI-native means speed with control and comprehension
**Decision:** Speed comes from delegating work to agents; control from engineering discipline built into the tooling; comprehension from a team that still understands and owns what it ships, with its intent written down where people and agents can read it. AI-native is a direction, not a status.
**Why:** The original v3 definition was adoption plus strong engineering discipline ("speed with control"). Adoption no longer distinguishes teams, and comprehension debt is the risk that grows when speed outruns understanding.
**Rejected:** Adoption as part of the definition (near-universal; see DORA 2025 and DX). "Speed comes from delegating in the open" (openness doesn't produce speed).

---

## Assessment model

### 5. Two dimensions, and the lower one sets the level
*Replaced by decision 32: three dimensions, and the lowest sets the level.*

**Decision:** Teams are assessed on AI Delegation & Governance and on Engineering Practices. The overall level is the lower of the two.
**Why:** AI amplifies whatever it lands on (DORA 2025). Strong delegation on weak engineering is a red flag. The lower-of-two rule is a design choice, not an empirical finding.
**Rejected:** "AI Adoption" as a dimension (v3).

### 6. A level is a set of conditions, not a score
**Decision:** Each level is a set of conditions a team meets on each dimension. There is no score, weighted or composite.
**Why:** A weighted score lets strength in one signal make up for weakness in another, the same problem that made comprehension a gate. Scores also invite ranking teams within a level and averaging across them.
**Rejected:** Weighted composite scores (v3), and ranking teams within a level by them.

### 7. Delegation is assessed through governance
**Decision:** The delegation dimension weights how agent work is governed (review, verification, maintained configuration) over how visible the delegation is.
**Why:** Teams working with agents in their editors leave few declared traces. Scoring visibility would measure tool choice, often an admin decision, rather than practice.
**Rejected:** Agent-authored PRs and issues assigned to agents as the main signal. AI commit rate as the main signal (v3; saturates as adoption rises).

### 8. What counts as declared AI involvement
*Extended by decision 43: a pull request a listed agent app opened for a person is also declared
involvement.*

**Decision:** Declared AI involvement is agent-authored PRs, issues assigned to agents, co-author trailers, and AI tool names in commit subjects. It shows Aints where to look; it doesn't score the delegation dimension by itself.
**Why:** Each is a declaration by the team or its tooling. A tool name in a commit subject is a person's deliberate attribution, weaker than a trailer the tool writes itself, but still declared rather than guessed.
**Rejected:** Inferring AI use from writing style, such as verbose commit messages, bullet points or large diffs.

### 43. Pull requests an agent app opened for a person
*Extends decisions 8 and 39, and signal 1. Settled with the owner on December 21 and 23, 2026 (#36,
#107).*

**Decision:**
- **Declared involvement:** a pull request that a listed agent app opened for a person is
  agent-involved, wherever it appears, read from GitHub's `performed_via_github_app`. It's GitHub
  declaring that the agent opened it.
- **Only listed agent apps count, never any GitHub App.** Aints recognizes five by the slug GitHub
  gives them: `copilot-swe-agent`, `chatgpt-codex-connector`, `cursor`, `claude` and
  `devin-ai-integration`. An organization adds others as `agent_apps`. The report names apps by
  slug, not by product, because one app can serve several products.
- **The person stays a person:** the PR's author is the person the app opened it for, who counts as
  a person, and the PR counts toward the author's team, like any PR a person wrote (decision 39).
- **Signal 1 counts them as agent PRs,** together with PRs from agent accounts, toward its minimum
  of 5 and its share. The report gives the two kinds as counts.
- **Only where someone else could approve them.** The person who asked can't approve these PRs:
  GitHub says so for Copilot, and we assume it for the other apps (see Why). So they count for signal 1 only when someone other than the author could: with a
  roster, someone else is listed on the author's team; without one, someone other than the author
  approved a merged pull request in the window (any, bot PRs included), and GitHub marks them as
  the repository's owner, a member of its organization or a collaborator. Otherwise they don't
  count, and the finding says why: a person working alone with agents stays unknown on signal 1,
  never low (decision 18). The finding says which basis it used.
- **When which app opened a PR can't be checked,** because GitHub's list can't be read or doesn't
  hold the PR, Aints counts what it could identify and says how many PRs it couldn't check. That
  never makes signal 1 unknown by itself, so no team loses a reading it would otherwise have.

**Why:** in our observation, GET requests on public repositories:
- Since late October 2026, most Copilot coding agent PRs are authored by the person who asked, so
  only PRs from agent accounts reached signal 1, and it read unknown for most teams using Copilot
  ([#36](https://github.com/robpurdie/ai-native-team-scanner/issues/36#issuecomment-7913528564)).
- GitHub marks these PRs with `performed_via_github_app` on its issues list, not on its pull
  request list (December 21 and 23, 2026). `Azure/awesome-azd#1160` is one: its only commit is the
  person's, with no trailer or tool name, so before this decision Aints didn't count it at all.
- Other agents' apps mark PRs the same way (December 23, 2026, merged PRs created December 15 to
  20, 100 sampled for each branch prefix): `copilot/` 72, `codex/` 46, `cursor/` 95, `claude/` 83
  and `devin/` 31. None of 8 hand-checked Codex PRs had a trailer or a commit by a bot account, so
  Codex's work was invisible to Aints.
- Other apps set the field too. Of 1,200 merged PRs created December 19, 459 had an app, including
  `graphite-app` (stacked pull requests), `github-codespaces` and `claude-github-mcp-connector` (a
  chat connector). Counting any app would count tools as agents.
- GitHub says the developer who asked Copilot for the work can't approve its PR
  ([GitHub's documentation](https://docs.github.com/en/copilot/concepts/agents/coding-agent/risks-and-mitigations),
  a vendor source). For the other apps we assume the same, since the person is the PR's author: we
  found no GitHub documentation saying an author can't approve their own PR, but in the 100 merged
  PRs with an approval below, none was approved by its own author.
- On a public repository anyone can leave an approving review. Of 71 approvals by people on 100
  merged PRs created December 19, 42 came from accounts GitHub marks as `CONTRIBUTOR` or `NONE`. So
  an approval shows that someone else could approve only when GitHub marks its author as an owner,
  member or collaborator.
- The issues list costs one call per page of closed issues and PRs updated in the window: on
  `dotnet/runtime`, 6,348 items against about 2,400 merged PRs, each of which the scan already
  reads with several calls.

**What it costs:** a team with someone else to approve can read lower on signal 1, now that PRs it
couldn't see before count. An organization whose members keep their membership private can show as
`CONTRIBUTOR`, so without a roster a real teammate's approval may not count, and the team stays
unknown. A PR one of these apps opened for a person who did the work themselves would count as
agent work.

**What would prove it wrong:** conversations that keep finding PRs these apps opened that no agent
wrote, or teams of one whose app PRs another person did review.

**Rejected:** Counting any GitHub App. Reading the field from each PR's own issue, one call per PR.
Counting these PRs for a team of one, which would mark a person working with agents down for
working alone. Taking anyone who wrote a PR as someone who could approve. Taking any approval,
including one from someone GitHub doesn't mark as having access, as showing that someone could.
Making signal 1 unknown when the list can't be read, which would take away readings teams have now.
A separate minimum of 5 for each kind of agent PR.

### 9. Missing AI signals mean unknown, not low
**Decision:** Where Aints sees no declared AI involvement, delegation is reported as unknown. The level then rests on engineering practices, is marked provisional, and the gap is raised in conversation.
**Why:** Absence of evidence isn't evidence of absence, and Aints shouldn't penalize a team for which tool it uses.

### 10. What read access can't see is unknown
**Decision:** Any signal Aints can't see with the access it has been granted is reported as unknown, not absent. Examples: branch protection or rulesets the token can't read, hooks that run only on developers' machines, and agent settings that aren't committed.
**Why:** The same reasoning as missing AI signals: what Aints can't see isn't evidence that a practice is missing. The docs promise only what Aints can observe.

### 11. Comprehension is a gate, passed in conversation
*Refined by decision 32: comprehension is now its own dimension, still set only in
conversation. The reasoning here stands.*

*What is shared with other teams is refined by decision 37.*

**Decision:** No team reaches Sharing without comprehension. Repo signals raise the question: human ownership of each area of the code, review depth relative to change size, rework of agent changes, and intent artifacts (specs, plans, decision records, PRs linked to an issue). The team's ability to explain its own recent changes answers it.
**Why:** A repository can't show understanding, only the conditions for it and the warning signs that it's missing. As a weighted score, high test and CI scores could offset low comprehension. An agent can write a spec as easily as code, so an intent artifact shows that intent was written down, not that the team understands it; like the other signals, it only raises the question.
**Rejected:** Comprehension as a weighted signal. Treating repo proxies as proof of understanding.

### 32. Comprehension is a third dimension, set only in conversation
*Refined by decision 34: only people's understanding counts toward Comprehension, and the layers set its level as decision 34 describes.*

*Its overall level is replaced by decision 36.*

*Wording updated in the other docs (#45): people and agents "understand" a layer rather than
"hold" it; intent is "why the change was made"; and Exploring is "at least one layer isn't
understood by anyone the team can point to". The decision is unchanged, and its text below
stands as written.*

**Decision:** Teams are assessed on three dimensions: AI Delegation & Governance, Engineering
Practices, and Comprehension. The overall level is the lowest of the three. Comprehension has
three layers:
- **Intent:** why a change exists: its goals, constraints and rationale.
- **Behavior:** what a change does, when it fails, and what its tests prove.
- **Implementation:** how the code does it.

The scan never sets a Comprehension level. Its signals (ownership spread, changes small
enough to understand, review depth relative to size, rework of agent changes, and intent
written down) only raise questions, and Comprehension stays unknown until the conversation.
For each layer, the conversation asks who holds it (people, agents, written artifacts) and
whether more than one person holds it. Signal 8 moves from Engineering Practices to
Comprehension, where it raises a question instead of setting a Sharing condition.
**Why:** The definition (decision 4) has three parts, but the model had two dimensions, and
comprehension folded into Engineering Practices disappeared from reports. We believe the part
of the definition that matters most should be the most visible. The layers exist because
understanding code is no longer one thing: people can hold intent and behavior while an AI
holds implementation. So the question is no longer whether every person understands every
line, but where each layer lives and whether that holds up. Understanding held by an AI is
real, but we assume it is fragile in three ways: it isn't kept between sessions, it may share
blind spots with the agent that wrote the code, and someone has to check it. Signal 12 (rework
of agent changes) tests this over time: if changes approved on review of behavior alone are
reworked no more often than changes whose code was reviewed, that weakens the case for
implementation-level comprehension. This repository is the worked example: intent is written
down (DECISIONS.md, AGENTS.md), the owner reviews behavior, an AI holds the implementation,
and no second human reads the code. By this decision, its Comprehension is not confirmed.
**Rejected:** Scoring Comprehension from repository signals (decision 11's reasoning stands:
a repository shows the conditions for understanding, not understanding). Requiring every
person to understand every line, a standard few teams met before AI. Treating understanding
held by an AI as either equal to a person's or worthless.

### 34. How the layers set Comprehension's level
*Refines decision 32.*

**Decision:** Comprehension is about people's understanding. An AI's understanding counts
toward how the team delegates and verifies its work, not toward Comprehension. For the change
under discussion, Comprehension's level comes from its layers:
- **Exploring:** whoever directed or approved the change doesn't understand its intent or its
  behavior.
- **Practicing:** whoever directed or approved the change understands its intent and behavior.
  Implementation may be understood by one person or by none.
- **Sharing:** more than one person on the team understands every layer, implementation
  included.

A person understands implementation when they can explain how the code does what it does, and
what would break if it changed. That doesn't mean they wrote it or read every line. An AI can
help them get there.

**Why:** The definition (decision 4) asks for a team that understands what it ships so that it
can own it, and agents can't be accountable (decision 30). When building is fast and cheap, so
is building the wrong thing, so understanding intent matters more than before. Intent and
behavior are what ownership needs first: they let a person decide what gets built, judge it
and accept it. Accepting agent work you couldn't explain isn't ownership, even if someone else
on the team, or outside it, knows why the change was made. Implementation is what makes
ownership resilient: someone can fix or change the code without the agent. A team where one
person understands intent and behavior, and only an agent understands the code, owns its work
but has two gaps. If that person leaves, nobody owns the work. If the agent gets something
wrong that a behavior review doesn't catch, nobody can tell. That team is Practicing. Sharing
is decision 12 applied to every layer.

**What would prove it wrong:** signal 12 and the records. If changes approved on review of
behavior alone are reworked no more often than changes whose implementation a person
understood, requiring implementation for Sharing is stricter than ownership needs. If they're
reworked much more often, implementation belongs at Practicing too.

**Rejected:** Counting an AI's understanding toward any layer, which decision 32 allowed (AI
understanding isn't worthless; it belongs to delegation and verification). Making all three
layers count equally, which would put a team whose owner can explain why each change was made
and what it does at Exploring. Leaving implementation out of Comprehension, which would drop
decision 12 for the code. Counting anyone the team can point to, which lets a team that only
implements what it's told pass on intent by naming whoever told it.

### 36. A profile instead of an overall level; teams decide what leaders see
*Replaces the overall level in decision 32 ("the overall level is the lowest of the three") and
revises decision 27 on what leaders see. Both texts stand as written.*

**Decision:**
- **No overall level.** Each team is reported as a profile: a level on each of the three
  dimensions, with observations, hypotheses and questions.
- **Comprehension keeps its weight without the veto.** The principle that strong engineering can't
  make up for weak comprehension still holds. It becomes the report's most prominent risk flag (for
  example, strong delegation with weak comprehension), and Comprehension is never presented as a
  footnote to the other two dimensions.
- **Leaders see system findings and aggregates.** A pattern is reported to leaders only when enough
  teams show it that no single team can be identified.
- **Each team decides what of its own results leaders see.** The coach brings a named result to
  leaders only with the team's agreement. Teams that agree can be named in a showcase (decision
  27); teams that are struggling are never named.
- **Leaders see how many teams chose to share, never which.** For example, "9 of 14 teams shared
  their results." We assume this number says something about trust in the engagement; it is never
  a target for teams.
- **One exception, stated before the engagement starts:** where a team's results show a serious
  risk to customers or safety, the coach raises that risk with leaders, naming the team. The coach
  goes to the team first and tells them what will be raised and why, and raises the risk, not the
  team's whole results.
- **These terms are part of the engagement agreement,** with the rest of decision 27's terms.
  Teams still can't opt out of being assessed, and a sponsor can still ask the coach to work with a
  particular team (decision 28).

**Why:** Once decision 35 sets the return at the level of the whole organization, nobody who sees
results needs a single team level. Leaders get system findings and outcomes. Coaches and teams need
to know where to start, which is a question about dimensions, patterns and practices that a
profile answers more directly than one label. The lowest-of-three rule also hid differences that
matter: two teams with the same overall level can need very different coaching.

Decision 27 held that a coach will be expected to present findings, so the protection lies in the
form of the output and the terms of the engagement, not in withholding data. Comprehension, added
since (decisions 32 and 34), changes that. It is set only in conversation, and that depends on
someone being willing to say "I approved this, but I couldn't explain how the code works." We
believe that if such an answer can reach leaders with the team's name on it, teams will overstate
their understanding, and the dimension Aints leads with stops meaning anything. Campbell's law
describes the same effect for any measure used for outside judgment
([Campbell, 1979](https://doi.org/10.1016/0149-7189(79)90048-X)).

This keeps transparency as decision 27 defines its purpose, so teams can inspect and adapt: nothing
is hidden from teams, the method stays open, and leaders see every system finding. What changes is
who decides when one team's results go further. Sharing becomes something a team does, not
something done to it.

**What it costs:** leaders can't see, unprompted, which team needs help, and a struggling team may
choose not to share. Some sponsors will want results team by team and will refuse these terms;
whether to take such an engagement is the coach's decision. In a small organization, aggregates may
still point to a team.

**What would prove it wrong:** if teams share freely and comprehension answers are no more candid
under these terms than under decision 27's, the protection costs more than it gives.

**Rejected:** Keeping decision 27's terms (named results reach leaders after the team has seen
them), because of the pressure on comprehension candor. Aggregates only, with no way for a team to
share (it blocks a team that wants leaders to know). Naming teams only when they ask leaders to
remove a constraint (too narrow to be the default; a team can still choose that under this
decision). Reporting which teams declined to share (it discloses the team and invites the suspicion
the choice protects against).

**Open question, not decided here:** whether one counting signal should be able to pull a whole
dimension down on its own (METHODOLOGY's rule that the lowest signal sets a dimension's level). The
review raised it; it needs its own decision.

**Consequences for the other docs:** AGENTS.md ("Lowest-of-three rule" under Decisions to Preserve),
README (the overall-level line; "Leaders see what they can act on"; the principles), VISION
("Leaders see what they can act on"), MATURITY_MODEL, METHODOLOGY (across dimensions; where to
start), REPORT_DESIGN (the At a glance table and the sample report).

### 37. Comprehension and what is shared with other teams
*Refines decisions 11 and 36.*

**Decision:** Each dimension's Sharing is confirmed once the conversation answers that dimension's
own unknowns; Comprehension doesn't gate it. A practice is put forward for other teams to learn
from (showcased, or offered as an example) only once Comprehension has been set in conversation
and isn't Exploring.

**Why:** Decision 36 removed Comprehension's veto over the other dimensions, so it can't hold back
confirming them. Decision 11's "no team reaches Sharing without comprehension" now applies to what
is shared with other teams, not to confirming a dimension: a team shouldn't be held up as an example
for work whose intent and behavior nobody who directed or approved it understands.

**Rejected:** Requiring Comprehension to be set before any dimension is confirmed (that would bring
back part of the veto decision 36 removed).

### 12. One builder is fine; one owner isn't
**Decision:** Every part of the system needs more than one human who understands it, however many agents a team runs.
**Why:** Directing many agents can build a great deal; ownership with a bus factor of one is fragile. Measured through the number of distinct humans who have changed or reviewed each area of the code.

### 13. Discipline is becoming infrastructure
*Signal 5b, checks required before merging, is settled in decision 41, and signal 5c, changes
arrive through pull requests, in decision 42.*

*Claims marked in the other docs (#68): that well-intentioned teams drift from their own working
agreements, and that agents often ignore them, is marked as the owner's experience. "Generated in
one command" now cites an example, a tool's documented init command (SIGNALS.md, signal 4). The
decision is unchanged, and its text below stands as written.*

**Decision:** Aints looks for discipline enforced by tooling (hooks, required checks, branch protection, CI on agent PRs), not just written in instruction files.
**Why:** Instruction files are soft constraints. Even well-intentioned teams drift from their own working agreements; enforcement is how a team keeps its promises to itself.
**Rejected:** Config file presence as a signal (v3; files are now generated in one command). Calling unenforced config "theater" (it describes drift, not pretense).

### 41. Checks required before merging (signal 5b)
*Applies decision 13 to signal 5b, settled with the owner on December 21, 2026 (#110).*

**Decision:**
- **What counts as required.** The default branch requires checks if GitHub's settings make at least one pass before merging: status checks or workflows a ruleset requires, or status checks branch protection requires. One source showing a required check is enough, even if the other can't be read.
- **Any required check counts,** including one that doesn't test the code, such as a contributor license agreement check. The report names each check, and says Aints can't tell what it tests.
- **Not required reads as Practicing.** METHODOLOGY.md gives 5b no Practicing condition, so a branch that requires no check is Practicing on 5b, never Exploring. It can stop a team's Engineering Practices reaching Sharing, but never pull it lower.
- **"Not required" means GitHub's settings require nothing,** and the report says it that way: a check enforced by another tool, such as a separate merge bot, wouldn't show.
- **Unknown, never "not required", when Aints can't be sure.** "Not required" needs both rulesets and branch protection to be read, with neither requiring a check. If either can't be read, the reading is unknown. It's also unknown when nothing counts but a ruleset has a rule that could block a merge on an automated result and isn't counted: `code_scanning`, `required_deployments`, `license_compliance_scanning`, `code_quality`, or any rule type Aints doesn't recognize. Whether `code_scanning`, `required_deployments` and `license_compliance_scanning` should count is **still open** (#120). `code_quality` has no effect unless Code Quality is switched on, which wasn't checked. Rules that don't count and don't make the reading unknown: `code_coverage`, which by GitHub's description doesn't wait for coverage results, so no check has to pass; `merge_queue`, which runs the required checks but sets none; `copilot_code_review`, which requests a review without blocking; `pull_request`, a person's approval (signals 3 and 5c); and rules about pushes, names, signatures and files.
- **Bypassing doesn't stop it counting.** Where branch protection exempts administrators, the report says so. A ruleset's list of who may bypass it isn't visible with read access, so the report says only that Aints can't see whether anyone is allowed to merge without the checks. It doesn't suggest that anyone is, and it says the same whoever's token runs the scan.
- **The repository's setting, on the day of the scan.** Every team in the repository gets the same reading, as with signal 4, and the report says so, and that it's the setting when the scan ran, not over the 90 days. Like any counting signal, it can be a team's starting point in the conversation; when a report has more than one team, that line says it's the repository's setting, shared by every team in it.

**Why:** SIGNALS.md assumed branch protection details need admin access, so 5b would often be unknown. In our observation on December 21, 2026, read access shows what 5b needs on public repositories (GET requests only, without signing in and with a token without admin access):
- `GET /repos/{owner}/{repo}/rules/branches/{branch}` returned the branch's rules from every ruleset, with rulesets set for an organization or an enterprise marked as such.
- `GET /repos/{owner}/{repo}/branches/{branch}` returned the checks branch protection requires, and whether administrators are exempt (`enforcement_level`).
- Both sources are needed. This repository's default branch showed `protected: true` with branch protection's checks off, and required its one check through a ruleset. Other repositories required theirs through branch protection only.
- The admin endpoint, `/branches/{branch}/protection`, answered 401 without signing in and 404 with a token without admin access, even where the branch had no branch protection, so it can't tell "none" from "can't read".
- A ruleset's bypass list read as `null`.
- GitHub's own marking of required checks on a recent merged pull request (GraphQL `isRequired`) matched these readings for this repository and four public ones, and listed one more check for a fifth, whose pull request may have been merged into another branch. That case is checked again when the signal is built.
- *Checked again when the signal was built (Dec 21, 2026):* the fifth repository's earlier pull request had been merged into a release branch, not the default branch. On a pull request merged into its default branch, GitHub marked as required exactly the checks its branch protection lists. The built signal's readings also matched GitHub's marking for six other public repositories.
- Private repositories weren't tested: the token available could read none.

The rule types and their descriptions are from GitHub's REST API description ([github/rest-api-description](https://github.com/github/rest-api-description), a vendor source), read the same day. METHODOLOGY.md's table already gave 5b no Practicing condition. Judging checks by their names would be guessing. SIGNALS.md already names "admins routinely bypass" as what would prove the healthy reading wrong, so bypass is a question for the conversation, not a reason to discount the setting. Reporting "not required" where a rule Aints doesn't read might require a check would count against a team what Aints can't see (decision 10).

**What it costs:** a repository that requires only a license agreement check reads as Sharing on 5b, and only the check's name shows the coach. Repositories that rely on the three open rule types read as unknown until #120 is settled.

**What would prove it wrong:** conversations that keep finding required checks that test little, or that are routinely bypassed, would mean the setting says little about whether changes pass their checks.

**Rejected:** Not required as Exploring, which contradicts METHODOLOGY.md's table and would lower teams for a setting they may not control. 5b as a question only, which would leave nothing on Engineering Practices that needs enforcement for Sharing. Leaving out checks by name, such as license checks, which guesses what a check does from its name. Counting only checks seen running on merged pull requests, which mixes a setting on one day with 90 days of work. Not counting branch protection that exempts administrators, which would judge the same practice differently depending on which GitHub feature set it. Keeping repository-wide settings out of where to start, since signal 4 is already eligible and the shared sentence says whose setting it is.

### 42. Changes arrive through pull requests (signal 5c)
*Applies decision 13 to signal 5c, settled with the owner on December 22, 2026 (#111).*

**Decision:**
- **One change is one update to the default branch:** a merged PR or a push, however many commits it holds, read from GitHub's record of changes to the branch (its repository activity). The share is the updates that arrived through a merged PR, out of those that arrived through a PR or were pushed directly.
- **Through a PR:** a PR merge, a merge queue's merge, or a push whose last commit is the merge commit of a PR merged in the window, as when a merge bot or a person pushes the merge that GitHub records for the PR.
- **When the branch changed puts a change in the window,** not its commits' dates.
- **Pushed directly** includes pushes by agent accounts, even those GitHub marks as bots, such as Copilot: Aints recognizes agent accounts before bots. Pushes by bots and by other machine accounts are left out of the share and listed in the finding under their own heading, so a coach can see whether automation changed real code. Where direct pushes are listed, the report says that an account that's really automation can be listed as a machine account.
- **Pushes are listed by commit,** each by its last commit's short id and the first line of its message, never by who pushed.
- **Rewrites count neither way.** A force push that replaced commits already on the branch is listed by date, with a neutral question: what was the rewrite for, and did anyone check what it changed? Changes that arrived before a rewrite still count as they arrived.
- **Below 95% is Practicing, never Exploring,** as METHODOLOGY.md's table gives 5c no Practicing condition.
- **Unknown, never "pushed directly", when Aints can't be sure:** the record can't be read; it starts after the window began without showing the branch being created then; it shows no change in the window though PRs were merged into the branch; or nothing that counts reached the branch. When the record covers less than the window, the report shows no figures, so a shorter period can't be taken for the whole window.
- **The repository's reading, shared by every team in it,** over the window, as with signals 4 and 5b. When a report has more than one team, its line under Where to start says so.
- **The conversation record holds its status, level, met and total,** what a rescan compares, as for signal 1.

**Why:** in our observation on December 22, 2026, on this repository and 18 public ones (GET requests only, with a token and without signing in):
- `GET /repos/{owner}/{repo}/activity`, filtered to the branch, lists each update to it as a PR merge, a merge queue's merge, a push, a force push, or the branch being created or deleted, with when it happened, who did it, and the branch's commit before and after ([GitHub's REST API documentation](https://docs.github.com/en/rest/repos/repos#list-repository-activities), a vendor source). It answered without signing in on public repositories, at one call per 100 updates. Private repositories weren't tested.
- The documentation doesn't say how far back the record reaches. For every repository checked that was created before 2023, its oldest entry was from March 7 to 11, 2023.
- A rewrite breaks readings from commits. In `jqlang/jq`, a force push on December 19, 2026 replaced the merge commits of `jqlang/jq#3859` and `jqlang/jq#3860`. Neither PR's merge commit is on the branch now, and GitHub links the replacement commits to no PR, so reading PRs' merge commits or GitHub's link from commits to PRs would have reported both as pushed directly. The activity record still lists both as PR merges.
- Merges look different by method. A merge commit and a squash each add one commit; a rebase merge added two or three commits in one update in `systemd/systemd`, and only the last is the PR's merge commit. Counting commits would also count every commit on a merged branch: `rust-lang/rust` had 9,527 commits in the 90 days, and 405 updates to its default branch.
- Some merges arrive as pushes. Every update in `rust-lang/rust` was a push by its merge bot, each one the merge commit of a merged PR. A person's push in `neovim/neovim` was also recorded as a PR's merge.
- Commit dates aren't when a change arrived: in `kubernetes/kubernetes`, a commit was made almost three hours before it was pushed, and in `systemd/systemd` a commit written in March was merged in November.
- Pushes by automation are common. `vercel/next.js` had 134 pushes in the 90 days by its release bot, and two release or merge accounts in `kubernetes/kubernetes` and `nodejs/node` are marked by GitHub as people, not bots.
- A push isn't proof that nobody reviewed a change. `curl/curl` had 1,017 pushes and 3 PR merges in the 90 days, and `nodejs/node` 176 pushes, many of them landing work from PRs that were closed instead of merged. Aints doesn't read commit messages for links to PRs: that would be guessing.

**What it costs:** a team that reviews in PRs but lands changes by pushing reads as Practicing on 5c, however careful its review. Automation that pushes real code isn't counted, though the finding shows each of its pushes. A repository whose branch was renamed or recreated in the window reads as unknown until the record covers the whole window.

**What would prove it wrong:** conversations that keep finding direct pushes reviewed as closely as merged PRs would mean the share says little about whether changes are open to review.

**Rejected:** Counting commits on the branch's main line, which counts a rebase merge once per commit and breaks after a rewrite. Counting every commit, which counts merged branches' commits. Looking up each commit's PRs, which costs a call per commit and also breaks after a rewrite. Attributing pushes to the pusher's team through the roster: a pusher often lands others' work. Counting pushes by automation in the share, which would mark teams down for release tooling. Leaving agent accounts' pushes out with automation, which would hide agent work reaching the main line without review. Counting a rewrite as a direct push, or making the reading unknown because of one. Showing a figure for a shorter period than the window.

### 14. Agents can't weaken the checks on their own work
**Decision:** Deleting or skipping tests, loosening assertions or lowering coverage thresholds needs explicit human approval, enforced by tooling: code owners on tests and CI configuration, a coverage ratchet, CI checks for removed or skipped tests, and agent permissions that stop edits to tests without asking. Tests sometimes need to change; agents never get to decide that alone. Aints looks for these controls as part of AI Delegation & Governance.
**Why:** An agent asked to make a change pass can make the tests pass instead, by weakening them. Verification only means something if the work being verified can't change the check.

### 15. Context is part of the discipline
**Decision:** Aints looks at whether a team maintains the context agents work from (documentation, agent configuration, skills, written rationale), not whether that context exists.
**Why:** Agents start most sessions cold and work only from what they're given. Keeping that context current, together, is now part of engineering practice (context engineering).
**Rejected:** Documentation presence as a signal (v3).

### 16. Signals replaced
*Claims marked in the other docs (#68): that agents write well-formed conventional commits and
generate test files freely is marked as the owner's experience in this repository, not a general
claim. The decision is unchanged, and its text below stands as written.*

**Decision:**
- Conventional commits are dropped as evidence of human review; replaced by review depth relative to PR size.
- Test file ratio is replaced by new or changed behavior arriving with tests that cover it, and CI test gates. Tests deleted, skipped or loosened, or coverage thresholds lowered, in the same PR as a code change are warning signs.
- Pull requests, not commits, are the unit of analysis.
- Bot accounts are separated from human contributors.
**Why:** Agents now write well-formed conventional commits and generate test files freely, so both measures stopped meaning what v3 assumed. Agentic work flows through PRs and squash merges. v3 counted bot accounts as human contributors with no AI use.

### 17. Teams, not repositories
*Refined by decision 38: a team is a group of people; CODEOWNERS shows who looks after which
code, not who is on a team.*

**Decision:** Work is grouped by declared ownership (CODEOWNERS files, GitHub team membership), not by repository.
**Why:** In large organizations one repo can hold dozens of teams, and one team can own many repos. Stale or missing ownership is itself a finding.
**Rejected:** One repo equals one team (v3).

### 38. What a team is
**Decision:** A team is a group of people. Aints gets teams, in order of preference, from a roster the organization provides; from GitHub team membership where it can be read; and otherwise reports on the repository as a whole. Work is attributed to a team through the person who authored it or, for agent work, the person who directed or approved it. Aints infers teams only by combining what the organization has declared, never from patterns of behavior. Every report states which source it used. Individuals are used only to attribute work to teams; no figure is reported per person.
**Why:** A team is the unit a coach works with, and it is made of people, not code areas. Ownership files describe review routing, which often doesn't match how people work together (one team across many areas, many owners on one area). Reporting the whole repository is more honest than inventing teams.
**Rejected:** Owner combinations in CODEOWNERS as teams (the v4 preview behavior); grouping people by who works with whom.

### 39. How a roster attributes pull requests to teams
*Refines decision 38. Extended by decision 43: a PR an agent app opened for a person counts toward
the author's team, like any PR a person wrote.*

**Decision:** With a roster, each merged PR counts toward the team of one person: its author, if a person wrote it. For a PR from an agent account, Aints looks for the person in this order, and the first way that names anyone decides, even if they aren't on the roster:
1. a person credited as co-author in its commits
2. a person assigned to the PR
3. the last person to approve it before the merge

A way that names people on different teams doesn't decide, so the next one is tried. A co-author counts only when the trailer uses GitHub's no-reply address, which contains a login; any other address is skipped, not guessed.

PRs that reach no team are never dropped or guessed. They go in a group called "Not on the roster", which keeps two kinds apart: PRs whose person isn't on the roster, with the logins to add, and agent PRs where no person could be found, with a question for the conversation. The group isn't a team, so it gets no levels, findings or conversation record. Teams on the roster with no merged PRs in the repository are named in one line.

**Why:** Whoever directed the work comes before whoever approved it. GitHub says Copilot's commits credit the developer who asked for the work as co-author, and that this developer can't approve the PR ([GitHub's documentation](https://docs.github.com/en/copilot/concepts/agents/coding-agent/risks-and-mitigations), a vendor source), so for Copilot the approver is someone else, who may be on another team. (Observed December 21, 2026, in public repositories: since late October most Copilot PRs are authored by the person who asked, with Copilot credited as co-author, so they're no longer agent-account PRs. On older ones, the developer was credited as co-author in some PRs but not all. See [#36](https://github.com/robpurdie/ai-native-team-scanner/issues/36#issuecomment-7913528564). The decision is unchanged.) An assignee is a weaker sign, because we assume some teams also use assignees for tracking or review. Approval comes last, but it is often all there is: in this repository, every PR from the agent account merged between September 20 and December 19, 2026 had a person's approval, and none had a human co-author or assignee. Trying each way until one matches the roster would be guessing.

**Known limit:** no figure is reported per person, but when only one person is missing from the roster, the group's count is in effect theirs. The same is true of a team of one.

**Rejected:** Whoever merged the PR (merging may be neither directing nor approving). Other people who committed to the PR (fixing something isn't directing it). A configured person for each agent account (wrong for accounts several people share). Whoever assigned the linked issue to the agent isn't used yet, because the scan doesn't read issues; it can be reconsidered when it does. Giving the group levels, as if it were a team.

### 18. A minimum number of PRs per team
**Decision:** A team needs a minimum number of PRs in the window before Aints assesses it. Contributor count isn't used.
**Why:** PRs are the unit of analysis, so PR volume is what says whether there's enough data. A human working with agents is a legitimate team.
**Rejected:** A minimum number of contributors (v3 `min_contributors`; assumes teams are made only of humans). A minimum number of commits (v3 `min_commits`; commits are no longer the unit of analysis).

### 19. Levels: Exploring, Practicing, Sharing
**Decision:** Three levels, named for what teams are doing, with no numbers.
**Why:** Every team is learning; levels describe where a coach's help fits, not a team's worth. Numbers turn roles into a ladder and invite averaging ("our org is at 1.7").
**Rejected:** Not Yet / Integrating / AI-Native (v3). Numbering 0–2 or 1–3. Learning / Practicing / Teaching (implies some teams teach and others are taught). Building / Practicing / Sharing (collided with decision 12, then titled "Building isn't owning").

### 20. Time window
*Claims marked in the other docs (#68): "tools change in months" is marked as an expectation, and
that 30–45 day windows are too noisy for small teams is an untested assumption, like the
thresholds (decision 21). The decision is unchanged, and its text below stands as written.*

**Decision:** A 90-day window, recomputed monthly, showing each team's trend.
**Why:** Tools change in months; trajectory says more than a pass/fail gate.
**Rejected:** Two consecutive 90-day windows to reach the highest level (v3; lags reality). Shorter 30–45 day windows (too noisy for small teams).

### 21. Thresholds start as labeled hypotheses
**Decision:** Every threshold is published as a hypothesis, with what would prove it wrong, and calibrated for each organization.
**Why:** No threshold has yet been tested against real teams. Calibration comes from the conversation records (see Closing the loop), and publishing thresholds keeps the method open.
**Rejected:** Fixed thresholds presented as a standard (v3).

---

## Method

### 22. Observe, interpret, discuss
**Decision:** Observe only what teams and their tools declare. Label every interpretation as a hypothesis, with its evidence and what would prove it wrong. Test hypotheses with the people involved, sharing observations before hypotheses, and change the model when it's wrong.
**Why:** A maturity model can't avoid interpretation; it can avoid hiding it. v3 treated conventional commits as evidence of human review; the interpretation stopped being true and nobody questioned it because it wasn't labeled.
**Rejected:** "Aints avoids inference by design" (it never avoided inference, only guessing at AI use from style).

### 23. Closing the loop
*Refined by decision 33: the record's format; calibrating across teams waits until records exist.*

**Decision:** Scanner output is a set of labeled hypotheses, and every level it reports is provisional. After the conversation, the coach records each hypothesis as confirmed, revised or disproved, and the level as confirmed or changed. The next scan reads the record, and records across teams are used to calibrate the signals.
**Why:** Without a record, the conversation's learning is lost: the next scan re-flags what the team already explained, and nobody can tell whether a signal works. This is where "change the model when it's wrong" actually happens.
**Constraints:** Records stay with the organization that made them, never in this repository. They record what the team explained, never who said it. The team sees and can correct the record. Recording should take minutes.
**Rejected:** A separate "Sharing candidate" state. Every level is provisional until the conversation; Sharing can't be confirmed without the comprehension gate.

### 33. The conversation record
*The record's level and Comprehension layer fields are revised by decision 40.*

**Decision:** Alongside each report, the scanner writes a pre-filled TOML record for each team. It holds what was observed, each finding's hypothesis, and the Comprehension questions anchored on a recent agent-involved PR. The coach fills in:
- each finding's outcome (confirmed, revised or disproved), with the team's explanation;
- for each Comprehension layer, who understands it (people, agents, written artifacts), whether more than one person does, and whether the team's review of the anchored PR covered it;
- Comprehension's level;
- answers to unknowns;
- whether the level is confirmed or changed.

A `recorded_by` field, always "coach" for now, leaves room for a later decision on whether Comprehension can be recorded without a coach. A record with Comprehension left blank is valid, and Comprehension then stays unknown. The next scan reads records from a path the coach gives it. It shows each outcome beside its finding and sets Comprehension from the record, following METHODOLOGY's rules for confirmed, revised and disproved findings. Records stay outside this repository and have no field for names. The scanner never writes to GitHub: the coach saves records to the organization's private repository, and gives the next scan a local copy. This repository's own record leaves Comprehension blank, because the repo can't hold a conversation with itself.

**Why:** Decision 23 needs a record that the next scan can read and that takes minutes to write. With a pre-filled file, the coach adds only what the conversation found. Recording which layers a review covered is what lets signal 12 test decision 32's assumption, and GitHub can't see it. A blank Comprehension lets a coach who ran out of time record what was learned without setting a level nobody tested. This is a starting format, to be revised once coaches have used it.

**Rejected:** A free-form markdown record, which the next scan can't read reliably. GitHub issues, which would split one conversation across many items. Calibrating across teams in the first version, which needs records from many teams first; decision 23's calibration stays the aim.

### 40. A level outcome for each dimension, and how older records are read
*Refines decision 33, following decisions 34 and 36.*

**Decision:**
- **A level outcome for each dimension.** The record holds what the scan reported on AI Delegation & Governance and on Engineering Practices, and for each, whether the conversation confirmed or changed it. A change needs the new level and a short explanation; an explanation is optional when the level is confirmed. Comprehension keeps its single level, because the scan never reports one to confirm or change.
- **Comprehension layers ask only about people.** For each layer, the record asks whether whoever directed or approved the change understands it, how many people on the team do (none, one or more than one), and whether the team's review covered it. These replace "who understands it (people, agents, written artifacts)" and "whether more than one person does".
- **Older records are read as they were written.** Each change to the record's fields gets a new `format_version`, and Aints reads every earlier one. It never converts a record or changes the file. What an older record says that has no place in the new fields is shown as it was recorded, and never applied to something it didn't say. So an outcome recorded for the team's level as a whole is shown once, and isn't applied to either dimension. An older answer that agents or written artifacts understood a layer is shown, marked as not counting toward Comprehension, and nothing is assumed about whoever directed or approved the change.

**Why:** Decision 36 removed the overall level, so an outcome for it no longer says anything the report shows. A changed level without a reason can't teach the next coach, or calibrate the model, anything. The layer fields are the report's own two questions, and what decision 34's levels need: whoever directed or approved the change for Exploring and Practicing, and more than one person for Sharing. Counting "one" also records that someone understands the implementation when the person who approved it doesn't, which signal 12 needs to test decision 34. Older records hold what teams said in real conversations, which can't be had again from the repository, so none of it may be lost or misread when the format changes.

**What it costs:** Aints keeps code to read every format it has written.

**Rejected:** Converting older records, because one outcome for the whole team would have to be guessed onto a dimension or dropped. Refusing them with a clear message, which would stop every coach's records working at each change of format until someone edited them by hand. An optional explanation for a changed level. Keeping only whether more than one person understands a layer, which can't tell nobody from one person. Keeping agents and written artifacts in a separate field as evidence about delegation, which adds fields to fill in that nothing uses.

### 24. System findings and team findings
**Decision:** Patterns common across teams are system findings, for whoever can change the system. Differences between teams under the same constraints are team findings, for the coach.
**Why:** Following Deming, we assume most of what we see is the system. Differences under the same constraints are learnable practice. This also gives leaders something useful that isn't a ranking.

### 25. When exceptions become defaults
**Decision:** Aints reports, as system findings, constraints that are genuine for some teams but adopted by all: private-by-default repositories, change freezes and release windows followed by teams they don't apply to.
**Why:** These are detectable (repo visibility, deployment cadence) and costly. A monthly release window caps whatever speed AI adds. Why a team follows such a constraint is a question for conversation, not an assumption about motive.

### 26. Where a coach starts
**Decision:** The rule for where a coach starts is the greatest value for the least effort, whichever team or system change that turns out to be. A team's trend is one input.
**Why:** A coach's time is the scarce resource. Neither the teams furthest along nor the teams just starting are the right place to begin by default; often, we assume, the greatest return is a change to the system.

---

## Transparency and use

### 27. Transparent both ways
*What leaders see is revised by decision 36.*

**Decision:**
- Every team is assessed; teams can't opt out. Assessment follows local law and any works-council or union agreements.
- The sponsor grants read access to every repository in scope before assessment begins.
- The method is open.
- Teams see their results first and can challenge them.
- No team is showcased without its agreement.
- Leaders see system findings in full and an aggregate picture of teams. Named team results reach leaders only after the team has seen them, always with system context.
- Results are never used for performance reviews, budgets or headcount, and this is agreed with leaders before assessment begins.
**Why:** Transparency exists so teams can inspect and adapt; used mainly for outside judgment, it makes the data meaningless. A coach hired by an organization will be expected to present findings; the protection lies in the form of the output and the terms of the engagement, not in withholding data.
**Rejected:** Opt-in assessment (lets teams opt out by default, and private repos make this easy). Percentile rankings and league tables.

### 28. Working with teams that need support
**Decision:** A sponsor may ask the coach to work with a particular team. That work is framed as support, not repair; the system is checked first; and terms are agreed with both sponsor and team.
**Why:** Attributing a problem to a team before ruling out the system contradicts the method, and coaching an assigned team only works if the team takes it on.

---

## Writing

### 29. How the docs make claims
**Decision:** Sourced claims are cited; vendor and sponsored sources are labeled. Beliefs and assumptions are marked as such ("we believe," "we assume"). The docs use US spelling and name no specific employer.
**Why:** Stated uncertainty is more credible than unstated certainty, and the docs should model the method they describe.

### 30. Delegation framing that was dropped
**Decision:** No "agents as teammates," no "private versus open" delegation, and no separate belief that agent work should belong to the team.
**Why:** Agents can't be accountable, so "teammates" misleads. Private versus open didn't hold up: shared configuration and team-reviewed PRs happen either way; making agent conversations visible leans toward surveilling individuals; and it would have biased scores toward autonomous agents. Evidence for it was one observation. The useful parts survive elsewhere: shared context as context engineering, and recorded rationale as written intent.

---

## This repository

### 31. Practice what Aints assesses
**Decision:** This repository should meet the standard its own docs describe for Sharing. When the docs name a good practice, the repo adopts it, or the gap is recorded openly.
**Why:** A tool that assesses engineering discipline loses credibility if its own repository doesn't show that discipline. It's also the most direct way to test whether the practices are workable.
