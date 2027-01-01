"""What the page shows. The reader fills it in, the renderer reads it."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import StrEnum


class State(StrEnum):
    """The state of a deliverable or of a lot; `waiting` is a lot's only."""

    ACCEPTED = "accepted"
    DONE = "done"
    REVIEW = "review"
    PROGRESS = "progress"
    WAITING = "waiting"
    FREE = "free"
    DEFERRED = "deferred"
    DROPPED = "dropped"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Project:
    name: str
    url: str | None  # on the forge; none without a remote
    commit: str | None  # none without a commit
    read_at: datetime


@dataclass(frozen=True)
class Cycle:
    """The cycle open now, as nstack plans it."""

    number: int
    name: str  # the title, without the number and its dash
    file: str  # relative to the project's root
    start: date
    end: date  # the first day it is over, as nstack counts it
    day: int
    length: int  # in days

    @property
    def last(self) -> date:
        """The last day of the cycle, never before its first."""
        return max(self.start, self.end - timedelta(days=1))


@dataclass(frozen=True)
class Deliverable:
    id: str
    title: str  # empty when it could not be read
    module: str | None
    state: State
    holder: str | None
    pull_request: int | None
    issue: int | None
    criteria: tuple[str | None, ...]  # None where one could not be read
    other_holders: tuple[str, ...] = ()  # the other agents on the same hold
    after: tuple[str, ...] = ()  # the deliverables it comes after
    stale: bool = False  # its hold was not renewed in time

    @property
    def holders(self) -> tuple[str, ...]:
        return () if self.holder is None else (self.holder, *self.other_holders)


@dataclass(frozen=True)
class Lot:
    id: str
    name: str
    deliverables: tuple[str, ...]
    after: tuple[str, ...]


@dataclass(frozen=True)
class LotState:
    state: State
    waits_for: tuple[str, ...]  # lots it comes after that are known not to be wholly delivered
    early: bool  # started while it waits


@dataclass(frozen=True)
class MergeStep:
    """One step of the expected merge order: an open pull request, or a lot still to come."""

    pull_request: int | None
    lot: str | None
    deliverables: tuple[str, ...]


@dataclass(frozen=True)
class Need:
    """What needs a person."""

    text: str


@dataclass(frozen=True)
class PastCycle:
    """A cycle already closed or stopped."""

    number: int
    name: str  # the title, without the number and its dash
    file: str
    start: date
    end: date  # the first day it is over, as nstack counts it
    ended_on: date | None  # a day that was worked
    outcome: str | None
    counts: dict[State, int]

    @property
    def last(self) -> date:
        """The day the cycle really ended, else the last one planned."""
        return self.ended_on or max(self.start, self.end - timedelta(days=1))


@dataclass(frozen=True)
class Thread:
    """The work on one deliverable; `None` is what was not read."""

    deliverable: str
    holders: tuple[str, ...]  # empty when not read
    first: date | None
    last: date | None
    pull_requests: tuple[int, ...]
    state: State
    days_to_merge: int | None  # from the hold


@dataclass(frozen=True)
class Lane:
    """One holder's counts in the cycle; `None` is what was not read, never zero."""

    holder: str
    held: int | None
    delivered: int | None
    opened: int | None  # pull requests still open
    merged: int | None  # pull requests merged
    last_work: date | None
    deliverables: tuple[str, ...]  # the threads it carries
    at_work: bool = False  # said in the live page alone: a file would keep saying it


@dataclass(frozen=True)
class Work:
    lanes: tuple[Lane, ...]
    threads: tuple[Thread, ...]


@dataclass(frozen=True)
class Unread:
    what: str
    reason: str


@dataclass(frozen=True)
class Reading:
    """When a source of the live page last answered; `reason`, why it has not since."""

    what: str
    at: datetime
    reason: str | None = None


class Cause(StrEnum):
    """Why the checks of one pull request ran again."""

    UNSTABLE = "unstable"  # the same commit, another answer
    SAME_ANSWER = "same-answer"  # the same commit, the same answer
    UPDATE_ONLY = "update-only"
    UPDATE_AFTER_RED = "update-after-red"
    NEW_AFTER_RED = "new-work-after-red"
    NEW_AFTER_GREEN = "new-work-after-green"
    NOT_KNOWN = "not-known"


@dataclass(frozen=True)
class Repeat:
    older: str
    newer: str
    cause: Cause
    base_moved: bool | None  # none when a base was not read


@dataclass(frozen=True)
class Repeated:
    pull: int
    answers: tuple[bool | None, ...]  # of each run, oldest first; none when not read
    repeats: tuple[Repeat, ...]


@dataclass(frozen=True)
class Scattered:
    deliverable: str
    pulls: tuple[int, ...]


@dataclass(frozen=True)
class Budget:
    lines: int
    max_lines: int
    files: int
    max_files: int


@dataclass(frozen=True)
class Over:
    pull: int
    commit: str
    budget: Budget


@dataclass(frozen=True)
class OverBudget:
    over: tuple[Over, ...]
    checked: int


@dataclass(frozen=True)
class Verdict:
    """What one rule found; its threshold is a constant of the page, not a project's setting."""

    rule: str
    threshold: int
    # None when the source was not read, never "nothing found".
    findings: tuple[Repeated | Scattered | OverBudget, ...] | None
    unread: tuple[Unread, ...]


@dataclass(frozen=True)
class Flow:
    """The rules' verdicts on the open cycle, else on the last one that ended."""

    name: str
    first: date
    last: date  # the last day planned when the cycle is open
    live: bool
    verdicts: tuple[Verdict, ...]


@dataclass(frozen=True)
class Tokens:
    """One model's counts, the four kinds kept apart."""

    model: str
    input: int
    output: int
    cache_read: int
    cache_written: int


@dataclass(frozen=True)
class Ledger:
    """What the sessions of the open cycle used, else those of the last one that ended."""

    name: str
    first: date
    last: date  # the last day planned when the cycle is open
    live: bool
    wanted: int  # sessions named
    found: int  # on this machine
    unreadable: int  # among those found
    tokens: tuple[Tokens, ...]  # by model, alphabetical
    unread: tuple[Unread, ...]  # why some may not be named


class Standing(StrEnum):
    """Whether a decision still holds, as its file says it."""

    HOLDS = "holds"
    LATE = "late"  # it holds, and a check date passed with no reading written
    PROPOSED = "proposed"
    REPLACED = "replaced"
    ABANDONED = "abandoned"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Decision:
    """One decision record; `None` is what its file does not say, or not in a way that is read."""

    id: str  # "ADR-0007", or "ADR" for a file without a number
    title: str
    file: str  # relative to the project's root
    standing: Standing
    on: date | None = None
    by: str | None = None  # the decision that replaced it
    due: date | None = None  # the first check date with no reading after it
    checked: date | None = None  # its last reading
    outcome: str | None = None  # of that reading: met, missed or superseded
    cycle: str | None = None  # the cycle whose closure it is to be read at, when it holds no date
    criterion: tuple[str, ...] = ()  # the paragraph that holds `due`, else the last date read, then the list it announces


@dataclass(frozen=True)
class Release:
    """One published version of nstack, in the CHANGELOG's words."""

    name: str  # v0.56.0
    day: date | None
    lead: str
    engine: str = ""
    project: str = ""
    migration: str = ""


@dataclass(frozen=True)
class Versions:
    """Which nstack the project records, which one wrote the page, and what each version changed."""

    project: str | None  # a tag, or what git describes; none when nothing records it
    engine: str  # v0.56.0
    published: bool = True  # the engine: false when it runs from sources
    releases: tuple[Release, ...] = ()  # the newest first; none when the CHANGELOG was not read


@dataclass(frozen=True)
class Page:
    project: Project
    cycle: Cycle | None
    deliverables: tuple[Deliverable, ...]
    lots: tuple[Lot, ...]
    needs: tuple[Need, ...] | None
    checks_passed: bool | None
    past: tuple[PastCycle, ...]
    unread: tuple[Unread, ...]
    stage: str | None = None
    work: Work | None = None  # none without an open cycle
    flow: Flow | None = None  # none without a cycle, open or ended
    ledger: Ledger | None = None  # none without a cycle, open or ended
    decisions: tuple[Decision, ...] = ()
    decisions_unread: tuple[Unread, ...] = ()  # the folders, said in their tab and the Guide
    versions: Versions | None = None
    versions_unread: tuple[Unread, ...] = ()
    reads: tuple[Reading, ...] = ()  # the live page's alone
