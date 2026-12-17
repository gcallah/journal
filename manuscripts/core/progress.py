"""
How far along the editorial process each manuscript has got.

The pipeline is the dashboard's column order with Published on the end:
the states a manuscript passes through, left to right, on its way to
publication. The state machine (query.STATE_TABLE) branches, so a paper
need not visit every column: one accepted straight from referee review
goes to copy editing without author revisions or editor review. A
manuscript's history records the states it actually entered, so columns
it passed by are marked SKIPPED rather than DONE.

Rejected and Withdrawn can happen from any state, so they are not
columns: a paper that ends that way is shown at the last pipeline state
it reached, with its outcome.

A manuscript still in progress also ages: it is GREEN for its first
green_days in its current state, YELLOW until yellow_days, and RED after
that. The limits are journal settings (settings.query); they can also be
passed in.
"""
import datetime as dt

import manuscripts.core.dashboard as dash
import manuscripts.core.states as st
from manuscripts.core.fields import HISTORY, LAST_UPDATED, STATE
from manuscripts.core.query import NEW_STATE
import settings.query as sqry

PIPELINE = dash.get_choices_order() + [st.PUBLISHED]

# Short column headings, in pipeline order.
STAGE_LABELS = {
    st.SUBMITTED: 'Submitted',
    st.REFEREE_REVIEW: 'Referee review',
    st.AUTHOR_REVISIONS: 'Author revisions',
    st.EDITOR_REVIEW: 'Editor review',
    st.COPY_EDITING: 'Copy editing',
    st.AUTHOR_REVIEW: 'Author review',
    st.FORMATTING: 'Formatting',
    st.PUBLISHED: 'Published',
}

# What a pipeline column means for one manuscript.
DONE = 'done'          # it went through this state
SKIPPED = 'skipped'    # it went past this state without entering it
CURRENT = 'current'    # the furthest state it has reached
AHEAD = 'ahead'        # not reached yet

# How long a manuscript has sat in its current state.
GREEN = 'green'
YELLOW = 'yellow'
RED = 'red'

# States that end a manuscript's progress off the pipeline.
OFF_PIPELINE = (st.REJECTED, st.WITHDRAWN)


def stages() -> list:
    """The pipeline as (state, short label) pairs, left to right."""
    return [(state, STAGE_LABELS[state]) for state in PIPELINE]


def steps(manu: dict) -> list:
    """
    The manuscript's history as (timestamp, new state) pairs, oldest
    first. Entries that don't name a valid state are left out.
    """
    history = manu.get(HISTORY) or {}
    return sorted((when, entry.get(NEW_STATE))
                  for when, entry in history.items()
                  if isinstance(entry, dict)
                  and st.is_valid_state(entry.get(NEW_STATE)))


def reached(manu: dict, history: list = None) -> str:
    """
    The pipeline state the manuscript has got to: its current state, or
    for a rejected or withdrawn paper the last pipeline state it was in.
    """
    state = manu.get(STATE)
    if state in PIPELINE:
        return state
    history = steps(manu) if history is None else history
    for _, step in reversed(history):
        if step in PIPELINE:
            return step
    return st.SUBMITTED


def since(manu: dict, history: list = None):
    """
    When the manuscript entered its current state (staying in it, as a
    referee's review does, doesn't count as entering it again). Falls back
    to the time last updated if the history doesn't say.
    """
    state = manu.get(STATE)
    history = steps(manu) if history is None else history
    entered = None
    for when, step in reversed(history):
        if step != state:
            break
        entered = when
    return entered or manu.get(LAST_UPDATED)


def _parse(when):
    """A stored timestamp as a naive UTC datetime, or None."""
    try:
        stamp = dt.datetime.fromisoformat(str(when))
    except ValueError:
        return None
    if stamp.tzinfo:
        stamp = stamp.astimezone(dt.timezone.utc).replace(tzinfo=None)
    return stamp


def days_since(when, now: dt.datetime = None):
    """Whole days from `when` to now (UTC), or None if `when` isn't a time."""
    stamp = _parse(when) if when else None
    if stamp is None:
        return None
    now = now or dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    return max((now - stamp).days, 0)


def aging(days, green_days: int, yellow_days: int):
    """GREEN, YELLOW or RED for a manuscript `days` into a state."""
    if days is None:
        return None
    if days < green_days:
        return GREEN
    if days < yellow_days:
        return YELLOW
    return RED


def progress(manu: dict, now: dt.datetime = None, limits: tuple = None) \
        -> dict:
    """
    How far along the manuscript is:
      cells: one status (DONE, SKIPPED, CURRENT, AHEAD) per pipeline
        column, left to right;
      reached: the pipeline state it has got to;
      outcome: REJECTED or WITHDRAWN if it left the pipeline, PUBLISHED if
        it finished, else None;
      since: when it entered its current state;
      days: whole days since then (None if unknown);
      aging: GREEN, YELLOW or RED for a paper still in progress, else None.
    `limits` is (green days, yellow days); by default the journal's
    settings. `now` is for testing.
    With no history we can't tell skipped columns from done ones, so every
    column before the one reached counts as done.
    """
    history = steps(manu)
    furthest = reached(manu, history)
    idx = PIPELINE.index(furthest)
    visited = {step for _, step in history}
    cells = []
    for i, state in enumerate(PIPELINE):
        if i < idx:
            cells.append(DONE if not history or state in visited
                         else SKIPPED)
        elif i == idx:
            cells.append(CURRENT)
        else:
            cells.append(AHEAD)
    state = manu.get(STATE)
    outcome = state if state in OFF_PIPELINE + (st.PUBLISHED,) else None
    entered = since(manu, history)
    days = days_since(entered, now)
    level = None
    if outcome is None:
        level = aging(days, *(limits or sqry.aging_limits()))
    return {
        'cells': cells,
        'reached': furthest,
        'outcome': outcome,
        'since': entered,
        'days': days,
        'aging': level,
    }
