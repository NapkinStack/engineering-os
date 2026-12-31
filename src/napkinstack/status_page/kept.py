"""What a source said last stays when it stops answering. Pure."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from .model import Unread
from .read import ForgeAnswer, PlanAnswer
from .sources.forge import MERGED
from .sources.plan import Plan

# The forge's three answers, by the name a problem of theirs bears.
PARTS = {"open pull requests": "open", MERGED: "merged", "issues": "issues"}

Late = tuple[Unread, ...]


def keep_plan(before: PlanAnswer, now: PlanAnswer) -> tuple[PlanAnswer, Late]:
    """The plan to show, and why it is the one of before when it is."""
    old, plan = before[0], now[0]
    if old is None:
        return now, ()
    if plan is None:
        return (old, None), (now[1],) if now[1] is not None else ()
    if old.cycle != plan.cycle:
        return now, ()
    # The command answered, but could not read a part itself.
    kept: dict[str, Any] = {
        part: getattr(old, part)
        for part in ("needs", "holds")
        if getattr(plan, part) is None and getattr(old, part) is not None and _says(plan, part)
    }
    if current(plan) is None and current(old) is not None:
        kept["cycles"] = old.cycles
    lost = {"cycle" if part == "cycles" else part for part in kept}
    late = "; ".join(f"{item.what}: {item.reason}" for item in plan.unread if item.what in lost)
    rest = tuple(item for item in plan.unread if item.what not in lost)
    return (replace(plan, **kept, unread=rest), None), (Unread("plan", late),) if late else ()


def _says(plan: Plan, part: str) -> bool:
    return any(item.what == part for item in plan.unread)


def current(plan: Plan | None) -> str | None:
    """The cycle open now, when the plan could read it."""
    return plan.cycle if plan and any(cycle.name == plan.cycle for cycle in plan.cycles) else None


def keep_forge(before: ForgeAnswer, now: ForgeAnswer) -> tuple[ForgeAnswer, Late]:
    """The same for each part of the forge's answer, both about the same cycle."""
    late = [item for item in now.merged_unread if before.merged is not None]
    forge = now.forge
    if forge is not None and before.forge is not None:
        of = {item.what: item for item in forge.unread}
        kept = {
            part: getattr(before.forge, part)
            for what, part in PARTS.items()
            if what in of and getattr(before.forge, part) is not None
        }
        late = [of[what] for what, part in PARTS.items() if part in kept]
        rest = tuple(item for item in forge.unread if item not in late)
        forge = replace(forge, **kept, unread=rest)
    if any(item.what == MERGED for item in late):
        return ForgeAnswer(forge, before.merged), tuple(late)
    return replace(now, forge=forge), tuple(late)


def answered(answer: ForgeAnswer) -> tuple[str, ...]:
    """The parts that hold something to show."""
    if answer.forge is None:
        return (MERGED,) if answer.merged is not None else ()
    return tuple(what for what, part in PARTS.items() if getattr(answer.forge, part) is not None)
