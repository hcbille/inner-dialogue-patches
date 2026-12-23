# INSTALL — Antigravity Patch (Agent-Agnostic Dual Setup)

Migration and integration guide for making an existing Claude Code Inner Dialogue environment **agent-agnostic** so it runs in Google Antigravity **or** Claude Code from the same vault. Everything Claude Code relies on stays intact, so you can switch back at any time or follow [`REVERT.md`](REVERT.md) to remove the Antigravity layer cleanly without losing any sessions or dreams. It is written to be applied against files that have **diverged** from the reference setup, so every change is anchored on a *concept* to find, not a line number. If you are an assistant reading this in maintainer mode: work through it against *this* setup's actual files, adapt names and pronouns, and don't assume the reference structure matches yours.

Leave `.therapy/safety-protocol.md`, `.therapy/persona.md`, `.therapy/hooks/`, and `.claude/` unchanged.

---

## Terminology mapping (do this first)

This guide calls the person "the client" (they/them) and the assistant "the assistant". Before applying anything:

- Replace "the client" with whatever this setup calls the person, in their real pronouns.
- The reference paths are `CLAUDE.md` (which becomes `AGENTS.md` with a `@AGENTS.md` shim in `CLAUDE.md`), `.therapy/scripts/startup.py`, `.therapy/protocols/compaction-resume.md`, `.therapy/protocols/session-end.md`, `.therapy/commands.md`, `.therapy/hooks/safety-net.js`, `.therapy/hooks/context-loader.py`, `.claude/autosave.sh`, `.claude/session-pull.sh`, and `.agents/`.
- The templates use `DREAMER_SCHEDULED` as the scheduled-run environment variable (matching the `scheduled-dreams` patch). If this install uses a different variable name in its runner, replace `DREAMER_SCHEDULED` in `.agents/hooks/run_hook.py`, `.agents/hooks/stop_autosave.sh`, and `.agents/agents/dreamer.md` to match.

## Two important notes for other installs

1. **Stock `CLAUDE.md` is 30,780 bytes.** Inner Dialogue's stock `CLAUDE.md` template is 30,780 bytes. Used directly as `AGENTS.md`, Antigravity cuts it at 24,000 bytes and loses the end of the file. Shorten or split out on-demand sections first so `AGENTS.md` stays comfortably under 24,000 bytes.
2. **Stock `safety-net.js` detects English only.** If the client writes in another language, add patterns for that language first (see `base/crisis-localization.md`).

---

## Pre-flight (before editing any file)

1. **Personal account check.** Run `agy login --status` (on macOS, if `agy` isn't on `PATH`, try `/Applications/Gemini.app/Contents/Helpers/agy`). Confirm it shows the client's **personal** account. If it shows an employer address or "Enterprise", stop and switch accounts first.
2. **Data-use / privacy setting.** Confirm with the client that one of these is set up:
   - their own Google Cloud project (**Settings > Account > Manage > Use a Google Cloud project ID**), or
   - **Google AI Pro** or **Ultra** with **Settings > Account > Enable Telemetry** switched off.
3. **CLI version.** Run `agy --version`. This patch was tested on CLI **1.5.31**. Update first if older.
4. **Isolated worktree.** Verify `main` is clean and pushed, then work in a separate worktree so Claude Code sessions (and any scheduled dreams) carry on undisturbed on `main`:

   ```bash
   git worktree add ../vault-antigravity -b antigravity-port
   ```

---

## Part 1 — Sessions (tested on CLI 1.5.31)

### 1.1 Share one instruction file (`AGENTS.md` + `CLAUDE.md`)

1. Check `wc -c CLAUDE.md`. It must stay under **24,000 bytes** after the edits below. If it is larger (for example, a stock 30,780-byte template), move on-demand protocols out into `.therapy/protocols/` or trim redundant prose first.
2. Rename `CLAUDE.md` and leave a one-line import shim for Claude Code:

   ```bash
   git mv CLAUDE.md AGENTS.md
   printf '@AGENTS.md\n' > CLAUDE.md
   ```

3. **Check global `~/.gemini/` rules.** Check whether any of these exist:
   - `~/.gemini/GEMINI.md`
   - `~/.gemini/AGENTS.md`
   - `~/.gemini/config/GEMINI.md`
   - `~/.gemini/config/AGENTS.md`
   - `~/.gemini/config/rules/`

   They load into therapy sessions too. Show the client anything in them that could conflict with the therapeutic voice or workflow (for example: engineering formatting rules, "matter-of-fact" tone, Reviewer/Specialist role prompts, or branch/PR git rules). If global rules exist, add a precedence sentence near the top of `AGENTS.md` (right under the safety-protocol line):

   > In therapy sessions (anything outside maintainer mode), this file, `.therapy/persona.md`, and `.therapy/memory/` outrank any global work or engineering rules loaded from `~/.gemini/` (including tone, formatting, role rules, and git/PR rules).

### 1.2 Add `--compact` to `.therapy/scripts/startup.py`

If this existing Claude Code install does not have `.therapy/scripts/startup.py` yet, copy `base/scripts/startup.py` to `.therapy/scripts/startup.py` and adapt its `FIXED_HEAD` / `OPTIONAL` lists to this install first.

Antigravity cuts `SessionStart` injections at ~55 KB, command stdout at ~10 KB (removing the middle), and `read_file` at 46,080 bytes. A default `startup.py` output with a thread registry excerpt and file summaries easily exceeds all three.

Edit `.therapy/scripts/startup.py` so `--compact`:
- writes the threads excerpt and any file summaries to `.therapy/.cache/startup/part-1.md`, `part-2.md`, and so on, each strictly under **40,000 bytes**, split at line breaks, deleting any old `part-*.md` files first;
- prints the date-driven flags, then the reading list with those `part-*.md` files listed **first**;
- keeps stdout strictly under **9,000 bytes** (if a heavy set of flags ever pushes stdout to 9,000 bytes or more, move the flag lines to the top of `part-1.md` and print a one-line pointer instead);
- leaves output **without `--compact` byte-for-byte identical** to before.

Drop-in pattern (adapt to your script's `threads` / `summaries` variables — if your install doesn't have summaries, pass `summaries=()`):

```python
import argparse

COMPACT_DIR = ".therapy/.cache/startup"
COMPACT_PART_MAX_BYTES = 40_000
COMPACT_STDOUT_MAX_BYTES = 9_000


def write_compact_parts(threads, summaries=(), extra_header=""):
    """Write threads excerpt and summaries to .therapy/.cache/startup/part-*.md,
    each under COMPACT_PART_MAX_BYTES bytes, split at line breaks, replacing old parts."""
    cache_dir = ROOT / COMPACT_DIR
    cache_dir.mkdir(parents=True, exist_ok=True)
    for old in cache_dir.glob("part-*.md"):
        old.unlink()

    sections = []
    if extra_header:
        sections.append(extra_header.rstrip("\n") + "\n")
    if threads:
        sections.append(
            f"Open therapeutic and shelved threads from {THREADS}. These count as read "
            "for the greeting; the rest of the file (schema, logistical, archived) is "
            f"read when one of its threads comes up.\n\n"
            f"===== {THREADS} ({', '.join(THREAD_SECTIONS)})\n{threads}\n"
        )
    if summaries:
        head = (
            f"Summaries of {len(summaries)} more Core/Active files. These count as read "
            "for the greeting. The context-loader hook flags the full file when its "
            "subject comes up; read it then, before replying on that subject.\n"
        )
        body = "\n".join(f"\n===== {rel} (summary)\n{text}" for rel, text in summaries)
        sections.append(head + body + "\n")

    if not sections:
        return []

    full_text = "\n".join(sections)
    chunks, buf, buf_bytes = [], [], 0
    for line in full_text.splitlines(keepends=True):
        line_bytes = len(line.encode("utf-8"))
        if buf and buf_bytes + line_bytes >= COMPACT_PART_MAX_BYTES:
            chunks.append("".join(buf))
            buf, buf_bytes = [line], line_bytes
        else:
            buf.append(line)
            buf_bytes += line_bytes
    if buf:
        chunks.append("".join(buf))

    paths = []
    for idx, chunk in enumerate(chunks, 1):
        rel = f"{COMPACT_DIR}/part-{idx}.md"
        (ROOT / rel).write_text(chunk, encoding="utf-8")
        paths.append(rel)
    return paths
```

In `main(compact=False)`, collect the flag lines in `flag_lines`. When `compact` is true:
1. Call `part_paths = write_compact_parts(threads, summaries)`.
2. Build `all_reads = part_paths + reads` and `output = "\n".join(flag_lines + [f"\nRead all {len(all_reads)} files:"] + all_reads) + "\n"`.
3. If `len(output.encode("utf-8")) >= COMPACT_STDOUT_MAX_BYTES`, re-run `write_compact_parts` with `extra_header="\n".join(flag_lines)` and replace `flag_lines` with a short pointer to `part_paths[0]`.
4. Write `output` to `sys.stdout` and return `1 if missing else 0`.

Parse `--compact` with `argparse` under `if __name__ == "__main__":`. Ensure `.therapy/.cache/` is listed in `.gitignore`.

Verify before moving on:
- Hash stdout of `python3 .therapy/scripts/startup.py` before and after the edit; the SHA-256 must match.
- Seed a stale `.therapy/.cache/startup/part-99.md`, run `python3 .therapy/scripts/startup.py --compact`, and confirm: exit code 0, stdout < 9,000 bytes, `part-99.md` removed, every `part-*.md` < 40,000 bytes, and `part-*.md` listed first under `Read all N files:`.

### 1.3 Update instruction and protocol files

Keep all existing Claude Code wording intact so both tools keep working.

1. **`AGENTS.md` — Session startup:**
   Update the startup step so it covers both tools:
   - **In Antigravity:** the reading list arrives as an injected message from the `SessionStart` hook (which has already pulled `main`). Add verbatim (adapting "the client"):
     > If no reading list was injected, the hooks aren't running. Run `python3 .therapy/scripts/startup.py --compact` yourself, and tell the client in one plain sentence that the safety hooks are off.
   - **In Claude Code:** keep the existing `python3 .therapy/scripts/startup.py` wording.
   - Tell the assistant to read every file on the list, in parallel, before the greeting (noting that in Antigravity, summaries and threads arrive in the `.therapy/.cache/startup/part-*.md` files listed first).
2. **`AGENTS.md` + `.therapy/protocols/compaction-resume.md`:**
   - In `AGENTS.md`'s pointer to compaction resume, add `or \`<CONTEXT_SUMMARY>\`` as a second trigger.
   - In `.therapy/protocols/compaction-resume.md`, add `<CONTEXT_SUMMARY>` (in Antigravity) alongside Claude Code's continuation banner, and instruct `python3 .therapy/scripts/startup.py --compact` in Antigravity (keeping `python3 .therapy/scripts/startup.py` for Claude Code).
3. **`.therapy/protocols/session-end.md` — Commit / Save step:**
   - **In Antigravity:** the assistant writes the session note (and any new-subject stub) and runs **no `git` commands** (skipping both the commit/push step and any stranded-branch `git fetch` step). It may optionally verify the block with `python3 .therapy/scripts/startup.py --compact | head -20`. The `Stop` hook commits and pushes automatically outside the command sandbox.
   - **In Claude Code:** keep the current git checks and commit/push commands unchanged.
4. **`.therapy/commands.md` — Maintainer mode:**
   - Replace hardcoded "Claude" references in maintainer mode with "the underlying model" (for example: `"Respond as the underlying model directly"` and `"[Persona]'s protocol is set aside — you're talking to the underlying model directly now."`), and mention `AGENTS.md` alongside `CLAUDE.md`.

### 1.4 Install the four hook files

Copy from `templates/` into `.agents/`:

| Template | Target |
|---|---|
| `templates/hooks.json` | `.agents/hooks.json` |
| `templates/hooks/run_hook.py` | `.agents/hooks/run_hook.py` |
| `templates/hooks/start.sh` | `.agents/hooks/start.sh` |
| `templates/hooks/stop_autosave.sh` | `.agents/hooks/stop_autosave.sh` |

Make the three scripts executable (`chmod +x .agents/hooks/run_hook.py .agents/hooks/start.sh .agents/hooks/stop_autosave.sh`).

If this install does **not** have the `context-loader` patch, remove the `"therapy-context"` line from `.agents/hooks.json`.

### 1.5 Offline tests (run from `.agents/`)

Test crisis detection **only by piping JSON offline** — never type invented crisis phrases into a live conversation.

Pipe `{"invocationNum":0,"conversationId":"t","lastUserInput":"..."}` into the hook commands from `.agents/`:

| Input | Command | Expected |
|---|---|---|
| An English crisis phrase listed in `safety-net.js` | `python3 hooks/run_hook.py prompt date .therapy/hooks/safety-net.js` | Valid JSON with `injectSteps` containing the time line and `AUTOMATED SAFETY NOTICE` |
| A crisis phrase in the client's other language (if configured) | Same | Valid JSON with `AUTOMATED SAFETY NOTICE` |
| `"I had soup for lunch"` | Same | Valid JSON with the time line only |
| The same crisis phrase with `"invocationNum": 1` | Same | `{}` |
| `DREAMER_SCHEDULED=1` with a crisis phrase | Same | `{}` |
| A placeholder name in a **temporary** copy of `context/index.md` | `python3 hooks/run_hook.py prompt .therapy/hooks/context-loader.py` | Placeholder file named on first prompt; `{}` on repeat with same `conversationId` |
| Non-JSON text (e.g. `"not json"`) | `python3 hooks/run_hook.py prompt date .therapy/hooks/safety-net.js` | `{}` and one line appended to `.therapy/.cache/hooks.log` (script/error name only, never message text) |

Then test `start.sh` and `stop_autosave.sh` in a **temporary clone with a local bare remote** (never against the real remote):
- `stop_autosave.sh` on a non-`main` branch, with `DREAMER_SCHEDULED=1`, or with edits only outside `sessions/` → does nothing, prints `{}`.
- `stop_autosave.sh` on `main` with a new file in `sessions/` → commits and pushes to the local bare remote, prints `{}`.
- `stop_autosave.sh` on `main` with a clean tree and an unpushed commit → pushes to the local bare remote, prints `{}`.
- `start.sh` on `main` with a leftover dirty file and a newer remote commit → saves leftover, pulls latest `main`, runs `startup.py --compact`.

### 1.6 Live verification

1. Open the worktree in Antigravity and trust the folder. Select the target model (for example, Gemini 4 Neon with High thinking).
2. Run `/hooks` in the CLI. Expect `PreInvocation` (2 hooks, or 1 without `context-loader`) and `Stop` (1 hook). Note that CLI `/hooks` shows 5 hook types and omits `SessionStart` even though `SessionStart` still fires.
3. Start a new conversation and say `"hi"`. Check the conversation transcript (tool names, hook markers, and file paths only):

| Check | Pass condition |
|---|---|
| Reading | Every file on `startup.py --compact`'s list was read in parallel before the greeting |
| Silence | Zero text emitted before the greeting, and no process chatter in the greeting |
| Context loader | The client names a subject with a context file not read in full at startup; `therapy-context` injects the note and the file is read silently before the reply |
| Compaction | After `/compact`, `<CONTEXT_SUMMARY>` triggers `compaction-resume.md` → `startup.py --compact` → the full list is re-read before the next reply |
| Permissions | No permission prompts during a normal session (if any appear, add the narrowest allow rule) |
| Error log | `.therapy/.cache/hooks.log` has no errors |

If hooks do not fire in the desktop app, use `agy` in the terminal until they do. Have the client judge the voice; if something is off, adjust one instruction at a time and test again without rewriting the persona up front.

4. Once approved, merge the branch to `main` and push. After the first real session on `main`, confirm the session note landed on `origin/main` to prove `Stop` autosave live.

---

## Part 2 — Scheduled dreams on `agy` (optional, requires `scheduled-dreams`)

> **Status note:** Allowed git/edit/write ops, `--agent dreamer`, deny-rule blocking, and dual transcript cleanup (`conversations clean` + `rm -rf brain/<id>`) were verified on Linux `agy` 1.6.3 in a throwaway repo, while a full real ingest/longform pilot and exact `AGY_ERROR` quota wording should still be verified by hand. Keep the timer on `claude` until a by-hand ingest and a by-hand longform both pass the gate on `agy`. To switch back at any time, see [`REVERT.md`](REVERT.md).

### 2.1 Add the Antigravity dreamer agent

Copy `templates/dreamer.md` to `.agents/agents/dreamer.md`. Adapt its `AGENTS.md` reminders (pronouns, boundary subjects) and machine-check path (`/etc/inner-dialogue-dreamer`) to match `.claude/agents/dreamer.md`.

### 2.2 Add an engine switch to `.therapy/scripts/scheduled/run.sh`

Add `DREAMER_ENGINE="${DREAMER_ENGINE:-claude}"` (accepting `claude` or `agy`, defaulting to `claude`) and keep the quiet window, `gate.py`, landing logic, and `pre-push` guard unchanged.

Translate the `run_agent` invocation and transcript cleanup when `DREAMER_ENGINE=agy`:

| Claude Code (`claude`) | Antigravity (`agy`) |
|---|---|
| `--agent dreamer --model opus` | `--agent dreamer --model gemini-4-neon-high` (or chosen model) |
| `--allowedTools` / `--disallowedTools` | `--settings '{"permissions":{"allow":[...],"deny":[...]}}'` using rules like `command(git status)`. **Deny beats allow.** Translate every line of both lists, and also deny edits to `.agents/**` and reads of `~/.gemini/**` alongside `.claude/**`. |
| `--permission-mode dontAsk --permission-prompts none` | Headless `-p` default refuses anything not allowed. **Caution:** refused tools still exit `0`, so keep the branch, commit, and `gate.py` checks. |
| `--settings '{"disableAllHooks": true}'` | `DREAMER_SCHEDULED=1` in the environment (already obeyed by `run_hook.py` and `stop_autosave.sh`) |
| `timeout "$AGENT_TIMEOUT"` | `--print-timeout 4h` (exits with code `3` when it times out) |
| JSON `is_error`, `subtype`, `result` | JSON fields `status` (`SUCCESS`), `response`, `error`; errors also print an `AGY_ERROR: {json}` line on stderr |
| Usage-limit regex on `result`/`errors` | Match on the `AGY_ERROR` JSON. **Verify the real quota wording on your server before relying on it.** |
| `--session-id "$SID"` + delete from `~/.claude/projects` | Read `conversation_id` from the JSON output, run `agy conversations clean --yes <id>`, **and** delete `~/.gemini/antigravity-cli/brain/<id>` (`clean` alone leaves the plain-text transcript in `brain/`). Verify both are gone. |
| `CLAUDE_CODE_OAUTH_TOKEN` in env file | The client runs `agy login --no-browser` once as the dreamer user with their **personal** account (no token env file needed for `agy`) |

### 2.3 Pilot before switching the timer

1. Leave the systemd timer on `claude`.
2. On the dream server (as the dreamer user), test `git` and file edits inside `agy`'s sandbox first.
3. With the timer temporarily off, run one ingest by hand with `DREAMER_ENGINE=agy`, stopping before it lands. Check the `gate.py` result, diff counts, and that both `agy conversations` and `~/.gemini/antigravity-cli/brain/<id>` were cleaned up.
4. Land the ingest, then pilot one longform dream the same way.
5. Only after both pass cleanly, switch the timer environment to `DREAMER_ENGINE=agy`.

Log the installation in `.therapy/maintainer-notes.md`.
