"""
How far along the editorial process a manuscript has got.
"""
from unittest.mock import patch

import manuscripts.core.progress as prg
import manuscripts.core.query as mqry
import manuscripts.core.states as st

D, S, C, A = prg.DONE, prg.SKIPPED, prg.CURRENT, prg.AHEAD


def manu(state, *path, updated='2026-02-01'):
    """A manuscript now in `state` whose history entered each of `path`."""
    history = {f'2026-01-{day + 1:02d}T00:00:00': {mqry.NEW_STATE: step,
                                                   mqry.ACTION: 'x'}
               for day, step in enumerate(path)}
    return {'state': state, 'history': history, 'timeUpdated': updated}


def test_pipeline_runs_from_submitted_to_published():
    assert prg.PIPELINE[0] == st.SUBMITTED
    assert prg.PIPELINE[-1] == st.PUBLISHED
    assert [s for s, _ in prg.stages()] == prg.PIPELINE
    assert not set(prg.OFF_PIPELINE) & set(prg.PIPELINE)


def test_every_state_is_on_or_off_the_pipeline():
    assert set(prg.PIPELINE) | set(prg.OFF_PIPELINE) \
        == set(st.get_valid_states())


def test_state_table_only_moves_forward_along_the_pipeline():
    """
    Each fixed transition in the state machine between pipeline states
    goes left to right (or stays put), so the column order matches it.
    """
    for state, actions in mqry.STATE_TABLE.items():
        for action, opts in actions.items():
            func = opts[mqry.FUNC]
            if func.__name__ != '<lambda>':
                continue    # assign/remove referee, editor move
            dest = func('some-id')
            if state in prg.PIPELINE and dest in prg.PIPELINE:
                assert prg.PIPELINE.index(dest) >= \
                    prg.PIPELINE.index(state), (state, action, dest)


def test_new_submission():
    p = prg.progress(manu(st.SUBMITTED, st.SUBMITTED))
    assert p['cells'] == [C] + [A] * 7
    assert p['reached'] == st.SUBMITTED
    assert p['outcome'] is None
    assert p['since'] == '2026-01-01T00:00:00'


def test_accepted_with_revisions_visits_every_column():
    p = prg.progress(manu(st.COPY_EDITING, st.SUBMITTED, st.REFEREE_REVIEW,
                          st.AUTHOR_REVISIONS, st.EDITOR_REVIEW,
                          st.COPY_EDITING))
    assert p['cells'] == [D, D, D, D, C, A, A, A]


def test_accepted_outright_skips_revisions():
    p = prg.progress(manu(st.COPY_EDITING, st.SUBMITTED, st.REFEREE_REVIEW,
                          st.COPY_EDITING))
    assert p['cells'] == [D, D, S, S, C, A, A, A]


def test_rejected_shown_where_it_stopped():
    p = prg.progress(manu(st.REJECTED, st.SUBMITTED, st.REFEREE_REVIEW,
                          st.REJECTED))
    assert p['cells'] == [D, C] + [A] * 6
    assert p['reached'] == st.REFEREE_REVIEW
    assert p['outcome'] == st.REJECTED


def test_withdrawn_straight_after_submission():
    p = prg.progress(manu(st.WITHDRAWN, st.SUBMITTED, st.WITHDRAWN))
    assert p['cells'] == [C] + [A] * 7
    assert p['outcome'] == st.WITHDRAWN


def test_published():
    p = prg.progress(manu(st.PUBLISHED, st.SUBMITTED, st.REFEREE_REVIEW,
                          st.COPY_EDITING, st.AUTHOR_REVIEW, st.FORMATTING,
                          st.PUBLISHED))
    assert p['cells'] == [D, D, S, S, D, D, D, C]
    assert p['outcome'] == st.PUBLISHED


def test_no_history_counts_earlier_columns_done():
    p = prg.progress({'state': st.EDITOR_REVIEW, 'timeUpdated': 'then'})
    assert p['cells'] == [D, D, D, C, A, A, A, A]
    assert p['since'] == 'then'


def test_since_ignores_staying_in_a_state():
    """Submitting a review leaves the paper in referee review."""
    p = prg.progress(manu(st.REFEREE_REVIEW, st.SUBMITTED, st.REFEREE_REVIEW,
                          st.REFEREE_REVIEW))
    assert p['since'] == '2026-01-02T00:00:00'


def test_editor_move_backwards():
    """Moved back to referee review after reaching copy editing."""
    p = prg.progress(manu(st.REFEREE_REVIEW, st.SUBMITTED, st.REFEREE_REVIEW,
                          st.COPY_EDITING, st.REFEREE_REVIEW))
    assert p['cells'] == [D, C] + [A] * 6
    assert p['since'] == '2026-01-04T00:00:00'


def test_junk_history_entries_ignored():
    m = manu(st.SUBMITTED, st.SUBMITTED)
    m['history']['2026-01-05T00:00:00'] = {mqry.NEW_STATE: None}
    m['history']['2026-01-06T00:00:00'] = 'not a dict'
    assert prg.steps(m) == [('2026-01-01T00:00:00', st.SUBMITTED)]


NOW = prg.dt.datetime(2026, 3, 1, 12, 0)
LIMITS = (30, 60)


def entered(days_ago):
    """A paper that has sat in referee review for `days_ago` days."""
    when = (NOW - prg.dt.timedelta(days=days_ago)).isoformat()
    return {'state': st.REFEREE_REVIEW,
            'history': {'2025-01-01T00:00:00': {mqry.NEW_STATE: st.SUBMITTED},
                        when: {mqry.NEW_STATE: st.REFEREE_REVIEW}}}


def test_aging_levels():
    assert prg.aging(0, 30, 60) == prg.GREEN
    assert prg.aging(29, 30, 60) == prg.GREEN
    assert prg.aging(30, 30, 60) == prg.YELLOW
    assert prg.aging(59, 30, 60) == prg.YELLOW
    assert prg.aging(60, 30, 60) == prg.RED
    assert prg.aging(None, 30, 60) is None


def test_progress_ages_from_entering_the_state():
    for days, level in ((3, prg.GREEN), (45, prg.YELLOW), (90, prg.RED)):
        p = prg.progress(entered(days), now=NOW, limits=LIMITS)
        assert (p['days'], p['aging']) == (days, level)


def test_finished_papers_do_not_age():
    p = prg.progress(manu(st.REJECTED, st.SUBMITTED, st.REJECTED),
                     now=NOW, limits=LIMITS)
    assert p['days'] > 30 and p['aging'] is None


def test_unreadable_time_has_no_age():
    p = prg.progress({'state': st.SUBMITTED, 'timeUpdated': 'whenever'},
                     now=NOW, limits=LIMITS)
    assert p['days'] is None and p['aging'] is None


def test_timezone_aware_times():
    assert prg.days_since('2026-02-27T12:00:00+00:00', NOW) == 2


def test_aging_limits_default_to_settings():
    with patch('settings.query.aging_limits', return_value=(1, 2)):
        p = prg.progress(entered(1), now=NOW)
    assert p['aging'] == prg.YELLOW
