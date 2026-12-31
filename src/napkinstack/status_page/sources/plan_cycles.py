"""The `cycles` list of `nstack plan --json` (schema 1). Pure."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime
from typing import Any

from ..model import Lot, Unread
from .checks import ReadError, Source, fail, mapping, optional_string, required, string, strings

SOURCE = "nstack plan --json"
STATUSES = ("proposed", "accepted", "closed", "stopped")
NO_CYCLES = "this nstack gives no cycles: a newer one is needed"


@dataclass(frozen=True)
class Delivery:
    """Who recorded a delivery, and when, while it stands."""

    at: datetime | None  # None when nstack could not read it
    person: str | None


@dataclass(frozen=True)
class Planned:
    """One deliverable of a cycle, as nstack plans it."""

    id: str
    title: str  # empty when nstack says null
    module: str | None
    state: str  # empty when nstack says null
    criteria: tuple[str | None, ...]  # None where one could not be read
    after: tuple[str, ...]
    delivered: Delivery | None = None


@dataclass(frozen=True)
class Cycle:
    """One cycle of the plan, open or past."""

    number: int
    name: str  # the file's name without `.md`
    title: str  # empty when nstack gives none
    goal: str | None
    status: str
    start: date
    end: date
    ended_on: date | None
    outcome: str | None
    deliverables: tuple[Planned, ...]
    lots: tuple[Lot, ...]
    lots_problem: str | None  # why the lots were refused, when nstack refused them
    accepted_on: date | None = None


def _day(value: Any, field: str, source: Source) -> date:
    """One ISO day written by nstack, as a date; anything else is refused."""
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise fail(source, f"field {field} is not an ISO date")


def _optional_day(value: Any, field: str, source: Source) -> date | None:
    return None if value is None else _day(value, field, source)


def _integer(value: Any, field: str, source: Source) -> int:
    if type(value) is not int:
        raise fail(source, f"field {field} is not an integer")
    return value


def _criteria(value: Any, source: Source) -> tuple[str | None, ...]:
    """The acceptance criteria; nstack writes null for one its file does not say readably."""
    if not isinstance(value, list):
        raise fail(source, "field deliverable acceptance is not a list")
    return tuple(optional_string(item, "deliverable criterion", source) for item in value)


def _nullable(obj: dict[str, Any], key: str, source: Source) -> str:
    """A deliverable's text that nstack may say null, then empty."""
    return (
        optional_string(required(obj, key, source, owner="deliverable"), f"deliverable {key}", source) or ""
    )


def _delivery(value: Any, source: Source) -> Delivery | None:
    if value is None:
        return None
    obj = mapping(value, "deliverable delivered", source)
    person = optional_string(obj.get("person"), "delivered person", source)
    at = optional_string(required(obj, "at", source, owner="deliverable delivered"), "delivered at", source)
    if at is None:
        return Delivery(at=None, person=person)
    try:
        moment = datetime.fromisoformat(at)
    except ValueError:
        moment = None
    if moment is None or moment.tzinfo is None:
        raise fail(source, "field delivered at is not a time with its zone")
    return Delivery(at=moment, person=person)


def _deliverable(entry: Any, source: Source) -> Planned:
    obj = mapping(entry, "deliverable", source)
    return Planned(
        id=string(required(obj, "id", source, owner="deliverable"), "deliverable id", source),
        title=_nullable(obj, "title", source),
        module=optional_string(obj.get("module"), "deliverable module", source),
        state=_nullable(obj, "state", source),
        criteria=_criteria(obj.get("acceptance", []), source),
        after=strings(obj.get("after", []), "deliverable after", source),
        delivered=_delivery(obj.get("delivered"), source),
    )


def _lots(entry: dict[str, Any], planned: tuple[Planned, ...]) -> tuple[Lot, ...]:
    raw = entry.get("lots")
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise fail(SOURCE, "field cycle lots is not a list")
    lots = []
    for item in raw:
        obj = mapping(item, "lot", SOURCE)
        lot_id = string(required(obj, "id", SOURCE, owner="lot"), "lot id", SOURCE)
        own = strings(required(obj, "deliverables", SOURCE, owner="lot"), "lot deliverables", SOURCE)
        # A lot without `after` waits for no other lot: nstack accepts it.
        lots.append(
            Lot(
                id=lot_id,
                name=lot_id,
                deliverables=own,
                after=strings(obj.get("after", []), "lot after", SOURCE),
            )
        )
    return _complete_after(tuple(lots), {item.id: item.after for item in planned})


def _complete_after(lots: tuple[Lot, ...], deliverable_after: dict[str, tuple[str, ...]]) -> tuple[Lot, ...]:
    """Add to each lot's `after` the lots carrying the deliverables its own wait for.

    Own mentions first, in their order, then the file order of the lots; a lot appears
    once, never itself; a deliverable in no lot adds nothing.
    """
    completed = []
    for lot in lots:
        wanted = {before for ident in lot.deliverables for before in deliverable_after.get(ident, ())}
        waiting = list(lot.after)
        for other in lots:
            if other.id != lot.id and other.id not in waiting and set(other.deliverables) & wanted:
                waiting.append(other.id)
        completed.append(replace(lot, after=tuple(waiting)))
    return tuple(completed)


def _deliverable_list(obj: dict[str, Any]) -> list[Any]:
    raw = required(obj, "deliverables", SOURCE, owner="cycle")
    if not isinstance(raw, list):
        raise fail(SOURCE, "field cycle deliverables is not a list")
    return raw


def _one_cycle(entry: Any) -> Cycle:
    obj = mapping(entry, "cycle", SOURCE)
    name = string(required(obj, "name", SOURCE, owner="cycle"), "cycle name", SOURCE)
    planned = tuple(_deliverable(item, SOURCE) for item in _deliverable_list(obj))
    problem = optional_string(obj.get("lots_problem"), "lots_problem", SOURCE)
    return Cycle(
        number=_integer(required(obj, "number", SOURCE, owner="cycle"), "number", SOURCE),
        name=name,
        title=optional_string(obj.get("title"), "cycle title", SOURCE) or "",
        goal=optional_string(obj.get("goal"), "goal", SOURCE),
        status=string(required(obj, "status", SOURCE, owner="cycle"), "cycle status", SOURCE),
        start=_day(required(obj, "start", SOURCE, owner="cycle"), "cycle start", SOURCE),
        end=_day(required(obj, "end", SOURCE, owner="cycle"), "cycle end", SOURCE),
        ended_on=_optional_day(obj.get("ended_on"), "ended_on", SOURCE),
        outcome=optional_string(obj.get("outcome"), "outcome", SOURCE),
        deliverables=planned,
        lots=_lots(obj, planned),
        # Lots refused: the cycle stays, with no lots and nstack's own reason.
        lots_problem=None if obj.get("lots") is not None else problem,
        accepted_on=_optional_day(obj.get("accepted_on"), "accepted_on", SOURCE),
    )


def read_cycles(cycles: Any, current: str | None = None) -> tuple[tuple[Cycle, ...], tuple[Unread, ...]]:
    """Read the `cycles` list. One cycle of another shape is refused on its own, with its name,
    and the other cycles stay; the shape of the list itself is an error. `cycles` is a list,
    or `None` when the plan gave none. `current` is the file name of the cycle the plan
    names as open: a refused cycle carrying that name is said as `cycle`. With none named, a
    file that does not say its status may be the running one: said as `cycle` too. A proposed
    one is not said, the page never shows it; any other is said as `past cycles`. A status
    nstack does not know, a slip of the pen on `accepted`, is said the same way."""
    if cycles is None:
        return (), (Unread(what="cycle", reason=NO_CYCLES),)
    if not isinstance(cycles, list):
        raise fail(SOURCE, "field cycles is not a list")
    read: list[Cycle] = []
    unread: list[Unread] = []
    for entry in cycles:
        try:
            read.append(cycle := _one_cycle(entry))
            if current is None and cycle.status not in STATUSES:
                unread.append(Unread(what="cycle", reason=f"cycle {cycle.name} has a status nstack does not know"))
        except ReadError:
            what = _what_is_unread(entry, current)
            if what is not None:
                unread.append(Unread(what=what, reason=_cycle_label(entry)))
    return tuple(read), tuple(unread)


def _what_is_unread(entry: Any, current: str | None) -> str | None:
    """What the page misses with this refused cycle; None when it shows nothing of it."""
    name, status = _cycle_name(entry), entry.get("status") if isinstance(entry, dict) else None
    if name is not None and name == current:
        return "cycle"
    if status == "proposed":
        return None
    return "cycle" if current is None and name is not None and status not in STATUSES else "past cycles"


def _cycle_name(entry: Any) -> str | None:
    """The name a refused cycle gave, when it gave one."""
    name = entry.get("name") if isinstance(entry, dict) else None
    return name if isinstance(name, str) else None


def _cycle_label(entry: Any) -> str:
    """How one unread cycle is named in the page: by its own name, when it gave one."""
    name = _cycle_name(entry)
    return f"cycle {name} is unreadable" if name is not None else "cycle unreadable"
