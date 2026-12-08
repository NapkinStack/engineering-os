"""The base a change is measured against (D358, #696).

`origin/main` by default: the default branch as the forge holds it. A repository with no remote at all — a
project with no forge, whose repository is its own folder — has no `origin/main`: its base is its own default
branch, `main`, the one `nstack init` creates. A base that cannot be found says which of the two cases it is.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

DEFAULT = "origin/main"
LOCAL = "main"


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)


def remoteless(root: Path) -> bool:
    """True when the repository has no remote at all; False when it has one, or is no repository."""
    found = _git(root, "remote")
    return found.returncode == 0 and not found.stdout.split()


def default(root: Path) -> str:
    """`origin/main`, or `main` in a repository with no remote that has it."""
    if remoteless(root) and _git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{LOCAL}").returncode == 0:
        return LOCAL
    return DEFAULT


def action(root: Path) -> str:
    """The Action for a base that cannot be found."""
    if remoteless(root):
        return (f"this repository has no remote: pass its own default branch, --base {LOCAL} — the default "
                "when nothing is passed and it exists.")
    return "fetch the history (fetch-depth: 0), or pass an existing commit."
