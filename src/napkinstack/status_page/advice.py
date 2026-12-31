"""Where work was paid for twice: three rules on the check records and the merged pull requests. Pure."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from itertools import pairwise

from .dates import plural
from .model import Cause, Over, OverBudget, Repeat, Repeated, Scattered, Unread, Verdict
from .sources.forge import PullRequest
from .sources.records import Records, Run

# Constants of the page, not a project's settings.
_RUNS = 3
_PULLS = 3
_OVER = 5
_LAST = 20


# The first instant of the period, and the first one after it.
Period = tuple[datetime, datetime]


def _behind(commit: str, parents: dict[str, tuple[str, ...]]) -> set[str]:
    """The commit and all it comes from; empty when it is not here."""
    seen: set[str] = set()
    left = [commit] if commit in parents else []
    while left:
        one = left.pop()
        if one not in seen:
            seen.add(one)
            left.extend(parents.get(one, ()))
    return seen


def _only_updates(first: Run, then: Run, parents: dict[str, tuple[str, ...]]) -> bool | None:
    """Whether all that came between the two is merges of the base; none when not known.
    A merge of anything else brings work."""
    brought: list[str] = []
    commit, work = then.commit, False
    while commit != first.commit:
        behind = parents.get(commit)
        if not behind:
            return None
        work = work or len(behind) == 1
        brought.extend(behind[1:])
        commit = behind[0]
    if work:
        return False
    base = _behind(then.base, parents) if then.base is not None else set()
    return all(side in base for side in brought) if base else None


def _cause(first: Run, then: Run, parents: dict[str, tuple[str, ...]]) -> Cause:
    if first.passed is None or then.passed is None:
        return Cause.NOT_KNOWN
    if first.commit == then.commit:
        # On another base, or one not read, the checks may have judged something else.
        if first.base is None or first.base != then.base:
            return Cause.NOT_KNOWN
        return Cause.SAME_ANSWER if first.passed == then.passed else Cause.UNSTABLE
    updates = _only_updates(first, then, parents)
    if updates is None:
        return Cause.NOT_KNOWN
    if updates:
        return Cause.UPDATE_ONLY if first.passed else Cause.UPDATE_AFTER_RED
    return Cause.NEW_AFTER_GREEN if first.passed else Cause.NEW_AFTER_RED


def _by_pull(runs: Sequence[Run]) -> dict[int, list[Run]]:
    pulls: dict[int, list[Run]] = {}
    for run in sorted(runs, key=lambda run: run.at):
        if run.pull is not None:
            pulls.setdefault(run.pull, []).append(run)
    return pulls


def _repeated(runs: Sequence[Run], parents: dict[str, tuple[str, ...]], period: Period) -> list[Repeated]:
    start, end = period
    found = []
    for pull, checks in sorted(_by_pull(runs).items()):
        # A pull request belongs to one period, that of its last check.
        if not start <= checks[-1].at < end:
            continue
        ran = [run for run in checks if run.ran]
        repeats = tuple(
            Repeat(
                first.commit,
                then.commit,
                _cause(first, then, parents),
                None if first.base is None or then.base is None else first.base != then.base,
            )
            for first, then in pairwise(ran)
        )
        if len(ran) >= _RUNS or any(repeat.cause == Cause.UNSTABLE for repeat in repeats):
            found.append(Repeated(pull, tuple(run.passed for run in ran), repeats))
    return found


def _scattered(merged: Sequence[PullRequest], period: Period) -> list[Scattered]:
    start, end = period
    carried: dict[str, list[int]] = {}
    for pull in merged:
        if pull.merged_at is not None and start <= pull.merged_at < end:
            for deliverable in pull.deliverables:
                carried.setdefault(deliverable, []).append(pull.number)
    return [
        Scattered(deliverable, tuple(sorted(pulls)))
        for deliverable, pulls in sorted(carried.items(), key=lambda item: int(item[0][1:]))
        if len(pulls) >= _PULLS
    ]


def _over_budget(runs: Sequence[Run], period: Period) -> tuple[tuple[OverBudget, ...] | None, int]:
    """The last pull requests checked before the period's end, each by its latest budget read, and
    how many of them had none to read. None when those could change the answer: that is not \"nothing found\"."""
    checked = [
        (pull, checks)
        for pull, every in _by_pull(runs).items()
        if (checks := [run for run in every if run.at < period[1]])
    ]
    checked.sort(key=lambda item: item[1][-1].at)
    read: list[Over] = []
    not_read = 0
    for pull, checks in checked[-_LAST:]:
        last = next((run for run in reversed(checks) if run.budget is not None), None)
        if last is None or last.budget is None:
            not_read += 1
        else:
            read.append(Over(pull, last.commit, last.budget))
    over = tuple(
        item
        for item in read
        if item.budget.lines > item.budget.max_lines or item.budget.files > item.budget.max_files
    )
    if len(over) >= _OVER:
        return (OverBudget(over, len(read)),), not_read
    return (None if len(over) + not_read >= _OVER or (not_read and not read) else ()), not_read


def _unnamed(runs: Sequence[Run]) -> tuple[bool, tuple[Unread, ...]]:
    """Whether none of these checks names its pull request, and what to say of those that do not: a
    record made with no forge, or before the pull request was opened, has no number."""
    count = sum(run.pull is None for run in runs)
    if not count:
        return False, ()
    said = f"{plural(count, 'record')} {'names' if count == 1 else 'name'} no pull request"
    return count == len(runs), (Unread("check records", said),)


def judge(
    records: Records,
    merged: Sequence[PullRequest] | None,
    merged_unread: tuple[Unread, ...],
    period: Period,
) -> tuple[Verdict, ...]:
    """`merged` must hold at least the pull requests merged in the period; none when not read."""
    # Records that could all not be read are a source not read.
    runs = None if records.unread and not records.runs else records.runs
    start, end = period
    none_in, said_in = _unnamed([run for run in runs or () if start <= run.at < end])
    none_before, said_before = _unnamed([run for run in runs or () if run.at < end])
    repeated = None if runs is None or none_in else tuple(_repeated(runs, records.parents, period))
    scattered = None if merged is None else tuple(_scattered(merged, period))
    over, missing = (None, 0) if runs is None or none_before else _over_budget(runs, period)
    unread = (*records.unread, *said_before)
    if missing:
        said = f"missing from the records of {plural(missing, 'pull request')}"
        unread = (*unread, Unread("review budget", said))
    return (
        Verdict("repeated-checks", _RUNS, repeated, (*records.unread, *said_in)),
        Verdict("scattered-deliverable", _PULLS, scattered, merged_unread),
        Verdict("budget-out-of-step", _OVER, over, unread),
    )
