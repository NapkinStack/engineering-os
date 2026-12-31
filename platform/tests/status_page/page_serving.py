"""A page of forty deliverables, and what a test changes in it."""

from dataclasses import replace
from datetime import date, datetime

import page_builders as build

from napkinstack.status_page.model import Deliverable, Need, Page, State
from napkinstack.status_page.render import render

READ = datetime(2026, 12, 20, 9, 0)


def item(no: int, state: State = State.FREE, holder: str | None = None) -> Deliverable:
    return build.deliverable(f"D{no}", state, holder, title=f"Title {no}", criteria=("A criterion",))


def page(count: int = 40) -> Page:
    items = tuple(item(no, holder="ann" if no % 2 else "bob") for no in range(1, count + 1))
    lots = tuple(
        build.lot(f"L{no}", tuple(item.id for item in items[no * 5 : no * 5 + 5]), name=f"Lot {no}")
        for no in range(count // 5)
    )
    past = tuple(
        build.past_cycle(
            no, name=f"Name {no}", file=f"c/{no}.md", start=date(2026, no, 1), end=date(2026, no, 9)
        )
        for no in range(1, 5)
    )
    cycle = build.cycle(
        number=5, name="Now", file="c/5.md", start=date(2026, 12, 15), end=date(2026, 12, 28), length=13
    )
    acme = build.project(url="https://github.com/example/acme", commit="abcdef0", read_at=READ)
    return build.page(
        items, lots, project=acme, cycle=cycle, needs=(Need("Approve one"),), checks_passed=True, past=past
    )


def having(page: Page, **states: State) -> Page:
    items = tuple(replace(one, state=states.get(one.id, one.state)) for one in page.deliverables)
    return replace(page, deliverables=items)
