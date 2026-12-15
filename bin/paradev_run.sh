#!/usr/bin/env bash
# Paradev run command: start the journal API dev server on this
# workspace's port. LOCAL_MONGO=1 uses a local MongoDB; JOURNAL_CODE
# picks the journal's collections. Either can be set in .env.
set -euo pipefail
. "$(dirname "$0")/paradev_common.sh"

[ -x "$VENV/bin/flask" ] || bin/paradev_setup.sh

# Load .env ourselves: python-dotenv isn't installed, so Flask won't.
set -a
[ -f .env ] && . ./.env
set +a

PORT="$(workspace_port)"
if ! port_is_free "$PORT"; then
    BUSY="$PORT"
    PORT="$(python3 "$PORTS_PY" free "$((PORT + 1))")"
    echo "Port $BUSY is busy; using $PORT for this run."
fi

export PYTHONPATH="${PYTHONPATH:+$PYTHONPATH:}$REPO_ROOT"
export LOCAL_MONGO="${LOCAL_MONGO:-}"
export JOURNAL_CODE="${JOURNAL_CODE:-$DEFAULT_JOURNAL_CODE}"
export FLASK_ENV=development PROJ_DIR="$REPO_ROOT" DEBUG=1
export HOST="$DEV_HOST" PORT

echo "Starting journal API at http://$HOST:$PORT"
exec "$VENV/bin/flask" --app "$DEV_APP" run --debug \
    --host="$HOST" --port="$PORT"
