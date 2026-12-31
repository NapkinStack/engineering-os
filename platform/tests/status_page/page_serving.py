"""A page of `--live` for the tests: the command is the test, and the clock is moved by hand."""

from dataclasses import replace
from datetime import date, datetime
from typing import Any

import page_builders as build

from napkinstack.status_page.model import Deliverable, Need, Page, State
from napkinstack.status_page.render import render

ADDRESS = "http://status.test/key/"
STILL = "() => !document.getAnimations().length"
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


def later(page: Page, minute: int = 1) -> Page:
    return replace(page, project=replace(page.project, read_at=READ.replace(minute=minute)))


class Served:
    """A page of `--live` whose command is this test, and whose clock is moved by hand."""

    def __init__(self, tab: Any, page: Page) -> None:
        self.tab, self.page, self.asked, self.gone, self.held = tab, page, 0, False, False

    def answer(self, route: Any) -> None:
        self.asked += 1
        if self.gone:
            route.abort()
        else:
            route.fulfill(body=render(self.page, live=True), content_type="text/html; charset=utf-8")

    def wait(self, seconds: float = 5) -> None:
        """That time passes, and the answer it brings, if any, is in the page."""
        before = self.asked
        self.tab.clock.run_for(int(seconds * 1000))
        self.tab.wait_for_timeout(120)
        if self.asked > before:
            self.tab.wait_for_load_state()
            if not self.held:  # an answer waits for what moves, and moves in its turn
                self.tab.wait_for_function(STILL)

    def read(self, page: Page, minute: int = 1) -> None:
        self.page = later(page, minute)
        self.wait()
        self.tab.wait_for_function(
            "(time) => document.querySelector('.read-line button').title.includes(time)",
            arg=f"09:{minute:02}",
        )
