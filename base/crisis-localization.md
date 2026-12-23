# Crisis Resource Localization & Non-English Safety Patterns

The stock Inner Dialogue safety protocol lists US crisis numbers only (988, 741741, 911), and the stock `.therapy/hooks/safety-net.js` hook matches English crisis phrases only. For any client outside the US or writing in another language, update both before using the install in real sessions.

## 1. Localize crisis numbers (three places, kept identical)

Confirm where the client lives from `profile.md` (or ask in maintainer mode — do not guess). Look up current national crisis numbers from official national sources (the government crisis-information site or national suicide-prevention line's own site) with real operating hours. Do not write numbers from memory.

Update all three places so they agree:

1. The Crisis Response script in `.therapy/safety-protocol.md` (the "Please reach out now" list).
2. The **Emergency Resources** fenced block in `.therapy/safety-protocol.md`.
3. The `EMERGENCY_RESOURCES` string in `.therapy/hooks/safety-net.js` (must stay byte-identical to the fenced block in `.therapy/safety-protocol.md`).

Verify that (2) and (3) are byte-identical:

```bash
diff <(sed -n '/^```$/,/^```$/p' .therapy/safety-protocol.md | sed '1d;$d') \
     <(node -e "const s=require('fs').readFileSync('.therapy/hooks/safety-net.js','utf8');console.log(eval(s.match(/var EMERGENCY_RESOURCES =([\s\S]*?);\n/)[1]))") \
  && echo IN_SYNC
```

## 2. Add crisis patterns for the client's other languages

Only needed if the client writes in a language other than English:

1. Add a short, lowercase, recall-first array of first-person crisis regexes to `.therapy/hooks/safety-net.js` (the hook lowercases input before matching).
2. JavaScript's `\b` word boundary is ASCII-only; around accented or non-ASCII letters, use explicit negative lookarounds (e.g. `(?<![a-z...])...(?![a-z...])`) instead of `\b`.
3. Wire the array into `scanAndEmit()` alongside `TIER1_PATTERNS` and `TIER2_PATTERNS`, and update the header comment's `LIMITATION` note.
4. Leave out everyday tiredness idioms that would over-fire on ordinary conversation.
5. Smoke-test offline by piping JSON into `node .therapy/hooks/safety-net.js` with both positive and benign sentences, and run `node --check .therapy/hooks/safety-net.js`. Never test crisis phrases in a live conversation.

**Updater note:** `.therapy/safety-protocol.md` and `.therapy/hooks/safety-net.js` are hash-tracked by `inner-dialogue update`. Once edited, future upstream updates skip them and keep your local versions, so merge upstream safety changes by hand when updating.
