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
    question="Some of the code changed this quarter has no named owner. Who looks after it?",
)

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
)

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
    question=(
        "If the one person who's worked on this area this quarter were away, who would pick it up?"
    ),
)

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
        "the code, a layer of a change (intent, behavior or implementation) may rest on one "
        "person, or on an AI alone."
    ),
    would_prove_wrong=(
        "For a recent agent-written change, more than one person can say why it exists and what "
        "it does, when it fails and what its tests prove; and people, or an AI whose work is "
        "checked independently, hold how the code does it."
    ),
    question=(
        "For each layer, who holds it (people, agents, written artifacts), and is it more than "
        "one person? Intent: why does it exist? Behavior: what does it do, when does it fail, and "
        "what do its tests prove? Implementation: how does the code do it?"
    ),
)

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
