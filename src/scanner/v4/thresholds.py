"""Every v4 threshold, in one place, each with its hypothesis text from SIGNALS.md.

No threshold has been tested against real teams. Each is a starting value, calibrated for each
organization (DECISIONS.md, decision 21). Change a value here and nowhere else.
"""

from scanner.v4.models import LevelThreshold, Threshold

MIN_MERGED_PRS = Threshold(
    value=10,
    name="Enough data",
    source="SIGNALS.md, Enough data",
    hypothesis="Below a minimum, there's too little work to read any pattern from.",
    would_prove_wrong=(
        "Teams below the threshold whose patterns turn out to be clear and stable, or teams "
        "above it whose readings keep being disproved in conversation."
    ),
    question="Not much of your work shows up here. Where does it happen?",
)

MIN_AGENT_INVOLVED_PRS = Threshold(
    value=5,
    name="Declared AI involvement",
    source="SIGNALS.md, Declared AI involvement",
    hypothesis=(
        "Where a team declares AI involvement, Aints knows which work to look at when asking "
        "how agent work is governed."
    ),
    would_prove_wrong=(
        "Declared involvement that doesn't match how the team actually works (for example, a "
        "trailer added to every commit by default)."
    ),
    question=(
        "How does your team work with agents day to day, and how much of that shows up in the "
        "repository?"
    ),
)

MAX_UNOWNED_FILE_SHARE = Threshold(
    value=0.20,
    name="Team grouping",
    source="SIGNALS.md, Team grouping",
    hypothesis=(
        "Where ownership isn't declared, or names a team that no longer works on that code, "
        "nobody is clearly responsible for it."
    ),
    would_prove_wrong="Ownership is clear and agreed, and recorded somewhere other than GitHub.",
    # {days} is the scan's window length, filled in by the assessment.
    question="Some of the code changed in the {days} days has no named owner. Who looks after it?",
)

# Team grouping's question when the repository has no CODEOWNERS file, so none of the code has a
# named owner (#37). {days} is the scan's window length.
NO_CODEOWNERS_QUESTION = "Who looks after the code changed in the {days} days?"

# Team grouping's question about agents' pull requests that name no person (#87).
NO_PERSON_QUESTION = "Who directed this work, and who checked it before it was merged?"

CHANGES_WITH_TESTS = LevelThreshold(
    practicing=0.50,
    sharing=0.75,
    name="Changes arrive with tests",
    source="SIGNALS.md, 6. Changes arrive with tests",
    hypothesis=(
        "A team whose changes arrive with tests is checking that new or changed behavior works."
    ),
    would_prove_wrong=(
        "Changes that legitimately need no new tests, such as restructuring code without "
        "changing what it does, while existing tests already cover it. Or test changes that "
        "don't actually test the change."
    ),
    question=("Here are changes that arrived without tests. How did you know they worked?"),
    sharing_reading=(
        "The team checks that new or changed behavior works, even when agents write the code."
    ),
    healthy_would_prove_wrong="Test changes that don't actually test the change.",
)

CI_RAN = LevelThreshold(
    practicing=0.80,
    sharing=0.95,
    name="CI ran on merged PRs",
    source="SIGNALS.md, 5. Discipline built into tooling (a)",
    hypothesis=(
        "A team whose rules are enforced by tooling keeps them; a team whose rules live only in "
        "documents drifts from them, however good its intentions."
    ),
    would_prove_wrong=(
        "A team that holds to its practices consistently with no enforcement in place."
    ),
    question=(
        "Which of your team's rules would stop a change, and which rely on people remembering?"
    ),
    sharing_reading="The team's rules are enforced by tooling, not left to memory.",
    healthy_would_prove_wrong=(
        "Checks that run but aren't required, so a change could merge without them."
    ),
)

CHECKS_REQUIRED = LevelThreshold(
    practicing=0,  # no condition: a branch that requires no check is Practicing (decision 41)
    sharing=1,  # checks GitHub's settings require before merging into the default branch
    name="Checks required before merging",
    source="SIGNALS.md, 5. Discipline built into tooling (b)",
    hypothesis=CI_RAN.hypothesis,
    would_prove_wrong=CI_RAN.would_prove_wrong,
    question=CI_RAN.question,
    sharing_reading="No change reaches the main line of code without passing its checks.",
    healthy_would_prove_wrong=(
        "Required checks that test little, or that admins routinely bypass."
    ),
)

CHANGES_THROUGH_PRS = LevelThreshold(
    practicing=0,  # no condition: below 95% is Practicing, never Exploring (decision 42)
    sharing=0.95,  # of updates to the default branch, through a merged PR
    name="Changes arrive through pull requests",
    source="SIGNALS.md, 5. Discipline built into tooling (c)",
    hypothesis=CI_RAN.hypothesis,
    would_prove_wrong=CI_RAN.would_prove_wrong,
    question=CI_RAN.question,
    sharing_reading="Every change is open to review before it joins the main line of code.",
    healthy_would_prove_wrong="Pull requests opened and merged at once, with nobody else looking.",
)

# Signal 5c's question when GitHub's record of changes to the branch couldn't be read whole, or
# can't settle it: {branch} is the default branch, as the report names it.
CHANGES_THROUGH_PRS_UNKNOWN_QUESTION = (
    "How do changes reach {branch}: always through a pull request, or sometimes pushed directly?"
)

# Signal 5c's question about rewrites of the branch's history (decision 42): neutral, since a
# rewrite can have good reasons. {dates} are the rewrites' dates.
REWRITE_QUESTION = (
    "The main line's history was rewritten on {dates}. What was the rewrite for, and did anyone "
    "check what it changed?"
)
REWRITES_QUESTION = (
    "The main line's history was rewritten on {dates}. What were the rewrites for, and did anyone "
    "check what they changed?"
)

# Signal 5b's question when GitHub's settings couldn't be read whole: {branch} is the default
# branch, as the report names it.
CHECKS_REQUIRED_UNKNOWN_QUESTION = (
    "Does anything stop a change being merged into {branch} when its checks fail or haven't run?"
)

# How many required checks a finding names before saying how many more there are.
MAX_LISTED_CHECKS = 10

# How many pushes of each kind a signal-5c finding lists by commit before saying how many more there
# are: those pushed directly, and those by automation.
MAX_LISTED_PUSHES = 10

HUMAN_REVIEW = LevelThreshold(
    practicing=0.50,
    sharing=0.90,
    name="Human review of agent work",
    source="SIGNALS.md, 1. Human review of agent work",
    hypothesis=(
        "Agent output that a person approves before it's merged is being governed; agent output "
        "merged without a person's approval is not."
    ),
    would_prove_wrong=(
        "Review happening in a way GitHub doesn't record, such as pairing on the change, or "
        "reviewing the agent's plan before it wrote any code."
    ),
    question=(
        "Here are agent PRs that merged without a recorded approval. How did someone check them?"
    ),
    sharing_reading="Agent work is read and approved by a person before it's merged.",
    healthy_would_prove_wrong=(
        "Approvals recorded without anyone reading the change, given to unblock a merge."
    ),
)

# Signal 1 needs this many agents' merged PRs in the window; fewer, and it's unknown. Agents' PRs
# are those from agent accounts, and those a listed agent app opened for a person where someone
# else could approve them (decision 43), not every agent-involved PR (SIGNALS.md, signal 1).
MIN_AGENT_ACCOUNT_PRS = 5

# Signal 1's question when it's unknown: there are no PRs to show (SIGNALS.md, signal 1).
HUMAN_REVIEW_UNKNOWN_QUESTION = "When an agent writes a change, what happens before it's merged?"

VERIFICATION = LevelThreshold(
    practicing=0.70,
    sharing=0.95,
    name="Verification of agent work",
    source="SIGNALS.md, 2. Verification of agent work",
    hypothesis=(
        "Agent output that passes automated checks before merging is being verified; output "
        "merged with checks failing or not run is not."
    ),
    would_prove_wrong=(
        "Verification that happens outside GitHub, such as a separate test system that doesn't "
        "report back to the PR."
    ),
    question="These agent PRs merged without checks passing. What happened there?",
    sharing_reading="Agent output is verified before it's merged.",
    healthy_would_prove_wrong="Checks that pass without testing what matters.",
)

# A Comprehension question, not a counting signal (decision 32): it raises its question when fewer
# than this share of areas changed in the window have MIN_PEOPLE_PER_AREA people.
OWNERSHIP_SPREAD = Threshold(
    value=0.80,
    name="Ownership spread",
    source="SIGNALS.md, 8. Ownership spread",
    hypothesis=(
        "An area that only one person has worked on depends on that person; if they leave, "
        "nobody understands it."
    ),
    would_prove_wrong=(
        "Others understand the area through work GitHub doesn't record, such as pairing, "
        "walkthroughs or shared design sessions."
    ),
    # {days} is the scan's window length, filled in by the assessment.
    question=(
        "If the one person who's worked on this area in the {days} days were away, who would "
        "pick it up?"
    ),
)

# A Comprehension question, not a counting signal (decision 32): it raises its question when more
# than this share of reviewed PRs are quick approvals.
REVIEW_DEPTH = Threshold(
    value=0.30,
    name="Review depth relative to size",
    source="SIGNALS.md, 10. Review depth relative to size",
    hypothesis=(
        "A large change approved within minutes, without comment, may not have been read closely."
    ),
    would_prove_wrong=(
        "The change was reviewed another way. Teams that pair or mob (work on a change together, "
        "live) can leave no review comments at all, because the review happened while the "
        "code was written."
    ),
    question=(
        "Many of your large changes were approved within minutes of their last change, without "
        "comment. How were they reviewed?"
    ),
)

# What makes a quick approval (signal 10). Each is a starting hypothesis, untested against real
# teams, like every threshold here (decision 21).
QUICK_APPROVAL_MIN_LINES = 200  # lines changed, leaving out generated, lock and third-party files
QUICK_APPROVAL_MINUTES = 10  # from the PR's last change to its latest approval by a person

AGENT_CONFIG_MAINTAINED = LevelThreshold(
    practicing=1,  # merged PRs in the window that changed agent configuration
    sharing=2,  # people who wrote or approved those changes (with at least one change)
    name="Agent configuration maintained",
    source="SIGNALS.md, 4. Agent configuration maintained",
    hypothesis=(
        "Configuration the team keeps changing, together, is part of how it works. Configuration "
        "nobody has touched is likely drifting from how the team works now."
    ),
    would_prove_wrong=(
        "Configuration that is stable because it's still right, confirmed by the team."
    ),
    question=("When did your agent instructions last change, and who decides what goes in them?"),
    sharing_reading=(
        "The team keeps its agent instructions current, together, as part of how it works."
    ),
    healthy_would_prove_wrong=(
        "Changes that touch the files in passing, while the instructions that matter go stale."
    ),
)

# Signal 4 when the configuration changed in the window, but one person wrote or approved every
# change: the reading, and what would prove it wrong, for that case.
AGENT_CONFIG_ONE_PERSON = Threshold(
    value=AGENT_CONFIG_MAINTAINED.sharing,
    name="Agent configuration maintained, by one person",
    source="SIGNALS.md, 4. Agent configuration maintained (when one person keeps it)",
    hypothesis=(
        "Instructions the team keeps changing, together, are part of how it works. Kept by one "
        "person, they reflect one person's view of how the team works."
    ),
    would_prove_wrong=(
        "Others shape the instructions in ways GitHub doesn't record, such as agreeing changes "
        "before one person makes them."
    ),
    question=AGENT_CONFIG_MAINTAINED.question,
)

AGENT_CONFIG_OUTSIDE = Threshold(
    value=0,
    name="Agent configuration kept outside the repository",
    source="SIGNALS.md, 4. Agent configuration maintained; DECISIONS.md, decision 10",
    hypothesis=(
        "Agent configuration kept outside the repository, such as personal or organization-wide "
        "settings, can't be seen with read access. What can't be seen isn't evidence that the "
        "practice is missing."
    ),
    would_prove_wrong=(
        "The team's agents work from no instructions or settings at all, confirmed by the team."
    ),
    question="Where does your team keep the instructions and settings its agents work from?",
)

# Part of signal 8's question: an area needs this many people.
MIN_PEOPLE_PER_AREA = 2

# Definitions, not thresholds: they carry hypothesis text too, so it lives here as well.

COMPREHENSION = Threshold(
    value=0,
    name="Comprehension",
    source="METHODOLOGY.md, Comprehension",
    hypothesis=(
        "A repository can't show understanding, only the conditions for it. Where agents write "
        "the code, whoever accepted a change may not understand why it was made or what it does, "
        "and nobody may understand how the code does it."
    ),
    # The report names the anchor PR in place of "the change".
    would_prove_wrong=(
        "More than one person on the team, including whoever directed or approved the change, "
        "understands why it was made, what it does and when it fails, and how the code does it."
    ),
    question=(
        "For each layer, does whoever directed or approved the change understand it, and how many "
        "people on the team do?"
    ),
)

# The Comprehension question as the report asks it: one row per layer, and a column for the
# coach to fill in (METHODOLOGY.md, Comprehension).
COMPREHENSION_LAYERS = (
    ("Intent", "Why was the change made?"),
    ("Behavior", "What does it do, when does it fail, and what do its tests prove?"),
    ("Implementation", "How does the code do it?"),
)
COMPREHENSION_ANSWER_COLUMN = (
    "Does whoever directed or approved it understand it? How many people on the team do?"
)

# What Comprehension needs at each level, set in conversation (DECISIONS.md, decision 34). Only
# people's understanding counts.
COMPREHENSION_LEVELS = {
    "Exploring": (
        "Whoever directed or approved the change doesn't understand its intent or its behavior"
    ),
    "Practicing": (
        "Whoever directed or approved the change understands its intent and behavior. "
        "Implementation may be understood by one person or by none"
    ),
    "Sharing": "More than one person on the team understands every layer, implementation included",
}

# Where to start the conversation (METHODOLOGY.md): Comprehension's opening question, and the
# one question asked of every practice that meets its Sharing value (decision 2).
COMPREHENSION_OPENING = (
    "Does whoever directed or approved it understand why the change was made, what it does and "
    "when it fails, and how the code does it? How many people on the team understand each of "
    "those?"
)
SPOTLIGHT_QUESTION = (
    "How does this practice help your team, and what advice would you give a team just starting "
    "out with it?"
)

# What the report calls each signal (SIGNALS.md, each signal's plain name). The headings keep the
# original names, which `source` cites.
PLAIN_NAMES = {
    "1": "Human review of agent work",
    "2": "Agent changes pass their checks",
    "3": "Controls that stop agents weakening checks",
    "4": "Agent instructions kept up to date",
    "5a": "Checks run on every change",
    "5b": "Checks required before merging",
    "5c": "Changes arrive through pull requests",
    "6": "Changes arrive with tests",
    "7": "Tests weakened alongside code",
    "8": "People per area",
    "9": "Changes small enough to understand",
    "10": "Review depth relative to size",
    "11": "Context kept current",
    "12": "Rework of agent changes",
    "13": "Intent written down",
    "S1": "Private by default",
    "S2": "Shared release windows and change freezes",
    "S3": "Where decisions sit",
    "S4": "Agent capabilities switched on and off centrally",
}

PEOPLE_AND_BOTS = Threshold(
    value=0,
    name="People and bots",
    source="SIGNALS.md, People and bots",
    hypothesis=("Counting bots as people distorts every measure of who reviews and owns the work."),
    would_prove_wrong=(
        "Nothing here is a judgment about a team; this is a definition. It's wrong if it "
        "misclassifies an account, which the team can correct."
    ),
    question="Are there accounts here that are really automation?",
)

BOT_PULL_REQUESTS = Threshold(
    value=0,
    name="Pull requests from bots",
    source="SIGNALS.md, Enough data (open question)",
    hypothesis=(
        "Pull requests opened by automation, such as dependency updates, aren't the team's own "
        "work, so counting them would overstate how much there is to read. This is an open "
        "question: v4 leaves them out of the minimum and of every rate for now."
    ),
    would_prove_wrong=(
        "Bot pull requests that the team reviews and shapes as closely as its own work."
    ),
    question="How does your team handle the pull requests its automation opens?",
)
