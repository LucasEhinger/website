"""A read-only note about label files that haven't been committed or pushed.

Labels are shared by git, but the app never commits or pushes. So that
unshared work is obvious, it asks git one question, `git status`, and
reports how many batches changed since the last commit and whether the branch
is ahead of its remote. That is the only git command the app runs.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

_BRANCH = re.compile(r"^## (?P<branch>.+?)(?:\.\.\.(?P<upstream>\S+))?(?: \[(?P<track>[^\]]*)\])?$")


def status(labels_dir) -> dict:
    """{"available": False} outside a git repository (or without git), else
    {"available": True, "branch", "upstream", "ahead", "behind", "changed",
    "batches"}: "changed" counts batches with a new or modified file under
    labels_dir, and "batches" names them."""
    labels = Path(labels_dir).resolve()
    where = labels
    while not where.exists():
        where = where.parent
    try:
        out = subprocess.run(
            ["git", "status", "--porcelain=v1", "--branch", "--untracked-files=all", "--", str(labels)],
            cwd=where, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return {"available": False}
    if out.returncode != 0:
        return {"available": False}

    info = {"available": True, "branch": None, "upstream": None, "ahead": 0, "behind": 0}
    batches = set()
    for line in out.stdout.splitlines():
        if line.startswith("## "):
            m = _BRANCH.match(line)
            if m:
                info["branch"], info["upstream"] = m.group("branch"), m.group("upstream")
                track = m.group("track") or ""
                for word, key in (("ahead", "ahead"), ("behind", "behind")):
                    n = re.search(rf"{word} (\d+)", track)
                    info[key] = int(n.group(1)) if n else 0
            continue
        name = Path(line[3:].strip().strip('"')).name
        if name.endswith(".json") and not name.startswith(".tmp-"):
            batches.add(name.split(".")[0])      # reviews/applied files are <batch>.<person>.json
    info["batches"] = sorted(batches)
    info["changed"] = len(batches)
    return info
