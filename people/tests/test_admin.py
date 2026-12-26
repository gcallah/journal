"""
Adding people, and who may do it.
"""
from unittest.mock import patch

import pytest

import people.admin as adm
import people.query as pqry
import people.roles as rls

EMAIL = 'new.person@example.org'


@pytest.fixture
def clean():
    def wipe():
        person = pqry.fetch_by_email(EMAIL)
        if person:
            pqry.delete(pqry.get_id(person))
    wipe()
    yield
    wipe()


def test_add_new_person(clean):
    result = adm.add_person(' New  Person ', ' New.Person@Example.org ',
                            [rls.RE, rls.EB], 'Univ. of Jos')
    person = pqry.fetch_by_email(EMAIL)
    assert result['created'] and result['added'] == [rls.RE, rls.EB]
    assert person['name'] == 'New Person'
    assert set(person['roles']) == {rls.RE, rls.EB}
    assert person['affiliation'] == 'Univ. of Jos'
    assert adm.describe(result).startswith('Added New Person')


def test_add_roles_to_existing_person(clean):
    adm.add_person('New Person', EMAIL, [rls.RE])
    result = adm.add_person('Another Name', EMAIL, [rls.RE, rls.AU])
    person = pqry.fetch_by_email(EMAIL)
    assert not result['created'] and result['added'] == [rls.AU]
    assert person['name'] == 'New Person'
    assert set(person['roles']) == {rls.RE, rls.AU}
    assert 'already on the records' in adm.describe(result)


def test_nothing_new(clean):
    adm.add_person('New Person', EMAIL, [rls.RE])
    result = adm.add_person('New Person', EMAIL, [rls.RE])
    assert result['added'] == []
    assert 'nothing changed' in adm.describe(result)


@pytest.mark.parametrize('name, email, roles, message', [
    ('', EMAIL, [rls.RE], 'name'),
    ('X', 'not-an-email', [rls.RE], 'email'),
    ('X', 'a@b', [rls.RE], 'email'),
    ('X', EMAIL, [], 'at least one role'),
    ('X', EMAIL, ['ZZ'], 'No such role'),
    ('X', EMAIL, ['CE'], 'No such role'),
    ('X' * 201, EMAIL, [rls.RE], 'too long'),
])
def test_bad_details_refused(clean, name, email, roles, message):
    with pytest.raises(ValueError, match=message):
        adm.add_person(name, email, roles)
    assert pqry.fetch_by_email(EMAIL) is None


def test_role_choices_cover_valid_roles():
    assert {c for c, _ in adm.role_choices()} == set(rls.get_valid_roles())


@pytest.mark.parametrize('roles, allowed', [
    ([rls.ED], True), ([rls.ME], True), ([rls.DE], True),
    ([rls.AU], False), ([rls.RE], False), ([rls.EB], False),
])
def test_who_may_add_people(roles, allowed):
    person = {'_id': 'p1', 'email': 'p@x.org', 'roles': roles}
    with patch('people.query.fetch_by_email', return_value=person):
        assert adm.may_add_people('p@x.org') is allowed


PEOPLE = {
    'a': {'_id': 'a', 'name': 'zed Zulu', 'email': 'z@x.org',
          'roles': ['RE']},
    'b': {'_id': 'b', 'name': 'Ada Obi', 'email': 'a@x.org',
          'roles': ['DE', 'AU'], 'affiliation': 'Jos'},
    'c': {'_id': 'c', 'name': 'Ben Musa', 'email': 'b@x.org'},
}


@patch('people.query.fetch_dict', return_value=PEOPLE)
def test_directory(_fetch):
    everyone = adm.directory()
    assert [p['name'] for p in everyone] == ['Ada Obi', 'Ben Musa',
                                            'zed Zulu']
    assert everyone[0]['role_names'] == ['Deputy Editor', 'Author']
    assert everyone[0]['affiliation'] == 'Jos'
    assert everyone[1]['roles'] == [] and everyone[1]['affiliation'] == ''
    assert [p['name'] for p in adm.directory('RE')] == ['zed Zulu']
    with pytest.raises(ValueError):
        adm.directory('ZZ')


@patch('people.query.fetch_dict', return_value=PEOPLE)
def test_role_counts(_fetch):
    assert adm.role_counts() == {'RE': 1, 'DE': 1, 'AU': 1}


def test_who_may_list_people():
    person = {'_id': 'p1', 'email': 'p@x.org', 'roles': ['AU']}
    with patch('people.query.fetch_by_email', return_value=person):
        assert not adm.may_list_people('p@x.org')
    person['roles'] = ['ME']
    with patch('people.query.fetch_by_email', return_value=person):
        assert adm.may_list_people('p@x.org')
