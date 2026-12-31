"""Where work was paid for twice: three rules on the check records and the merged pull requests. Pure."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from itertools import pairwise

from .dates import plural
from .model import Budget, Cause, Over, OverBudget, Repeat, Repeated, Scattered, Unread, Verdict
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


def _unnamed(runs: Sequence[Run]) -> tuple[Unread, ...]:
    """What to say of checks that name no pull request: made with no forge, or before it was opened."""
    if not runs:
        return ()
    names = "names" if len(runs) == 1 else "name"
    return (Unread("check records", f"{plural(len(runs), 'record')} {names} no pull request"),)


def _repeats_not_known(runs: Sequence[Run], unnamed: Sequence[Run], period: Period) -> bool:
    """Whether the unnamed checks could be the ones that reach the rule's threshold. Known limit: a pull
    request checked across the period's edge, unnamed on one side of it, is judged without them."""
    if not unnamed:
        return False
    pulls = [checks for checks in _by_pull(runs).values() if period[0] <= checks[-1].at < period[1]]
    named = [[run for run in checks if run.ran] for checks in pulls]
    if max(map(len, named), default=0) + len(unnamed) >= _RUNS:
        return True
    others = [*unnamed, *(run for checks in named for run in checks)]
    return any(
        one.base is not None
        and (one.commit, one.base) == (run.commit, run.base)
        and one.passed != run.passed
        for one in unnamed
        for run in others
    )


def _exceeds(budget: Budget) -> bool:
    return budget.lines > budget.max_lines or budget.files > budget.max_files


def _over_budget(
    runs: Sequence[Run], period: Period
) -> tuple[tuple[OverBudget, ...] | None, tuple[Unread, ...]]:
    """The last pull requests checked before the period's end, each by its latest budget read, and
    what was not read of them. None when that could change the answer: it is not \"nothing found\"."""
    before = [run for run in runs if run.at < period[1]]
    checked = sorted(_by_pull(before).items(), key=lambda item: item[1][-1].at)[-_LAST:]
    read: list[Over] = []
    not_read = 0
    # Until when a commit's checks are counted by its own pull request.
    counted: dict[str, datetime] = {}
    for pull, checks in checked:
        last = next((run for run in reversed(checks) if run.budget is not None), None)
        if last is None or last.budget is None:
            not_read += 1
        else:
            read.append(Over(pull, last.commit, last.budget))
        # One over its budget, or whose size is not read, is counted already: nothing later adds to it.
        until = period[1] if last is None or last.budget is None or _exceeds(last.budget) else last.at
        counted.update((run.commit, max(until, counted.get(run.commit, until))) for run in checks)
    over = tuple(item for item in read if _exceeds(item.budget))
    # Behind twenty pull requests checked later, an unnamed check is not among the last ones.
    since = checked[0][1][-1].at if len(checked) == _LAST else None
    unnamed = [run for run in before if run.pull is None and (since is None or run.at >= since)]
    unread = _unnamed(unnamed)
    if not_read:
        said = f"missing from the records of {plural(not_read, 'pull request')}"
        unread = (*unread, Unread("review budget", said))
    if len(over) >= _OVER:
        return (OverBudget(over, len(read)),), unread
    # Each commit may be a pull request of its own, or give the later size of one already counted.
    may_exceed = {
        run.commit
        for run in unnamed
        if (
            run.commit not in counted
            if run.budget is None
            else _exceeds(run.budget) and (run.commit not in counted or run.at > counted[run.commit])
        )
    }
    return (None if len(over) + not_read + len(may_exceed) >= _OVER else ()), unread


def judge(
    records: Records,
    merged: Sequence[PullRequest] | None,
    merged_unread: tuple[Unread, ...],
    period: Period,
) -> tuple[Verdict, ...]:
    """`merged` must hold at least the pull requests merged in the period; none when not read."""
    # Records that could all not be read are a source not read.
    runs = None if records.unread and not records.runs else records.runs
    repeated: tuple[Repeated, ...] | None = None
    over: tuple[OverBudget, ...] | None = None
    repeated_unread = over_unread = records.unread
    if runs is not None:
        unnamed = [
            run for run in runs if run.pull is None and run.ran is not False and period[0] <= run.at < period[1]
        ]
        repeated = tuple(_repeated(runs, records.parents, period))
        if not repeated and _repeats_not_known(runs, unnamed, period):
            repeated = None
        repeated_unread = (*records.unread, *_unnamed(unnamed))
        over, missing = _over_budget(runs, period)
        over_unread = (*records.unread, *missing)
    scattered = None if merged is None else tuple(_scattered(merged, period))
    return (
        Verdict("repeated-checks", _RUNS, repeated, repeated_unread),
        Verdict("scattered-deliverable", _PULLS, scattered, merged_unread),
        Verdict("budget-out-of-step", _OVER, over, over_unread),
    )
