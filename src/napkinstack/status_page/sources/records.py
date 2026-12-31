"""Read the check records `nstack attest` keeps in git notes, without fetching or writing."""

from __future__ import annotations

import json
import os
import re
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from itertools import batched
from pathlib import Path
from typing import Any

from ..model import Budget, Unread
from .git import _run

# nstack writes the first and fetches a remote's into the second before it merges them.
_REFS = ("refs/notes/nstack/checks", "refs/notes/nstack-remote/checks")
_RECORD = "attested-checks/v1"
# A record has no field for the size: the line `nstack pr-scope` prints is the one place it is kept.
_BUDGET = re.compile(r"^Review budget : (\d+)/(\d+) lines, (\d+)/(\d+) files\b", re.M)
_WHAT = "check records"
# A record holds the whole output of its checks: a project's notes are never all in memory.
_AT_ONCE = 100


@dataclass(frozen=True)
class Run:
    """One record of one commit; `None` is what was not read."""

    pull: int | None  # none too when the record was made before there was one
    commit: str
    base: str | None
    at: datetime
    ran: bool | None  # the module checks ran, neither kept from an earlier record nor waiting
    passed: bool | None
    budget: Budget | None


@dataclass(frozen=True)
class Records:
    runs: tuple[Run, ...] | None
    parents: dict[str, tuple[str, ...]]  # of every commit still here behind a recorded one or its base
    unread: tuple[Unread, ...]


def _fed(root: Path, args: tuple[str, ...], ids: list[str]) -> bytes:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        input="".join(f"{ident}\n" for ident in ids).encode(),
        capture_output=True,
        # A partial clone would otherwise ask its remote for what is missing.
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        timeout=30,
        check=True,
    )
    return result.stdout


def _notes(root: Path) -> set[tuple[str, str]] | None:
    """The (note blob, commit) pairs of both refs; none when git cannot say."""
    pairs: set[tuple[str, str]] = set()
    for ref in _REFS:
        listed = _run(root, "notes", f"--ref={ref}", "list")
        if listed.returncode != 0:
            return None
        pairs.update((blob, commit) for blob, commit in (line.split() for line in listed.stdout.splitlines()))
    return pairs


def _blobs(root: Path, ids: list[str]) -> dict[str, str]:
    out = _fed(root, ("cat-file", "--batch"), ids)
    found, at = {}, 0
    for ident in ids:
        end = out.index(b"\n", at)
        header = out[at:end].split()
        at = end + 1
        if len(header) != 3:
            continue  # "<object> missing": no content follows
        size = int(header[2])
        found[ident] = out[at : at + size].decode("utf-8", errors="replace")
        at += size + 1
    return found


def _check(checks: list[Any], name: str) -> dict[str, Any] | None:
    return next((item for item in checks if isinstance(item, dict) and item.get("name") == name), None)


def _ran(check: dict[str, Any]) -> bool:
    steps = check.get("steps")
    kept = (
        isinstance(steps, list) and steps and all(isinstance(s, dict) and s.get("kept_from") for s in steps)
    )
    return not (check.get("kept_from") or check.get("kept_commit") or check.get("waiting") or kept)


def _budget(check: dict[str, Any] | None) -> Budget | None:
    steps = check.get("steps") if check is not None else None
    for step in steps if isinstance(steps, list) else ():
        output = step.get("output") if isinstance(step, dict) else None
        if isinstance(output, str) and (found := _BUDGET.search(output)):
            return Budget(*(int(value) for value in found.groups()))
    return None


def _time(value: Any) -> datetime | None:
    try:
        at = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return at if at.tzinfo is not None else None


def _one(record: dict[str, Any], commit: str, at: datetime) -> tuple[Run, bool]:
    """The run, and whether all of it was read."""
    pull = record.get("pull")
    number = pull.get("number") if isinstance(pull, dict) else None
    checks = record.get("checks")
    checks = checks if isinstance(checks, list) else []
    module = _check(checks, "Module checks")
    passed = module.get("passed") if module is not None else None
    base = record.get("base_commit")
    run = Run(
        pull=number if type(number) is int else None,
        commit=commit,
        base=base if isinstance(base, str) else None,
        at=at,
        ran=_ran(module) if module is not None else None,
        passed=passed if isinstance(passed, bool) else None,
        budget=_budget(_check(checks, "PR scope and review budget")),
    )
    return run, run.ran is not None and run.passed is not None and (pull is None or isinstance(pull, dict))


def _lines(root: Path, notes: set[tuple[str, str]]) -> Iterator[tuple[str, dict[str, Any] | None]]:
    """Each line of each note with its commit; none for what is not an object, or a note not there."""
    for some in batched(sorted(notes), _AT_ONCE):
        blobs = _blobs(root, sorted({blob for blob, _ in some}))
        for blob, commit in some:
            if blob not in blobs:
                yield commit, None
            # nstack's lines; an output may hold other separators
            for text in blobs.get(blob, "").split("\n"):
                if not text.strip():
                    continue
                try:
                    record = json.loads(text)
                except (ValueError, RecursionError):
                    record = None
                yield commit, record if isinstance(record, dict) else None


def _parse(root: Path, notes: set[tuple[str, str]]) -> tuple[list[Run], int, int]:
    """The runs no void names, then how many lines were of another version, and not wholly read."""
    records: dict[tuple[str, str], tuple[Run, bool]] = {}
    voided: set[tuple[str, str]] = set()
    other = broken = 0
    for commit, record in _lines(root, notes):
        if record is not None and record.get("record") != _RECORD:
            other += 1
        elif record is None or record.get("commit") != commit or (at := _time(record.get("at"))) is None:
            broken += 1
        elif "void" in record:
            voids = record.get("voids")
            voided.update((commit, str(name)) for name in (voids if isinstance(voids, list) else ()))
        else:
            records[commit, record["at"]] = _one(record, commit, at)
    runs = []
    for key, (run, whole) in records.items():
        if key not in voided:
            runs.append(run)
            broken += not whole
    return sorted(runs, key=lambda run: (run.at, run.commit)), other, broken


def _parents(root: Path, commits: list[str]) -> dict[str, tuple[str, ...]]:
    out = _fed(root, ("rev-list", "--parents", "--ignore-missing", "--stdin"), commits)
    return {ids[0]: tuple(ids[1:]) for ids in (line.split() for line in out.decode().splitlines())}


def _failed(reason: str) -> Records:
    return Records(None, {}, (Unread(what=_WHAT, reason=reason),))


def read_records(root: Path) -> Records:
    try:
        notes = _notes(root)
        if notes is None:
            return _failed("git notes not read")
        if not notes:
            return _failed("no check records in this clone")
        runs, other, broken = _parse(root, notes)
        parents = _parents(root, sorted({ident for run in runs for ident in (run.commit, run.base) if ident}))
    except subprocess.TimeoutExpired:
        return _failed("git timed out")
    except (OSError, ValueError, subprocess.CalledProcessError):
        return _failed("git failed")
    unread = []
    if other:
        records = "record" if other == 1 else "records"
        unread.append(Unread(_WHAT, f"{other} {records} of another version than {_RECORD}, not read"))
    if broken:
        unread.append(Unread(_WHAT, f"{broken} record{'' if broken == 1 else 's'} not wholly read"))
    return Records(tuple(runs), parents, tuple(unread))
