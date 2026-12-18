# Vision: Where Should a Coach Start?

## Purpose

Aints is a coaching tool. It helps a coach in a large organization read the system through the work of its teams, and decide where to focus their coaching.

We believe engineers have a responsibility to share better ways of working with each other. In our experience, people commit to greatness once they've seen it, so Aints is designed to shine a spotlight on the teams that are already showing what good looks like. Those teams can be helped to become great, and then help others do the same. As Jonathan Smart puts it, "Nail it before you scale it." The same holds for Aints itself: before running it across an organization, validate it against a handful of teams you can talk to.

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

## What an engagement is for: Doing the Work Right

Aints is about Doing the Work Right: delivering quickly and with control, recovering when the unexpected happens, and continuing to understand and own what is delivered. It leads with comprehension: it treats a team's understanding of what it ships as a subject to assess in its own right, not something to infer from speed and stability. Whether the organization is doing the right work, maximizing the flow of value to its customers, is a separate question that Aints doesn't answer.

### Speed and control, reported together

We believe an engagement's return is some combination of better delivery, sustained comprehension, and systemic blockers found and acted on. Better delivery means speed and control reported together: higher throughput and shorter cycle time, with a lower change failure rate and a lower time to restore service. They're named together because of what the evidence so far suggests. DORA's 2024 research found that, as AI adoption rose, delivery stability fell ([DORA 2024](https://dora.dev/research/2024/dora-report/2024-dora-accelerate-state-of-devops-report.pdf)). Its 2025 research found AI adoption associated with higher throughput, while the association with instability remained ([DORA 2025](https://services.google.com/fh/files/misc/2025_state_of_ai_assisted_software_development.pdf)). Both are surveys, so they show association, not cause. So speed reported on its own, we reason, would hide the part that was getting worse.

### Sustained comprehension is part of the return

We believe a team can stay fast and stable for a while as its understanding erodes, and that the cost arrives later, as slower and riskier change and harder incidents. So keeping that understanding as the team delegates more to agents is part of what an engagement returns, not a side effect of better delivery. That belief is why comprehension is its own dimension ([why it matters most](#comprehension-matters-most-so-it-should-be-most-visible)).

### What better delivery is worth

For leaders who want the link from these measures to value made explicit, we reason that:

- shorter cycle time gets work to customers, and learning back, sooner: if a capability is worth a certain amount per week, each week saved is worth that amount
- a lower change failure rate frees capacity now spent on rework
- a shorter time to restore service lowers what incidents cost
- higher throughput explores more options for the same spend
- we believe sustained comprehension protects how fast a team can deliver later, not just how fast it delivers now

We also reason that comparing teams on delivery measures gives wrong answers, not just unwelcome ones: different codebases, risk profiles and dependencies make the same number mean different things.

One caveat always goes with all of this: faster delivery of the wrong things just delivers the wrong things faster. Better delivery becomes value only when the organization is aiming at the right work.

How an engagement states its expected return, sets a delivery baseline, and gets leaders' commitment to act on system findings is in [METHODOLOGY.md](METHODOLOGY.md#before-an-engagement-starts).

## Reading the system through the work of its teams

Whatever Aints finds is shaped by the system people work in: tools, admin settings, policies, how work is organized. Following Deming, we assume most of what we see is the system.

But not all of it. Within the same system, under the same constraints, some teams still work differently, and that difference is practice that can be learned and shared. So Aints reports **system findings**, patterns common across teams, to whoever can change the system, and **team findings**, differences between teams under the same constraints, to the coach ([how they're reported](METHODOLOGY.md#system-findings-and-team-findings); the system signals are in [SIGNALS.md](SIGNALS.md#system-signals)). Where decisions sit is among the most important system findings.

This gives leaders something useful that isn't a ranking: what the system enables and what it blocks.

### When exceptions become defaults

One system pattern deserves special attention: a constraint that is genuine for some teams becomes the default for everyone. In our experience, it looks like this:

- **Private by default.** Some repositories hold sensitive data and must be restricted. Over time, every repository becomes private, whether it needs to be or not. The sensitive cases become a blanket reason, and sharing better ways of working gets harder for everyone.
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

Understanding code is no longer one thing. People can understand why a change was made and what it does while only an AI understands how the code does it. So Aints looks at comprehension in three layers, intent, behavior and implementation, defined in the [Maturity Model](MATURITY_MODEL.md#comprehension).

The question is no longer whether every person understands every line, a standard few teams met before AI. It's where each layer lives, and whether that holds up. An AI's understanding is real, but we assume it's fragile in three ways: it isn't kept between sessions, it may share blind spots with the agent that wrote the code, and someone has to check it. Aints treats it as neither equal to a person's understanding nor worthless.

A repository can't show understanding; that lives in people. It can show the conditions that make understanding likely, and the warning signs that it's missing: the [Maturity Model](MATURITY_MODEL.md#comprehension) names them, and [SIGNALS.md](SIGNALS.md#comprehension) says how Aints looks for each.

They are proxies, and all can mislead. So comprehension is set in conversation, never by the scanner. The repo signals raise the questions; the answers come from the team. Only people's understanding counts.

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

Aints reads the evidence teams leave in their GitHub repositories and assesses each team on three dimensions, AI Delegation & Governance, Engineering Practices and Comprehension, defined in the [Maturity Model](MATURITY_MODEL.md#the-three-dimensions).

### Observe, interpret, discuss

We have to make sense of what we find, and we have to discuss it, and what we think might be going on, with the people involved. So Aints works in three steps, each with its own rule: it observes only what teams and their tools declare, labels every interpretation as a hypothesis, and tests the hypotheses with the people involved ([how](METHODOLOGY.md#the-method-observe-interpret-discuss)).

Observing only what's declared means Aints never guesses at AI use from writing style. It will miss some teams; it won't invent any. When it sees no declared AI involvement, it reports delegation as unknown, not low, so no team is scored on which tool it uses ([when Aints can't see something](METHODOLOGY.md#when-aints-cant-see-something)).

Labeling interpretations matters because a maturity model can't avoid interpretation; it can avoid hiding it. v3 treated well-formed conventional commits as evidence of human review. The observation was accurate; the interpretation stopped being true once agents wrote the commits. Unlabeled, nobody questioned it.

Discussing matters because the people involved often explain what was observed better than the hypothesis did. When they show a hypothesis is wrong, the model changes.

This is inspect and adapt, applied to Aints itself.

Its three levels, Exploring, Practicing and Sharing, are named for what teams are doing, not for rank. Every team is learning; the levels describe where a coach's help fits, not a team's worth ([what each means](MATURITY_MODEL.md#the-three-levels)).

A 90-day window, recomputed monthly, shows which way each team is heading ([time and trend](MATURITY_MODEL.md#time-and-trend)).

## What a repository can and can't tell you

A repository shows what a team's way of working leaves behind. It doesn't show everything: comprehension lives in people's heads, not in code, and much of the work happens where Aints can't see it ([limitations](METHODOLOGY.md#limitations)).

So **Aints informs the coach's decision; it doesn't make it. It suggests where to look, and talking with the teams settles where to start.** The conversation is part of the method, not a footnote to it.

## Transparent both ways

Transparency lets teams inspect and adapt their own work. We believe that when it is used mainly for outside judgment, teams learn to manage what is visible, and the data stops meaning anything, an idea known as Campbell's law ([Campbell, 1979](https://doi.org/10.1016/0149-7189(79)90048-X)). That's also why Aints's results should never drive performance reviews, budgets or headcount: the more they do, the less they'll mean.

So Aints holds itself to the same standard it asks of teams, on terms agreed with leaders before any assessment begins. Every team is assessed, because system findings depend on broad coverage, and the sponsor grants read access to every repository in scope, since otherwise teams could opt out simply by never granting it. The method is open, and each team sees its own results first. Leaders see system findings and aggregates, and a team's own results only with its agreement, with one stated exception for a serious risk to customers or safety. [METHODOLOGY.md](METHODOLOGY.md#before-an-engagement-starts) states the terms in full, including [what leaders see](METHODOLOGY.md#what-leaders-see).

That agreement matters most for Comprehension, which depends on someone being willing to say "I approved this, but I couldn't explain how the code works." We believe that if such an answer can reach leaders with the team's name on it, teams will overstate their understanding, and the dimension Aints leads with stops meaning anything.

## What success looks like

- A coach knows where to start, with the evidence for each suggestion
- Conversations that confirm (or overturn) what the scanner found
- Teams with strong practices connected with teams that want to build them
- Over time, more teams sharing, and practices spreading from team to team rather than from slide decks

## The bigger picture

We expect the tools to keep changing every few months. What lasts is a team's ability to adopt new capabilities together, hold itself to a standard its tooling enforces, and keep understanding what it builds. We believe those teams will do well whatever comes next, and by sharing what works, they help everyone else get there too.

---

**Next:** See the [Maturity Model](MATURITY_MODEL.md).
