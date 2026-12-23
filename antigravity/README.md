# Inner Dialogue Patch — Antigravity (Move from Claude Code)

Move an existing Claude Code Inner Dialogue environment over to Google Antigravity (`agy` CLI) while keeping Claude Code working from the same instructions and hook scripts, so the client can switch back at any time.

Built and verified on Antigravity CLI 1.5.31 on 2026-12-23. **It contains no personal content**: everything is genericized to "the client" and "the assistant".

**Prerequisites:**
- an existing Claude Code Inner Dialogue install;
- `.therapy/scripts/startup.py` (from [`base`](../base/) `scripts/startup.py` if your install does not have one yet);
- optional: `context-loader`, `dreaming`, `scheduled-dreams` (each step notes what to skip if a patch is not installed).

## What problem it solves

An Inner Dialogue install built for Claude Code silently fails in several ways if opened directly in Antigravity:

1. **Instructions don't load.** Antigravity reads `AGENTS.md`, not `CLAUDE.md`, and cuts `AGENTS.md` at 24,000 bytes.
2. **Hooks use a different file, event set, working directory, and JSON contract.** Antigravity reads `.agents/hooks.json`, runs hooks with `.agents/` as working directory without `CLAUDE_PROJECT_DIR`, uses `PreInvocation` instead of `UserPromptSubmit`, has `Stop` after every reply instead of `SessionEnd`, and silently ignores Claude Code's `hookSpecificOutput` JSON.
3. **Startup output is truncated.** A default `startup.py` output with threads and summaries (~70 KB) exceeds Antigravity's ~55 KB `SessionStart` injection limit, its ~10 KB command-output limit, and its 46,080-byte `read_file` limit.
4. **Compaction uses a different marker.** Antigravity compacted sessions open with `<CONTEXT_SUMMARY>`, not Claude Code's continuation banner.
5. **Sandboxed `git` can fail.** In Antigravity's command sandbox, `git` fails with `Operation not permitted` when the user's git config includes external files; hooks run outside that sandbox, so `Stop` handles session-end commits and pushes instead.
6. **Scheduled dreams (optional Part 2).** `agy` uses different flags, permission rules, error JSON, and transcript storage (`brain/<id>/`) than `claude`.

## Notes for other installs (read before starting)

- **Stock `CLAUDE.md` is 30,780 bytes.** Inner Dialogue's stock `CLAUDE.md` template is 30,780 bytes. Used directly as `AGENTS.md`, Antigravity cuts it at 24,000 bytes and silently loses the end of the file, so it must be shortened or split into on-demand files first.
- **Stock `safety-net.js` detects English only.** If the client writes in another language, add patterns for that language first (see [`base/crisis-localization.md`](../base/crisis-localization.md)).

## Facts about Antigravity

"Tested" means run on CLI 1.5.31 on 2026-12-23. "Docs" means `antigravity.google/docs`, same date. The desktop app was not tested, and forum posts report hooks that do not fire in some versions, so prove each hook there before relying on it.

| Topic | Fact | Source |
|---|---|---|
| Instruction file | `AGENTS.md` loads. `CLAUDE.md` in the workspace doesn't. | Tested |
| Size limit | `AGENTS.md` is cut at 24,000 bytes. | Tested |
| Hook file | `.agents/hooks.json`. Hooks run with `.agents/` as working directory, outside the command sandbox, and inherit environment variables. `CLAUDE_PROJECT_DIR` isn't set. | Tested |
| Trust | The desktop app blocks workspace hooks until the folder is trusted. | Docs |
| `/hooks` UI | The CLI `/hooks` menu lists 5 hook types and omits `SessionStart`, even though `SessionStart` hooks still load and fire. | Tested |
| `SessionStart` | Fires once per new conversation. Doesn't fire again on resume or after compaction. | Tested |
| Injected text | A `SessionStart` message is cut at about 55 KB. | Tested |
| `PreInvocation` | Fires before every model call. `invocationNum` is 0 for the first call after each user message. The full message is in `lastUserInput`. | Tested |
| `Stop` | Fires after every reply. There is no session-end event. | Tested, docs |
| Hook output | Must be Antigravity's JSON (`injectSteps`). Claude's `hookSpecificOutput` or an unknown key means nothing is injected, and no error is shown. | Docs |
| Command output | Cut to about 10 KB, with the middle removed. | Tested |
| `read_file` | Up to 46,080 bytes per call. | Tested |
| Git in the sandbox | Can fail with "Operation not permitted" when the git config includes other files. | Tested |
| Compaction | The context then opens with `<CONTEXT_SUMMARY>`. | Tested |
| Transcripts | Every conversation is stored in plain text under `brain/<id>/` in `~/.gemini/antigravity-cli/` (CLI) or `~/.gemini/antigravity/` (app). `agy conversations clean` doesn't remove that folder. | Tested on the CLI, docs for the app |
| Headless `-p` | A tool without permission is refused and the exit code is still 0. | Tested |

## What's in the box

```
antigravity/
  README.md                         ← you are here
  INSTALL.md                        ← the integration guide — hand THIS to your assistant in maintainer mode
  templates/
    hooks.json                      → .agents/hooks.json                      (part 1)
    hooks/
      run_hook.py                   → .agents/hooks/run_hook.py               (part 1)
      start.sh                      → .agents/hooks/start.sh                  (part 1)
      stop_autosave.sh              → .agents/hooks/stop_autosave.sh          (part 1)
    dreamer.md                      → .agents/agents/dreamer.md               (part 2, optional)
```

## How to install (two ways)

**Easiest — let your assistant do it.** In maintainer mode, give it this folder and say: *"Install this antigravity patch into your own setup, following INSTALL.md. Adapt it to my files — don't assume they look like the reference."*

**By hand.** Open `INSTALL.md` and work through it in order.

## Design notes worth knowing

- **One instruction source for both tools.** `git mv CLAUDE.md AGENTS.md` and a one-line `CLAUDE.md` containing `@AGENTS.md` lets Claude Code and Antigravity share a single file without drift.
- **Wrappers, not forks.** `.agents/hooks/` wraps `.therapy/hooks/` and `.claude/` without modifying them, so Claude Code continues working unchanged.
- **Compact startup without touching default mode.** `startup.py --compact` splits the threads excerpt and summaries into `< 40,000`-byte cache files under `.therapy/.cache/startup/` (already gitignored) and keeps stdout under 9,000 bytes. Without `--compact`, stdout is byte-for-byte unchanged for Claude Code.
- **Global `~/.gemini/` rules load too.** Any engineering or work rules in `~/.gemini/GEMINI.md`, `~/.gemini/AGENTS.md`, `~/.gemini/config/GEMINI.md`, or `~/.gemini/config/rules/` load into therapy sessions as well. Add an explicit precedence line in `AGENTS.md` so the therapy persona and boundaries outrank them outside maintainer mode.
- **Phone use.** Remote Control steers a session running on the client's own computer (where workspace hooks run). Remote Agents run in Google's cloud; do not use Remote Agents for therapy sessions unless crisis-hook firing there is proven.

## Honest limits

- **CLI tested, desktop app untested.** Part 1 (sessions, `SessionStart`, `PreInvocation` safety & context hooks, `/compact` reload, zero permission prompts) was verified end-to-end on Antigravity CLI 1.5.31. Prove each hook in the desktop app before relying on it there, or use `agy` in the terminal.
- **Part 2 (scheduled dreams on `agy`) is not yet live-piloted on a dream server.** The CLI flag mapping, permission rules, error JSON, and transcript cleanup are documented from CLI 1.5.31 testing, but the exact quota-limit error wording in `AGY_ERROR` and Linux sandbox behavior for git/file edits must be verified during a by-hand pilot before switching a server timer over.
- **`inner-dialogue doctor` checks Claude Code hooks only.** A pass there says nothing about Antigravity.

## Changelog

- **2026-12-23:** first release (part 1: sessions, `--compact` startup, wrapper hooks, offline and live verification; part 2: optional dreamer agent and `run.sh` engine switch for `agy`).
