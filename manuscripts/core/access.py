"""
Which manuscripts a person may see.

A person is identified by email, which links their login to their record
in the people store. Editors, Managing Editors and Deputy Editors
(SEES_ALL_ROLES) may see every manuscript; anyone else may see the
manuscripts they wrote (their email is among the authors') and
those they referee. Someone with no record sees nothing.

(This is about seeing a manuscript; what someone may *do* to one is
decided by the state table in query.py.)
"""
from backendcore.common.constants import EMAIL

import manuscripts.core.query as mqry
from manuscripts.core.fields import AUTHORS, LAST_UPDATED, REFEREES
import people.query as pqry
from people.roles import EDITORIAL_ROLES

ALL = 'all'
AS_AUTHOR = 'author'
AS_REFEREE = 'referee'

# Roles whose holders may see every manuscript.
SEES_ALL_ROLES = EDITORIAL_ROLES


def _same_email(a, b):
    return bool(a) and bool(b) and a.strip().lower() == b.strip().lower()


def wrote(person: dict, manu: dict) -> bool:
    """Is this person one of the manuscript's authors?"""
    email = (person or {}).get(EMAIL)
    return any(_same_email(author.get(EMAIL), email)
               for author in manu.get(AUTHORS) or [])


def referees(person: dict, manu: dict) -> bool:
    """Is this person refereeing the manuscript?"""
    if not person:
        return False
    return pqry.get_id(person) in (manu.get(REFEREES) or {})


def sees_all(person: dict) -> bool:
    """May this person see every manuscript?"""
    return bool(person) and any(pqry.has_role(person, role)
                                for role in SEES_ALL_ROLES)


def can_see(person: dict, manu: dict) -> bool:
    if not person:
        return False
    return sees_all(person) or wrote(person, manu) \
        or referees(person, manu)


def _person(email):
    return pqry.fetch_by_email(email.strip().lower()) if email else None


def may_see_all(email: str) -> bool:
    """May the person with this email see every manuscript?"""
    return sees_all(_person(email))


def may_see(email: str, manu_id: str) -> bool:
    """May the person with this email see this manuscript?"""
    mqry.refresh()
    manu = mqry.fetch_by_key(manu_id)
    return bool(manu) and can_see(_person(email), manu)


def visible_manuscripts(email: str) -> dict:
    """
    The manuscripts the person with this email may see, newest first, as
    lists of (manuscript id, manuscript):
    {ALL: [...]} for anyone who sees_all(), else
    {AS_AUTHOR: [...], AS_REFEREE: [...]}.
    Someone with no record gets {AS_AUTHOR: [], AS_REFEREE: []}.
    """
    person = _person(email)
    mqry.refresh()      # submissions may have come in through other workers
    manus = sorted(mqry.fetch_dict().items(),
                   key=lambda item: item[1].get(LAST_UPDATED) or '',
                   reverse=True)
    if sees_all(person):
        return {ALL: manus}
    return {
        AS_AUTHOR: [(i, m) for i, m in manus if wrote(person, m)],
        AS_REFEREE: [(i, m) for i, m in manus if referees(person, m)],
    }
