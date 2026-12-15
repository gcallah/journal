"""
General tests of the journal API's endpoints: each answers, with the
right status, and bad input gets a 4xx rather than a server error.
"""
import io
from copy import deepcopy
from http import HTTPStatus
from unittest.mock import patch

import pytest

import journal_api.journal as jrnl
import manuscripts.core.query as mqry
import manuscripts.core.states as mst
import people.query as pqry
import text.query as tqry
from journal_api.tests.conftest import make_app
from manuscripts.core.tests.test_query import temp_manu  # noqa: F401
from people.tests.test_query import temp_person  # noqa: F401
from text.tests.test_query import temp_text  # noqa: F401

PREFIX = f'/{jrnl.JOURNAL}'
MANU = f'{PREFIX}/{jrnl.MANU}'
PEOPLE = f'{PREFIX}/{jrnl.PEOPLE}'
TEXT = f'{PREFIX}/{jrnl.TEXT}'
BAD_ID = '123456789'
SEND_MAIL = 'manuscripts.core.query.send_mail'

pytestmark = pytest.mark.usefixtures('no_auth_lookup')


def plain_get_routes():
    """Every journal GET route that takes no path parameters."""
    return sorted(rule.rule for rule in make_app().url_map.iter_rules()
                  if rule.rule.startswith(PREFIX)
                  and 'GET' in rule.methods and '<' not in rule.rule)


def is_client_error(resp):
    return 400 <= resp.status_code < 500


@pytest.mark.parametrize('route', plain_get_routes())
def test_plain_gets_answer(client, route):
    resp = client.get(route)
    assert resp.status_code == HTTPStatus.OK
    assert isinstance(resp.get_json(), dict)


# Write endpoints that check permission, with a body each can accept.
GUARDED_WRITES = [
    ('put', f'{TEXT}/update/{tqry.TEST_TITLE}', {jrnl.TEXT: 'x'}),
    ('delete', f'{TEXT}/delete/{tqry.TEST_TITLE}', {}),
    ('put', f'{MANU}/receive_action/{BAD_ID}',
     {jrnl.ACTION: mst.REJECT, jrnl.EDITOR: pqry.TEST_EMAIL}),
    ('put', f'{MANU}/delete/{BAD_ID}', {}),
    ('put', f'{PEOPLE}/create', {}),
    ('delete', f'{PEOPLE}/delete/{BAD_ID}', {}),
    ('put', f'{PEOPLE}/update/{BAD_ID}', {}),
]


@pytest.mark.parametrize('method, route, body', GUARDED_WRITES)
def test_guarded_writes_forbidden(client, forbidden, method, route, body):
    resp = getattr(client, method)(route, json=body)
    assert resp.status_code == HTTPStatus.FORBIDDEN


@pytest.mark.parametrize('method, route, body', GUARDED_WRITES)
def test_guarded_writes_bad_target(client, permitted, method, route,
                                   body):
    """Writes aimed at records that don't exist are client errors."""
    resp = getattr(client, method)(route, json=body)
    assert is_client_error(resp)


def test_text_update(client, permitted, temp_text):  # noqa: F811
    resp = client.put(f'{TEXT}/update/{tqry.TEST_TITLE}',
                      json={jrnl.TEXT: 'New guidelines'})
    assert resp.status_code == HTTPStatus.OK
    assert tqry.fetch_by_key(tqry.TEST_TITLE)[jrnl.TEXT] == 'New guidelines'


def test_text_update_needs_text(client, permitted):
    resp = client.put(f'{TEXT}/update/{tqry.TEST_TITLE}', json={})
    assert is_client_error(resp)


def test_manu_create_and_delete(client, permitted):
    resp = client.put(f'{MANU}/create', json=deepcopy(mqry.TEST_MANU))
    assert resp.status_code == HTTPStatus.OK
    manu_id = resp.get_json()[jrnl.MANU_ID]
    assert mqry.exists(manu_id)
    resp = client.put(f'{MANU}/delete/{manu_id}', json={})
    assert resp.status_code == HTTPStatus.OK
    assert not mqry.exists(manu_id)


def test_manu_create_bad_data(client):
    resp = client.put(f'{MANU}/create', json={})
    assert is_client_error(resp)


def test_receive_action(client, permitted, temp_manu,  # noqa: F811
                        temp_person):  # noqa: F811
    resp = client.put(f'{MANU}/receive_action/{temp_manu}',
                      json={jrnl.ACTION: mst.REJECT,
                            jrnl.EDITOR: pqry.TEST_EMAIL})
    assert resp.status_code == HTTPStatus.OK
    assert resp.get_json()[jrnl.NEW_STATE] == mst.REJECTED


def test_receive_action_needs_action(client, permitted):
    resp = client.put(f'{MANU}/receive_action/{BAD_ID}',
                      json={jrnl.EDITOR: pqry.TEST_EMAIL})
    assert is_client_error(resp)


def test_receive_action_not_allowed_now(client, permitted,
                                        temp_manu,  # noqa: F811
                                        temp_person):  # noqa: F811
    """An action the manuscript's state doesn't offer is refused."""
    resp = client.put(f'{MANU}/receive_action/{temp_manu}',
                      json={jrnl.ACTION: mst.DONE,
                            jrnl.EDITOR: pqry.TEST_EMAIL})
    assert is_client_error(resp)


def test_fetch_by_state(client, temp_manu):  # noqa: F811
    resp = client.get(f'{MANU}/state/retrieve/{mst.SUBMITTED}')
    assert resp.status_code == HTTPStatus.OK
    assert temp_manu in resp.get_json()


def test_fetch_by_bad_state(client):
    resp = client.get(f'{MANU}/state/retrieve/not-a-state')
    assert is_client_error(resp)


def test_upload_and_fetch_file(client, temp_manu,  # noqa: F811
                               temp_person, tmp_path,  # noqa: F811
                               monkeypatch):
    monkeypatch.setattr(mqry, 'UPLOAD_DIR', str(tmp_path))
    upload = {mqry.MANU_FILE: (io.BytesIO(b'Some words.'), 'paper.txt')}
    with patch(SEND_MAIL, return_value=True):
        resp = client.put(f'{MANU}/add_file/{temp_manu}', data=upload,
                          content_type='multipart/form-data')
    assert resp.status_code == HTTPStatus.OK
    resp = client.get(f'{MANU}/file/retrieve/{temp_manu}')
    assert resp.status_code == HTTPStatus.OK
    assert b'Some words.' in resp.data


def test_fetch_file_bad_id(client):
    resp = client.get(f'{MANU}/file/retrieve/{BAD_ID}')
    assert is_client_error(resp)


def test_people_create_update_delete(client, permitted):
    person = deepcopy(pqry.TEST_PERSON)
    resp = client.put(f'{PEOPLE}/create', json=person)
    assert resp.status_code == HTTPStatus.OK
    person_id = resp.get_json()['ret']
    person[pqry.NAME] = 'Renamed'
    resp = client.put(f'{PEOPLE}/update/{person_id}', json=person)
    assert resp.status_code == HTTPStatus.OK
    assert pqry.get_name(person_id) == 'Renamed'
    resp = client.delete(f'{PEOPLE}/delete/{person_id}', json={})
    assert resp.status_code == HTTPStatus.OK


def test_people_read_by_role(client, temp_person):  # noqa: F811
    resp = client.get(f'{PEOPLE}/read', query_string={'role': 'ED'})
    assert resp.status_code == HTTPStatus.OK
    assert temp_person in resp.get_json()[jrnl.PEOPLE]


def test_people_read_by_user_id(client, temp_person):  # noqa: F811
    resp = client.get(f'{PEOPLE}/read',
                      query_string={'user_id': temp_person})
    assert resp.status_code == HTTPStatus.OK
    assert resp.get_json()[jrnl.PEOPLE]
