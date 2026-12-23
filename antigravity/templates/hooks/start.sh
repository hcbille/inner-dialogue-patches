#!/usr/bin/env bash
# SessionStart: save what the last session left, pull main, print the reading list.
cd "$CLAUDE_PROJECT_DIR" || exit 0
if [ "$(git rev-parse --abbrev-ref HEAD 2>/dev/null)" = main ]; then
  if [ -n "$(git status --porcelain 2>/dev/null)" ] && [ -f .claude/autosave.sh ]; then
    bash .claude/autosave.sh >/dev/null 2>&1
  fi
  if [ -f .claude/session-pull.sh ]; then
    bash .claude/session-pull.sh >/dev/null 2>&1
  fi
fi
python3 .therapy/scripts/startup.py --compact
