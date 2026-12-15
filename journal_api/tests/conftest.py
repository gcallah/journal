"""
Shared fixtures for the journal API tests: a bare Flask app with the
journal namespace mounted, and switches for the security manager.
"""
from unittest.mock import patch

import pytest
from flask import Flask
from flask_restx import Api

import journal_api.journal as jrnl

IS_PERMITTED = 'backendcore.security.sec_manager2.is_permitted'


def make_app():
    app = Flask(__name__)
    Api(app).add_namespace(jrnl.api)
    return app


@pytest.fixture()
def client():
    return make_app().test_client()


@pytest.fixture()
def no_auth_lookup():
    """Requests carry no auth key, so don't look one up in the DB."""
    with patch('backendcore.api.common.get_auth_key_from_request',
               return_value=None), \
         patch('journal_api.journal.fetch_id_by_auth_key',
               return_value=None):
        yield


@pytest.fixture()
def permitted():
    with patch(IS_PERMITTED, return_value=True):
        yield


@pytest.fixture()
def forbidden():
    with patch(IS_PERMITTED, return_value=False):
        yield
