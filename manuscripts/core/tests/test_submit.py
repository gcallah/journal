"""
Submitting a manuscript.
"""
import io
import os
from unittest.mock import patch

import pytest
from werkzeug.datastructures import FileStorage

import manuscripts.core.query as mqry
import manuscripts.core.states as st
import manuscripts.core.submit as sub
import people.query as pqry

AUTHORS = [{'name': ' Ada  Obi ', 'email': 'Ada.Obi@Example.org'},
           {'name': '', 'email': ''},
           {'name': 'Ben Musa', 'email': 'ben.musa@example.org'}]
ABSTRACT = 'A short abstract.'
TEXT = 'Some words of a paper, pasted in.'


def upload(filename, content=TEXT):
    return FileStorage(stream=io.BytesIO(content.encode()),
                       filename=filename)


@pytest.fixture
def made(tmp_path, monkeypatch):
    """Uploads go to a throwaway folder; what's added is removed after."""
    monkeypatch.setattr(mqry, 'UPLOAD_DIR', str(tmp_path))
    ids = []
    yield ids, tmp_path
    for manu_id in ids:
        if mqry.exists(manu_id):
            mqry.delete(manu_id)
    for author in AUTHORS:
        person = pqry.fetch_by_email(author['email'].lower())
        if person:
            pqry.delete(pqry.get_id(person))


def test_submit_pasted_text(made):
    ids, folder = made
    manu_id = sub.submit(' My  Paper ', ABSTRACT, AUTHORS, text=TEXT)
    ids.append(manu_id)
    manu = mqry.fetch_by_key(manu_id)
    assert manu['title'] == 'My Paper'
    assert manu['state'] == st.SUBMITTED
    assert manu['text'] == TEXT
    assert manu['wcount'] == len(TEXT.split())
    assert [a['email'] for a in manu['authors']] \
        == ['ada.obi@example.org', 'ben.musa@example.org']
    assert pqry.has_role(pqry.fetch_by_email('ben.musa@example.org'), 'AU')
    assert os.path.isfile(folder / manu_id / f'{manu_id}.md')


def test_submit_file(made):
    ids, folder = made
    manu_id = sub.submit('My Paper', ABSTRACT, AUTHORS,
                         file=upload('paper.md', '# Head\n\nBody words.\n'))
    ids.append(manu_id)
    manu = mqry.fetch_by_key(manu_id)
    assert 'Body words' in manu['text']
    assert os.path.isfile(folder / manu_id / f'{manu_id}.md')


def test_unreadable_file_adds_nothing(made):
    ids, _ = made
    before = set(mqry.fetch_dict())
    with patch('manuscripts.core.query.convert_file',
               side_effect=RuntimeError('pandoc died')):
        with pytest.raises(ValueError, match='could not read'):
            sub.submit('My Paper', ABSTRACT, AUTHORS,
                       file=upload('paper.docx'))
    assert set(mqry.fetch_dict()) == before


@pytest.mark.parametrize('kwargs, message', [
    ({'title': ''}, 'title'),
    ({'title': 'x' * 301}, 'too long'),
    ({'abstract': ''}, 'abstract'),
    ({'abstract': 'word ' * 201}, '200 words'),
    ({'authors': []}, 'at least one author'),
    ({'authors': [{'name': 'A', 'email': 'nope'}]}, 'valid email'),
    ({'authors': [{'name': '', 'email': 'a@b.org'}]}, 'name of the author'),
    ({'authors': [{'name': 'A', 'email': 'a@b.org'},
                  {'name': 'B', 'email': 'A@b.org'}]}, 'own email'),
    ({'authors': [{'name': f'A{i}', 'email': f'a{i}@b.org'}
                  for i in range(11)]}, 'At most'),
    ({'text': ''}, 'upload your paper'),
    ({'file': upload('paper.md')}, 'not both'),
    ({'text': '', 'file': upload('paper.exe')}, 'Please upload a'),
    ({'text': 'x' * 1_000_001}, 'too long to paste'),
])
def test_bad_submissions_refused(kwargs, message):
    args = {'title': 'T', 'abstract': ABSTRACT, 'authors': AUTHORS,
            'text': TEXT, 'file': None, **kwargs}
    with patch('manuscripts.core.query.add') as add:
        with pytest.raises(ValueError, match=message):
            sub.submit(**args)
    add.assert_not_called()


def test_empty_upload_counts_as_none():
    """A form with no file chosen sends an upload with no filename."""
    assert sub.check('T', ABSTRACT, AUTHORS, text=TEXT,
                     file=upload(''))['file'] is None
