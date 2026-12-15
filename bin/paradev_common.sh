#!/usr/bin/env bash
# Shared settings and helpers for the Paradev workspace scripts.
# Source it; don't run it. All tunable values live here.

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT" || exit 1

# Paradev sets SUPERSET_* (and PARADEV_* aliases); fall back sensibly.
ROOT="${SUPERSET_ROOT_PATH:-${PARADEV_ROOT_PATH:-}}"
WORKSPACE="${SUPERSET_WORKSPACE_NAME:-${PARADEV_WORKSPACE_NAME:-}}"
WORKSPACE="${WORKSPACE:-$(basename "$REPO_ROOT")}"

VENV=.venv
PORT_FILE=.paradev/port
PORTS_PY=bin/paradev_ports.py
DEV_APP=.paradev/dev_app.py
DEV_HOST=127.0.0.1
DEFAULT_JOURNAL_CODE=SFA
# Storage: a SQLite file per workspace unless DATABASE says otherwise
# (DATABASE=MongoDB, with LOCAL_MONGO=1 for a local server).
DEFAULT_DATABASE=sqlite
DATA_DIR=data
# Interpreters to try, nearest to CI's 3.10 first (pins predate 3.14).
PYTHONS="python3.12 python3.11 python3.10 python3"
# Untracked files to copy from the main checkout into a new workspace.
# (The data folder brings the main checkout's SQLite database along.)
UNTRACKED_FILES=".env .env.local .env.development .flaskenv $DATA_DIR"

# Print this workspace's reserved port, reserving one if needed.
workspace_port() {
    local port
    port="$(cat "$PORT_FILE" 2>/dev/null || true)"
    if [ -z "$port" ]; then
        port="$(python3 "$PORTS_PY" allocate "$WORKSPACE")"
        echo "$port" > "$PORT_FILE"
    fi
    echo "$port"
}

# Succeed if nothing is listening on port $1.
port_is_free() {
    python3 -c "import socket; socket.socket().bind(('$DEV_HOST', $1))" \
        2>/dev/null
}
