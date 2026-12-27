"""
A cycle's lots (C13, PDR-0033): which deliverables go together in one pull request, as the decider
accepts them. One reader, for `nstack pr-check`, which refuses, and for `nstack plan`, `nstack claim`
and the JSON, which say.

    lots:
      - {id: L1, deliverables: [D1, D2]}
      - {id: L2, deliverables: [D3], after: [L1], alone: "the only one in its module"}

A lot delivers deliverables of ONE module, at most lot_size. Every deliverable with a module is in exactly
one, except deferred or dropped; one of no module may stay out, and goes alone. `alone` says why a lot
of one is not grouped. The lots' `after` and the deliverables' make one order, with no loop.
"""

from __future__ import annotations

import graphlib
import json
import re

import yaml

from napkinstack.fitness import plan
from napkinstack.fitness.manifests import unfilled

KEYS = ("id", "deliverables", "after", "alone")
LOT_ID = re.compile(r"[A-Za-z0-9_-]+")
OUT = {"deferred", "dropped"}  # the states that need no lot, and may stay in theirs
MODEL = "<reason>"
GROUPING = "which go together: .nstack/playbooks/coordination.md, Group a lot"

Problem = tuple[str, str]  # the cause in one sentence, and its Action


def _word(value) -> str:
    """An id as YAML reads it back as the same text: quoted where bare it is a number or a boolean."""
    text = str(value)
    return text if LOT_ID.fullmatch(text) and yaml.safe_load(text) == text else json.dumps(text, ensure_ascii=False)


def line(lot: dict) -> str:
    """A lot as the cycle file writes it, to paste."""
    said = [f"id: {_word(lot['id'])}", f"deliverables: [{', '.join(map(_word, lot['deliverables']))}]"]
    if lot.get("after"):
        said.append(f"after: [{', '.join(map(_word, lot['after']))}]")
    if lot.get("alone") is not None:
        said.append(f"alone: {json.dumps(lot['alone'], ensure_ascii=False)}")
    return f"- {{{', '.join(said)}}}"


def read(data: dict, size: int | None) -> tuple[list[dict] | None, list[Problem]]:
    """The cycle's lots — id, deliverables, after with what the deliverables' own order adds, alone —, or
    None and every problem at once; None and no problem where none is written and none is owed. `size`:
    the project's lot_size; None on a cycle that is over, which today's setting does not judge."""
    listed = data.get("deliverables")
    items = {item["id"]: item for item in (listed if isinstance(listed, list) else [])
             if isinstance(item, dict) and isinstance(item.get("id"), str)}
    homes = {ident: item["module"] if isinstance(item.get("module"), str) else None for ident, item in items.items()}
    owed = [ident for ident, home in homes.items() if home and not plan.one_of(items[ident].get("state"), OUT)]
    written = data.get("lots")
    if written is None:
        return None, [("no lots: which deliverables go together in one pull request is not said",
                       _write_them())] if owed else []
    if not isinstance(written, list):
        return None, [(f"lots {written!r}: expected a list", _write_them())]

    problems: list[Problem] = []
    lots: list[dict] = []
    for index, one in enumerate(written, start=1):
        lots.append(_entry(one, index, homes, size, problems))
    ids = [lot["id"] for lot in lots if lot["id"]]
    for ident in dict.fromkeys(ident for ident in ids if ids.count(ident) > 1):
        problems.append((f"lot {ident}: id used twice", "give one of them another id"))
    for lot in lots:
        if gone := [ref for ref in lot["after"] if ref not in ids]:
            problems.append((f"lot {lot['name']}: after {', '.join(gone)}, and this cycle has no such lot",
                             "correct the id, or remove it: a lot waits for lots of its own cycle"))
    for ident in homes:
        where = [lot["name"] for lot in lots if ident in lot["deliverables"]]
        if len(where) > 1:
            problems.append((f"{ident} is in {' and '.join(where)}", f"keep {ident} in one of them"))
        elif not where and ident in owed:
            free = next(f"L{n}" for n in range(1, len(ids) + len(homes) + 2) if f"L{n}" not in ids)
            ids.append(free)
            problems.append((f"{ident} is in no lot", f"add {ident} to a lot of {homes[ident]}, or, alone and "
                             f"with the reason why: {line({'id': free, 'deliverables': [ident], 'alone': MODEL})}"))
    if problems:
        return None, problems
    waits = _order(lots, items)
    if loop := _loop(waits):
        return None, [loop]
    return [{"id": lot["id"], "deliverables": lot["deliverables"], "after": list(waits[lot["id"]]),
             "alone": lot["alone"]} for lot in lots], []


def _write_them() -> str:
    pair = line({"id": "L1", "deliverables": ["D1", "D2"]})
    single = line({"id": "L2", "deliverables": ["D3"], "alone": MODEL})
    return (f"write lots: in the front matter, one entry per pull request, such as {pair} or {single} — {GROUPING}; "
            "each one's budget: .nstack/handbook/05-workflow.md §4")


def _entry(one, index: int, homes: dict[str, str | None], size: int | None, problems: list[Problem]) -> dict:
    """One entry of `lots` as far as it is readable, its problems added. The line to paste is given only
    where the correction leaves no choice."""
    if not isinstance(one, dict):
        problems.append((f"lot no. {index} {one!r}: expected its id and its deliverables",
                         f"write it as {{id: L{index}, deliverables: […]}}"))
        return {"id": None, "name": f"no. {index}", "deliverables": [], "after": [], "alone": None}
    ident = one.get("id")
    good_id = isinstance(ident, str) and bool(LOT_ID.fullmatch(ident))
    name = str(ident) if good_id else f"no. {index}"
    inside, after, alone = one.get("deliverables"), one.get("after", []), one.get("alone")
    refs = isinstance(inside, list) and bool(inside) and all(isinstance(ref, str) for ref in inside)
    each = list(dict.fromkeys(inside)) if refs else []
    awaited = isinstance(after, list) and all(isinstance(ref, str) for ref in after)
    lot = {"id": ident if good_id else None, "name": name, "deliverables": each,
           "after": list(dict.fromkeys(after)) if awaited else [], "alone": alone}

    def paste(**changes) -> str:
        """The entry with its one correction, when nothing else in it is in doubt."""
        whole = {**{key: one.get(key) for key in KEYS}, "deliverables": each, "after": lot["after"], **changes}
        return f": {line(whole)}" if refs and set(one) <= set(KEYS) and (
            whole["alone"] is None or isinstance(whole["alone"], str)) else ""

    def problem(cause: str, action: str) -> None:
        problems.append((f"lot {name}: {cause}", action))

    if unknown := [str(key) for key in one if key not in KEYS]:
        problem(f"unknown key {', '.join(unknown)}", f"a lot holds {', '.join(KEYS)}: correct the key, or remove it")
    if ident is None:
        problem("id missing", "give it an id nobody else has, such as L1")
    elif isinstance(ident, int) and not isinstance(ident, bool):
        problem(f"id {ident} is a number, and an id is text", f"quote it{paste(id=str(ident))}")
    elif not good_id:
        problem(f"id {ident!r}: not an id", "write it with letters, digits, - and _, quoted if YAML reads it otherwise")
    if not refs:
        problem(f"deliverables {inside!r}: expected a list of at least one deliverable of this cycle",
                "write them by their ids, at least one, or remove the lot")
        return lot
    if gone := [ref for ref in each if ref not in homes]:
        problem(f"{', '.join(gone)}: this cycle has no such deliverable", "correct the id, or remove it")
    if twice := [ref for ref in each if inside.count(ref) > 1]:
        problem(f"{', '.join(twice)} listed twice", f"list it once{paste()}")
    known = [ref for ref in each if ref in homes]
    modules = sorted({homes[ref] for ref in known if homes[ref]})
    if len(modules) > 1:
        problem(f"two modules or more, {', '.join(modules)}: one pull request changes one module", "write one lot per module")
    if len(each) > 1 and (bare := [ref for ref in known if not homes[ref]]):
        problem(f"{', '.join(bare)}, of no module, with others", f"take {', '.join(bare)} out: it goes on its own, "
                "in no lot or alone in one")
    if size is not None and len(each) > size:
        problem(f"{len(each)} deliverables, and the project's lot_size is {size}", f"split it within lot_size — {GROUPING}")
    if not awaited:
        single = [after] if isinstance(after, str) and LOT_ID.fullmatch(after) else None
        problem(f"after {after!r}: expected a list of lots", f"write a list{paste(after=single) if single else ', such as after: [L1]'}")
    if len(each) > 1:
        if alone is not None:
            problem(f"alone on a lot of {len(each)}: it says why a lot of one is not grouped", f"remove it{paste(alone=None)}")
    elif alone is None or isinstance(alone, str) and unfilled(alone):
        problem("one deliverable, and no alone: the reason why nothing goes with it", f"write the reason in alone"
                f"{paste(alone=MODEL)}, or group it — {GROUPING}")
    elif not isinstance(alone, str) or not alone.strip().isprintable():
        problem(f"alone {alone!r}: expected a reason", "write it as text, on one line")
    return lot


def _order(lots: list[dict], items: dict[str, dict]) -> dict[str, dict[str, str]]:
    """What each lot waits for, and where that comes from: its own `after` first, then what its deliverables'
    `after` impose — through a deliverable in no lot too, whose own wait still holds."""
    home = {ident: lot["id"] for lot in lots for ident in lot["deliverables"]}
    waits: dict[str, dict[str, str]] = {}
    for lot in lots:
        mine = waits[lot["id"]] = {ref: f"lot {lot['id']} is after {ref}" for ref in lot["after"]}
        for ident in lot["deliverables"]:
            ahead, seen = [(ref, "") for ref in plan.after(items[ident])], set()
            while ahead:
                ref, through = ahead.pop(0)
                if ref in seen or ref not in items:
                    continue
                seen.add(ref)
                if ref not in home:
                    ahead += [(far, through or f", through {ref}") for far in plan.after(items[ref])]
                elif home[ref] != lot["id"]:
                    mine.setdefault(home[ref], f"{ident} is after {ref}{through}")
    return waits


def _loop(waits: dict[str, dict[str, str]]) -> Problem | None:
    try:
        graphlib.TopologicalSorter(waits).prepare()
    except graphlib.CycleError as error:
        round_ = list(reversed(error.args[1]))  # each one waits for the next
        causes = [waits[one][other] for one, other in zip(round_, round_[1:])]
        return (f"the lots wait in a loop: {' → '.join(round_)} ({'; '.join(causes)})",
                "remove the wait that is not one, or group the deliverables otherwise")
    return None


def mates(lots: list[dict] | None, ident: str) -> tuple[str, list[str]] | None:
    """The lot of a deliverable and the others in it; None when it is in none, or the lots are not read."""
    return next(((lot["id"], [one for one in lot["deliverables"] if one != ident])
                 for lot in lots or [] if ident in lot["deliverables"]), None)


def of_cycle(root, data: dict) -> tuple[list[dict] | None, list[Problem]]:
    """`read`, with the project's lot_size — not on a cycle that is over."""
    from napkinstack import pull_request

    return read(data, None if plan.one_of(data.get("status"), plan.OUTCOMES) else pull_request.lot_size(root)[0])
