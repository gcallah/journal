"""
Submitting a manuscript: checking what an author sends and adding it.

A submission has a title, an abstract, one or more authors (each with a
name and an email; the first is the corresponding author) and the paper
itself, either uploaded as a file (docx, md, html or txt) or pasted as
text. It is added in the Submitted state (query.add), which also puts
each author on the journal's records with the Author role; an uploaded
file is kept and converted to text (query.add_file).
"""
import re

import manuscripts.core.query as mqry
from manuscripts.core.add_form import (CONTACT_NAME, MANU_FILE, TEXT_ENTRY)
from manuscripts.core.fields import (ABSTRACT, AUTHORS, CONTACT_EMAIL,
                                     TITLE, WCOUNT)

EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s.]+$')
MAX_AUTHORS = 10
MAX_TITLE = 300
MAX_ABSTRACT_WORDS = 200
MAX_TEXT_CHARS = 1_000_000
NAME = 'name'
EMAIL = 'email'


def _clean(value) -> str:
    return ' '.join(str(value or '').split())


def check_authors(authors: list) -> list:
    """
    The authors with blank rows dropped, names tidied and emails in lower
    case; ValueError if any is incomplete or there are none.
    """
    kept = []
    for author in authors or []:
        name = _clean(author.get(NAME))
        email = _clean(author.get(EMAIL)).lower()
        if not name and not email:
            continue
        if not name:
            raise ValueError(f'Please give the name of the author with '
                             f'email {email}.')
        if not EMAIL_RE.match(email):
            raise ValueError(f'Please give a valid email for {name}.')
        kept.append({NAME: name, EMAIL: email})
    if not kept:
        raise ValueError('Please name at least one author.')
    if len(kept) > MAX_AUTHORS:
        raise ValueError(f'At most {MAX_AUTHORS} authors, please.')
    if len({a[EMAIL] for a in kept}) < len(kept):
        raise ValueError('Each author needs their own email address.')
    return kept


def check(title, abstract, authors, text=None, file=None) -> dict:
    """
    The submission, tidied, if it is fit to add; else ValueError with a
    message fit to show the author. `file` is an upload with a
    .filename (e.g. werkzeug's FileStorage), or None.
    """
    title = _clean(title)
    abstract = (abstract or '').strip()
    text = (text or '').strip()
    has_file = bool(file and getattr(file, 'filename', ''))
    if not title:
        raise ValueError('Please give the title of your paper.')
    if len(title) > MAX_TITLE:
        raise ValueError('That title is too long.')
    if not abstract:
        raise ValueError('Please include an abstract.')
    if len(abstract.split()) > MAX_ABSTRACT_WORDS:
        raise ValueError(f'The abstract should be no more than '
                         f'{MAX_ABSTRACT_WORDS} words.')
    authors = check_authors(authors)
    if has_file and text:
        raise ValueError('Please either upload a file or paste your text, '
                         'not both.')
    if not has_file and not text:
        raise ValueError('Please upload your paper or paste its text.')
    if has_file and not mqry.is_valid_file(file.filename):
        raise ValueError('Please upload a '
                         + ', '.join(f'.{e}' for e in mqry.get_valid_exts())
                         + ' file.')
    if len(text) > MAX_TEXT_CHARS:
        raise ValueError('That text is too long to paste; please upload '
                         'it as a file.')
    return {'title': title, 'abstract': abstract, 'authors': authors,
            'text': text, 'file': file if has_file else None}


def submit(title, abstract, authors, text=None, file=None) -> str:
    """
    Check and add a submission; returns its manuscript id. Raises
    ValueError (see check()) if it won't do, adding nothing.
    """
    sub = check(title, abstract, authors, text, file)
    contact = sub['authors'][0]
    manu_id = mqry.add({
        TITLE: sub['title'],
        ABSTRACT: sub['abstract'],
        AUTHORS: sub['authors'],
        CONTACT_NAME: contact[NAME],
        CONTACT_EMAIL: contact[EMAIL],
        TEXT_ENTRY: sub['text'],
    })
    manu_id = str(manu_id)
    try:
        if sub['file']:
            body, _ = mqry.add_file(manu_id, {MANU_FILE: sub['file']})
        else:
            mqry.save_text_as_file(manu_id)
            body = sub['text']
        mqry.update(manu_id, {WCOUNT: len((body or '').split())})
    except Exception as err:
        mqry.delete(manu_id)
        raise ValueError('We could not read that file. Please try another '
                         'format, or paste your text.') from err
    return manu_id
