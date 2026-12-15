#!/usr/bin/env python3
"""
Build the GitHub Pages site in docs/ from docs/src/index.tmpl.html.

The prose lives in the template; every reference table (workflow, roles,
fields, endpoints) is generated from the code itself, so the site can't
drift from what the package actually does.

Run with the repo's venv: `make site` (or .venv/bin/python bin/build_site.py).
"""
import os
import sys
from html import escape

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [REPO, os.path.join(REPO, '.paradev')]
os.environ.setdefault('JOURNAL_CODE', 'SFA')

import manuscripts.core.dashboard as dash  # noqa: E402
import manuscripts.core.fields as mflds  # noqa: E402
import manuscripts.core.query as mqry  # noqa: E402
import manuscripts.core.states as mst  # noqa: E402
import manuscripts.reports.fields as rflds  # noqa: E402
import people.fields as pflds  # noqa: E402
import people.roles as rls  # noqa: E402
import text.fields as tflds  # noqa: E402
from backendcore.data.form_filler import DISP_NAME, DESCR  # noqa: E402

TEMPLATE = os.path.join(REPO, 'docs', 'src', 'index.tmpl.html')
OUTPUT = os.path.join(REPO, 'docs', 'index.html')
API_PREFIX = '/Journal'
HTTP_METHODS = ('get', 'put', 'post', 'delete', 'patch')
ACTION_HEADERS = ['Action', 'Code', 'Who', 'Moves to']

# Destinations of actions whose next state is computed, not fixed.
COMPUTED_DESTINATIONS = {
    'assign_referee': mst.STATE_MAP[mst.REFEREE_REVIEW],
    'remove_referee': (f'{mst.STATE_MAP[mst.SUBMITTED]} if no referees '
                       f'remain, else {mst.STATE_MAP[mst.REFEREE_REVIEW]}'),
    'editor_move': 'Any state the editor chooses',
}


def html_table(headers, rows):
    """Render headers and rows of plain text as an escaped HTML table."""
    head = ''.join(f'\n  <th>{escape(h)}</th>' for h in headers)
    body = '\n'.join(
        '<tr>\n' + ''.join(f'  <td>{escape(str(c))}</td>\n' for c in row)
        + '</tr>' for row in rows)
    return (f'<table>\n<thead><tr>{head}\n</tr></thead>\n'
            f'<tbody>\n{body}\n</tbody>\n</table>')


def code(text):
    """Mark a table cell to be shown as code (see render_cells)."""
    return f'\0{text}'


def render_cells(table_html):
    """Turn cells marked by code() into <code> elements."""
    return '\n'.join(
        line.replace('<td>\0', '<td><code>').replace('</td>', '</code></td>')
        if '<td>\0' in line else line
        for line in table_html.split('\n'))


def destination(func):
    """Name the state an action moves a manuscript to."""
    if func.__name__ == '<lambda>':
        return mst.STATE_MAP[func(None)]
    return COMPUTED_DESTINATIONS[func.__name__]


def role_names(codes):
    return ', '.join(rls.get_descr(c) for c in codes)


def action_row(action, opts):
    return [mst.ACTION_MAP[action], code(action),
            role_names(opts[rls.ROLES]), destination(opts[mqry.FUNC])]


def workflow_rows():
    """
    One row per state-specific action, with states in the order a
    manuscript passes through them (the dashboard's column order).
    """
    rows = []
    for state in dash.get_choices_order():
        for action, opts in mqry.STATE_TABLE[state].items():
            if action not in mqry.COMMON_ACTIONS:
                rows.append([mst.STATE_MAP[state]]
                            + action_row(action, opts))
    return rows


def common_action_rows():
    """Actions available in every non-final state."""
    return [action_row(a, o) for a, o in mqry.COMMON_ACTIONS.items()]


def terminal_states():
    """States from which no action is possible."""
    return [mst.STATE_MAP[s] for s in mst.VALID_STATES
            if s not in mqry.STATE_TABLE]


def role_rows():
    masthead = rls.get_masthead_roles()
    return [[code(c), name, 'yes' if c in masthead else '']
            for c, name in rls.get_choices().items()]


def field_rows(fields):
    return [[code(name), spec.get(DISP_NAME, ''), spec.get(DESCR, '')]
            for name, spec in fields.items()]


def field_table(fields):
    """Field table, leaving out the description column if it's empty."""
    headers = ['Field', 'Label', 'Description']
    rows = field_rows(fields)
    if not any(row[-1] for row in rows):
        headers, rows = headers[:-1], [row[:-1] for row in rows]
    return html_table(headers, rows)


def swagger_paths():
    """Fetch the journal API's paths from the dev app's Swagger spec."""
    import dev_app
    spec = dev_app.app.test_client().get('/swagger.json').get_json()
    return {p: ops for p, ops in spec['paths'].items()
            if p.startswith(API_PREFIX)}


def endpoint_rows():
    rows = []
    for path, ops in sorted(swagger_paths().items()):
        for method in HTTP_METHODS:
            if method in ops:
                summary = ops[method].get('summary', '')
                rows.append([method.upper(), code(path), summary])
    return rows


def placeholders():
    """Map each {{name}} in the template to its generated HTML."""
    tables = {
        'workflow_table': (['State'] + ACTION_HEADERS, workflow_rows()),
        'common_actions_table': (ACTION_HEADERS, common_action_rows()),
        'roles_table': (['Code', 'Role', 'On masthead'], role_rows()),
        'endpoints_table': (['Method', 'Path', 'Purpose'], endpoint_rows()),
    }
    html = {k: html_table(*v) for k, v in tables.items()}
    html.update(manuscript_fields=field_table(mflds.get_flds()),
                report_fields=field_table(rflds.FIELDS),
                people_fields=field_table(pflds.get_flds()),
                text_fields=field_table(tflds.get_flds()),
                terminal_states=escape(', '.join(terminal_states())),
                upload_types=escape(', '.join(mqry.get_valid_exts())))
    return {k: render_cells(v) for k, v in html.items()}


def main():
    with open(TEMPLATE) as f:
        page = f.read()
    for name, html in placeholders().items():
        page = page.replace('{{' + name + '}}', html)
    if '{{' in page:
        sys.exit('Unfilled placeholder left in the template.')
    with open(OUTPUT, 'w') as f:
        f.write(page)
    print(f'Wrote {os.path.relpath(OUTPUT, REPO)}')


if __name__ == '__main__':
    main()
