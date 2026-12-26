"""
Temporary passwords, and people changing their own.
"""
import re
from unittest.mock import patch

import pytest

from backendcore.security.password import correct_pw
import backendcore.users.query as usr

import people.accounts as acct
import people.query as pqry

EMAIL = 'login.test@example.org'


@pytest.fixture
def person():
    def wipe():
        if usr.exists(EMAIL):
            usr.delete(EMAIL)
        found = pqry.fetch_by_email(EMAIL)
        if found:
            pqry.delete(pqry.get_id(found))
    wipe()
    pqry.add({'name': 'Login Tester', 'email': EMAIL, 'roles': ['RE']})
    yield EMAIL
    wipe()


def test_new_password_shape():
    for _ in range(50):
        pw = acct.new_password()
        assert re.fullmatch(r'[a-z]+-[a-z]+-[a-z]+-\d\d', pw)
        assert len(pw) >= acct.MIN_LENGTH
    assert len(set(acct.WORDS)) == len(acct.WORDS) >= 200


def test_issue_makes_a_login(person):
    assert not acct.has_login(EMAIL)
    pw = acct.issue(' Login.Test@Example.org ')
    assert acct.has_login(EMAIL)
    assert correct_pw(EMAIL, pw)
    assert acct.must_change(EMAIL)


def test_issue_again_resets(person):
    first = acct.issue(EMAIL)
    second = acct.issue(EMAIL)
    assert first != second
    assert correct_pw(EMAIL, second) and not correct_pw(EMAIL, first)


def test_issue_needs_a_record():
    with pytest.raises(ValueError, match='No one on the records'):
        acct.issue('nobody.here@example.org')


def test_change_password(person):
    temp = acct.issue(EMAIL)
    acct.change_password(EMAIL, temp, 'my own words', 'my own words')
    assert correct_pw(EMAIL, 'my own words')
    assert not acct.must_change(EMAIL)


@pytest.mark.parametrize('current, new, again, message', [
    ('wrong', 'long enough', 'long enough', 'current password'),
    (None, 'short', 'short', 'at least 8'),
    (None, 'long enough', 'long enougH', "don't match"),
    (None, 'SAME', 'SAME', 'different'),
])
def test_bad_changes_refused(person, current, new, again, message):
    temp = acct.issue(EMAIL)
    current = temp if current is None else current
    new = temp if new == 'SAME' else new
    again = temp if again == 'SAME' else again
    with pytest.raises(ValueError, match=message):
        acct.change_password(EMAIL, current, new, again)
    assert correct_pw(EMAIL, temp) and acct.must_change(EMAIL)


@pytest.mark.parametrize('roles, allowed', [
    (['ED'], True), (['ME'], True), (['DE'], True),
    (['AU'], False), (['RE'], False),
])
def test_who_may_issue(roles, allowed):
    p = {'_id': 'p1', 'email': 'p@x.org', 'roles': roles}
    with patch('people.query.fetch_by_email', return_value=p):
        assert acct.may_issue('p@x.org') is allowed
