#!/usr/bin/env bash
# Paradev workspace teardown: stop this workspace's dev server and
# release its port. Never fails, so workspace deletion isn't blocked.
. "$(dirname "$0")/paradev_common.sh" || exit 0

# Kill processes listening on port $1 whose cwd is this worktree.
stop_listeners() {
    local pid cwd
    for pid in $(lsof -ti "tcp:$1" -sTCP:LISTEN 2>/dev/null); do
        cwd="$(lsof -a -p "$pid" -d cwd -Fn 2>/dev/null \
            | sed -n 's/^n//p')"
        [ "$cwd" = "$REPO_ROOT" ] && kill "$pid" 2>/dev/null
    done
}

PORT="$(cat "$PORT_FILE" 2>/dev/null || true)"
[ -n "$PORT" ] && stop_listeners "$PORT"
python3 "$PORTS_PY" release "$WORKSPACE" || true
rm -f "$PORT_FILE"
exit 0
