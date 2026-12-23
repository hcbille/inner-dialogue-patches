#!/usr/bin/env python3
"""Run Claude Code-style hook scripts under Antigravity hooks.json.

usage (cwd is .agents/): python3 hooks/run_hook.py prompt|start [date] <script> [<script> ...]
prompt: PreInvocation. Feeds {"prompt","session_id"} to each script, once per user message.
date:   adds the current local time.
start:  SessionStart. Runs each script; its stdout becomes session context.
Always exits 0 and prints valid JSON. A script that fails is reported in hooks.log
(names and exit codes only, never message text).
"""
import json, os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOG = ROOT / ".therapy/.cache/hooks.log"
RUN = {".py": ["python3"], ".js": ["node"], ".sh": ["bash"]}


def note(line):
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a") as f:
            f.write(time.strftime("%F %T ") + line + "\n")
    except OSError:
        pass


def text_of(out):
    out = out.strip()
    try:
        data = json.loads(out)
    except ValueError:
        return out
    if isinstance(data, dict):
        return (data.get("hookSpecificOutput") or {}).get("additionalContext", "")
    return out


def main():
    mode, scripts = sys.argv[1], sys.argv[2:]
    d = json.loads(sys.stdin.read() or "{}")
    if os.environ.get("DREAMER_SCHEDULED") == "1":
        return {}
    if mode == "prompt" and d.get("invocationNum", 0) != 0:
        return {}
    payload = json.dumps({
        "hook_event_name": "UserPromptSubmit" if mode == "prompt" else "SessionStart",
        "session_id": d.get("conversationId", ""), "cwd": str(ROOT),
        "prompt": d.get("lastUserInput", "")})
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(ROOT))
    parts = []
    for s in scripts:
        if s == "date":
            parts.append(time.strftime("Current local time: %A, %Y-%m-%d %H:%M %Z"))
            continue
        try:
            r = subprocess.run(RUN[Path(s).suffix] + [str(ROOT / s)], input=payload, text=True,
                               capture_output=True, cwd=ROOT, env=env, timeout=50 if mode == "start" else 10)
            if r.returncode:
                note(f"{s} exit {r.returncode}")
            if text_of(r.stdout):
                parts.append(text_of(r.stdout))
        except Exception as e:
            note(f"{s} {type(e).__name__}")
    if not parts:
        return {}
    return {"injectSteps": [{"systemMessage": {"systemMessage": "\n\n".join(parts)}}]}


if __name__ == "__main__":
    try:
        result = main()
    except Exception as e:
        note(f"run_hook {type(e).__name__}")
        result = {}
    print(json.dumps(result))
