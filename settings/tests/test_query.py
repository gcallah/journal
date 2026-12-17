"""
Journal settings, and who may change them.
"""
from unittest.mock import patch

import pytest

import settings.query as sqry


@pytest.fixture
def clean():
    """Remove any saved settings before and after."""
    def wipe():
        for code in sqry._stored():
            sqry.get_cache(sqry.CACHE_NM).delete(code)
    sqry._stored()      # registers the cache
    wipe()
    yield
    wipe()


def test_defaults(clean):
    assert sqry.get_all() == {sqry.AGING_GREEN_DAYS: 30,
                              sqry.AGING_YELLOW_DAYS: 60}
    assert sqry.aging_limits() == (30, 60)


def test_set_aging(clean):
    assert sqry.set_aging('10', 20, 'ed@x.org') \
        == {sqry.AGING_GREEN_DAYS: 10, sqry.AGING_YELLOW_DAYS: 20}
    assert sqry.aging_limits() == (10, 20)
    sqry.set_aging(14, 28, 'ed@x.org')     # updates, doesn't duplicate
    assert sqry.aging_limits() == (14, 28)
    rec = sqry._stored()[sqry.AGING_GREEN_DAYS]
    assert rec[sqry.EDITOR] == 'ed@x.org'


@pytest.mark.parametrize('green, yellow', [
    ('ten', 20), (10, ''), (0, 20), (10, 10), (20, 10), (10, 99999),
])
def test_bad_aging_limits_refused(clean, green, yellow):
    with pytest.raises(ValueError):
        sqry.set_aging(green, yellow, 'ed@x.org')
    assert sqry.aging_limits() == (30, 60)


def test_unknown_setting():
    with pytest.raises(ValueError):
        sqry.get('no-such-setting')


def test_labels_for_every_setting():
    assert set(sqry.LABELS) == set(sqry.DEFAULTS)


@pytest.mark.parametrize('roles, allowed', [
    (['ED'], True), (['ME'], True), (['DE'], True),
    (['AU'], False), (['RE'], False), (['JE'], False),
])
def test_who_may_change(roles, allowed):
    person = {'_id': 'p1', 'email': 'p@x.org', 'roles': roles}
    with patch('people.query.fetch_by_email', return_value=person):
        assert sqry.may_change('p@x.org') is allowed


def test_no_record_may_not_change():
    with patch('people.query.fetch_by_email', return_value=None):
        assert not sqry.may_change('nobody@x.org')
