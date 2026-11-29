"""
Fitness function 5 — What a shared repository must not carry.

A tracked file is read by everyone who clones the repository, and by their agents. A path
rooted in one person's home directory is wrong for all of them: it does not exist on their
machine, and it publishes the layout — often the locale — of the machine it was written on.
Found in M9 (D27): a plan told its reader to change into the French name of the author's
desktop folder, four times, once inside a block meant to be copy-pasted.

Rules:
  H1  no path rooted in a personal home directory, in any tracked text file
  H2  at a push in an agent's session, no commit of the agent's own that the remote lacks and
      that names no Agent-Session, a merge included (D308)
  H3  (warning) at a push, a branch that records an older NapkinStack version than the remote's
      default branch: its hooks and checks are that version's (D308)

H2 and H3 are read at a push only (pre-commit's pre-push stage sets PRE_COMMIT_REMOTE_NAME), of the
ref pre-commit names — the first of a push of several, the rest left to CI's T2 —, and
here, in the engine the workstation runs, because the hooks a branch carries are as old as the
branch: one made before a rule never runs it. A person's commits owe no session; what the remote
holds is not the push's.

Refused: the home of a named user, on any of the three systems, and a tilde followed by a
real folder. Accepted, because they are true on every machine: a tilde followed by a
dot-directory (`~/.config`, `~/.cache`, `~/.ssh` — tooling is documented legitimately) and
its macOS counterpart, `~/Library`, where every Mac keeps software's own files and a macOS
app documents its storage (D97); a tilde inside an address, the repository's placeholders
(`<workspace>`), environment variables, and the home of an image's own user — `node`, `vscode`, `runner`, `codespace`,
`gitpod`, `jovyan` — which is the same wherever the image runs (D41).

The patterns are written so that this file, the rule's tests and any document describing
the rule are not findings of it: a placeholder or a concatenation never matches. That is
deliberate — there is no way to mark a line as allowed, so no file can exempt itself.

Files out of the rule's subject are named here rather than configurable. .copier-answers.yml
is written by Copier, which forbids editing it by hand (ADR-0001): the template source it
records is a fact about how the project was generated, not a sentence a reader can act on.
A container or a runner's definition — a Dockerfile, a compose file, .devcontainer/, the
workflows — describes a machine that is the same for everyone, not one person's (D41).

Usage :  nstack hygiene [--root ROOT]
Output:  0 when no tracked file carries such a path; 1 otherwise.
A root that is not a git repository is out of scope: the check reads the tracked files.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

GENERATED = {"copier-answers.yml", ".copier-answers.yml"}
MACHINES = re.compile(r"(^|/)(Dockerfile[^/]*|[^/]*\.dockerfile|(docker-)?compose[^/]*\.ya?ml)$"
                      r"|(^|/)\.devcontainer/|^\.github/workflows/")
IMAGE_USERS = r"(?:node|vscode|runner|codespace|gitpod|jovyan)(?![A-Za-z0-9_.-])"
SEGMENT = r"[A-Za-z0-9_.-]+"
HOME_PATH = re.compile(
    rf"(?:/home/(?!{IMAGE_USERS}){SEGMENT}|/Users/{SEGMENT}|[A-Za-z]:\\Users\\{SEGMENT}"
    r"|(?<![\w/:])~(?=/[A-Za-z0-9])(?!/Library(?![\w.-])))"
    r"[^\s'\"`,;)\]]*"
)
ACTION = ("write what the step needs: a path relative to the repository, a placeholder such "
          "as <idea-file>, or a variable the reader sets")


def tracked_files(root: Path) -> list[Path] | None:
    """The tracked files, or None when the root is not a git repository."""
    try:
        listed = subprocess.run(["git", "ls-files", "-z"], cwd=root, check=True,
                                capture_output=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    names = listed.stdout.decode("utf-8", "surrogateescape").split("\0")
    return [root / name for name in names if name]


def untracked(root: Path) -> int:
    """How many files git does not track yet and does not ignore."""
    try:
        listed = subprocess.run(["git", "ls-files", "-z", "--others", "--exclude-standard"], cwd=root,
                                check=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError):
        return 0
    return len([name for name in listed.stdout.split(b"\0") if name])


def _git(root: Path, *args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True).stdout
    except OSError:
        return ""


VERSION = re.compile(r"^_commit:\s*['\"]?v(\d+)\.(\d+)\.(\d+)", re.M)


def _version(root: Path, ref: str) -> tuple[int, int, int] | None:
    """The NapkinStack version a commit's answers file records (`_commit`), or None."""
    found = VERSION.search(_git(root, "show", f"{ref}:.copier-answers.yml"))
    return (int(found[1]), int(found[2]), int(found[3])) if found else None


def _shown(version: tuple[int, int, int]) -> str:
    return "v" + ".".join(map(str, version))


def at_push(root: Path) -> tuple[list[str], list[str]]:
    """H2 and H3 at a push: (failures, warnings); nothing outside one."""
    remote = os.environ.get("PRE_COMMIT_REMOTE_NAME", "").strip()
    if not remote:
        return [], []
    tip = os.environ.get("PRE_COMMIT_TO_REF") or os.environ.get("PRE_COMMIT_LOCAL_BRANCH") or "HEAD"
    failures: list[str] = []
    warnings: list[str] = []
    agent = os.environ.get("NSTACK_AGENT", "").strip()
    # The agent's own identity, as nstack agent run writes it in the agent's git configuration.
    mine = _git(root, "config", "--global", "user.email").strip().lower()
    if agent and mine:
        start = os.environ.get("PRE_COMMIT_FROM_REF", "")
        # The agent's own: authored and committed by it. A squash the forge made of the agent's work is
        # committed by the forge, and what the remote holds — under its branches or under the refs
        # nstack claim fetches into (refs/nstack-remote/) — is not the push's.
        listed = _git(root, "log", "--format=%ae%x1f%ce%x1f%h %s%x1f%(trailers:key=Agent-Session,valueonly,separator=)%x1e",
                      tip, "--not", "--remotes", "--glob=refs/nstack-remote/*", *([start] if start.strip("0") else []))
        records = (record.strip("\n").split("\x1f") for record in listed.split("\x1e"))
        unnamed = [fields[2] for fields in records
                   if len(fields) == 4 and fields[0].lower() == mine == fields[1].lower() and not fields[3].strip()]
        if unnamed:
            failures.append(
                f"[H2] {len(unnamed)} commit(s) of agent {agent} name no Agent-Session:\n"
                + "".join(f"        {line}\n" for line in unnamed)
                + "      Every commit an agent makes, a merge too, carries Agent-Session: <your session> in its\n"
                  "      last paragraph. Action: the last commit, git commit --amend -m \"<message>\" -m\n"
                  "      \"Agent-Session: <your session>\"; earlier ones, git rebase -i --rebase-merges <their base>, reword each;\n"
                  "      a merge made again: git merge <branch> -m \"Merge <branch>\" -m \"Agent-Session: <your session>\".")
    default = _git(root, "rev-parse", "--abbrev-ref", f"{remote}/HEAD").strip()
    here = _version(root, tip)
    there = _version(root, default) if default and default != f"{remote}/HEAD" else None
    if here and there and here < there:
        warnings.append(
            f"[H3] {tip} records NapkinStack {_shown(here)}, {default} {_shown(there)}: its hooks and\n"
            f"      checks are {_shown(here)}'s, not the project's. Action: git merge {default}, then push again.")
    return failures, warnings


def run(root: Path) -> int:
    files = tracked_files(root)
    if files is None:
        print(f"Hygiene: not applicable, {root} is not a git repository.")
        return 0

    failures: list[str] = []
    read = 0
    for path in files:
        if path.name in GENERATED or MACHINES.search(path.relative_to(root).as_posix()):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue  # binary, or listed by git and no longer on disk
        read += 1
        for number, line in enumerate(text.splitlines(), start=1):
            found = HOME_PATH.search(line)
            if found:
                failures.append(f"[H1] {path.relative_to(root)}:{number}\n"
                                f"      '{found.group()}' is a path in someone's home "
                                f"directory — {ACTION}")

    print(f"Hygiene: {read} tracked text file(s) read.")
    # A file not yet added is read by nobody here and by everyone once committed: said, so
    # that a check passed before `git add` is not taken for one passed on the commit.
    waiting = untracked(root)
    if waiting:
        print(f"Hygiene: {waiting} file(s) not yet added to git, not read — add them and run it again.")
    homes = len(failures)
    pushed, warnings = at_push(root)
    failures.extend(pushed)
    for warning in warnings:
        print(f"  WARNING {warning}")
    for failure in failures:
        print(f"  FAIL {failure}")
    if failures:
        print(f"\n{len(failures)} violation(s)."
              + (" A tracked file is read on every machine but the one it was written on." if homes else ""))
        return 1
    print("Hygiene: compliant.")
    return 0
