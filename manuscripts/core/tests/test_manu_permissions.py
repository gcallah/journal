"""
Who may do what to a manuscript: roles, allowed actions, and actions
taken on someone's behalf.
"""
import pytest

import manuscripts.core.query as qry
import manuscripts.core.states as mst
import people.query as pqry
from people.roles import AU, ED
from manuscripts.core.tests.test_query import temp_manu  # noqa: F401
from people.tests.test_query import temp_person  # noqa: F401

TEST_AUTHOR_EMAIL = qry.TEST_MANU[qry.AUTHORS][0][qry.EMAIL]


def test_editor_role(temp_manu, temp_person):  # noqa: F811
    assert qry.is_editor_for(temp_person, temp_manu)
    assert qry.get_users_role_for_manu(temp_person, temp_manu) == ED


def test_author_role(temp_manu):  # noqa: F811
    author_id = pqry.fetch_id_by_email(TEST_AUTHOR_EMAIL)
    assert qry.is_author_for(author_id, temp_manu)
    assert qry.get_users_role_for_manu(author_id, temp_manu) == AU


def test_referee_role(temp_manu):  # noqa: F811
    assert qry.is_referee_for(qry.TEST_REFEREE, temp_manu)


def test_editor_actions(temp_manu, temp_person):  # noqa: F811
    actions = qry.get_users_actions_for_manu(temp_person, temp_manu)
    assert isinstance(actions, list)
    assert mst.REJECT in actions


def test_action_allowed(temp_manu, temp_person):  # noqa: F811
    assert qry.is_valid_action(temp_manu, temp_person, mst.REJECT)


def test_action_not_offered_in_state(temp_manu,  # noqa: F811
                                     temp_person):  # noqa: F811
    assert not qry.is_valid_action(temp_manu, temp_person, mst.DONE)


def test_action_wrong_role(temp_manu):  # noqa: F811
    author_id = pqry.fetch_id_by_email(TEST_AUTHOR_EMAIL)
    assert not qry.is_valid_action(temp_manu, author_id, mst.REJECT)


def test_receive_action_by_editor(temp_manu, temp_person):  # noqa: F811
    new_state = qry.receive_action(temp_manu, mst.REJECT,
                                   email=pqry.TEST_EMAIL)
    assert new_state == mst.REJECTED


def test_receive_action_not_offered(temp_manu,  # noqa: F811
                                    temp_person):  # noqa: F811
    with pytest.raises(ValueError):
        qry.receive_action(temp_manu, mst.DONE, email=pqry.TEST_EMAIL)


def test_receive_action_unknown_email(temp_manu):  # noqa: F811
    with pytest.raises(ValueError):
        qry.receive_action(temp_manu, mst.REJECT,
                           email='nobody@example.com')


def test_fetch_manuscripts_for_editor(temp_manu,  # noqa: F811
                                      temp_person):  # noqa: F811
    manus = qry.fetch_manuscripts(pqry.TEST_EMAIL)
    assert temp_manu in manus
    assert manus[temp_manu][qry.ACTIONS]


def test_editor_move(temp_manu):  # noqa: F811
    """An editor can move a manuscript straight to any state."""
    new_state = qry.receive_action(temp_manu, mst.EDITOR_MOVE,
                                   **{qry.STATE: mst.COPY_EDITING})
    assert new_state == mst.COPY_EDITING
    assert qry.get_state(temp_manu) == mst.COPY_EDITING


def test_editor_move_needs_state(temp_manu):  # noqa: F811
    with pytest.raises(ValueError):
        qry.receive_action(temp_manu, mst.EDITOR_MOVE)
