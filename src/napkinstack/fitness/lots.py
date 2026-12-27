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
    try:
        bare = bool(LOT_ID.fullmatch(text)) and yaml.safe_load(text) == text
    except (ValueError, yaml.YAMLError):  # 2026-99-99: YAML builds the date, and Python refuses it
        bare = False
    return text if bare else json.dumps(text, ensure_ascii=False)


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

    problems: list[Problem] = []  # what is wrong between the lots; each entry holds its own
    lots = [_entry(one, index, homes, size) for index, one in enumerate(written, start=1)]
    ids = [lot["id"] for lot in lots if lot["id"]]
    for ident in dict.fromkeys(ident for ident in ids if ids.count(ident) > 1):
        problems.append((f"lot {ident}: id used twice", "give one of them another id"))
        for lot in lots:
            lot["doubt"] |= lot["id"] == ident
    for lot in lots:
        if gone := [ref for ref in lot["after"] if ref not in ids]:
            lot["doubt"] = True
            problems.append((f"lot {lot['name']}: after {', '.join(gone)}, and this cycle has no such lot",
                             "correct the id, or remove it: a lot waits for lots of its own cycle"))
    for ident in homes:
        where = [lot for lot in lots if ident in lot["deliverables"]]
        if len(where) > 1:
            for lot in where:
                lot["doubt"] = True
            problems.append((f"{ident} is in {' and '.join(lot['name'] for lot in where)}", f"keep {ident} in one of them"))
        elif not where and ident in owed:
            free = next(f"L{n}" for n in range(1, len(ids) + len(homes) + 2) if f"L{n}" not in ids)
            ids.append(free)
            problems.append((f"{ident} is in no lot", f"add {ident} to a lot of {homes[ident]}, or, alone and "
                             f"with the reason why: {line({'id': free, 'deliverables': [ident], 'alone': MODEL})}"))
    if problems := [one for lot in lots for one in _said(lot)] + problems:
        return None, problems
    waits = _order(lots, items)
    if loop := _loop(waits):
        return None, [loop]
    return [{"id": lot["id"], "deliverables": lot["deliverables"], "after": list(waits[lot["id"]]),
             "alone": lot["alone"]} for lot in lots], []


def _write_them() -> str:
    first, second, third = (f"D{number}" for number in (1, 2, 3))  # examples, and no rule's code
    pair = line({"id": "L1", "deliverables": [first, second]})
    single = line({"id": "L2", "deliverables": [third], "alone": MODEL})
    return (f"write lots: in the front matter, one entry per pull request, such as {pair} or {single} — {GROUPING}; "
            "each one's budget: .nstack/handbook/05-workflow.md §4")


def _entry(one, index: int, homes: dict[str, str | None], size: int | None) -> dict:
    """One entry of `lots` as far as it is readable, with what is wrong in it."""
    if not isinstance(one, dict):
        return {"id": None, "name": f"no. {index}", "deliverables": [], "after": [], "alone": None, "forced": {}, "doubt": True,
                "found": [(f"lot no. {index} {one!r}: expected its id and its deliverables",
                           f"write it as {{id: L{index}, deliverables: […]}}", "", False)]}
    ident = one.get("id")
    number = isinstance(ident, int) and not isinstance(ident, bool)
    good_id = isinstance(ident, str) and bool(LOT_ID.fullmatch(ident))
    name = str(ident) if good_id else f"no. {index}"
    inside, after, alone = one.get("deliverables"), one.get("after", []), one.get("alone")
    refs = isinstance(inside, list) and bool(inside) and all(isinstance(ref, str) for ref in inside)
    each = list(dict.fromkeys(inside)) if refs else []
    awaited = isinstance(after, list) and all(isinstance(ref, str) for ref in after)
    # `forced`: the corrections that leave no choice, all in the one line to paste; `doubt`: something else is wrong
    lot = {"id": ident if good_id else str(ident) if number else None, "name": name, "deliverables": each,
           "after": list(dict.fromkeys(after)) if awaited else [], "alone": alone, "forced": {}, "doubt": False, "found": []}

    def problem(cause: str, action: str, then: str = "", **forced) -> None:
        lot["found"].append((f"lot {name}: {cause}", action, then, bool(forced)))
        lot["forced"].update(forced)
        lot["doubt"] |= not forced

    if unknown := [str(key) for key in one if key not in KEYS]:
        problem(f"unknown key {', '.join(unknown)}", f"a lot holds {', '.join(KEYS)}: correct the key, or remove it")
    if ident is None:
        problem("id missing", "give it an id nobody else has, such as L1")
    elif number:
        problem(f"id {ident} is a number, and an id is text", "quote it", id=str(ident))
    elif not good_id:
        problem(f"id {ident!r}: not an id", "write it with letters, digits, - and _, quoted if YAML reads it otherwise")
    if not refs:
        problem(f"deliverables {inside!r}: expected a list of at least one deliverable of this cycle",
                "write them by their ids, at least one, or remove the lot")
        return lot
    if gone := [ref for ref in each if ref not in homes]:
        problem(f"{', '.join(gone)}: this cycle has no such deliverable", "correct the id, or remove it")
    if twice := [ref for ref in each if inside.count(ref) > 1]:
        problem(f"{', '.join(twice)} listed twice", "list it once", deliverables=each)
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
        if isinstance(after, str) and LOT_ID.fullmatch(after):
            lot["after"] = [after]
            problem(f"after {after!r}: expected a list of lots", "write a list", after=[after])
        else:
            problem(f"after {after!r}: expected a list of lots", "write a list, such as after: [L1]")
    if len(each) > 1:
        if alone is not None:
            problem(f"alone on a lot of {len(each)}: it says why a lot of one is not grouped", "remove it", alone=None)
    elif alone is None or isinstance(alone, str) and unfilled(alone):
        problem("one deliverable, and no alone: the reason why nothing goes with it", "write the reason in alone",
                f", or group it — {GROUPING}", alone=MODEL)
    elif not isinstance(alone, str) or len(alone.strip().splitlines()) != 1:
        problem(f"alone {alone!r}: expected a reason", "write it as text, on one line")
    return lot


def _said(lot: dict) -> list[Problem]:
    """An entry's own problems. The line to paste comes once, on the first correction it carries, and only
    when nothing is left in doubt: pasted, the entry is right but for the words of its reason."""
    given = "" if lot["doubt"] or not lot["forced"] else f": {line({**lot, **lot['forced']})}"
    said = []
    for cause, action, then, forced in lot["found"]:
        said.append((cause, action + (given if forced else "") + then))
        given = "" if forced else given
    return said


def _order(lots: list[dict], items: dict[str, dict]) -> dict[str, dict[str, str]]:
    """What each lot waits for, and where that comes from: its own `after` first, then what its deliverables'
    `after` impose — through a deliverable in no lot too, whose own wait still holds; one that comes back
    to the lot it left is a wait of the lot for itself."""
    home = {ident: lot["id"] for lot in lots for ident in lot["deliverables"]}
    waits: dict[str, dict[str, str]] = {}
    for lot in lots:
        mine = waits[lot["id"]] = {ref: f"lot {lot['id']} is after {ref}" for ref in lot["after"]}
        for ident in lot["deliverables"]:
            ahead, seen = [(ref, "") for ref in plan.after(items[ident])], set()
            while ahead:
                ref, through = ahead.pop(0)
                if (ref, bool(through)) in seen or ref not in items:
                    continue
                seen.add((ref, bool(through)))  # waited for directly and through another: each says its own
                if ref not in home:
                    ahead += [(far, through or f", through {ref}") for far in plan.after(items[ref])]
                elif home[ref] != lot["id"] or through:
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
