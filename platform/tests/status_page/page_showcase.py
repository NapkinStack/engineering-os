"""Three pages that show every part of the page: what `test_browser_look.py` and `test_page_sheet.py` read."""

from dataclasses import replace
from datetime import date, datetime

import page_builders as build

from napkinstack.status_page.model import (
    Budget,
    Decision,
    Flow,
    Ledger,
    Need,
    Over,
    OverBudget,
    Page,
    Repeated,
    Scattered,
    Standing,
    State,
    Tokens,
    Unread,
    Verdict,
    Versions,
)

LONG = "Meetings, notes and everything that follows them across the whole team and its guests"
NEED = "D1 \u2014 decider: "
ACME = build.project(url="https://example.org/acme/acme", commit="abcdef0", read_at=datetime(2026, 12, 20, 9))
CYCLE = build.cycle(
    number=4, name="Now", file="c/4.md", start=date(2026, 12, 15), end=date(2026, 12, 29), day=6, length=14
)
# The state of the one deliverable of each lot; the lot `waiting` comes after `free`.
STATES = [state for state in State if state is not State.WAITING]


def decisions() -> tuple[Decision, ...]:
    """Every standing, both kinds, an empty run of weeks, and one without a date."""
    return (
        build.decision(1, on=date(2026, 9, 1)),
        build.decision(2, "pdr", on=date(2026, 11, 2), standing=Standing.LATE, due=date(2026, 12, 1),
                       criterion=("By **2026-12-01**, `one` of them:", "a", "b")),
        build.decision(3, "pdr", on=date(2026, 11, 3), standing=Standing.PROPOSED, title=LONG),
        build.decision(4, on=date(2026, 11, 17), standing=Standing.REPLACED, by="ADR-0007"),
        build.decision(5, on=date(2026, 11, 18), standing=Standing.ABANDONED),
        build.decision(6, on=date(2026, 12, 2), standing=Standing.UNKNOWN),
        build.decision(8, on=None),
        build.decision(7, on=date(2026, 12, 10), due=date(2026, 12, 30), criterion=("By **2026-12-30**, all.",)),
    )


def versions() -> Versions:
    """A project two versions behind this machine, and a text with each part the CHANGELOG has."""
    text = "A word, **bold with `code`**.\n\n- One\n- Two\n\n```bash\nnstack update\n```"
    return build.versions("v1.5.0", "v1.7.0", releases=(
        build.release(7, engine=text, project="One file.", migration="Nothing."),
        *(build.release(no, lead=LONG * 3) for no in range(6, -1, -1)),
    ))


def full() -> Page:
    """Every state on a card, a row, a thread and a segment; needs of each kind; past cycles; the flow."""
    items = [
        build.deliverable(
            f"D{no}",
            state,
            {State.REVIEW: "acme-a-very-long-name[bot]", State.PROGRESS: "acme-nell[bot]"}.get(state),
            title=LONG if state is State.REVIEW else f"Title {no}",
            pull_request=100 + no if state is State.REVIEW else None,
            criteria=("A criterion", None),
        )
        for no, state in enumerate(STATES, 1)
    ]
    lots = [
        build.lot(state.value, (item.id,), name=LONG if state is State.REVIEW else state.value.title())
        for state, item in zip(STATES, items, strict=True)
    ]
    mixed = [
        build.deliverable(f"D{40 + no}", state, pull_request=140 if state is State.REVIEW else None)
        for no, state in enumerate(STATES)
    ]
    large = [build.deliverable(f"D{60 + no}", State.DONE if no < 10 else State.FREE) for no in range(15)]
    asked = [build.deliverable(f"D{80 + no}", State.REVIEW, "zoe", pull_request=180 + no) for no in range(6)]
    late = [
        build.deliverable("D20", title="Held back"),
        build.deliverable("D21", State.PROGRESS, "acme-nell[bot]", title="Early", after=("D20",)),
        build.deliverable("D22", title="Far"),
    ]
    lots += [
        build.lot("W", ("D20", "D21"), ("free", "done"), name="Waiting"),
        build.lot("F", ("D22",), ("W", "done", "accepted"), name=""),
        *(
            build.lot(name[0], (item.id for item in held), name=name)
            for name, held in (("Mixed", mixed), ("Large", large), ("Requests", asked))
        ),
    ]
    items += [*late, build.deliverable("D30", title="In no lot"), *mixed, *large, *asked]
    needs = (
        Need(NEED + "Set the secret"),
        Need(NEED + "Name it"),
        Need("Read this. " * 40),
        Need("Approve one"),
        Need("Approve two"),
    )
    past = tuple(
        build.past_cycle(
            no,
            start=date(2026, no, 1),
            end=date(2026, no, 9),
            counts={State.DONE: 4 * no, State.DEFERRED: 2, State.FREE: 1, State.UNKNOWN: 1},
        )
        for no in (1, 2, 3)
    )
    dates = {"first": date(2026, 12, 15), "last": date(2026, 12, 18), "holders": ("ann",)}
    threads = [build.thread(item.id, state=item.state, **dates) for item in items[:8]]
    lanes = (
        build.lane("ann", (one.deliverable for one in threads), held=2, delivered=1),
        build.lane("zoe", ("D22",), held=1),
    )
    ledger = Ledger("Now", CYCLE.start, CYCLE.last, True, 20, 12, 0,
                    (Tokens("model-a", 40, 30, 20, 10), Tokens("model-b", 4, 3, 2, 1)), ())
    flow = Flow(
        "Now",
        CYCLE.start,
        CYCLE.last,
        True,
        (
            Verdict(
                "repeated-checks",
                3,
                tuple(Repeated(no, (True, False, None), ()) for no in range(101, 108)),
                (),
            ),
            Verdict("scattered-deliverable", 4, (Scattered("D1", (101, 102, 103, 104)),), ()),
            Verdict(
                "budget-out-of-step",
                1,
                (OverBudget((Over(102, "abcdef0", Budget(900, 400, 9, 20)),), 3),),
                (),
            ),
            Verdict("repeated-checks", 3, None, (Unread("forge", "not read"),)),
        ),
    )
    return build.page(
        items,
        lots,
        project=ACME,
        cycle=CYCLE,
        needs=needs,
        checks_passed=True,
        past=past,
        unread=(Unread("issues", "not read"),),
        work=build.work(lanes, (*threads, build.thread("D22", holders=("zoe",)))),
        flow=flow,
        ledger=ledger,
        decisions=decisions(),
        versions=versions(),
    )


def board() -> Page:
    """The same deliverables without a lot, nothing needed, no version recorded: the board of the states."""
    return replace(full(), lots=(), needs=(), versions=build.versions(None))


def finished() -> Page:
    """Everything is delivered."""
    items = tuple(build.deliverable(f"D{no}", State.DONE) for no in range(1, 31))
    return build.page(
        items, (build.lot("A", (item.id for item in items)),), project=ACME, cycle=CYCLE, needs=(),
        versions=build.versions(),
    )


def sizes() -> Page:
    """A lot of 24 for each share of it delivered, from 1 to 11 twelfths."""
    held = [
        [build.deliverable(f"D{share}-{no}", "done" if no < 2 * share else "free") for no in range(24)]
        for share in range(1, 12)
    ]
    lots = [build.lot(f"L{share}", (item.id for item in items)) for share, items in enumerate(held, 1)]
    return build.page([item for items in held for item in items], lots, project=ACME)


def one(state: State) -> Page:
    """One lot of one deliverable, the first to merge."""
    return build.page(
        (build.deliverable("D1", state),), (build.lot("A", ("D1",)),), project=ACME, cycle=CYCLE
    )


def every_page() -> list[Page]:
    alone = [one(state) for state in (State.PROGRESS, State.FREE, State.UNKNOWN)]
    here = build.page(project=build.project(), decisions=(build.decision(),),
                      versions=build.versions(None))  # no web address
    return [full(), board(), finished(), sizes(), *alone, here]
