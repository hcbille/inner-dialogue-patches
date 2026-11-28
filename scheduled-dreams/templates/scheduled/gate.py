#!/usr/bin/env python3
"""Gate for an ingest: decide whether HEAD may land on main unreviewed.

The scheduled runner (run.sh, next to this file) runs it on the ingest/<id>
branch the dreamer agent committed, before landing it on main
(.therapy/protocols/dream-ingest.md). An ingest run by hand in maintainer
mode runs it too, and it can be run on a failed ingest branch to see why it
didn't land.

Run from anywhere inside the install:
    python3 .therapy/scripts/scheduled/gate.py --base origin/main

Read-only. Compares HEAD with --base and checks:
  1. exactly one non-merge commit on top of base, subject "Ingest <id>: ...";
  2. changed paths only context/** (minus PROTECTED), sessions/index.md
     (added lines only), dreams/ingests/**, dreams/flags.md; no file deleted,
     and no rename except context/events/pending-<slug>.md ->
     context/events/YYYY-MM-DD-<slug>.md (an ingest setting a confirmed date);
  3. no added line contains a name in NEVER_ADD (any case), in any file;
  4. per file, lines removed minus lines added is at most 3 (a renamed
     file against its old path);
  5. every line under "How to hold it" in a summary block in base still
     appears verbatim in HEAD's version of that file;
  6. evidence_check.py --commit HEAD passes (base patch);
  7. a report dreams/ingests/<id>.md is added and dreams/ingests/index.md
     gains exactly one entry line, for that same <id>, saying merged.

With --kind longform (part 4, optional) it gates a longform dream instead,
which then lands on main unreviewed: one "Dream <date>: ..." commit; paths
context/** (not LF_PROTECTED), profile.md, sessions/index.md (added lines
only), the report dreams/<date>.md, dreams/index.md, flags.md, backlog.md;
deletes only of small context stubs; boundary subjects' names (NEVER_ADD)
in no more places than before (their own files aside); no file shrinking by more than 35%; every "How
to hold it" line kept or folded (quotes kept, 90% of its words and 75% of each sentence's kept), with no
never/don't/not words lost; profile.md changes only with BLOCK/ANSWER ·
PROFILE lines in the report and Things to Never Do untouched; the evidence
check; the report saying merged and one index line saying merged.

Output names files and line numbers only, never the text of a line, so it can
go into a log. Exit 0 pass, 1 fail, 2 usage error (bad ref, not an install).
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

# ---- Set these for this install (INSTALL.md, part 2) ------------------------
# Files an ingest may never change: the file of each boundary subject
# (dream.md rule 9) and any working document the client has asked dreams to
# leave alone. Paths relative to the install root.
PROTECTED = set()
# Names an ingest may never add, lowercase: the boundary subjects' names and
# the aliases the client uses for them. Leave empty if there are none.
NEVER_ADD = []
# ------------------------------------------------------------------------------

MAX_NET_REMOVED = 3
ID_RE = r"\d{4}-\d{2}-\d{2}(?:-\d+)?"
REPORT_RE = re.compile(rf"^dreams/ingests/({ID_RE})\.md$")
INDEX = "dreams/ingests/index.md"
# Same shape the startup script's INGEST_LINE_RE reads.
ENTRY_RE = re.compile(
    rf"^- ({ID_RE}) · covered (\d{{4}}-\d{{2}}-\d{{2}}[a-z]?) → (\d{{4}}-\d{{2}}-\d{{2}}[a-z]?)"
    r".*outcome: ([a-z ]+?)\s*(?:·|$)")
SUBJECT_RE = re.compile(rf"^Ingest ({ID_RE}): \S")
PENDING_EVENT_RE = re.compile(r"^context/events/pending-[^/]+\.md$")
DATED_EVENT_RE = re.compile(r"^context/events/\d{4}-\d{2}-\d{2}-[^/]+\.md$")
HOLD_RE = re.compile(r"^\s*[-*]?\s*\**how to hold it\b", re.I)
TOP_ITEM_RE = re.compile(r"^(?:[-*] |\*\*|#)")


class UsageError(Exception):
    pass


def git(*args, check=True):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise UsageError(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout


def allowed_path(path):
    if path in PROTECTED:
        return False
    return (path.startswith("context/") or path == "sessions/index.md"
            or path.startswith("dreams/ingests/") or path == "dreams/flags.md")


def file_at(rev, path):
    r = subprocess.run(["git", "-C", str(ROOT), "show", f"{rev}:{path}"],
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def hold_lines(text):
    """(line number, line) for every line under "How to hold it" inside a
    summary block: the line itself and its continuation lines, up to the
    next top-level item or the end of the block."""
    out, in_block, holding = [], False, False
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if s == "<!-- summary -->":
            in_block, holding = True, False
            continue
        if s == "<!-- /summary -->":
            in_block = holding = False
            continue
        if not in_block:
            continue
        if HOLD_RE.match(line):
            holding = True
        elif holding and (TOP_ITEM_RE.match(line) or not s):
            holding = False
        if holding and s:
            out.append((n, line.rstrip()))
    return out


def allowed_rename(old, new):
    """An ingest setting a confirmed date: events/pending-<slug>.md ->
    events/YYYY-MM-DD-<anything>.md, staying inside context/events/."""
    return bool(PENDING_EVENT_RE.match(old) and DATED_EVENT_RE.match(new))


def added_removed(base, head, path, old=None):
    """Added and removed lines of one file's diff, without context. For a
    rename, the diff is between the old path in base and the new one in head."""
    if old:
        out = git("diff", "-U0", f"{base}:{old}", f"{head}:{path}")
    else:
        out = git("diff", "--no-renames", "-U0", base, head, "--", path)
    added, removed = [], []
    for line in out.splitlines():
        if line.startswith(("+++", "---")):
            continue
        if line.startswith("+"):
            added.append(line[1:])
        elif line.startswith("-"):
            removed.append(line[1:])
    return added, removed


def check(base):
    fails = []
    try:
        base_sha = git("rev-parse", "--verify", f"{base}^{{commit}}").strip()
        head_sha = git("rev-parse", "--verify", "HEAD^{commit}").strip()
    except UsageError as e:
        raise UsageError(f"can't resolve --base or HEAD ({e})")

    # 1. One commit on top of base.
    if subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor",
                       base_sha, head_sha]).returncode != 0:
        fails.append(f"HEAD is not on top of {base}: base isn't an ancestor of HEAD")
    count = int(git("rev-list", "--count", f"{base_sha}..{head_sha}").strip() or 0)
    if count != 1:
        fails.append(f"{count} commits on top of {base}; exactly one expected")
    parents = git("rev-list", "--parents", "-n", "1", head_sha).split()[1:]
    if len(parents) != 1:
        fails.append(f"HEAD has {len(parents)} parents; a single non-merge commit expected")
    elif count == 1 and parents[0] != base_sha:
        fails.append(f"HEAD's parent is not {base}")
    subject = git("log", "-1", "--format=%s", head_sha).strip()
    m = SUBJECT_RE.match(subject)
    subject_id = m.group(1) if m else None
    if not subject_id:
        fails.append('commit subject is not "Ingest <id>: <summary>"')

    if git("status", "--porcelain", "--untracked-files=no").strip():
        fails.append("working tree has uncommitted changes to tracked files; "
                     "the evidence check reads the working tree, so commit or discard them first")

    # 2. Paths.
    # (status, path, old path for a rename). Renames are detected so the one
    # allowed kind (pending event -> dated event) can pass; any other rename,
    # and any delete, fails. Copies are treated as plain additions.
    changes = []
    for line in git("diff", "-M", "--name-status", base_sha, head_sha).splitlines():
        fields = line.split("\t")
        status = fields[0][:1]
        if status == "R":
            changes.append(("R", fields[2], fields[1]))
        elif status == "C":
            changes.append(("A", fields[2], None))
        else:
            changes.append((status, fields[1], None))
    if not changes:
        fails.append("the commit changes no files")
    for status, path, old in changes:
        if status == "D":
            fails.append(f"{path}: deleted")
        elif status == "R" and not allowed_rename(old, path):
            fails.append(f"{old} -> {path}: renamed; only context/events/pending-<slug>.md -> "
                         "context/events/YYYY-MM-DD-<slug>.md is allowed")
        elif not allowed_path(path):
            why = "protected file" if path in PROTECTED else "outside the paths an ingest may change"
            fails.append(f"{path}: {why}")

    # 3, 4, and sessions/index.md added-only. A rename is measured against its old path.
    for status, path, old in changes:
        if status == "D":
            continue
        if old:
            stat = git("diff", "--numstat", f"{base_sha}:{old}", f"{head_sha}:{path}")
        else:
            stat = git("diff", "--no-renames", "--numstat", base_sha, head_sha, "--", path)
        if stat.startswith("-\t-\t"):
            fails.append(f"{path}: binary change")
            continue
        added, removed = added_removed(base_sha, head_sha, path, old)
        for i, text in enumerate(added, 1):
            low = text.lower()
            if any(name and name in low for name in NEVER_ADD):
                fails.append(f"{path}: added line {i} of the diff contains a name ingests may never add")
        if path == "sessions/index.md" and removed:
            fails.append(f"{path}: {len(removed)} line(s) removed or changed; only added lines are allowed")
        net = len(removed) - len(added)
        if net > MAX_NET_REMOVED:
            fails.append(f"{path}: net {net} lines removed (limit {MAX_NET_REMOVED})")

    # 5. How to hold it lines survive (a renamed file is compared with its old path).
    for status, path, old in changes:
        if status not in ("M", "R") or not path.endswith(".md"):
            continue
        before = file_at(base_sha, old or path)
        after = file_at(head_sha, path)
        if before is None or after is None:
            continue
        after_lines = {l.rstrip() for l in after.splitlines()}
        for n, line in hold_lines(before):
            if line not in after_lines:
                fails.append(f"{path}: \"How to hold it\" line {n} of the base version "
                             "is no longer there word for word")

    # 6. Evidence check (base patch). Skipped with a failure if it's missing,
    # since an ingest writes quotes nobody reviews.
    checker = ROOT / ".therapy/scripts/evidence_check.py"
    if not checker.exists():
        fails.append(".therapy/scripts/evidence_check.py is missing (base patch); "
                     "ingests can't land without it")
    else:
        ev = subprocess.run([sys.executable, str(checker), "--commit", head_sha],
                            cwd=str(ROOT), capture_output=True, text=True)
        if ev.returncode != 0:
            n = sum(1 for l in ev.stdout.splitlines() if l.startswith("- "))
            fails.append(f"evidence_check.py failed: {n} added quote(s) not found in any session note "
                         "(run it with --commit HEAD to see them)")

    # 7. Report and index line.
    reports = [REPORT_RE.match(p).group(1) for s, p, _ in changes if s == "A" and REPORT_RE.match(p)]
    index_status = next((s for s, p, _ in changes if p == INDEX), None)
    entry_id = None
    if index_status is None:
        fails.append(f"{INDEX}: no line added")
    else:
        added, removed = added_removed(base_sha, head_sha, INDEX)
        entries = [l for l in added if l.startswith("- ")]
        others = [l for l in added if not l.startswith("- ") and l.strip()]
        if len(entries) != 1:
            fails.append(f"{INDEX}: {len(entries)} entry lines added; exactly one expected")
        if index_status != "A" and (others or len(added) != 1):
            fails.append(f"{INDEX}: {len(added)} lines added; exactly one expected")
        if removed:
            fails.append(f"{INDEX}: {len(removed)} existing line(s) removed or changed")
        if len(entries) == 1:
            em = ENTRY_RE.match(entries[0])
            if not em:
                fails.append(f"{INDEX}: the added line doesn't match "
                             "\"- <id> · covered <first> → <last> (N sessions) · outcome: merged · ...\"")
            else:
                entry_id = em.group(1)
                if not em.group(4).strip().startswith("merged"):
                    fails.append(f"{INDEX}: the added line's outcome is not merged")
    if entry_id:
        if entry_id not in reports:
            fails.append(f"dreams/ingests/{entry_id}.md: report not added in this commit")
        if subject_id and subject_id != entry_id:
            fails.append(f"commit subject names ingest {subject_id} but the index line names {entry_id}")
    elif not reports:
        fails.append("no report dreams/ingests/<id>.md added")
    extra = [r for r in reports if r != entry_id]
    if entry_id and extra:
        fails.append(f"{len(extra)} extra report(s) added besides dreams/ingests/{entry_id}.md")

    return fails, entry_id


# --- longform ------------------------------------------------------------------
# Optional (INSTALL.md, part 4): a longform dream lands on main unreviewed
# when this passes, and a fail sends its dream/* branch to review
# (dream-review.md). The limits are looser than an ingest's, because a
# longform may merge, archive, fold handling rules and edit a boundary
# subject's own file, but each one guards something that can't be taken back
# quietly.

# Files a longform may never change: working documents the client asked
# dreams to leave alone (usually PROTECTED minus the boundary subjects' files).
LF_PROTECTED = set()
# The boundary subjects' own files: the only places their names may grow.
BOUNDARY_FILES = set()
LF_SUBJECT_RE = re.compile(r"^Dream (\d{4}-\d{2}-\d{2}): \S")
LF_REPORT_RE = re.compile(r"^dreams/(\d{4}-\d{2}-\d{2})\.md$")
LF_INDEX = "dreams/index.md"
LF_ENTRY_RE = re.compile(
    r"^- (\d{4}-\d{2}-\d{2}) · covered (\d{4}-\d{2}-\d{2}[a-z]?) → (\d{4}-\d{2}-\d{2}[a-z]?)"
    r" \(\d+ sessions?\) · branch dream/\S+ · outcome: ([a-z ]+?)\s*(?:·|$)")
LF_MAX_SHRINK = 0.35        # a file may lose at most this share of its lines or bytes
LF_STUB_MAX_BYTES = 2500    # a context file this small may be removed (a thin stub folded into mentions)
LF_HOLD_COVERAGE = 0.90     # a reworded "How to hold it" line keeps this share of its words
LF_SENTENCE_COVERAGE = 0.75 # ...and each of its sentences keeps this share of its own
NEG_RE = re.compile(r"\b(?:never|not|no|don't|dont|avoid|without|unless|only)\b", re.I)
WORD_RE = re.compile(r"(?<![\w'])(?=[\w']*[^\W\d_])[\w']{4,}")  # words of 4+ with a letter (not dates)
QUOTE_RE = re.compile(r'"([^"]{6,})"')
PROFILE = "profile.md"
NEVER_DO_RE = re.compile(r"^#+\s*Things to Never Do\b.*?(?=^#+\s|\Z)", re.M | re.S)
STAMP_RE = re.compile(r"\*\(\d{4}-\d{2}-\d{2}\)\*")
PROFILE_LABEL_RE = re.compile(r"\b(?:BLOCK|ANSWER) · PROFILE\b")


def boundary_count(text):
    """Mentions of the boundary subjects' names, not counting their files'
    paths (a report may name the file without detail, dream.md rule 9)."""
    low = text.lower()
    for path in BOUNDARY_FILES:
        low = low.replace(path.rsplit("/", 1)[-1].lower(), "")
    return sum(low.count(name) for name in NEVER_ADD)


def negations(lines):
    """never/don't/not words in rule lines, outside quotes: a quote the client gave is
    checked on its own, and a fold may drop a repeated one."""
    return sum(len(NEG_RE.findall(QUOTE_RE.sub("", l))) for _, l in lines)


def lf_allowed_path(path):
    if path in LF_PROTECTED:
        return False
    return (path.startswith("context/") or path == "sessions/index.md" or path == PROFILE
            or LF_REPORT_RE.match(path) is not None
            or path in (LF_INDEX, "dreams/flags.md", "dreams/backlog.md"))


def hold_ok(line, after_text, after_lines):
    """A base "How to hold it" line survives word for word, or is reworded
    (a fold of two rules into one) keeping its quotes and most of its words."""
    if line in after_lines:
        return True
    if any(q not in after_text for q in QUOTE_RE.findall(line)):
        return False
    have = {w.lower() for w in WORD_RE.findall(after_text)}

    def coverage(text):
        words = {w.lower() for w in WORD_RE.findall(text)}
        return 1.0 if not words else len(words & have) / len(words)

    if coverage(line) < LF_HOLD_COVERAGE:
        return False
    # A dropped sentence inside a long line barely moves the line's coverage.
    return all(coverage(s) >= LF_SENTENCE_COVERAGE
               for s in re.split(r"(?<=[.;!?])\s+", QUOTE_RE.sub('""', line)) if len(s) > 20)


def check_longform(base):
    fails = []
    try:
        base_sha = git("rev-parse", "--verify", f"{base}^{{commit}}").strip()
        head_sha = git("rev-parse", "--verify", "HEAD^{commit}").strip()
    except UsageError as e:
        raise UsageError(f"can't resolve --base or HEAD ({e})")

    # 1. One commit on top of base, "Dream <date>: ...".
    if subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor",
                       base_sha, head_sha]).returncode != 0:
        fails.append(f"HEAD is not on top of {base}: base isn't an ancestor of HEAD")
    count = int(git("rev-list", "--count", f"{base_sha}..{head_sha}").strip() or 0)
    if count != 1:
        fails.append(f"{count} commits on top of {base}; exactly one expected")
    parents = git("rev-list", "--parents", "-n", "1", head_sha).split()[1:]
    if len(parents) != 1:
        fails.append(f"HEAD has {len(parents)} parents; a single non-merge commit expected")
    elif count == 1 and parents[0] != base_sha:
        fails.append(f"HEAD's parent is not {base}")
    m = LF_SUBJECT_RE.match(git("log", "-1", "--format=%s", head_sha).strip())
    subject_id = m.group(1) if m else None
    if not subject_id:
        fails.append('commit subject is not "Dream <YYYY-MM-DD>: <summary>"')
    if git("status", "--porcelain", "--untracked-files=no").strip():
        fails.append("working tree has uncommitted changes to tracked files; "
                     "the evidence check reads the working tree, so commit or discard them first")

    # 2. Paths. Deletes only of small context stubs; renames only pending -> dated events.
    changes = []
    for line in git("diff", "-M", "--name-status", base_sha, head_sha).splitlines():
        fields = line.split("\t")
        status = fields[0][:1]
        if status == "R":
            changes.append(("R", fields[2], fields[1]))
        elif status == "C":
            changes.append(("A", fields[2], None))
        else:
            changes.append((status, fields[1], None))
    if not changes:
        fails.append("the commit changes no files")
    for status, path, old in changes:
        if status == "D":
            size = len((file_at(base_sha, path) or "").encode())
            if not (path.startswith("context/") and path not in LF_PROTECTED
                    and size <= LF_STUB_MAX_BYTES):
                fails.append(f"{path}: deleted; only a context stub under {LF_STUB_MAX_BYTES} bytes may be")
        elif status == "R" and not allowed_rename(old, path):
            fails.append(f"{old} -> {path}: renamed; only context/events/pending-<slug>.md -> "
                         "context/events/YYYY-MM-DD-<slug>.md is allowed")
        elif not lf_allowed_path(path):
            why = "protected file" if path in LF_PROTECTED else "outside the paths a longform may change"
            fails.append(f"{path}: {why}")

    report_path = next((p for s, p, _ in changes if s == "A" and LF_REPORT_RE.match(p)), None)
    report = file_at(head_sha, report_path) if report_path else ""

    # 3. Boundary subjects never spread: no file gains mentions of their names, except their own.
    # 4. No file shrinks by more than LF_MAX_SHRINK. sessions/index.md only gains lines.
    for status, path, old in changes:
        if status == "D":
            continue
        before = file_at(base_sha, old or path) or ""
        after = file_at(head_sha, path) or ""
        if path not in BOUNDARY_FILES:
            if boundary_count(after) > boundary_count(before):
                fails.append(f"{path}: a boundary subject's name appears more often than before")
        added, removed = added_removed(base_sha, head_sha, path, old)
        if path == "sessions/index.md" and removed:
            fails.append(f"{path}: {len(removed)} line(s) removed or changed; only added lines are allowed")
        if before:
            bl, al = len(before.splitlines()), len(after.splitlines())
            bb, ab = len(before.encode()), len(after.encode())
            if bl > 10 and (bl - al) / bl > LF_MAX_SHRINK:
                fails.append(f"{path}: lost {bl - al} of {bl} lines (limit {LF_MAX_SHRINK:.0%})")
            elif bb > 1000 and (bb - ab) / bb > LF_MAX_SHRINK:
                fails.append(f"{path}: lost {bb - ab} of {bb} bytes (limit {LF_MAX_SHRINK:.0%})")

    # 5. Handling rules survive: every "How to hold it" line, word for word or
    # folded (quotes kept, most words kept), and no file loses negations
    # ("never", "don't", ...) from its rules.
    for status, path, old in changes:
        if status not in ("M", "R") or not path.endswith(".md"):
            continue
        before = file_at(base_sha, old or path)
        after = file_at(head_sha, path)
        if before is None or after is None:
            continue
        after_lines = {l.rstrip() for l in after.splitlines()}
        # A rule must stay among the summary's rules, which is what startup
        # prints; the same words further down the file don't count.
        after_hold = "\n".join(l for _, l in hold_lines(after))
        base_hold = hold_lines(before)
        for n, line in base_hold:
            if not hold_ok(line, after_hold, after_lines):
                fails.append(f"{path}: \"How to hold it\" line {n} of the base version "
                             "is neither kept nor folded with its quotes and words")
        neg_before = negations(base_hold)
        neg_after = negations(hold_lines(after))
        if neg_after < neg_before:
            fails.append(f"{path}: \"How to hold it\" lines lost {neg_before - neg_after} "
                         "never/don't/not word(s)")

    # 6. profile.md: Things to Never Do untouched; any change carries a
    # "BLOCK · PROFILE" or "ANSWER · PROFILE" line in the report, one per stamp changed.
    if any(p == PROFILE for _, p, _ in changes):
        before, after = file_at(base_sha, PROFILE) or "", file_at(head_sha, PROFILE) or ""
        nb, na = NEVER_DO_RE.search(before), NEVER_DO_RE.search(after)
        if (nb.group(0) if nb else None) != (na.group(0) if na else None):
            fails.append(f"{PROFILE}: the Things to Never Do section changed")
        labels = len(PROFILE_LABEL_RE.findall(report or ""))
        if not labels:
            fails.append(f"{PROFILE}: changed, but the report has no BLOCK · PROFILE or ANSWER · PROFILE line")
        added, removed = added_removed(base_sha, head_sha, PROFILE)
        old_stamps = {s for l in removed for s in STAMP_RE.findall(l)}
        if labels and len(set(s for l in added for s in STAMP_RE.findall(l)) - old_stamps) > labels:
            fails.append(f"{PROFILE}: more new date stamps than BLOCK/ANSWER · PROFILE lines in the report")

    # 7. Evidence check.
    ev = subprocess.run([sys.executable, str(ROOT / ".therapy/scripts/evidence_check.py"),
                         "--commit", head_sha], cwd=str(ROOT), capture_output=True, text=True)
    if ev.returncode != 0:
        n = sum(1 for l in ev.stdout.splitlines() if l.startswith("- "))
        fails.append(f"evidence_check.py failed: {n} added quote(s) not found in any session note "
                     "(run it with --commit HEAD to see them)")

    # 8. Report and index line.
    entry_id = None
    if not report_path:
        fails.append("no report dreams/<YYYY-MM-DD>.md added")
    elif not re.search(r"^\*\*Status:\*\*\s*merged\b", report, re.M):
        fails.append(f"{report_path}: Status is not merged")
    if not any(p == LF_INDEX for _, p, _ in changes):
        fails.append(f"{LF_INDEX}: no line added")
    else:
        added, removed = added_removed(base_sha, head_sha, LF_INDEX)
        entries = [l for l in added if l.startswith("- ")]
        if len(entries) != 1 or len(added) != 1:
            fails.append(f"{LF_INDEX}: {len(added)} lines added; exactly one entry line expected")
        if removed:
            fails.append(f"{LF_INDEX}: {len(removed)} existing line(s) removed or changed")
        if len(entries) == 1:
            em = LF_ENTRY_RE.match(entries[0])
            if not em:
                fails.append(f"{LF_INDEX}: the added line doesn't match \"- <date> · covered <first> → "
                             "<last> (N sessions) · branch dream/<date> · outcome: merged · ...\"")
            else:
                entry_id = em.group(1)
                if em.group(4).strip() != "merged":
                    fails.append(f"{LF_INDEX}: the added line's outcome is not merged")
    if entry_id and report_path and LF_REPORT_RE.match(report_path).group(1) != entry_id:
        fails.append(f"{report_path}: the report's date doesn't match the index line's ({entry_id})")
    if entry_id and subject_id and subject_id != entry_id:
        fails.append(f"commit subject names dream {subject_id} but the index line names {entry_id}")

    return fails, entry_id


def main():
    ap = argparse.ArgumentParser(description="Gate a scheduled ingest or longform dream commit.")
    ap.add_argument("--base", required=True, help="ref the commit should sit on, e.g. origin/main")
    ap.add_argument("--kind", choices=("ingest", "longform"), default="ingest",
                    help="which limits to check (default: ingest)")
    args = ap.parse_args()
    if not (ROOT / ".therapy").is_dir():
        print(f"Gate: error: {ROOT} doesn't look like the install root", file=sys.stderr)
        return 2
    try:
        fails, entry_id = (check_longform if args.kind == "longform" else check)(args.base)
    except UsageError as e:
        print(f"Gate: error: {e}", file=sys.stderr)
        return 2
    if not fails:
        print(f"Gate: pass ({args.kind} {entry_id})")
        return 0
    print(f"Gate: fail, {len(fails)} reason(s):")
    for f in fails:
        print(f"- {f}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
