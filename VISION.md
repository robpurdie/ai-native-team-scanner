# Vision: Where Should a Coach Start?

## Purpose

Aints is a coaching tool. It helps a coach in a large organization read the system through the work of its teams, and decide where to focus their coaching.

We believe engineers have a responsibility to share better ways of working with each other. In our experience, people commit to greatness once they've seen it, so Aints is designed to shine a spotlight on the teams that are already showing what good looks like. Those teams can be helped to become great, and then help others do the same. As Jonathan Smart puts it, "Nail it before you scale it."

## What we mean by AI-native

**AI-native means speed with control and comprehension.**

- **Speed** comes from delegating work to agents.
- **Control** comes from engineering discipline built into the tooling.
- **Comprehension** means the team still understands and owns everything it ships, with its intent (goals, constraints, rationale) written down where both people and agents can read it.

In our view, most teams today are *AI-assisted*: the same way of working, with AI tools added. *AI-native* is a way of working designed around agents.

AI-native is a direction, not a status. It is an adaptive capability, of teams and of the organizations around them, and it is never finished, because we expect the tools to keep changing every few months. Every level in Aints is moving in this direction; none of them has arrived.

## The problem

AI tool adoption among software engineers is now close to universal. [DORA's 2025 research](https://services.google.com/fh/files/misc/2025_state_of_ai_assisted_software_development.pdf) reports: "The majority of survey respondents (90%) use AI as part of their work." [DX](https://www.atlassian.com/blog/ai-at-work/measuring-and-orchestrating-ai-across-the-full-engineering-lifecycle), a vendor of developer-productivity measurement, reports adoption above 95% across the 500+ organizations it studies (reported on Atlassian's blog). Using AI no longer tells one team from another. What does is *how* teams use it:

- whether engineering discipline is **built into the tooling**, or left to instruction files and good intentions
- whether the team still **understands and owns** what it ships

A coach trying to help a whole organization improve has to start somewhere. Sometimes the greatest return comes from strengthening a team whose practices can spread to others. Often, we assume, it comes from changing something in the system that holds every team back. But one coach, or a small coaching team, can't observe hundreds of teams directly to tell which is which.

## Reading the system through the work of its teams

Whatever Aints finds is shaped by the system people work in: tools, admin settings, policies, how work is organized. Following Deming, we assume most of what we see is the system.

But not all of it. Within the same system, under the same constraints, some teams still work differently, and that difference is practice that can be learned and shared. So Aints reports two kinds of findings:

- **System findings:** patterns common across teams, for whoever can change the system. Where decisions sit is among the most important: who must approve a merge, whether teams can change their own CI and agent configuration, and whether agent capabilities are controlled by teams or switched on and off centrally. Another is whether repositories are visible across the organization by default, or private by default. Some code has good reason to be restricted: sensitive data, security, regulation. But when everything is private whether it needs to be or not, the sensitive cases become a blanket reason, and sharing better ways of working gets harder for everyone.
- **Team findings:** differences between teams under the same constraints, for the coach

This gives leaders something useful that isn't a ranking: what the system enables and what it blocks.

### When exceptions become defaults

One system pattern deserves special attention: a constraint that is genuine for some teams becomes the default for everyone. In our experience, it looks like this:

- **Private by default.** Some repositories hold sensitive data and must be restricted. Over time, every repository becomes private, whether it needs to be or not.
- **Change freezes.** Teams working on financial systems stop changes at quarter-end, for good reason. Teams with no financial systems adopt the same freeze.
- **Release windows.** Teams whose changes touch large systems without automated end-to-end testing can only deploy in scheduled monthly windows. Teams with no such dependencies deploy on the same monthly schedule.

The last of these matters most for AI. If agents help a team produce changes several times faster, but the team still deploys once a month, the extra speed just waits in a queue. By the reasoning of the theory of constraints (Goldratt, *The Goal*, 1984), AI speeds up the part of the system that wasn't the constraint. And for the teams that really do have the dependency, the fix isn't a team behavior; it's investment in automated testing, which only the system can make.

Patterns like these should be visible in repositories: repository visibility, deployment cadence, and quiet periods that line up with someone else's calendar. Aints reports them as system findings. Why a team follows a constraint that doesn't apply to it is a question for the conversation, not an assumption: start with the observation ("you deploy monthly, but nothing you own depends on the shared release; what's the thinking there?") and listen.

A repository is not a team. In large organizations one repo can hold dozens of teams, and one team can own many repos. Aints groups work by declared ownership (CODEOWNERS files and GitHub team membership). Where ownership is stale or missing, that's a finding too.

## What we believe

### AI amplifies whatever it lands on

AI adoption and engineering discipline are inseparable. AI makes strong practices stronger and weak practices more dangerous. [DORA's 2025 research](https://services.google.com/fh/files/misc/2025_state_of_ai_assisted_software_development.pdf) reached the same conclusion: AI's primary role in software development is that of an amplifier.

Strong delegation on a weak foundation, or on changes nobody understands, is a red flag, not a strength. Aints doesn't combine a team's three dimensions into one overall level. Each team is reported as a profile: a level on each dimension, with observations, hypotheses and questions. We believe one level hides differences that matter: two teams with the same overall level can need very different coaching.

### Comprehension matters most, so it should be most visible

Good engineering discipline has always assumed the team understands what it is building. AI makes that assumption worth stating. We believe agents produce code faster than people can understand it, and the code looks clean while understanding quietly drains away. This is *comprehension debt*: the gap between the code that exists and the code any human understands ([Osmani](https://addyosmani.com/blog/comprehension-debt/)). One study, by researchers at Anthropic, an AI vendor, points the same way: developers learning an unfamiliar Python library with AI help scored 4.15 points lower than those without, on a 27-point quiz about it, 15.4% of the maximum score ([Shen and Tamkin, 2026](https://arxiv.org/abs/2601.20245v3)). It studied 52 developers in one session of about an hour, so it shows learning in the moment, not established teams over time.

Tests and CI make AI-generated code safer to ship. They don't make anyone understand it. We believe the part of the definition that matters most should be the most visible, so comprehension is its own **dimension**, alongside delegation and engineering practice, not folded into either. Strong engineering can't make up for weak comprehension, however green the builds. So weak Comprehension is the report's most prominent risk flag (for example, strong delegation with weak comprehension), and Comprehension is never presented as a footnote to the other two dimensions.

Understanding code is no longer one thing. People can understand why a change was made and what it does while only an AI understands how the code does it. So Aints looks at comprehension in three layers:

- **Intent:** why the change was made: its goals, constraints and rationale
- **Behavior:** what a change does, when it fails, and what its tests prove
- **Implementation:** how the code does it

The question is no longer whether every person understands every line, a standard few teams met before AI. It's where each layer lives, and whether that holds up. An AI's understanding is real, but we assume it's fragile in three ways: it isn't kept between sessions, it may share blind spots with the agent that wrote the code, and someone has to check it. Aints treats it as neither equal to a person's understanding nor worthless.

A repository can't show understanding; that lives in people. It can show the conditions that make understanding likely, and the warning signs that it's missing:

- **Ownership:** how many people have changed or reviewed each area of the code, and whether agent-written code has since been reworked by a person
- **Review:** review depth relative to the size of a change, and whether changes are small enough to understand
- **Aftermath:** agent changes reverted or substantially rewritten soon after merging
- **Intent:** specs, plans, decision records and PRs linked to an issue. An agent can write a spec as easily as code, so a spec shows that intent was written down, not that the team understands it

All of these are proxies, and all can mislead. So comprehension is set in conversation, never by the scanner. The repo signals raise the questions; the answers come from the team. The coach takes a recent agent-written change and, for each layer, asks whether whoever directed or approved it understands it, and how many people on the team do. Only people's understanding counts.

### Discipline is becoming infrastructure

An instruction file is a soft constraint: it expresses intent, and agents can drift from it. Hooks, required checks, branch protection and CI that runs on every agent PR are hard constraints. A configuration file without enforcement behind it is a good intention. In our experience, well-intentioned teams drift from their own working agreements, and agents often ignore them. That's why Aints looks for discipline built into tooling. Enforcement isn't a sign of distrust; it's how a team keeps its promises to itself.

We believe teams are moving their discipline out of documents and into tooling. Aints looks for that.

### Context is part of the discipline

Agents work from the context they're given: documentation, agent configuration, skills, and the written rationale for how the system is the way it is. An agent starts most sessions cold, carrying none of the knowledge a team built up over years ([Osmani](https://addyosmani.com/blog/intent-debt/)). So maintaining that context, sometimes called *context engineering*, is now part of engineering practice, not an afterthought. What matters isn't whether a team has documentation or an agent configuration file, but whether the team keeps it current, together, as the system changes.

### One builder is fine; one owner isn't

One person directing many agents can build a great deal. Owning it is different. However many agents a team runs, every part of the system needs more than one human who understands it. A bus factor of one is fragile, however impressive the output.

### Review is where the work is now

We believe code has become cheap while knowing whether it is right has not, and that review is becoming the bottleneck. Many teams are trying to automate their way past it. In one 2026 survey, 45% named review capacity as their biggest bottleneck, and 47% said their organizations rely on agents to review the code agents wrote ([LeadDev, via VentureBeat](https://venturebeat.com/technology/nearly-half-of-surveyed-engineers-and-leaders-say-the-ai-agents-that-write-their-code-also-review-it); sponsored by an AI code review vendor). Automated review catches defects, but we believe it can't do review's other job: spreading understanding across the team. Emerging practice includes reviewing plans before code is written, routing changes by risk, and keeping humans on the changes that matter ([IEEE Spectrum](https://spectrum.ieee.org/ai-code-review-software-engineers)).

## The approach

Aints reads the evidence teams leave in their GitHub repositories and assesses each team on three dimensions:

1. **AI Delegation & Governance:** how the team governs the work it delegates to agents: review, verification, maintained configuration
2. **Engineering Practices:** the discipline that makes delegation safe: tooling, tests and the context agents work from
3. **Comprehension:** whether the team still understands and owns what it ships, layer by layer. The repository raises the questions; the conversation sets the level

### Observe, interpret, discuss

We have to make sense of what we find, and we have to discuss it, and what we think might be going on, with the people involved. Aints works in three steps, each with its own rule:

1. **Observe:** only what teams and their tools declare, such as agent-authored PRs, issues assigned to agents, co-author trailers, AI tool names in commit subjects and committed configuration. Aints never guesses at AI use from writing style. It will miss some teams; it won't invent any. And when it sees no declared AI involvement, it reports delegation as unknown, not low: teams working with agents in their editors leave few traces, and which agents a team can use can be decided for it. Aints shouldn't score a team on which tool it uses.
2. **Interpret:** every interpretation is labeled as a hypothesis, with the evidence for it and what would prove it wrong. A maturity model can't avoid interpretation; it can avoid hiding it. (v3 treated well-formed conventional commits as evidence of human review. The observation was accurate; the interpretation stopped being true once agents wrote the commits. Unlabeled, nobody questioned it.)
3. **Discuss:** test the hypotheses with the people involved. Share the observation first and ask what they make of it ("most of your PRs merge within minutes of opening; what's going on there?") before offering a hypothesis. Often they explain it better than the hypothesis did. When they show a hypothesis is wrong, the model changes.

This is inspect and adapt, applied to Aints itself.

Its three levels, Exploring, Practicing and Sharing, are named for what teams are doing, not for rank. Every team is learning; the levels describe where a coach's help fits, not a team's worth.

A 90-day window, recomputed monthly, shows which way each team is heading.

## What a repository can and can't tell you

A repository shows what a team's way of working leaves behind. It doesn't show everything: much agentic work happens in agent sessions, chat threads and tickets, and comprehension lives in people's heads, not in code.

So **Aints informs the coach's decision; it doesn't make it. It suggests where to look, and talking with the teams settles where to start.** The conversation is part of the method, not a footnote to it.

## Transparent both ways

Transparency lets teams inspect and adapt their own work. We believe that when it is used mainly for outside judgment, teams learn to manage what is visible, and the data stops meaning anything, an idea known as Campbell's law ([Campbell, 1979](https://doi.org/10.1016/0149-7189(79)90048-X)). That's also why Aints's results should never drive performance reviews, budgets or headcount: the more they do, the less they'll mean.

So Aints holds itself to the same standard it asks of teams:

- **Every team is assessed.** Teams can't opt out: system findings depend on broad coverage. Assessment follows local law and any works-council or union agreements.
- **The method is open.** Every signal, threshold and rule is published.
- **Teams see their results first.** Each team sees what Aints found about it before anyone else does, and can challenge it.
- **Showcasing is by agreement.** No team is held up as an example to others without saying yes first.
- **Leaders see what they can act on.** Leaders see system findings and aggregates. A pattern is reported to leaders only when enough teams show it that no single team can be identified.
- **Each team decides what of its own results leaders see.** The coach brings a named result to leaders only with the team's agreement, and teams that are struggling are never named. Leaders see how many teams chose to share, never which; for example, "9 of 14 teams shared their results." We assume this number says something about trust in the engagement; it is never a target for teams. Comprehension depends on someone being willing to say "I approved this, but I couldn't explain how the code works." We believe that if such an answer can reach leaders with the team's name on it, teams will overstate their understanding, and the dimension Aints leads with stops meaning anything.
- **One exception, stated before the engagement starts.** Where a team's results show a serious risk to customers or safety, the coach raises that risk with leaders, naming the team. The coach goes to the team first and tells them what will be raised and why, and raises the risk, not the team's whole results.
- **Access comes with the engagement.** The sponsor grants read access to every repository in scope before assessment begins. Otherwise teams can opt out simply by never granting it.
- **Terms come first.** Aints's results are never used for performance reviews, budgets or headcount, and we agree on that with leaders before any assessment begins.

## What success looks like

- A coach knows where to start, with the evidence for each suggestion
- Conversations that confirm (or overturn) what the scanner found
- Teams with strong practices connected with teams that want to build them
- Over time, more teams sharing, and practices spreading from team to team rather than from slide decks

## The bigger picture

We expect the tools to keep changing every few months. What lasts is a team's ability to adopt new capabilities together, hold itself to a standard its tooling enforces, and keep understanding what it builds. We believe those teams will do well whatever comes next, and by sharing what works, they help everyone else get there too.

---

**Next:** See the [Maturity Model](MATURITY_MODEL.md).
