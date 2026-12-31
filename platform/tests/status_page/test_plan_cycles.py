"""The `cycles` list of `nstack plan --json`, read as typed objects. Pure: no file, no command."""

import json
from collections.abc import Callable
from datetime import UTC, date, datetime

import page_builders as build
import pytest
from page_project import _base_plan, _cycle, _planned

from napkinstack.status_page.model import Unread
from napkinstack.status_page.sources.checks import ReadError
from napkinstack.status_page.sources.plan import read_plan
from napkinstack.status_page.sources.plan_cycles import Cycle, Delivery, read_cycles

NAME = "23-first-sale"
CRITERION = "Given a plan, when it runs, then the page shows it"


def cycle(name: str = NAME, **more: object) -> dict:
    """A cycle of one deliverable in one lot."""
    whole = {
        "goal": "Sell the first licence",
        "deliverables": [_planned("D1", acceptance=[CRITERION])],
        "lots": [{"id": "A", "deliverables": ["D1"], "after": []}],
    }
    return _cycle(name, **{**whole, **more})


def one(**fields: object) -> dict:
    """A cycle whose only deliverable has `fields`."""
    return cycle(deliverables=[{**_planned("D1"), **fields}])


def lot(**fields: object) -> dict:
    """A cycle whose only lot has `fields`."""
    return cycle(lots=[{"id": "A", "deliverables": ["D1"], **fields}])


def without(entry: dict, key: str) -> dict:
    return {name: value for name, value in entry.items() if name != key}


def read(entry: dict) -> Cycle:
    (found,), unread = read_cycles([entry], NAME)
    assert unread == ()
    return found


@pytest.mark.parametrize(
    ("entry", "pick", "want"),
    [
        pytest.param(
            cycle(),
            lambda c: (c.start, c.end, c.ended_on, c.outcome, c.lots_problem),
            (date(2026, 1, 5), date(2026, 1, 12), None, None, None),
            id="an open cycle",
        ),
        pytest.param(
            cycle(status="closed", ended_on="2026-03-20", outcome="Shipped"),
            lambda c: (c.ended_on, c.outcome),
            (date(2026, 3, 20), "Shipped"),
            id="an ended cycle",
        ),
        pytest.param(
            one(module="core", acceptance=[CRITERION], after=["D0"]),
            lambda c: [(d.id, d.title, d.module, d.state, d.criteria, d.after) for d in c.deliverables],
            [("D1", "Title D1", "core", "ready", (CRITERION,), ("D0",))],
            id="a deliverable",
        ),
        pytest.param(cycle(), lambda c: c.lots, (build.lot("A", ("D1",)),), id="a lot"),
        pytest.param(lot(), lambda c: c.lots[0].after, (), id="a lot without after"),
        pytest.param(cycle(lots=None), lambda c: (c.lots, c.lots_problem), ((), None), id="no lots"),
        pytest.param(
            cycle(lots=None, lots_problem="two lots hold D1"),
            lambda c: (c.lots, c.lots_problem, len(c.deliverables)),
            ((), "two lots hold D1", 1),
            id="lots refused by nstack",
        ),
        pytest.param(cycle(title=None), lambda c: c.title, "", id="title null"),
        pytest.param(without(cycle(), "title"), lambda c: c.title, "", id="title absent"),
        pytest.param(one(title=None), lambda c: c.deliverables[0].title, "", id="deliverable title null"),
        pytest.param(one(state=None), lambda c: c.deliverables[0].state, "", id="deliverable state null"),
        pytest.param(
            one(acceptance=["One", None, "Three"]),
            lambda c: c.deliverables[0].criteria,
            ("One", None, "Three"),
            id="a null criterion keeps its place",
        ),
        pytest.param(
            cycle(deliverables=[without(_planned("D1"), "acceptance")]),
            lambda c: c.deliverables[0].criteria,
            (),
            id="no acceptance",
        ),
        pytest.param(cycle(status="shipped"), lambda c: c.status, "shipped", id="an unknown status"),
    ],
)
def test_what_is_read(entry: dict, pick: Callable[[Cycle], object], want: object) -> None:
    assert pick(read(entry)) == want


@pytest.mark.parametrize(
    ("waits", "lots", "want"),
    [
        pytest.param({"D1": [], "D2": ["D1"]}, "A:D1 B:D2", ["", "A"], id="from a deliverable"),
        pytest.param(
            {"D1": [], "D2": [], "D3": ["D2", "D1"]},
            "A:D1 B:D2 C:D3",
            ["", "", "A B"],
            id="in the file order of the lots",
        ),
        pytest.param({"D1": [], "D2": ["D1"]}, "A:D1 B:D2:A", ["", "A"], id="never twice"),
        pytest.param(
            {"D1": [], "D2": [], "D3": ["D1"]}, "A:D1 B:D2 C:D3:B", ["", "", "B A"], id="own mentions first"
        ),
        pytest.param({"D1": [], "D2": ["D1"]}, "A:D1,D2", [""], id="never itself"),
        pytest.param({"D1": ["D9"]}, "A:D1", [""], id="a deliverable in no lot"),
    ],
)
def test_a_lot_comes_after_the_lots_its_deliverables_wait_for(waits, lots: str, want: list) -> None:
    """`lots` is written `id:deliverables[:after]`."""
    written = []
    for spec in lots.split():
        name, own, *after = spec.split(":")
        written.append({"id": name, "deliverables": own.split(","), "after": after})
    planned = [_planned(ident, after=before) for ident, before in waits.items()]
    found = read(cycle(deliverables=planned, lots=written))
    assert [" ".join(item.after) for item in found.lots] == want


@pytest.mark.parametrize(
    "broken",
    [
        pytest.param(cycle(number="23"), id="number string"),
        pytest.param(cycle(number=23.0), id="number 23.0"),
        pytest.param(cycle(number=True), id="number true"),
        pytest.param(cycle(number=None), id="number null"),
        pytest.param(without(cycle(), "number"), id="no number"),
        pytest.param(cycle() | {"name": 23}, id="name number"),
        pytest.param(cycle() | {"name": None}, id="name null"),
        pytest.param(cycle(title=23), id="title number"),
        pytest.param(cycle(goal=3), id="goal number"),
        pytest.param(cycle(status=None), id="status null"),
        pytest.param(cycle(start="01/03/2026"), id="start day first"),
        pytest.param(cycle(start="2026-03-01T12:00:00"), id="start with a time"),
        pytest.param(cycle(start=20260301), id="start number"),
        pytest.param(cycle(start=None), id="start null"),
        pytest.param(cycle(end=None), id="end null"),
        pytest.param(cycle(end="not a date"), id="end text"),
        pytest.param(cycle(ended_on="yesterday"), id="ended_on text"),
        pytest.param(cycle(outcome=3), id="outcome number"),
        pytest.param(cycle(deliverables={}), id="deliverables object"),
        pytest.param(cycle(deliverables=["text"]), id="deliverable text"),
        pytest.param(without(cycle(), "deliverables"), id="no deliverables"),
        pytest.param(one(id=3), id="deliverable id number"),
        pytest.param(one(title=3), id="deliverable title number"),
        pytest.param(one(state=3), id="deliverable state number"),
        pytest.param(one(after="D0"), id="deliverable after string"),
        pytest.param(one(acceptance=None), id="acceptance null"),
        pytest.param(one(acceptance=["One", 3]), id="criterion number"),
        pytest.param(cycle(lots={}), id="lots object"),
        pytest.param(cycle(lots=["text"]), id="lot text"),
        pytest.param(cycle(lots=[{"id": "A", "after": []}]), id="lot without deliverables"),
        pytest.param(lot(id=3), id="lot id number"),
        pytest.param(lot(after="L0"), id="lot after string"),
        pytest.param(cycle(lots_problem=3), id="lots_problem number"),
    ],
)
def test_a_cycle_of_another_shape_is_refused_on_its_own_and_said(broken: dict) -> None:
    """A cycle that lost its own name cannot be known as the current one."""
    cycles, unread = read_cycles([broken, cycle("24-next")], NAME)
    assert [item.number for item in cycles] == [24]
    named = broken["name"] == NAME
    what, reason = ("cycle", f"cycle {NAME} is unreadable") if named else ("past cycles", "cycle unreadable")
    assert unread == (Unread(what=what, reason=reason),)


def test_a_nameless_broken_cycle_is_not_the_current_one_when_none_is_open() -> None:
    assert read_cycles(["text"], None) == ((), (Unread(what="past cycles", reason="cycle unreadable"),))


def test_the_cycles_list_must_be_a_list() -> None:
    with pytest.raises(ReadError, match="^nstack plan --json: .*cycles"):
        read_cycles({"23": cycle()})


NO_CYCLES = "this nstack gives no cycles: a newer one is needed"


@pytest.mark.parametrize(
    ("cycles", "numbers", "said"),
    [
        pytest.param([cycle()], [23], (), id="kept"),
        pytest.param(None, [], (Unread("cycle", NO_CYCLES),), id="an older nstack gives none"),
        pytest.param(
            [cycle(), cycle("24-next", status=None)],
            [23],
            (Unread("cycle", "cycle 24-next is unreadable"),),
            id="one broken, of no status: it may be the running one",
        ),
    ],
)
def test_read_plan_carries_the_cycles_and_what_it_could_not_read_of_them(cycles, numbers, said) -> None:
    plan = read_plan(json.dumps(_base_plan() | {"cycle": None, "holds": None, "cycles": cycles}))
    assert ([item.number for item in plan.cycles], plan.unread) == (numbers, said)


def _delivery(value: object) -> Delivery | None:
    (cycle,), unread = read_cycles([_cycle(deliverables=[_planned("D1", "delivered", delivered=value)])])
    assert unread == ()
    return cycle.deliverables[0].delivered


def test_who_recorded_a_delivery_and_when() -> None:
    assert _delivery({"at": "2026-01-08T10:00:00Z", "person": "ada"}) == Delivery(datetime(2026, 1, 8, 10, tzinfo=UTC), "ada")
    assert _delivery({"at": "2026-01-08T10:00:00Z", "person": None}) == Delivery(datetime(2026, 1, 8, 10, tzinfo=UTC), None)
    assert _delivery({"at": None, "person": "ada"}) == Delivery(None, "ada")  # its time alone is unread
    assert _delivery(None) is None


@pytest.mark.parametrize("bad", ["ada", {}, {"at": 4}, {"at": "yesterday"}, {"at": "2026-01-08T10:00:00"}, {"at": "2026-01-08T10:00:00Z", "person": 4}])
def test_a_delivery_of_another_shape_refuses_its_cycle(bad: object) -> None:
    cycles, unread = read_cycles([_cycle(deliverables=[_planned("D1", "delivered", delivered=bad)])])
    assert cycles == () and unread[0].what == "past cycles"
