#!/usr/bin/env bash
# Paradev workspace setup: venv, untracked files, dev-server port.
set -euo pipefail
. "$(dirname "$0")/paradev_common.sh"

# Pick the first available interpreter (JOURNAL_PYTHON overrides).
pick_python() {
    local cand
    for cand in ${JOURNAL_PYTHON:-} $PYTHONS; do
        if command -v "$cand" >/dev/null 2>&1; then
            echo "$cand"
            return
        fi
    done
    return 1
}

# Install deps without BackEndCore, then BackEndCore from a local
# checkout (like `make local_core`), for when git+ssh is unavailable.
install_local_core() {
    local core="${MIX_HOME:-$HOME/TechProjects}/BackEndCore"
    [ -d "$core" ] || return 1
    echo "Falling back to local BackEndCore at $core"
    grep -v BackEndCore requirements.txt > "$VENV/requirements-nocore.txt"
    "$VENV/bin/pip" install -r "$VENV/requirements-nocore.txt" \
        -r <(grep -v '^-r' requirements-dev.txt)
    "$VENV/bin/pip" install "git+file://$core"
}

# A venv per worktree: venvs hard-code absolute paths, so never copy one.
install_deps() {
    [ -x "$VENV/bin/python" ] || "$(pick_python)" -m venv "$VENV"
    "$VENV/bin/pip" install --upgrade pip
    "$VENV/bin/pip" install -r requirements-dev.txt || install_local_core
}

copy_untracked() {
    local f
    [ -n "$ROOT" ] && [ "$ROOT" != "$REPO_ROOT" ] || return 0
    for f in $UNTRACKED_FILES; do
        if [ -e "$ROOT/$f" ] && [ ! -e "$f" ]; then
            cp -R "$ROOT/$f" "$f"
            echo "Copied $f from $ROOT"
        fi
    done
}

install_deps
copy_untracked
echo "Workspace '$WORKSPACE' dev server port: $(workspace_port)"
