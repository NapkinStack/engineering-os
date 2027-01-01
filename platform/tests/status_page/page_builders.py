"""The model objects the tests build: plain defaults, any field overridden by name.

A field the model gains without a default is given one here, and nowhere else.
"""

from collections.abc import Iterable
from datetime import date, datetime
from typing import Any

from napkinstack.status_page.model import (
    Cycle,
    Decision,
    Deliverable,
    Lane,
    Lot,
    Page,
    PastCycle,
    Project,
    Standing,
    State,
    Thread,
    Work,
)

READ_AT = datetime(2026, 12, 28, 19, 2)


def project(name: str = "Acme", url: str | None = None, commit: str | None = None, **fields: Any) -> Project:
    return Project(**{"name": name, "url": url, "commit": commit, "read_at": READ_AT, **fields})


def cycle(**fields: Any) -> Cycle:
    defaults = {
        "number": 3,
        "name": "Alpha",
        "file": "cycles/alpha.md",
        "start": date(2026, 12, 1),
        "end": date(2026, 12, 15),
        "day": 6,
        "length": 14,
    }
    return Cycle(**{**defaults, **fields})


def deliverable(
    id: str = "D1", state: str = State.FREE, holder: str | None = None, **fields: Any
) -> Deliverable:
    defaults = {
        "id": id,
        "title": f"Title {id}",
        "module": None,
        "state": State(state),
        "holder": holder,
        "pull_request": None,
        "issue": None,
        "criteria": (),
    }
    return Deliverable(**{**defaults, **fields})


def lot(
    id: str = "A", deliverables: Iterable[str] = (), after: Iterable[str] = (), name: str | None = None
) -> Lot:
    return Lot(id=id, name=id if name is None else name, deliverables=tuple(deliverables), after=tuple(after))


def decision(number: int = 1, kind: str = "adr", **fields: Any) -> Decision:
    defaults = {
        "id": f"{kind.upper()}-{number:04d}",
        "title": f"Choice {number}",
        "file": f"docs/{kind}/{number:04d}-choice.md",
        "standing": Standing.HOLDS,
        "on": date(2026, 12, 1),
    }
    return Decision(**{**defaults, **fields})


def page(deliverables: Iterable[Deliverable] = (), lots: Iterable[Lot] = (), **fields: Any) -> Page:
    """A page with nothing read but what is given: no cycle, no need, no check."""
    defaults = {
        "project": fields["project"] if "project" in fields else project(),
        "cycle": None,
        "deliverables": tuple(deliverables),
        "lots": tuple(lots),
        "needs": None,
        "checks_passed": None,
        "past": (),
        "unread": (),
    }
    return Page(**{**defaults, **fields})


def past_cycle(number: int = 1, **fields: Any) -> PastCycle:
    defaults = {
        "number": number,
        "name": f"Name {number}",
        "file": f"cycles/{number}.md",
        "start": date(2026, 11, 1),
        "end": date(2026, 11, 15),
        "ended_on": None,
        "outcome": None,
        "counts": {},
    }
    return PastCycle(**{**defaults, **fields})


def thread(deliverable: str = "D1", **fields: Any) -> Thread:
    defaults = {
        "deliverable": deliverable,
        "holders": (),
        "first": None,
        "last": None,
        "pull_requests": (),
        "state": State.PROGRESS,
        "days_to_merge": None,
    }
    return Thread(**{**defaults, **fields})


def lane(holder: str = "ada", deliverables: Iterable[str] = (), **fields: Any) -> Lane:
    defaults = {
        "holder": holder,
        "held": 0,
        "delivered": 0,
        "opened": 0,
        "merged": 0,
        "last_work": None,
        "deliverables": tuple(deliverables),
    }
    return Lane(**{**defaults, **fields})


def work(lanes: Iterable[Lane] = (), threads: Iterable[Thread] = ()) -> Work:
    return Work(lanes=tuple(lanes), threads=tuple(threads))
