"""
General checks on the site builder: it runs, fills every placeholder,
and covers every journal endpoint and manuscript state.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import build_site as bs  # noqa: E402


def test_placeholders_all_filled():
    html = bs.placeholders()
    assert html
    assert all(isinstance(v, str) and v for v in html.values())


def test_every_endpoint_listed():
    table = bs.placeholders()['endpoints_table']
    for path in bs.swagger_paths():
        assert path in table


def test_every_state_named():
    page = '\n'.join(bs.placeholders().values())
    for state in bs.mst.VALID_STATES:
        assert bs.mst.STATE_MAP[state] in page
