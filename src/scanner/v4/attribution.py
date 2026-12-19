"""Which team each merged PR counts toward, through one person (DECISIONS.md, decisions 38 and 39).
Attribution only: no signals, levels or wording. People are used only to find the team, so nothing
here counts anything per person.
"""

from scanner.v4.detectors import (
    assigned_people,
    human_coauthors,
    is_deleted_account,
    latest_human_approval,
)
from scanner.v4.models import (
    AccountKind,
    AccountLists,
    Attribution,
    NotOnRoster,
    PullRequest,
    Roster,
)


def _team(login: str, roster: Roster) -> str | None:
    """The one team a person's work counts toward, or None when they aren't on the roster."""
    return roster.team_of.get(login.lower())


def _agent_pr_people(pr: PullRequest, roster: Roster, lists: AccountLists) -> tuple:
    """The people an agent's PR counts toward a team through: those named by the first way that
    names anyone, whether or not they're on the roster. A way that names people on different teams
    doesn't decide, so the next one is tried. Empty when no way decides.
    """
    approval = latest_human_approval(pr, lists)
    ways = (
        human_coauthors(pr, lists),
        assigned_people(pr, lists),
        (approval.reviewer,) if approval else (),
    )
    for people in ways:
        if len({_team(login, roster) for login in people}) == 1:
            return people
    return ()


def attribute(pulls: list, kinds: dict, roster: Roster, lists: AccountLists) -> Attribution:
    """Each counted PR in exactly one place: a team, or the group that isn't on the roster. kinds
    is each author's AccountKind.
    """
    teams: dict = {}
    outside = NotOnRoster()
    logins: dict = {}  # by lower case, so a login is listed once
    for pr in pulls:
        if kinds[pr.author] is AccountKind.AGENT:
            people = _agent_pr_people(pr, roster, lists)
        else:
            people = (pr.author,)
        if not people:
            outside.no_person.append(pr.number)
            outside.reviews_unread += pr.reviews_unread
            continue
        team = _team(people[0], roster)
        if team is not None:
            teams.setdefault(team, []).append(pr)
            continue
        outside.pr_numbers.append(pr.number)
        for login in people:
            if is_deleted_account(login):
                outside.deleted = True
            else:
                logins.setdefault(login.lower(), login)
    outside.logins = tuple(logins[key] for key in sorted(logins))
    return Attribution(
        teams=teams,
        not_on_roster=outside,
        quiet_teams=tuple(name for name in roster.teams if name not in teams),
    )
