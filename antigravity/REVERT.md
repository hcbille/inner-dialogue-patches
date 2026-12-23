# REVERT — Moving Back from Antigravity to Claude Code Only

Guide for reverting an Inner Dialogue install from Antigravity back to Claude Code only, without losing any session notes, context updates, or dreams recorded while using Antigravity.

If you are an assistant reading this in maintainer mode: verify every step before pushing or touching a scheduled dream server, and never discard session notes or dream commits.

---

## Before reverting: do you need a full revert?

Because the `antigravity` patch keeps the install **agent-agnostic** (`CLAUDE.md` imports `@AGENTS.md`, default `startup.py` output is unchanged, `.claude/` and `.therapy/hooks/` are untouched, and `run.sh` defaults to `DREAMER_ENGINE=claude`), **you do not have to revert to go back to Claude Code**:

1. Open the vault in Claude Code again — it works immediately.
2. If you switched a scheduled dream server to `DREAMER_ENGINE=agy`, set it back to `claude` (Step 1 below).

Use the full revert below only if you want `.agents/`, `AGENTS.md`, and the Antigravity-specific branches removed from the repo completely.

---

## Step 1 — Revert the scheduled dream timer to Claude (if you have `scheduled-dreams`)

Do this first, before touching the repo, so no tick runs under `agy` mid-revert.

1. Check the server's systemd unit and drop-ins:

   ```bash
   systemctl --user is-active dreamer.timer
   systemctl --user cat dreamer.service
   ```

   If `DREAMER_ENGINE=agy` is **not** set in `dreamer.service` or a drop-in under `~/.config/systemd/user/dreamer.service.d/`, the timer is already running on `claude` and needs no change.

2. If `DREAMER_ENGINE=agy` is set:
   - Remove the `Environment=DREAMER_ENGINE=agy` line (or delete the override drop-in file).
   - Reload and verify:

     ```bash
     systemctl --user daemon-reload
     systemctl --user cat dreamer.service
     systemctl --user is-active dreamer.timer
     ```

   - Confirm the Claude OAuth token env file (`~/.config/dreamer/env`, mode `600`) is still present and valid.

---

## Step 2 — Revert the repo

Choose **Path A** if the Antigravity changes were committed cleanly and no later commit edited `AGENTS.md` or the modified protocol files. Choose **Path B** if you edited `AGENTS.md`, protocols, or scripts while using Antigravity and want to keep those edits.

### Path A — Clean `git revert` (preserves all later sessions and dreams)

1. Sync `main` with `origin/main` first so any recent session note or ingest is included:

   ```bash
   git checkout main
   git fetch origin
   git merge --ff-only origin/main
   ```

2. Find the Antigravity port commit SHA(s) (newest first) with `git log --oneline`.
3. Revert them into a single clean commit without rewriting history:

   ```bash
   git revert --no-commit <newest-antigravity-sha> [<older-antigravity-sha> ...]
   git commit -m "Revert Antigravity port"
   ```

   Never use `git reset --hard` to an older commit — that would drop every session note and dream committed after the port.

4. Verify that every machinery file matches the commit just before the Antigravity port (`<pre-port-sha>`):

   ```bash
   git diff <pre-port-sha> HEAD -- \
     CLAUDE.md AGENTS.md .agents \
     .therapy/scripts/startup.py \
     .therapy/scripts/scheduled/run.sh \
     .therapy/protocols/compaction-resume.md \
     .therapy/protocols/session-end.md \
     .therapy/commands.md
   ```

   This diff should be empty.

### Path B — Manual revert (when `AGENTS.md` or protocols changed since the port)

1. **Restore standalone `CLAUDE.md` (preserving new therapeutic edits):**

   ```bash
   git rm CLAUDE.md
   git mv AGENTS.md CLAUDE.md
   ```

   Open `CLAUDE.md` and remove only the Antigravity-specific additions:
   - the global `~/.gemini/` precedence sentence (if added);
   - the Antigravity bullet in Session startup (and its `--compact` fallback sentence), leaving the Claude Code `python3 .therapy/scripts/startup.py` instructions intact;
   - `or <CONTEXT_SUMMARY>` in the compacted-session pointer.

   Keep any therapeutic rules, boundaries, or preferences added while using Antigravity.

2. **Remove Antigravity hooks and dreamer agent:**

   ```bash
   git rm -r .agents
   ```

3. **Clean up protocol files:**
   - `.therapy/protocols/compaction-resume.md`: remove `<CONTEXT_SUMMARY>` and the `--compact` option, leaving `python3 .therapy/scripts/startup.py`.
   - `.therapy/protocols/session-end.md`: remove the "In Antigravity: do not run any `git` commands" block and the Step 5 Antigravity skip note, leaving Claude Code's git checks and commit/push commands.
   - `.therapy/commands.md`: keeping "the underlying model" is harmless and agent-agnostic; leave it as-is unless you prefer naming Claude explicitly.
4. **Optional script cleanup:**
   - `.therapy/scripts/startup.py`: `--compact` has zero effect when invoked without the flag, so you can leave it or remove `write_compact_parts()`, `COMPACT_*`, and `--compact` argument parsing.
   - `.therapy/scripts/scheduled/run.sh`: `DREAMER_ENGINE` defaults to `claude`, so you can leave it or remove the `agy` branch, `AGY_ALLOW`, and `agy_settings_json()`.
5. **Commit on `main`.**

---

## Step 3 — Verify Claude Code works before pushing

Run from the vault root:

1. Check `CLAUDE.md` is the full instruction file (not `@AGENTS.md`), and `AGENTS.md` and `.agents/` are gone:

   ```bash
   test ! -e AGENTS.md && test ! -e .agents && head -n 3 CLAUDE.md
   ```

2. Verify `.therapy/scripts/startup.py` exits `0` (suppress output so no vault text prints to logs):

   ```bash
   python3 .therapy/scripts/startup.py >/dev/null && echo "startup OK"
   ```

3. Verify Claude Code hooks are still intact:

   ```bash
   npx inner-dialogue doctor
   ```

4. Push `main` to `origin/main` (only after the client confirms). If you run a scheduled dream server, its next tick resets its clone to `origin/main` automatically.

---

## Step 4 — Optional local and server cleanup

Ask the client before deleting any of these:

1. **Compact startup cache:** `rm -rf .therapy/.cache/startup` (gitignored, harmless if left).
2. **Test worktree / branch:** if you created a worktree for the port, remove it once merged or reverted (`git worktree remove ../vault-antigravity && git branch -d antigravity-port`).
3. **Antigravity plain-text transcripts (privacy):** remember `agy conversations clean` alone does **not** remove `brain/<id>/`. To delete transcripts of sessions run in Antigravity:

   ```bash
   agy conversations clean --yes <conversation-id>
   rm -rf ~/.gemini/antigravity-cli/brain/<conversation-id>
   ```

   (For the Antigravity desktop app, check `~/.gemini/antigravity/brain/<conversation-id>`.)
4. **Server `agy` binary (optional):** if you installed `agy` on a dream server and no longer want it there, run `agy logout` as the dreamer user and remove `~/.local/bin/agy` and `~/.gemini/antigravity-cli/`.
