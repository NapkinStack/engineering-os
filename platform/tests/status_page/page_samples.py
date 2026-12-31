"""Pages several test files render."""

from datetime import date, datetime

import page_builders as build

from napkinstack.status_page.model import Page, State


def overview_page() -> Page:
    """A cycle of 24 deliverables in twelve lots in a row, long titles, every column filled."""
    states = [State.DONE] * 8 + [State.REVIEW] * 4 + [State.PROGRESS] * 4 + [State.FREE] * 8
    items = tuple(
        build.deliverable(
            f"D{n}",
            s,
            "acme-marc[bot]",
            title="A title long enough to wrap in the column",
            pull_request=100 + n if s is State.REVIEW else None,
        )
        for n, s in enumerate(states)
    )
    lots = tuple(
        build.lot(
            f"L{n}",
            tuple(i.id for i in items[n * 2 : n * 2 + 2]),
            (f"L{n - 1}",) if n else (),
            name=f"Lot number {n}",
        )
        for n in range(12)
    )
    cycle = build.cycle(
        name="Now", file="cycles/now.md", start=date(2026, 12, 15), end=date(2026, 12, 28), length=13
    )
    project = build.project(url="https://example.org/acme/acme", read_at=datetime(2026, 12, 20, 9, 0))
    return build.page(items, lots, project=project, cycle=cycle, needs=())
