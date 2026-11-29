#!/usr/bin/env python3
"""Find tracked files that went back to an older committed version.

Installs that live in a synced folder (iCloud Drive, Dropbox, OneDrive) can
have the sync tool restore an older copy of a file over one git has already
moved on from, quietly undoing merged work. This script spots that shape: a
tracked file that is modified or missing in the working tree, whose content is
exactly the file as it was in one of its earlier commits (not HEAD's). A real
edit almost never matches an old commit byte for byte; a sync revert always
does.

Install: copy to .therapy/scripts/drift_check.py. status.py (scheduled
dreams) imports it; a SessionEnd autosave that runs `git add -A` should
unstage what it lists (scheduled-dreams INSTALL.md, 2026-11-29 update).

    python3 .therapy/scripts/drift_check.py          # list them; exit 1 if any
    python3 .therapy/scripts/drift_check.py --paths  # paths only, one per line

Read-only: it never restores anything. The fix, once the maintainer has
looked, is `git checkout -- <path>` for each one. It prints paths and short
commit ids only, never file content. Deleted files count when the path still
exists in HEAD (a sync tool's "evicted" or removed copy); they are listed too.
"""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HISTORY = 30  # how many earlier commits of a file to compare against


def git(*args, input_=None):
    try:
        p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, timeout=60,
                           input=input_)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout.decode("utf-8", "replace") if p.returncode == 0 else None


def changed_paths():
    """(status, path) for tracked files that differ from HEAD in the working tree."""
    out = git("diff", "--name-status", "--no-renames", "HEAD")
    if out is None:
        return []
    rows = []
    for line in out.splitlines():
        parts = line.split("\t", 1)
        if len(parts) == 2 and parts[0] in ("M", "D"):
            rows.append((parts[0], parts[1]))
    return rows


def old_match(path):
    """Short id of an earlier commit whose version of path equals the working
    copy, or None. Only for modified files (a deleted file has no content)."""
    blob = git("hash-object", "--", path)
    if not blob:
        return None
    blob = blob.strip()
    head = (git("rev-parse", f"HEAD:{path}") or "").strip()
    if blob == head:
        return None
    log = git("log", f"-{HISTORY}", "--format=%h", "HEAD", "--", path) or ""
    for sha in log.split()[1:]:  # skip the newest (HEAD's version)
        if (git("rev-parse", f"{sha}:{path}") or "").strip() == blob:
            return sha
    return None


def drift():
    """[(path, how)] where how is 'matches <sha>' or 'missing'."""
    found = []
    for status, path in changed_paths():
        if status == "D":
            found.append((path, "missing on disk"))
            continue
        sha = old_match(path)
        if sha:
            found.append((path, f"matches its version in {sha}"))
    return found


def main(argv=None):
    ap = argparse.ArgumentParser(description="Find tracked files reverted to an older commit.")
    ap.add_argument("--paths", action="store_true", help="print paths only")
    args = ap.parse_args(argv)
    found = drift()
    for path, how in found:
        print(path if args.paths else f"{path}: {how}")
    if found and not args.paths:
        print(f"{len(found)} file(s) look reverted (likely the folder sync). Check each, then "
              "`git checkout -- <path>` to restore HEAD's version.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
