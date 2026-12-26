"""
Editing the journal's page texts on the site, and who may do it.

Editors, Managing Editors and Deputy Editors (those who may see every
manuscript) may change any existing text. Each change records who made
it and when (text.query.update).
"""
import manuscripts.core.access as acc
import text.query as tqry
from text.fields import EDITOR, TEXT

MAX_CHARS = 200_000


def may_edit(email: str) -> bool:
    """May the person with this email edit page texts?"""
    return acc.may_see_all(email)


def edit(title: str, body: str, editor: str):
    """
    Replace the text called `title` with `body`, recording `editor`.
    Raises ValueError, with a message fit to show the editor, if there's
    no such text or the new one won't do.
    """
    if not tqry.fetch_by_key(title):
        raise ValueError(f'There is no page text called {title!r}.')
    body = (body or '').replace('\r\n', '\n').strip()
    if not body:
        raise ValueError('The page cannot be empty.')
    if len(body) > MAX_CHARS:
        raise ValueError('That is too long for one page.')
    return tqry.update(title, body + '\n', editor)


def edited_on_site(title: str, seed_editor: str) -> bool:
    """
    Has someone other than `seed_editor` (the loader of the texts kept in
    files) changed this text since? Loaders use this to avoid overwriting
    an editor's work.
    """
    entry = tqry.fetch_by_key(title) or {}
    return bool(entry.get(TEXT)) and entry.get(EDITOR) not in (None, '',
                                                               seed_editor)
