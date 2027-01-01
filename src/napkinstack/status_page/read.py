"""Assemble the sources into one page model, saying what could not be read."""

from __future__ import annotations

import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, tzinfo
from pathlib import Path

from .advice import judge
from .model import Cycle, Deliverable, Flow, Ledger, Page, PastCycle, Project, State, Unread
from .sources.checks import ReadError
from .sources.decisions import read_decisions
from .sources.forge import MERGED, Forge, PullRequest, read_forge, read_merged
from .sources.git import read_git, read_trailers
from .sources.plan import Hold, Plan, read_plan, shareable
from .sources.plan_cycles import Cycle as PlannedCycle
from .sources.plan_cycles import Planned
from .sources.records import read_records
from .sources.sessions import Kept, read_sessions
from .sources.versions import read_versions
from .state import Facts, deliverable_state
from .work import build_work, holders_of

_CYCLES_DIR = "docs/project/cycles"
_NUMBERED = re.compile(r"^(\d+)-(.+)$")
_CYCLE_HEAD = re.compile(r"^Cycle\s+\d+\s*[—–:,-]?\s*")
_VERDICTS = {"accepted": State.ACCEPTED, "deferred": State.DEFERRED, "dropped": State.DROPPED}
# Words nstack writes in holds.deliverables. `ended` is also written; we take nothing
# from it. The four below are the claims we can show.
_HOLD_WORDS = {"free", "held", "stale", "delivered"}


PlanAnswer = tuple[Plan | None, Unread | None]


@dataclass(frozen=True)
class ForgeAnswer:
    """What the forge said of the open cycle, else of the last one that ended."""

    forge: Forge | None = None  # none without an open cycle
    merged: tuple[PullRequest, ...] | None = None
    merged_unread: tuple[Unread, ...] = ()

    @property
    def refused(self) -> bool:
        """A part of it did not come."""
        return bool(self.merged_unread or (self.forge is not None and self.forge.unread))


def ask_plan(root: Path) -> PlanAnswer:
    """The plan as `nstack plan --json` gives it, from this same engine; `-P`, so that no file of the
    project (its own `json.py`) is imported in place of a module."""
    try:
        result = subprocess.run(
            [sys.executable, "-P", "-m", "napkinstack", "plan", "--json", "--root", str(root)],
            cwd=root,
            capture_output=True,
            stdin=subprocess.DEVNULL,
            timeout=120,
        )
    except subprocess.TimeoutExpired:
        return None, Unread(what="plan", reason="plan command timed out")
    except OSError:
        return None, Unread(what="plan", reason="plan command unavailable")
    reason = "plan command failed" if result.returncode != 0 else "plan output unreadable"
    try:
        text = result.stdout.decode("utf-8")
    except UnicodeDecodeError:
        return None, Unread(what="plan", reason=reason)
    try:
        return read_plan(text), None
    except ReadError:
        return None, Unread(what="plan", reason=reason)


_PAST_STATUSES = ("closed", "stopped")


def _title(title: str, name: str) -> str:
    """The cycle's name as the page reads it: the title without its number, so
    `Cycle 23 — First sale` reads "First sale". A title that is only the number
    falls back to the file's name without its number."""
    rest = _CYCLE_HEAD.sub("", title).strip()
    match = _NUMBERED.match(name)
    return rest or (match.group(2) if match else name)


def _current(cycles: tuple[PlannedCycle, ...], name: str | None) -> PlannedCycle | None:
    """The cycle open now: the one whose file name the plan says."""
    if name is None:
        return None
    return next((cycle for cycle in cycles if cycle.name == name), None)


def _past(cycles: tuple[PlannedCycle, ...]) -> tuple[PastCycle, ...]:
    past = [
        PastCycle(
            number=cycle.number,
            name=_title(cycle.title, cycle.name),
            file=f"{_CYCLES_DIR}/{cycle.name}.md",
            start=cycle.start,
            end=cycle.end,
            ended_on=cycle.ended_on,
            outcome=cycle.outcome,
            counts=_counts(cycle.deliverables),
        )
        for cycle in cycles
        if cycle.status in _PAST_STATUSES
    ]
    return tuple(sorted(past, key=lambda item: item.number))


def _project_name(url: str | None, root: Path) -> str:
    if url and "/" in url:
        segment = url.rstrip("/").rsplit("/", 1)[-1]
        if segment:
            return segment
    return root.name


def _counts(deliverables: tuple[Planned, ...]) -> dict[State, int]:
    counted: Counter[State] = Counter()
    for planned in deliverables:
        counted[_VERDICTS.get(planned.state.lower(), State.UNKNOWN)] += 1
    return dict(counted)


def _first_by_id(items: tuple[Hold, ...] | None) -> dict[str, Hold]:
    return {item.id: item for item in reversed(items or ())}


def _open_by_id(open_prs: tuple[PullRequest, ...] | None) -> dict[str, list[int]]:
    by_id: dict[str, list[int]] = {}
    if open_prs is not None:
        for pull_request in open_prs:
            if not pull_request.draft:
                for deliverable_id in pull_request.deliverables:
                    by_id.setdefault(deliverable_id, []).append(pull_request.number)
    return by_id


def _first_day(cycle: PlannedCycle, cycles: tuple[PlannedCycle, ...]) -> date:
    """The day the work of the cycle could begin: its deliverables can be claimed once it is accepted,
    even before its start, but not while the cycle before it still runs."""
    if cycle.accepted_on is None:
        return cycle.start
    ended = [other.ended_on for other in cycles if other.ended_on and other.number < cycle.number]
    return min(cycle.start, max([cycle.accepted_on, *ended]))


def _of_the_cycle(
    prs: tuple[PullRequest, ...] | None, first: date, holds: tuple[Hold, ...] | None, zone: tzinfo | None
) -> tuple[PullRequest, ...] | None:
    """The pull requests of the cycle whose work could begin on `first`. An identifier may serve in several
    cycles: one opened before that day names another's, unless a hold of this one names it as a merge, or had begun when it was opened."""
    if prs is None:
        return None
    merges = {number for hold in holds or () for number in hold.merges or ()}
    since = {hold.id: hold.since for hold in holds or () if hold.since}

    def ours(item: PullRequest) -> bool:
        under_a_hold = any(item.opened_at >= since[ident] for ident in item.deliverables if ident in since)
        return item.number in merges or under_a_hold or item.opened_at.astimezone(zone).date() >= first

    return tuple(item for item in prs if ours(item))


def _hold_facts(hold: Hold | None) -> tuple[bool | None, bool | None]:
    """The delivered and held facts of one holds line. `free` is a claim of not being
    held; `held` and `stale` both mean someone is on it. A word outside
    `_HOLD_WORDS` (nstack also writes `ended`) is unread, never a guess."""
    if hold is None or hold.state.lower() not in _HOLD_WORDS:
        return None, None
    word = hold.state.lower()
    return word == "delivered", word in {"held", "stale"}


def _build_deliverables(
    planned: tuple[Planned, ...],
    holds: tuple[Hold, ...] | None,
    forge: Forge | None,
    opened: tuple[PullRequest, ...] | None,
    number: int,
) -> tuple[Deliverable, ...]:
    hold_by_id = _first_by_id(holds)
    open_by_id = _open_by_id(opened)
    issues: dict[str, list[int]] = {}
    if forge is not None and forge.issues is not None:
        for issue in forge.issues:
            if issue.cycle != number:
                continue  # an identifier may serve in several cycles: another's issue is not this one's
            issues.setdefault(issue.deliverable, []).append(issue.number)
    deliverables = []
    for item in planned:
        hold = hold_by_id.get(item.id)
        delivered, held = _hold_facts(hold)
        if item.state.lower() == "proposed" and (hold is None or hold.state.lower() == "ended"):
            delivered = held = False  # nobody can take it yet: no line, or a hold that ended with it
        facts = Facts(
            verdict=_VERDICTS.get(item.state.lower()),
            delivered=None if holds is None else delivered,
            open_pr=None if opened is None else item.id in open_by_id,
            held=None if holds is None else held,
        )
        state = deliverable_state(facts)
        if state == State.REVIEW:
            pull_request = min(open_by_id.get(item.id, []), default=None)
        elif state in {State.DONE, State.ACCEPTED}:
            pull_request = hold.merges[-1] if hold is not None and hold.merges else None
        else:
            pull_request = None
        holders = holders_of(hold)
        deliverables.append(
            Deliverable(
                id=item.id,
                title=item.title,
                module=item.module,
                state=state,
                holder=holders[0] if holders else None,
                other_holders=holders[1:],
                pull_request=pull_request,
                issue=min(issues.get(item.id, []), default=None),
                criteria=item.criteria,
                after=item.after,
                stale=hold is not None and hold.state.lower() == "stale",
            )
        )
    return tuple(deliverables)


def _make_cycle(cycle: PlannedCycle, read_at: datetime) -> Cycle:
    return Cycle(
        number=cycle.number,
        name=_title(cycle.title, cycle.name),
        file=f"{_CYCLES_DIR}/{cycle.name}.md",
        start=cycle.start,
        end=cycle.end,
        day=(read_at.date() - cycle.start).days + 1,
        length=(cycle.end - cycle.start).days,
    )


def _read_flow(
    root: Path, cycle: Cycle | None, past: tuple[PastCycle, ...], asked: ForgeAnswer, read_at: datetime
) -> Flow | None:
    """The rules on the open cycle up to now, else on the last one that ended. What they could not
    read is said beside them alone: a project that keeps no check records has nothing to repair."""

    def midnight(day: date) -> datetime:
        """Where the page is read, with that day's own clock."""
        return datetime.combine(day, time()).astimezone()

    if cycle is not None:
        name, first, last, end = cycle.name, cycle.start, cycle.last, read_at.astimezone()
    elif past:
        ended = past[-1]
        name, first, last = ended.name, ended.start, ended.last
        end = midnight(last + timedelta(days=1))
    else:
        return None
    verdicts = judge(read_records(root), asked.merged, asked.merged_unread, (midnight(first), end))
    return Flow(name, first, last, cycle is not None, verdicts)


def _read_ledger(root: Path, plan: Plan | None, read_at: datetime, kept: Kept | None) -> Ledger | None:
    """The tokens of the sessions that the cycle's commits name, and its holds still in progress: the
    open cycle up to now, past its planned end too, else the last one that ended."""
    if plan is None:
        return None
    cycle = _current(plan.cycles, plan.cycle)
    ended = [one for one in plan.cycles if one.status in _PAST_STATUSES]
    held: set[str] = set()
    if cycle is not None:
        last, until = _make_cycle(cycle, read_at).last, None
        for item in plan.holds or ():
            if _hold_facts(item)[1]:
                held.update(item.sessions)
    elif ended:
        cycle = max(ended, key=lambda one: one.number)
        last = until = _past((cycle,))[0].last
    else:
        return None
    first = _first_day(cycle, plan.cycles)
    named, problem = read_trailers(root, first, until, read_at.tzinfo)
    wanted = named | held
    found = read_sessions(wanted, kept)
    return Ledger(_title(cycle.title, cycle.name), first, last, until is None, len(wanted), found.found, found.unreadable,
                  found.tokens, (problem,) if problem is not None else ())


def ask_forge(root: Path, plan: Plan | None) -> ForgeAnswer:
    """Ask the forge about the cycle the plan says is open, else about the last one that ended."""
    if plan is None:
        return ForgeAnswer()
    cycle = _current(plan.cycles, plan.cycle)
    if cycle is not None:
        held = (hold.since.astimezone().date() for hold in plan.holds or () if hold.since)
        forge = read_forge(root, min([_first_day(cycle, plan.cycles), *held]))
        return ForgeAnswer(forge, forge.merged, tuple(item for item in forge.unread if item.what == MERGED))
    past = _past(plan.cycles)
    if not past:
        return ForgeAnswer()
    merged, problem = read_merged(root, past[-1].start)
    return ForgeAnswer(None, merged, (problem,) if problem is not None else ())


def read_page(root: Path, read_at: datetime, answers: tuple[PlanAnswer, ForgeAnswer] | None = None,
              kept: Kept | None = None) -> Page:
    """Read one project into a `Page`; unreadable data is said, never raised. `answers`, when given,
    stand for the plan's and the forge's, which are then not asked: the live page,
    which also hands back what it `kept` of the transcripts."""
    live = answers is not None
    if answers is None:
        said = ask_plan(root)
        answers = said, ask_forge(root, said[0])
    (plan, plan_unread), asked = answers
    forge = asked.forge
    plan_unread_tuple = plan.unread if plan is not None else (plan_unread,)
    cycles = plan.cycles if plan is not None else ()
    cycle = _current(cycles, plan.cycle if plan is not None else None)
    git = read_git(root)
    current = _make_cycle(cycle, read_at) if cycle is not None else None
    deliverables: tuple[Deliverable, ...] = ()
    past = _past(cycles)
    work = None
    if cycle is not None:
        holds = plan.holds if plan is not None else None
        opened, merged = (
            _of_the_cycle(prs, _first_day(cycle, cycles), holds, read_at.tzinfo)
            for prs in ((forge.open, forge.merged) if forge is not None else (None, None))
        )
        deliverables = _build_deliverables(cycle.deliverables, holds, forge, opened, cycle.number)
        work = build_work(deliverables, holds, opened, merged, read_at.tzinfo, now=read_at if live else None)
    lots_unread = (
        ()
        if cycle is None or cycle.lots_problem is None
        else (Unread(what="lots", reason=shareable(cycle.lots_problem)),)
    )
    unread = tuple(
        item
        for item in (
            *plan_unread_tuple,
            *lots_unread,
            *git.unread,
            *(forge.unread if forge is not None else ()),
        )
        if item is not None
    )
    decisions, decisions_unread = read_decisions(root, read_at.date())
    versions, versions_unread = read_versions(root)
    return Page(
        project=Project(
            name=_project_name(git.url, root),
            url=git.url,
            commit=git.commit,
            read_at=read_at,
        ),
        cycle=current,
        deliverables=deliverables,
        lots=cycle.lots if cycle is not None else (),
        needs=plan.needs if plan is not None else None,
        checks_passed=plan.checks_passed if plan is not None else None,
        past=past,
        unread=unread,
        stage=plan.stage if plan is not None else None,
        work=work,
        flow=_read_flow(root, current, past, asked, read_at),
        ledger=_read_ledger(root, plan, read_at, kept),
        decisions=decisions,
        decisions_unread=decisions_unread,
        versions=versions,
        versions_unread=versions_unread,
    )
