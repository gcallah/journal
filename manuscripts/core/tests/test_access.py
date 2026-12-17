"""
Who may see which manuscripts.
"""
from unittest.mock import patch

import manuscripts.core.access as acc

EDITOR = {'_id': 'ed1', 'email': 'ed@x.org', 'roles': ['ED']}
AUTHOR = {'_id': 'au1', 'email': 'au@x.org', 'roles': ['AU']}
REFEREE = {'_id': 're1', 'email': 're@x.org', 'roles': ['RE']}
STRANGER = {'_id': 'st1', 'email': 'st@x.org', 'roles': ['AU']}
PEOPLE = {p['email']: p for p in (EDITOR, AUTHOR, REFEREE, STRANGER)}
MANUS = {
    'm1': {'authors': [{'name': 'A', 'email': 'AU@x.org '}],
           'referees': {'re1': {}}, 'timeUpdated': '2026-01-02'},
    'm2': {'authors': [{'name': 'B', 'email': 'b@x.org'}],
           'referees': {}, 'timeUpdated': '2026-01-03'},
    'm3': {'authors': [{'name': 'C', 'email': ''}],
           'referees': {}, 'timeUpdated': '2026-01-01'},
}


def patched(fn):
    fn = patch('people.query.fetch_by_email', side_effect=PEOPLE.get)(fn)
    fn = patch('manuscripts.core.query.fetch_dict',
               side_effect=lambda: dict(MANUS))(fn)
    return patch('manuscripts.core.query.fetch_by_key',
                 side_effect=MANUS.get)(fn)


def test_editor_sees_all():
    assert all(acc.can_see(EDITOR, m) for m in MANUS.values())


def test_author_sees_own_only():
    assert acc.can_see(AUTHOR, MANUS['m1'])  # case and spaces ignored
    assert not acc.can_see(AUTHOR, MANUS['m2'])


def test_referee_sees_reffed_only():
    assert acc.can_see(REFEREE, MANUS['m1'])
    assert not acc.can_see(REFEREE, MANUS['m2'])


def test_blank_author_email_matches_no_one():
    assert not acc.wrote({'email': ''}, MANUS['m3'])
    assert not acc.can_see(STRANGER, MANUS['m3'])


def test_no_record_sees_nothing():
    assert not any(acc.can_see(None, m) for m in MANUS.values())


@patched
def test_may_see(*_mocks):
    assert acc.may_see('ed@x.org', 'm2')
    assert acc.may_see(' AU@x.org', 'm1')
    assert not acc.may_see('au@x.org', 'm2')
    assert not acc.may_see('au@x.org', 'missing')
    assert not acc.may_see('nobody@x.org', 'm1')
    assert not acc.may_see('', 'm1')


@patched
def test_visible_to_editor_newest_first(*_mocks):
    vis = acc.visible_manuscripts('ed@x.org')
    assert [i for i, _ in vis[acc.ALL]] == ['m2', 'm1', 'm3']


@patched
def test_visible_to_author_and_referee(*_mocks):
    assert [i for i, _ in acc.visible_manuscripts('au@x.org')[acc.AS_AUTHOR]] \
        == ['m1']
    ref = acc.visible_manuscripts('re@x.org')
    assert [i for i, _ in ref[acc.AS_REFEREE]] == ['m1']
    assert ref[acc.AS_AUTHOR] == []


@patched
def test_visible_to_unknown(*_mocks):
    vis = acc.visible_manuscripts('nobody@x.org')
    assert vis == {acc.AS_AUTHOR: [], acc.AS_REFEREE: []}
