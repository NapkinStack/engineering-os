"""The state of each deliverable and lot, the counts and the order: from plain facts, reading nothing.

A fact that could not be read is `None`, and a state that depends on it is `unknown`, never free.
Pull requests are the exception: a forge is optional, so without one, or when it could not be
read, the hold decides between progress and free, and the page says beside it that pull requests were not read.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter

from .model import Deliverable, Lot, LotState, MergeStep, State

APART = {State.DEFERRED, State.DROPPED}  # never counted as delivered, never holding a lot back
DELIVERED = {State.ACCEPTED, State.DONE}
MERGEABLE = DELIVERED | {State.REVIEW}
STARTED = MERGEABLE | {State.PROGRESS}


@dataclass(frozen=True)
class Facts:
    """What is known of one deliverable."""

    verdict: State | None  # accepted, deferred or dropped, as the cycle file says
    delivered: bool | None
    open_pr: bool | None
    held: bool | None


def deliverable_state(facts: Facts) -> State:
    """The first fact that holds decides, unless one that would outweigh it is unread; pull requests
    unread are passed over, as in a project with no forge."""
    if facts.verdict:
        return facts.verdict
    for fact, state in (
        (facts.delivered, State.DONE),
        (facts.open_pr, State.REVIEW),
        (facts.held, State.PROGRESS),
    ):
        if fact is None and state != State.REVIEW:
            return State.UNKNOWN
        if fact:
            return state
    return State.FREE


def count(deliverables: Sequence[Deliverable]) -> dict[State, int]:
    """How many deliverables are in each state, those with none included."""
    return {state: sum(d.state == state for d in deliverables) for state in State}


def depths(lots: Sequence[Lot]) -> dict[str, int]:
    """Each lot's depth in the graph of `after`: 0 when it comes after none."""
    after = {lot.id: lot.after for lot in lots}
    for lot in lots:
        if sum(other.id == lot.id for other in lots) > 1:
            raise ValueError(f"two lots are named {lot.id}: rename one")
        for before in lot.after:
            if before not in after:
                raise ValueError(f"lot {lot.id} comes after {before}, which is not a lot: fix its `after`")
    try:
        order = tuple(TopologicalSorter(after).static_order())
    except CycleError as error:
        loop = ", ".join(error.args[1])
        raise ValueError(
            f"lots come after one another in a loop ({loop}): remove one of these `after`"
        ) from error
    found: dict[str, int] = {}
    for ident in order:
        found[ident] = 1 + max((found[before] for before in after[ident]), default=-1)
    return {ident: found[ident] for ident in after}


def chain(lots: Sequence[Lot], ident: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The ids of every lot before `ident` and of every lot after it, in the lots' order.

    A broken graph has no chain: the map says what is wrong with it.
    """
    try:
        depth = depths(lots)
    except ValueError:
        return (), ()
    ordered = sorted(lots, key=lambda lot: depth[lot.id])
    before, after = {ident}, {ident}
    for lot in reversed(ordered):
        if lot.id in before:
            before.update(lot.after)
    for lot in ordered:
        if after.intersection(lot.after):
            after.add(lot.id)
    return (
        tuple(lot.id for lot in lots if lot.id in before - {ident}),
        tuple(lot.id for lot in lots if lot.id in after - {ident}),
    )


def _checked(
    deliverables: Sequence[Deliverable], lots: Sequence[Lot]
) -> tuple[dict[str, State], dict[str, int]]:
    """Each deliverable's state and each lot's depth, once the lots are known to make sense."""
    of = {d.id: d.state for d in deliverables}
    depth = depths(lots)
    for lot in lots:
        if not lot.deliverables:
            raise ValueError(f"lot {lot.id} has no deliverable: name its deliverables or remove it")
        for ident in lot.deliverables:
            if ident not in of:
                raise ValueError(f"lot {lot.id} names {ident}, which is not a deliverable of the cycle")
    return of, depth


def _delivered(states: list[State]) -> bool | None:
    """Whether a lot is wholly delivered; `None` when what is unread could change the answer."""
    if any(state not in DELIVERED | {State.UNKNOWN} for state in states):
        return False
    return None if State.UNKNOWN in states else True


def lot_states(deliverables: Sequence[Deliverable], lots: Sequence[Lot]) -> dict[str, LotState]:
    of, _ = _checked(deliverables, lots)
    counted = {lot.id: [of[i] for i in lot.deliverables if of[i] not in APART] for lot in lots}
    delivered = {ident: _delivered(states) for ident, states in counted.items()}
    found = {}
    for lot in lots:
        states = counted[lot.id]
        waits_for = () if delivered[lot.id] else tuple(a for a in lot.after if delivered[a] is False)
        if not states:
            dropped = all(of[i] == State.DROPPED for i in lot.deliverables)
            state = State.DROPPED if dropped else State.DEFERRED
        elif State.UNKNOWN in states:
            state = State.UNKNOWN
        elif all(s == State.ACCEPTED for s in states):
            state = State.ACCEPTED
        elif delivered[lot.id]:
            state = State.DONE
        elif all(s in MERGEABLE for s in states):
            state = State.REVIEW
        elif waits_for:
            state = State.WAITING
        elif any(delivered[a] is None for a in lot.after):
            state = State.UNKNOWN
        elif any(s in STARTED for s in states):
            state = State.PROGRESS
        else:
            state = State.FREE
        early = bool(waits_for) and any(s in STARTED for s in states)
        found[lot.id] = LotState(state, waits_for, early)
    return found


def merge_order(deliverables: Sequence[Deliverable], lots: Sequence[Lot]) -> tuple[MergeStep, ...]:
    """The expected order: the open pull requests, then what each lot has still to bring to one.

    Both follow the graph of `after`; at the same depth, by pull request number and by the lots' order.
    """
    of, depth = _checked(deliverables, lots)
    level = {
        i: depth[lot.id] for lot in sorted(lots, key=lambda lot: depth[lot.id]) for i in lot.deliverables
    }
    requests: dict[int, list[str]] = {}
    for d in deliverables:
        if d.state == State.REVIEW:
            if d.pull_request is None:
                raise ValueError(f"{d.id} is in review without a pull request number")
            requests.setdefault(d.pull_request, []).append(d.id)
    opened = sorted(requests, key=lambda n: (max(level.get(i, 0) for i in requests[n]), n))
    steps = [MergeStep(number, None, tuple(requests[number])) for number in opened]
    for lot in sorted(lots, key=lambda lot: depth[lot.id]):
        left = tuple(i for i in lot.deliverables if of[i] not in APART | MERGEABLE)
        if left:
            steps.append(MergeStep(None, lot.id, left))
    return tuple(steps)
