"""
Moving a manuscript through the editorial process, for a web page.

What someone may do to a manuscript depends on its state and on their
role for it, exactly as the state machine (query.STATE_TABLE) says: an
editor (EDITORIAL_ROLES) may e.g. assign a referee or accept a paper in
referee review; an author may withdraw it or say their revisions are done;
a referee may submit their review. query.receive_action() checks the
permission again and makes the move.

Some actions need more than a button press; NEEDS says what:
  NEW_REFEREE: the person to assign (anyone on the records with an email
    who isn't an author of the paper or already refereeing it);
  CURRENT_REFEREE: which of its referees to remove;
  STATE: the state to move it to (the editor's forced move);
  REVIEW: the referee's verdict and report.

Pages should send back the state the manuscript was in when they were
shown, so a move made in the meantime by someone else isn't trampled.
"""
from backendcore.common.constants import EMAIL

import manuscripts.core.query as mqry
import manuscripts.core.states as st
from manuscripts.core.fields import (AUTHORS, HISTORY, REF_REPORT,
                                     REF_VERDICT, REFEREES, STATE)
import people.query as pqry
from people.fields import NAME

NEW_REFEREE = 'new_referee'
CURRENT_REFEREE = 'current_referee'
STATE_CHOICE = 'state'
REVIEW = 'review'

NEEDS = {
    st.ASSIGN_REFEREE: NEW_REFEREE,
    st.REMOVE_REFEREE: CURRENT_REFEREE,
    st.EDITOR_MOVE: STATE_CHOICE,
    st.SUBMIT_REVIEW: REVIEW,
}

# Actions that end a paper's progress or take something away, which a
# page should ask to have confirmed.
CONFIRM = (st.REJECT, st.WITHDRAW, st.REMOVE_REFEREE)

VERDICT_LABELS = {
    st.ACCEPT: 'Accept',
    st.ACCEPT_W_REV: 'Accept with revisions',
    st.REJECT: 'Reject',
}

# How past actions read in a manuscript's history, where the button's
# wording (ACTION_MAP) would read oddly.
HISTORY_LABELS = {
    st.SUBMIT_REVIEW: 'Review submitted',
    st.EDITOR_MOVE: 'Moved by an editor',
    st.ASSIGN_REFEREE: 'Referee assigned',
    st.REMOVE_REFEREE: 'Referee removed',
    st.WITHDRAW: 'Withdrawn by the author',
}

MOVED = 'This paper has moved on since you opened the page; please look ' \
        'again.'


def _key(email) -> str:
    return (email or '').strip().lower()


def _manu(manu_id) -> dict:
    mqry.refresh()      # another worker may have moved it
    manu = mqry.fetch_by_key(manu_id)
    if not manu:
        raise ValueError(f'No such manuscript: {manu_id}')
    return manu


def _person_id(email):
    pqry.refresh()
    return pqry.fetch_id_by_email(_key(email))


def destination(state: str, action: str):
    """
    Where `action` takes a manuscript in `state`, if that is fixed (most
    actions); None where it depends (assigning, removing referees, the
    editor's move).
    """
    opts = mqry.STATE_TABLE.get(state, {}).get(action)
    if not opts or action in NEEDS:
        return None
    return opts[mqry.FUNC](None)


def actions_for(email: str, manu_id: str) -> list:
    """
    The actions the person with this email may take on the manuscript
    now, as dicts of action, label, needs (None or one of NEEDS'
    values), to (the state it leads to, if fixed) and confirm.
    """
    manu = _manu(manu_id)
    person_id = _person_id(email)
    if not person_id:
        return []
    state = manu.get(STATE)
    return [{'action': action,
             'label': st.ACTION_MAP.get(action, action),
             'needs': NEEDS.get(action),
             'to': destination(state, action),
             'confirm': action in CONFIRM}
            for action in mqry.get_users_actions_for_manu(person_id,
                                                          manu_id)]


def _author_emails(manu) -> set:
    return {_key(a.get(EMAIL)) for a in manu.get(AUTHORS) or []
            if a.get(EMAIL)}


def referee_candidates(manu_id: str) -> list:
    """
    (person id, name) of everyone who could be asked to referee: on the
    records with an email, not an author of the paper (reviews are
    double-blind) and not already refereeing it. By name.
    """
    manu = _manu(manu_id)
    authors = _author_emails(manu)
    current = manu.get(REFEREES) or {}
    pqry.refresh()
    people = [(pid, p) for pid, p in pqry.fetch_dict().items()
              if p.get(EMAIL) and _key(p.get(EMAIL)) not in authors
              and pid not in current]
    return sorted(((pid, p.get(NAME) or p.get(EMAIL)) for pid, p in people),
                  key=lambda c: c[1].lower())


def referees(manu_id: str) -> list:
    """
    The manuscript's referees as dicts of id, name, and (once they have
    reviewed) verdict label and report.
    """
    manu = _manu(manu_id)
    out = []
    for pid, review in (manu.get(REFEREES) or {}).items():
        person = pqry.fetch_by_key(pid) or {}
        review = review or {}
        out.append({'id': pid,
                    'name': person.get(NAME) or pid,
                    'verdict': VERDICT_LABELS.get(review.get(REF_VERDICT)),
                    'report': review.get(REF_REPORT)})
    return sorted(out, key=lambda r: r['name'].lower())


def state_choices(current: str) -> list:
    """(state, label) the editor may force a manuscript in `current` to."""
    return [(state, label) for state, label in st.STATE_MAP.items()
            if state != current]


def perform(email: str, manu_id: str, action: str, shown_state: str,
            referee: str = None, state: str = None, verdict: str = None,
            report: str = None) -> str:
    """
    Take `action` on the manuscript for the person with this email, and
    return its new state. `shown_state` is the state the page showed;
    the other arguments are what the action needs (see NEEDS). Raises
    ValueError, with a message fit to show them, if it can't be done.
    """
    manu = _manu(manu_id)
    current = manu.get(STATE)
    if shown_state != current:
        raise ValueError(MOVED)
    choice = next((a for a in actions_for(email, manu_id)
                   if a['action'] == action), None)
    if not choice:
        raise ValueError("You can't do that to this paper now.")
    kwargs = {}
    needs = choice['needs']
    if needs == NEW_REFEREE:
        if referee not in dict(referee_candidates(manu_id)):
            raise ValueError('Please choose someone to referee the paper.')
        kwargs[mqry.REFEREE_ARG] = referee
    elif needs == CURRENT_REFEREE:
        if referee not in (manu.get(REFEREES) or {}):
            raise ValueError('Please choose which referee to remove.')
        kwargs[mqry.REFEREE_ARG] = referee
    elif needs == STATE_CHOICE:
        if state not in dict(state_choices(current)):
            raise ValueError('Please choose where to move the paper.')
        kwargs[STATE] = state
    elif needs == REVIEW:
        if verdict not in VERDICT_LABELS:
            raise ValueError('Please choose your verdict.')
        if not (report or '').strip():
            raise ValueError('Please write your report.')
        kwargs.update({mqry.REFEREE_ARG: _person_id(email),
                       REF_VERDICT: verdict, REF_REPORT: report.strip()})
    return mqry.receive_action(manu_id, action, email=_key(email), **kwargs)


def history(manu_id: str) -> list:
    """
    The manuscript's moves, newest first, as dicts of when, action label,
    new state label and (for referee changes) who.
    """
    manu = _manu(manu_id)
    out = []
    for when, entry in (manu.get(HISTORY) or {}).items():
        if not isinstance(entry, dict):
            continue
        action = entry.get(mqry.ACTION)
        who = None
        if entry.get(mqry.REFEREE_ARG):
            person = pqry.fetch_by_key(entry[mqry.REFEREE_ARG]) or {}
            who = person.get(NAME)
        out.append({'when': when,
                    'action': HISTORY_LABELS.get(action) or
                    st.ACTION_MAP.get(action) or
                    st.STATE_MAP.get(action) or action,
                    'state': st.STATE_MAP.get(entry.get(mqry.NEW_STATE),
                                              entry.get(mqry.NEW_STATE)),
                    'who': who})
    return sorted(out, key=lambda h: h['when'], reverse=True)
