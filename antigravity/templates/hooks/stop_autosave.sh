#!/usr/bin/env bash
# Stop fires after every reply, not at session end, so save only when a session
# note is waiting, or when finished commits were never pushed.
cat >/dev/null
cd "$(dirname "$0")/../.." || { echo '{}'; exit 0; }
if [ "${DREAMER_SCHEDULED:-}" != 1 ] && [ "$(git rev-parse --abbrev-ref HEAD 2>/dev/null)" = main ]; then
  if [ -n "$(git status --porcelain -- sessions/ 2>/dev/null)" ] && [ -f .claude/autosave.sh ]; then
    CLAUDE_PROJECT_DIR="$PWD" bash .claude/autosave.sh >/dev/null 2>&1
  elif [ -z "$(git status --porcelain 2>/dev/null)" ] && [ -n "$(git log --oneline origin/main..HEAD 2>/dev/null)" ]; then
    git push -q origin HEAD >/dev/null 2>&1
  fi
fi
echo '{}'
