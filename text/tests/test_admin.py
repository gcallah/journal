"""
Editing page texts, and who may do it.
"""
from unittest.mock import patch

import pytest

import text.admin as tadm
import text.query as tqry

TITLE = 'admin-test-page'


@pytest.fixture
def page():
    tqry.add({tqry.TITLE: TITLE, tqry.TEXT: 'Original.'})
    yield TITLE
    tqry.delete(TITLE)


def test_edit(page):
    tadm.edit(page, '  # New\r\n\r\nText.  ', 'ed@x.org')
    entry = tqry.fetch_by_key(page)
    assert entry[tqry.TEXT] == '# New\n\nText.\n'
    assert entry['Editor'] == 'ed@x.org'


@pytest.mark.parametrize('title, body, message', [
    ('no-such-page', 'x', 'no page text'),
    (TITLE, '   ', 'cannot be empty'),
    (TITLE, 'x' * 200_001, 'too long'),
])
def test_bad_edits_refused(page, title, body, message):
    with pytest.raises(ValueError, match=message):
        tadm.edit(title, body, 'ed@x.org')
    assert tqry.fetch_by_key(page)[tqry.TEXT] == 'Original.'


def test_edited_on_site(page):
    assert not tadm.edited_on_site(page, 'loader')
    tqry.update(page, 'From the files.', 'loader')
    assert not tadm.edited_on_site(page, 'loader')
    tadm.edit(page, 'By an editor.', 'ed@x.org')
    assert tadm.edited_on_site(page, 'loader')
    assert not tadm.edited_on_site('no-such-page', 'loader')


@pytest.mark.parametrize('roles, allowed', [
    (['ED'], True), (['ME'], True), (['DE'], True),
    (['AU'], False), (['RE'], False), (['EB'], False),
])
def test_who_may_edit(roles, allowed):
    person = {'_id': 'p1', 'email': 'p@x.org', 'roles': roles}
    with patch('people.query.fetch_by_email', return_value=person):
        assert tadm.may_edit('p@x.org') is allowed
