# Inner Dialogue Patches

Add-ons for [Inner Dialogue](https://github.com/ataglianetti/inner-dialogue), the private, file-based AI therapist that runs in Claude Code (and, with the `antigravity` patch, in Google Antigravity).

Each patch fixes a problem that came up in real use of a long-running install called **Sage**, the reference install. Sage's own files are private, so nothing here comes from its sessions. These are the generic mechanisms, written so any install can adopt them.

**This is not part of the Inner Dialogue project**, and its maintainers don't review it. Inner Dialogue is an AI support tool, not a licensed therapist, and these patches don't change that. Keep the safety protocol intact.

## How the patches work

Every install's files drift away from the stock template as they're customized, so the patches don't ship diffs. Each folder has:

- `README.md`: the human overview (what it fixes, design notes, limits).
- `INSTALL.md`: the integration guide. Each change is anchored on a *concept* to find ("wherever your session-start protocol reads `mentions.md`"), not a line number.
- `templates/` (some patches): files to copy in.

The easiest way to install one is to let your assistant do it. In maintainer mode (from the `base` patch), give it the folder and say:

> Install this patch into your own setup, following INSTALL.md. Adapt it to my files — don't assume they look like the reference.

Or work through `INSTALL.md` by hand.

## The patches

| Patch | What it does | Needs |
|---|---|---|
| [`base`](base/) | Maintainer mode, a richer session-end protocol, arc reviews (a zoom-out every ~2 weeks), a context-library guide, `mentions.md`, `startup.py`, and crisis-resource localization for clients outside the US. | — |
| [`narration-hardening`](narration-hardening/) | A top-level rule against narrating process or describing the client in the third person in messages meant for them. | — |
| [`visible-edits`](visible-edits/) | All changes to the install's files go through the Edit tool (Write for new files), never shell scripts, so the client can see each one. | — |
| [`momentum-protection`](momentum-protection/) | Offer a stop-or-continue check only when the person shows a real sign of wanting to stop, not whenever the subject gets heavy. | — |
| [`thread-registry`](thread-registry/) | One canonical file for threads to revisit, gently surfaced when they go stale. | — |
| [`no-topic-greeting-offer`](no-topic-greeting-offer/) | When the client opens with a plain hello, offer up to two open threads as optional starting points. | `thread-registry` |
| [`near-term-event-surfacing`](near-term-event-surfacing/) | Raise events dated today or in the next two days, with a session-end fallback if they never came up. | some event tracking |
| [`context-loader`](context-loader/) | A hook that tells the assistant which context files to read, based on what the client just said. | — |
| [`dreaming`](dreaming/) | Offline memory consolidation between sessions, reviewed before it lands and undoable in one commit. Includes audit dreams (one at a time or across parallel subagents) and a research synthesis. | `base`, a git repo |
| [`scheduled-dreams`](scheduled-dreams/) | Optional, after `dreaming`: session end writes only the note, small "ingest" dreams keep files current behind a gate, (part 3) a Linux server runs them by itself, and (part 4) longform dreams can land behind a gate too. | `dreaming` parts 1–3, `base`; a Linux server for part 3 |
| [`antigravity`](antigravity/) | Agent-agnostic dual-harness setup for Google Antigravity (`agy` CLI) and Claude Code via `AGENTS.md` + `@AGENTS.md`, compact startup, and wrapper hooks, with optional scheduled-dream engine switch and a full rollback guide ([`REVERT.md`](antigravity/REVERT.md)) back to Claude Code only. | `base` (`scripts/startup.py`) |

If you're outside the US, start with [`base/crisis-localization.md`](base/crisis-localization.md).

**Dreams without a server.** `dreaming` is self-contained: everything runs on the client's own machine, dreams are started by hand in maintainer mode, and no server is needed. As of 2026-11-18, the note-only session end and the scheduled dreams on a server live in the separate, optional `scheduled-dreams` patch, so `dreaming` stays this way. Install `scheduled-dreams` only if you want it; its parts 1–2 also run without a server.

## Suggested order

1. `base` (including `crisis-localization.md` if outside the US)
2. `narration-hardening`, `momentum-protection`, `visible-edits`
3. `thread-registry`, then `no-topic-greeting-offer`
4. `near-term-event-surfacing`, `context-loader`
5. `dreaming`, in its five parts, after a few weeks of sessions
6. `scheduled-dreams`, only if you want it, once dreams are routine
7. `antigravity`, optional, whenever you want to move an existing Claude Code environment over to Antigravity (while keeping Claude Code working)

## Privacy

The patches ship empty templates on purpose. Seed registries, topic links and memory files from your own install, never from anyone else's. Every patch was scanned for personal content before publishing. If you find something that looks personal, please open an issue.

## License

MIT, same as Inner Dialogue. See [LICENSE](LICENSE).
