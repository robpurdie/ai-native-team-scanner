#!/usr/bin/env bash
# Starts Claude Code as the agent account, passing any arguments through to claude.
# See DEVELOPMENT.md, "Agents under their own identity".
#
# The token is read from a file outside the repo, never from a password manager, so the
# session has no route into the owner's other secrets.
set -euo pipefail
cd "$(dirname "$0")/.."

TOKEN_FILE="$HOME/.config/aints-agent/token"

if [ ! -f "$TOKEN_FILE" ]; then
  echo "agent.sh: $TOKEN_FILE not found. See DEVELOPMENT.md, \"Agents under their own" \
       "identity\"." >&2
  exit 1
fi

# Choose the stat form by OS: on Linux, stat -f is filesystem status and doesn't fail.
if [ "$(uname)" = "Darwin" ]; then
  mode=$(stat -f %Lp "$TOKEN_FILE")
else
  mode=$(stat -c %a "$TOKEN_FILE")
fi
if [ "$mode" != "600" ]; then
  echo "agent.sh: $TOKEN_FILE must be mode 600, not $mode. Run: chmod 600 $TOKEN_FILE" >&2
  exit 1
fi

# Load .env.agent without executing it: accept only KEY="value" lines, export each one.
while IFS= read -r line || [ -n "$line" ]; do
  case "$line" in '' | \#*) continue ;; esac
  if [[ "$line" =~ ^([A-Z_][A-Z0-9_]*)=\"([^\"]*)\"$ ]]; then
    export "${BASH_REMATCH[1]}=${BASH_REMATCH[2]}"
  else
    echo "agent.sh: unexpected line in .env.agent: $line" >&2
    exit 1
  fi
done < .env.agent

# Set last, so nothing in .env.agent can override it.
GH_TOKEN=$(tr -d '[:space:]' < "$TOKEN_FILE")
if [ -z "$GH_TOKEN" ]; then
  echo "agent.sh: $TOKEN_FILE is empty." >&2
  exit 1
fi
export GH_TOKEN
# Keep the owner's token, if the parent shell has one, out of the agent's session.
unset GITHUB_TOKEN

exec claude "$@"
