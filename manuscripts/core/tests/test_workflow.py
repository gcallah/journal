"""
Moving manuscripts through the editorial process.
"""
from unittest.mock import patch

import pytest

import manuscripts.core.query as mqry
import manuscripts.core.states as st
import manuscripts.core.workflow as wf
import people.query as pqry

DE = 'wf.deputy@example.org'
AUTHOR = 'wf.author@example.org'
REF = 'wf.referee@example.org'
OTHER = 'wf.other@example.org'


@pytest.fixture
def paper():
    """A submitted paper, a deputy editor, its author and two others."""
    def wipe():
        for email in (DE, AUTHOR, REF, OTHER):
            person = pqry.fetch_by_email(email)
            if person:
                pqry.delete(pqry.get_id(person))
    wipe()
    pqry.add({'name': 'Dee Deputy', 'email': DE, 'roles': ['DE']})
    pqry.add({'name': 'Rae Referee', 'email': REF, 'roles': ['EB']})
    pqry.add({'name': 'Otto Other', 'email': OTHER, 'roles': ['EB']})
    manu_id = str(mqry.add({'title': 'Workflow Paper', 'abstract': 'A.',
                            'authors': [{'name': 'Al Author',
                                         'email': AUTHOR}],
                            'textentry': 'Text.'}))
    with patch('manuscripts.core.query.notify_referee'):
        yield manu_id
    if mqry.exists(manu_id):
        mqry.delete(manu_id)
    wipe()


def ids():
    return {e: pqry.fetch_id_by_email(e) for e in (DE, AUTHOR, REF, OTHER)}


def names(actions):
    return {a['action'] for a in actions}


def move(email, manu_id, action, **kw):
    state = mqry.get_state(manu_id)
    return wf.perform(email, manu_id, action, state, **kw)


def test_deputy_editor_acts_as_editor(paper):
    acts = wf.actions_for(DE, paper)
    assert names(acts) == {st.REJECT, st.ASSIGN_REFEREE, st.EDITOR_MOVE}
    reject = next(a for a in acts if a['action'] == st.REJECT)
    assert reject['to'] == st.REJECTED and reject['confirm']


def test_author_may_only_withdraw(paper):
    assert names(wf.actions_for(AUTHOR, paper)) == {st.WITHDRAW}
    with pytest.raises(ValueError, match="can't do that"):
        move(AUTHOR, paper, st.REJECT)


def test_stranger_may_do_nothing(paper):
    assert wf.actions_for(OTHER, paper) == []
    assert wf.actions_for('nobody@example.org', paper) == []


def test_cannot_accept_before_referee_review(paper):
    with pytest.raises(ValueError, match="can't do that"):
        move(DE, paper, st.ACCEPT)
    assert mqry.get_state(paper) == st.SUBMITTED


def test_referee_candidates_exclude_authors_and_referees(paper):
    who = ids()
    cands = dict(wf.referee_candidates(paper))
    assert who[REF] in cands and who[OTHER] in cands
    assert who[AUTHOR] not in cands
    move(DE, paper, st.ASSIGN_REFEREE, referee=who[REF])
    assert who[REF] not in dict(wf.referee_candidates(paper))


def test_full_path_with_revisions(paper):
    who = ids()
    assert move(DE, paper, st.ASSIGN_REFEREE, referee=who[REF]) \
        == st.REFEREE_REVIEW
    assert pqry.has_role(pqry.fetch_by_email(REF), 'RE')
    # The referee sees only their review.
    assert names(wf.actions_for(REF, paper)) == {st.SUBMIT_REVIEW}
    move(REF, paper, st.SUBMIT_REVIEW, verdict=st.ACCEPT_W_REV,
         report='Good, but fix section 2.')
    [review] = wf.referees(paper)
    assert review['verdict'] == 'Accept with revisions'
    assert review['report'] == 'Good, but fix section 2.'
    assert move(DE, paper, st.ACCEPT_W_REV) == st.AUTHOR_REVISIONS
    assert names(wf.actions_for(AUTHOR, paper)) == {st.DONE, st.WITHDRAW}
    assert move(AUTHOR, paper, st.DONE) == st.EDITOR_REVIEW
    assert move(DE, paper, st.ACCEPT) == st.COPY_EDITING
    assert move(DE, paper, st.DONE) == st.AUTHOR_REVIEW
    assert move(AUTHOR, paper, st.DONE) == st.FORMATTING
    assert move(DE, paper, st.DONE) == st.PUBLISHED
    assert wf.actions_for(DE, paper) == []
    steps = [h['state'] for h in wf.history(paper)]
    assert steps[0] == 'Published' and steps[-1] == 'Submitted'
    assert any(h['who'] == 'Rae Referee' and h['action'] == 'Referee assigned'
               for h in wf.history(paper))
    assert any(h['action'] == 'Review submitted' for h in wf.history(paper))


def test_remove_last_referee_goes_back_to_submitted(paper):
    who = ids()
    move(DE, paper, st.ASSIGN_REFEREE, referee=who[REF])
    move(DE, paper, st.ASSIGN_REFEREE, referee=who[OTHER])
    assert move(DE, paper, st.REMOVE_REFEREE, referee=who[REF]) \
        == st.REFEREE_REVIEW
    assert move(DE, paper, st.REMOVE_REFEREE, referee=who[OTHER]) \
        == st.SUBMITTED


def test_editor_move(paper):
    assert move(DE, paper, st.EDITOR_MOVE, state=st.FORMATTING) \
        == st.FORMATTING
    with pytest.raises(ValueError, match='where to move'):
        move(DE, paper, st.EDITOR_MOVE, state=st.FORMATTING)


@pytest.mark.parametrize('kw, message', [
    ({}, 'someone to referee'),
    ({'referee': 'no-such-person'}, 'someone to referee'),
])
def test_assign_needs_a_real_referee(paper, kw, message):
    with pytest.raises(ValueError, match=message):
        move(DE, paper, st.ASSIGN_REFEREE, **kw)


def test_review_needs_verdict_and_report(paper):
    move(DE, paper, st.ASSIGN_REFEREE, referee=ids()[REF])
    with pytest.raises(ValueError, match='verdict'):
        move(REF, paper, st.SUBMIT_REVIEW, verdict='maybe', report='x')
    with pytest.raises(ValueError, match='report'):
        move(REF, paper, st.SUBMIT_REVIEW, verdict=st.ACCEPT, report=' ')


def test_stale_page_refused(paper):
    with pytest.raises(ValueError, match='moved on'):
        wf.perform(DE, paper, st.REJECT, st.REFEREE_REVIEW)
    assert mqry.get_state(paper) == st.SUBMITTED


def test_withdraw(paper):
    assert move(AUTHOR, paper, st.WITHDRAW) == st.WITHDRAWN
