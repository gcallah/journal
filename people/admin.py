"""
Listing and adding people on the journal's records, and who may do it.

Editors, Managing Editors and Deputy Editors (the people who may see
every manuscript) may list and add people. Everyone added gets at least
one role. Adding someone already on the records (matched by email)
gives them the new roles and leaves the rest of their record alone,
except that an affiliation given fills in a blank one.

This records people and their roles; it doesn't create logins.
"""
import re

from backendcore.common.constants import EMAIL

import manuscripts.core.access as acc
import people.query as pqry
import people.roles as rls
from people.fields import AFFILIATION, NAME

EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s.]+$')
MAX_LEN = 200


def may_add_people(email: str) -> bool:
    """May the person with this email add people?"""
    return acc.may_see_all(email)


def may_list_people(email: str) -> bool:
    """May the person with this email see the list of everyone?"""
    return acc.may_see_all(email)


def directory(role: str = None) -> list:
    """
    Everyone on the journal's records (or only those with `role`), by
    name, as dicts of name, email, affiliation, role codes and role
    descriptions.
    """
    if role is not None and not rls.is_valid(role):
        raise ValueError(f'No such role: {role}.')
    people = [p for p in pqry.fetch_dict().values()
              if role is None or pqry.has_role(p, role)]
    people.sort(key=lambda p: ((p.get(NAME) or '').lower(),
                               p.get(EMAIL) or ''))
    return [{'name': p.get(NAME) or '',
             'email': p.get(EMAIL) or '',
             'affiliation': p.get(AFFILIATION) or '',
             'roles': list(p.get(rls.ROLES) or []),
             'role_names': [rls.get_descr(r) or r
                            for r in p.get(rls.ROLES) or []]}
            for p in people]


def role_counts() -> dict:
    """How many people hold each role, for roles someone holds."""
    counts = {}
    for p in pqry.fetch_dict().values():
        for r in p.get(rls.ROLES) or []:
            counts[r] = counts.get(r, 0) + 1
    return counts


def role_choices() -> list:
    """(code, description) for each role one can be given, by description."""
    return sorted(((code, rls.get_descr(code))
                   for code in rls.get_valid_roles()),
                  key=lambda choice: choice[1])


def _clean(value) -> str:
    return ' '.join(str(value or '').split())


def check(name, email, roles) -> tuple:
    """
    The name, email (lower case) and roles, tidied, if they are fit to
    add; else ValueError with a message fit to show the editor.
    """
    name, email = _clean(name), _clean(email).lower()
    roles = list(dict.fromkeys(_clean(r).upper() for r in roles or []))
    if not name:
        raise ValueError('Please give a name.')
    if len(name) > MAX_LEN or len(email) > MAX_LEN:
        raise ValueError('That name or email is too long.')
    if not EMAIL_RE.match(email):
        raise ValueError('Please give a valid email address.')
    if not roles:
        raise ValueError('Please choose at least one role.')
    bad = [r for r in roles if not rls.is_valid(r)]
    if bad:
        raise ValueError(f'No such role: {", ".join(bad)}.')
    return name, email, roles


def add_person(name, email, roles, affiliation='') -> dict:
    """
    Add someone with these roles, or give an existing person (same email)
    the roles they don't yet have. Returns
      {'person': their record, 'created': True if they are new,
       'added': the roles they didn't have before}.
    Raises ValueError (see check()) if the details won't do.
    """
    name, email, roles = check(name, email, roles)
    affiliation = _clean(affiliation)[:MAX_LEN]
    person = pqry.fetch_by_email(email)
    created = person is None
    held = [] if created else [r for r in roles if pqry.has_role(person, r)]
    for role in roles:
        pqry.possibly_new_person_add_role(email, role, name)
    person = pqry.fetch_by_email(email)
    if affiliation and not person.get(AFFILIATION):
        person[AFFILIATION] = affiliation
        pqry.update(pqry.get_id(person), person)
    return {
        'person': person,
        'created': created,
        'added': [r for r in roles if r not in held],
    }


def describe(result: dict) -> str:
    """A sentence saying what add_person() did."""
    person = result['person']
    who = f'{person.get(NAME)} ({person.get(EMAIL)})'
    added = ', '.join(rls.get_descr(r) for r in result['added'])
    if result['created']:
        return f'Added {who} as {added}.'
    if added:
        return f'{who} was already on the records; added {added}.'
    return f'{who} already has those roles; nothing changed.'
