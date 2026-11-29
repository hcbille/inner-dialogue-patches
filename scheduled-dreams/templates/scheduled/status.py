#!/usr/bin/env python3
"""Ingest and dream status, for the scheduled runner and for maintainer mode.

Run from anywhere (paths resolve from this file):
    python3 .therapy/scripts/scheduled/status.py --pending       # prints N
    python3 .therapy/scripts/scheduled/status.py --longform-due  # exit 0 = due
    python3 .therapy/scripts/scheduled/status.py [--fetch]       # health lines

--pending prints how many session notes no ingest or longform dream has
covered (startup.unprocessed_sessions()). The ingest itself caps its range.
--longform-due exits 0 when startup.dream_state() says due or overdue, 1
otherwise (also when there is no merged longform yet: the first one is run by
hand), and prints the Dream: line.
With no flag it prints maintainer-mode health lines: the last ingest, notes
waiting and how long, failed ingest branches, open dream branches on origin,
and a Longform: line. With a server, a longform that is merely due is the
runner's job, so the line only asks for attention when one has stalled: due,
no dream/* branch on origin, and main quiet for over STALL_HOURS, so the
runner had its window and pushed nothing. It reads `git branch -r` as it is; --fetch runs `git fetch --prune
origin` first. Read-only otherwise: it never edits a file, and it prints
stems, dates and branch names, never note content.

Works without a server too: with ingests run by hand, the health lines still
say how many notes wait and whether a failed ingest branch is open. Set
SCHEDULED = False below so the "over 24 h" warning talks about a by-hand
ingest instead of a server that may be down, and a due longform is offered
instead of left to the runner.
"""

import argparse
import datetime as dt
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import startup  # noqa: E402

ROOT = startup.ROOT
SCHEDULED = True           # False when ingests only run by hand (INSTALL.md, part 2)
WAIT_WARN_HOURS = 24
INGEST_STOP_BRANCHES = 2
# Quiet window (2 h) plus the longest a run usually takes before the runner
# would have pushed a dream/* branch. Raise it if your quiet window is longer.
STALL_HOURS = 6


def git(*args):
    """stdout of a git command in the install, or None if it failed."""
    try:
        p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout if p.returncode == 0 else None


def remote_branches(prefix):
    """Names under origin/<prefix> from `git branch -r`, without "origin/"."""
    out = git("branch", "-r", "--format=%(refname:short)") or ""
    names = [l.strip() for l in out.splitlines()]
    return sorted(n[len("origin/"):] for n in names if n.startswith(f"origin/{prefix}"))


def hours_ago(ts):
    return (time.time() - ts) / 3600


def fmt_age(hours):
    if hours < 1:
        return f"{int(hours * 60)} min ago"
    if hours < 48:
        return f"{hours:.0f} h ago"
    return f"{hours / 24:.0f} days ago"


def last_ingest_time():
    """Commit time of the newest "Ingest ..." commit on HEAD or origin/main, or None."""
    refs = ["HEAD"] + (["origin/main"] if git("rev-parse", "--verify", "-q", "origin/main") else [])
    out = git("log", "-1", "--format=%ct", "--grep=^Ingest ", *refs)
    return int(out.strip()) if out and out.strip() else None


def main_quiet_hours():
    """Hours since the newest commit on origin/main (else HEAD), or None."""
    ref = "origin/main" if git("rev-parse", "--verify", "-q", "origin/main") else "HEAD"
    out = git("log", "-1", "--format=%ct", ref)
    return hours_ago(int(out.strip())) if out and out.strip() else None


def longform_line(dreams):
    """The Longform: line. With a server, a due longform is the runner's job,
    so this asks for attention only when one stalled or none has ever merged."""
    today = dt.date.today()
    state, _, _, since = startup.dream_state(today, startup.reading_list(today)["startup_bytes"])
    if state == "none":
        return "Longform: none merged yet; the first one is run by hand (offer it)"
    if state not in ("due", "overdue"):
        return "Longform: not due"
    if dreams:
        return "Longform: due; a dream branch is already waiting for review"
    if not SCHEDULED:
        return f"Longform: {state} ({since} sessions since the last); offer one"
    quiet = main_quiet_hours()
    if quiet is not None and quiet > STALL_HOURS:
        return (f"Longform: STALLED — {state} ({since} sessions since the last), main quiet "
                f"{fmt_age(quiet)[:-4]} and no dream branch on origin; check the runner's "
                "log on the dream server (~/dreamer.log) or offer one by hand")
    return f"Longform: {state}; the server will run it in the next quiet window"


def note_time(name):
    """When a note arrived: the commit that added it, else its mtime."""
    out = git("log", "--diff-filter=A", "-1", "--format=%ct", "--", f"sessions/{name}")
    if out and out.strip():
        return int(out.strip())
    try:
        return int((ROOT / "sessions" / name).stat().st_mtime)
    except OSError:
        return None


def health():
    lines = []
    ingest = startup.last_ingest()
    if ingest:
        ts = last_ingest_time()
        when = fmt_age(hours_ago(ts)) if ts else f"dated {ingest[0][:10]}, commit not found"
        lines.append(f"Last ingest: {ingest[0]} ({when}), covered through {ingest[1]}")
    else:
        lines.append("Last ingest: none yet")

    # With a server, ingests pause while a dream/* branch waits for review and
    # stop at INGEST_STOP_BRANCHES failed ingest/* branches. Either one explains
    # a long wait, so the "server likely down" warning only fires when neither does.
    failed = remote_branches("ingest/")
    dreams = remote_branches("dream/")
    blocked_by = None
    if SCHEDULED:
        blocked_by = ("the dream review (ingests are paused until it's merged)" if dreams
                      else "the failed ingest branches (ingests are stopped)"
                      if len(failed) >= INGEST_STOP_BRANCHES else None)

    waiting = startup.unprocessed_sessions()
    if waiting:
        ts = note_time(waiting[0])
        age = hours_ago(ts) if ts else None
        lines.append(f"Notes waiting for an ingest: {len(waiting)} ({waiting[0][:-3]} → {waiting[-1][:-3]}); "
                     f"oldest arrived {fmt_age(age) if age is not None else 'at an unknown time'}")
        if age is not None and age > WAIT_WARN_HOURS:
            if blocked_by:
                lines.append(f"{waiting[0][:-3]} has waited over {WAIT_WARN_HOURS} h, "
                             f"waiting on {blocked_by}, not a server problem")
            else:
                why = ("the dream server is likely down, or its timer is off" if SCHEDULED
                       else "offer an ingest")
                lines.append(f"WARNING: {waiting[0][:-3]} has waited over {WAIT_WARN_HOURS} h; {why}")
    else:
        lines.append("Notes waiting for an ingest: none")

    if failed:
        stopped = len(failed) >= INGEST_STOP_BRANCHES
        lines.append(f"Failed ingest branches on origin: {len(failed)} ({', '.join(failed)})"
                     + ("; ingest STOPPED until they're reviewed and deleted" if stopped else ""))
    else:
        lines.append("Failed ingest branches on origin: none")

    if dreams:
        lines.append(f"Open dream branches on origin: {', '.join(dreams)} "
                     "(longform/audit waiting for review; ingest paused)")
    else:
        lines.append("Open dream branches on origin: none")
    lines.append(longform_line(dreams))

    # A synced folder can restore an older copy over a file git already moved
    # on from. Only meaningful on the client's machine; the server's clone is
    # clean. Skipped if drift_check.py isn't installed.
    try:
        import drift_check
        reverted = drift_check.drift()
    except Exception:
        reverted = []
    if reverted:
        lines.append(f"WARNING: {len(reverted)} tracked file(s) on disk look reverted to an older "
                     f"commit (likely the folder sync): {', '.join(p for p, _ in reverted)}. Check with "
                     "`python3 .therapy/scripts/drift_check.py`, then `git checkout -- <path>`")
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description="Ingest and dream status (read-only).")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--pending", action="store_true", help="print the number of notes not yet ingested")
    mode.add_argument("--longform-due", action="store_true", help="exit 0 if a longform dream is due")
    ap.add_argument("--fetch", action="store_true", help="git fetch --prune origin first")
    args = ap.parse_args(argv)

    if args.fetch and git("fetch", "--prune", "--quiet", "origin") is None:
        print("status.py: git fetch failed; using the remote branches as last fetched", file=sys.stderr)

    if args.pending:
        print(len(startup.unprocessed_sessions()))
        return 0
    if args.longform_due:
        today = dt.date.today()
        bytes_ = startup.reading_list(today)["startup_bytes"]
        print(startup.dream_status(today, bytes_))
        return 0 if startup.dream_state(today, bytes_)[0] in ("due", "overdue") else 1
    for line in health():
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
