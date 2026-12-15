"""
Local dev server for the journal API.

The production host (AthenaKouKou/CosmosAndTaxis, server/apis/__init__.py)
mounts journal_api alongside BackEndCore's user_data, text and sec_manager
namespaces; this mirrors that so the journal endpoints can be exercised
from a Paradev workspace. Run via bin/paradev_run.sh.
"""
from flask import Flask
from flask_cors import CORS
from flask_restx import Api

from journal_api.journal import api as journal

from backendcore.api.user_data import api as user_data
from backendcore.api.text import api as text
from backendcore.api.sec_manager import api as sec_manager

app = Flask(__name__)
app.config['RESTX_ERROR_404_HELP'] = False
app.config['JSON_SORT_KEYS'] = False
CORS(app)

api = Api(app, title='Journal API (dev)')
for ns in (journal, user_data, text, sec_manager):
    api.add_namespace(ns)
