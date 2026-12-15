"""
Manuscript files: which uploads are accepted, how they are stored and
converted to text, and that the editor hears about them.
"""
import io
import os
from unittest.mock import patch

import pytest
from werkzeug.datastructures import FileStorage

import manuscripts.core.query as qry
from manuscripts.core.tests.test_query import temp_manu  # noqa: F401
from people.tests.test_query import temp_person  # noqa: F401

SEND_MAIL = 'manuscripts.core.query.send_mail'
WORDS = 'Some words of a manuscript.'


@pytest.fixture()
def upload_dir(tmp_path, monkeypatch):
    """Keep uploads in a throwaway folder."""
    monkeypatch.setattr(qry, 'UPLOAD_DIR', str(tmp_path))
    return tmp_path


def upload(filename, content=WORDS):
    return FileStorage(stream=io.BytesIO(content.encode()),
                       filename=filename)


def test_valid_files():
    assert qry.is_valid_file('paper.docx')
    assert not qry.is_valid_file('paper.exe')
    assert not qry.is_valid_file('no_extension')


def test_submission_directory(tmp_path):
    first = qry.get_submission_directory(str(tmp_path), 'manu1')
    again = qry.get_submission_directory(str(tmp_path), 'manu1')
    assert os.path.isdir(first)
    assert first == again


def test_convert_text_file(tmp_path):
    path = tmp_path / 'paper.txt'
    path.write_text(WORDS)
    assert WORDS in qry.convert_file(str(path), str(tmp_path))


def test_convert_markdown_file(tmp_path):
    """Non-text uploads go through pandoc."""
    path = tmp_path / 'paper.md'
    path.write_text(f'# Title\n\n{WORDS}\n')
    text = qry.convert_file(str(path), str(tmp_path))
    assert isinstance(text, str)
    assert 'words' in text


def test_process_file(tmp_path):
    text, filename = qry.process_file(upload('paper.txt'), str(tmp_path))
    assert WORDS in text
    assert (tmp_path / filename).exists()


def test_process_bad_file(tmp_path):
    with pytest.raises(ValueError):
        qry.process_file(upload('paper.exe'), str(tmp_path))


def test_add_file(upload_dir, temp_manu, temp_person):  # noqa: F811
    with patch(SEND_MAIL, return_value=True) as send_mail:
        qry.add_file(temp_manu, {qry.MANU_FILE: upload('paper.txt')})
    assert WORDS in qry.get_text(temp_manu)
    assert qry.get_original_submission_filename(temp_manu)
    assert send_mail.called


def test_add_file_without_file_saves_text(upload_dir,
                                          temp_manu):  # noqa: F811
    text, filename = qry.add_file(temp_manu, {})
    assert text == qry.get_text(temp_manu)
    assert os.path.exists(filename)


def test_add_file_wrong_key(upload_dir, temp_manu):  # noqa: F811
    with pytest.raises(ValueError):
        qry.add_file(temp_manu, {'not_the_file': upload('paper.txt')})


NO_EDITORS = patch('people.query.fetch_all_or_some', return_value={})


def test_editor_email(temp_manu, temp_person):  # noqa: F811
    assert '@' in qry.get_editor_email(temp_manu)


def test_no_editor_email(temp_manu):  # noqa: F811
    with NO_EDITORS:
        assert qry.get_editor_email(temp_manu) is None


def test_notify_editor_no_editor(temp_manu):  # noqa: F811
    """With no editor there is no one to email, so nothing is sent."""
    with NO_EDITORS, patch(SEND_MAIL) as send_mail:
        assert qry.notify_editor(temp_manu) == qry.NO_EDITOR
    assert not send_mail.called


def test_add_file_no_editor(upload_dir, temp_manu):  # noqa: F811
    """An upload still succeeds when there's no editor to tell."""
    with NO_EDITORS, patch(SEND_MAIL):
        qry.add_file(temp_manu, {qry.MANU_FILE: upload('paper.txt')})
    assert WORDS in qry.get_text(temp_manu)
