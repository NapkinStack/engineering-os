"""Read `nstack plan --json` (schema 1) text. Pure: runs no command."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from ..model import Need, Unread
from .checks import fail, mapping, optional_string, required, string, strings
from .plan_cycles import Cycle, read_cycles

_SOURCE = "nstack plan --json"
_ELSEWHERE = " is open on the default branch, not in this checkout"
_REFUSED = ("is unreadable", "has a status nstack does not know")  # what `plan_cycles` says of a cycle's file


@dataclass(frozen=True)
class Hold:
    id: str
    state: str
    person: str | None
    agents: tuple[str, ...]
    merges: tuple[int, ...] | None  # None when nstack could not read them
    since: datetime | None = None
    last_worked: datetime | None = None
    sessions: tuple[str, ...] = ()


@dataclass(frozen=True)
class Plan:
    cycle: str | None
    cycles: tuple[Cycle, ...]  # every cycle of the plan, open or past
    needs: tuple[Need, ...] | None
    holds: tuple[Hold, ...] | None
    checks_passed: bool
    unread: tuple[Unread, ...]
    stage: str | None = None


_USER_INFO = re.compile(r"//\S*@")
# An absolute path of this machine, or a file:// address: to the closing quote or bracket when it
# follows an opening one, else to the next space. Never a part of a web address or a relative path.
# Known limit: a path with a space, neither quoted nor in brackets, is cut at the space.
_START = r"(?:file:(?://[^/\s]*)?(?=/)|~(?=/)|[A-Za-z]:(?=[/\\]))?[/\\]"
_LOCAL_PATH = re.compile(rf"""(?<=['"(]){_START}[^'"()\n]+(?=['")])|(?<![\w/\\:.~@*}}>\])-]){_START}[^\s'"()]*[^\s'"().,:;]""")


def shareable(text: str) -> str:
    """nstack's own sentence without what a shared page must not carry: the user info
    (`user:password@`) of an address, well formed or broken, and this machine's paths."""
    return _LOCAL_PATH.sub("a local path", _USER_INFO.sub("//", text))


_STAGE_VALUES = ("framed", "unframed", "unreadable")


def _stage(data: dict[str, Any]) -> str | None:
    """The stage nstack writes; any value we do not know is read as absent."""
    raw = data.get("stage")
    return raw if isinstance(raw, str) and raw in _STAGE_VALUES else None


def _needs(data: dict[str, Any]) -> tuple[tuple[Need, ...] | None, Unread | None]:
    unknown = data.get("needs_you_unknown")
    if isinstance(unknown, str):
        return None, Unread(what="needs", reason=shareable(unknown))
    if unknown is not None:
        raise fail(_SOURCE, "field needs_you_unknown is not a string or null")
    raw = data["needs_you"]
    if raw is None:
        # An unframed project has no needs and no reason: nothing failed, the page says so.
        if data.get("stage") == "unframed":
            return None, None
        return None, Unread(what="needs", reason="nstack gave no reason")
    return tuple(Need(text=item) for item in strings(raw, "needs_you", _SOURCE)), None


def _checks_passed(data: dict[str, Any]) -> bool:
    obj = mapping(data["checks"], "checks", _SOURCE)
    passed = required(obj, "passed", _SOURCE, owner="checks")
    if not isinstance(passed, bool):
        raise fail(_SOURCE, "field checks passed is not a boolean")
    return passed


def _cycle(data: dict[str, Any]) -> str | None:
    raw = data["cycle"]
    if raw is None:
        return None
    obj = mapping(raw, "cycle", _SOURCE)
    return string(required(obj, "name", _SOURCE, owner="cycle"), "cycle name", _SOURCE)


def _merges(entry: Any) -> tuple[int, ...] | None:
    """The `merges` of one deliverable: pull request numbers, in order, without the nulls."""
    if "merges" not in entry:
        return ()
    raw = entry["merges"]
    if raw is None:  # nstack says it could not read them, as in a shallow clone
        return None
    if not isinstance(raw, list):
        raise fail(_SOURCE, "field deliverable merges is not a list")
    numbers: list[int] = []
    for item in raw:
        obj = mapping(item, "deliverable merge", _SOURCE)
        number = required(obj, "pull_request", _SOURCE, owner="deliverable merge")
        if number is None:
            continue
        if type(number) is not int:
            raise fail(_SOURCE, "field deliverable merge pull_request is not an integer or null")
        numbers.append(number)
    return tuple(numbers)


def _time(value: Any) -> datetime | None:
    """A time nstack writes in UTC; absent or unreadable, it costs that time alone."""
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return None
    return moment if moment.tzinfo else None


def _hold(entry: Any) -> Hold:
    obj = mapping(entry, "deliverable", _SOURCE)
    return Hold(
        id=string(required(obj, "id", _SOURCE, owner="deliverable"), "deliverable id", _SOURCE),
        state=string(required(obj, "state", _SOURCE, owner="deliverable"), "deliverable state", _SOURCE),
        person=optional_string(obj.get("person"), "deliverable person", _SOURCE),
        agents=strings(obj.get("agents", []), "deliverable agents", _SOURCE),
        merges=_merges(obj),
        since=_time(obj.get("since")),
        last_worked=_time(obj.get("last_worked")),
        sessions=strings(obj.get("sessions", []), "deliverable sessions", _SOURCE),
    )


def _holds(data: dict[str, Any], named: str | None) -> tuple[tuple[Hold, ...] | None, tuple[Unread, ...]]:
    """The holds of `named`, the cycle this checkout has open. nstack reads them for the default
    branch's cycle: of another one, the same identifiers are other deliverables, so none is kept."""
    raw = data["holds"]
    if raw is None:
        return None, ()
    obj = mapping(raw, "holds", _SOURCE)
    unknown = obj.get("unread")
    if isinstance(unknown, str):
        return None, (Unread(what="holds", reason=shareable(unknown)),)
    if unknown is not None:
        raise fail(_SOURCE, "field holds.unread is not a string or null")
    differs = obj.get("differs")
    if differs is not None and not isinstance(differs, str):
        raise fail(_SOURCE, "field holds.differs is not a string or null")
    held = optional_string(obj.get("cycle"), "holds.cycle", _SOURCE)
    if held is not None and held != named:
        if named is None:
            return None, (Unread(what="cycle", reason=f"cycle {held}{_ELSEWHERE}"),)
        return None, (Unread(what="holds", reason=f"they follow cycle {held} of the default branch, this checkout has {named}"),)
    deliverables = required(obj, "deliverables", _SOURCE, owner="holds")
    if not isinstance(deliverables, list):
        raise fail(_SOURCE, "holds.deliverables is not a list")
    holds = tuple(_hold(entry) for entry in deliverables)
    # A differing checkout is a warning: the lines are read on the default branch,
    # they stay true. Only `unread` means nothing was read.
    unread = [Unread(what="holds", reason=shareable(differs))] if differs else []
    if any(hold.merges is None for hold in holds):
        unread.append(Unread(what="merges", reason="nstack could not read them"))
    return holds, tuple(unread)


def read_plan(text: str) -> Plan:
    """Read `nstack plan --json` (schema 1) text; pure, runs no command."""
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as exc:
        raise fail(_SOURCE, f"invalid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise fail(_SOURCE, "root is not an object")
    if data.get("schema") != 1 or isinstance(data.get("schema"), bool):
        raise fail(_SOURCE, "schema is not 1")
    for key in ("needs_you", "cycle", "holds", "checks"):
        required(data, key, _SOURCE)
    needs, needs_unread = _needs(data)
    named = _cycle(data)
    holds, holds_unread = _holds(data, named)
    cycles, cycles_unread = read_cycles(data.get("cycles"), named)
    # The cycle open on the default branch has its file here, said unreadable: once is enough.
    refused = {item.reason for item in cycles_unread if item.what == "cycle"}
    holds_unread = tuple(
        item for item in holds_unread
        if item.what != "cycle" or refused.isdisjoint(f"{item.reason.removesuffix(_ELSEWHERE)} {why}" for why in _REFUSED)
    )
    # The plan names a cycle the list does not carry, and nothing said it yet.
    said = any(item.what == "cycle" for item in cycles_unread)
    if named is not None and not said and not any(item.name == named for item in cycles):
        cycles_unread = (*cycles_unread, Unread(what="cycle", reason=f"cycle {named} is not in the plan"))
    unread = tuple(item for item in (needs_unread, *holds_unread, *cycles_unread) if item is not None)
    return Plan(
        cycle=named,
        cycles=cycles,
        needs=needs,
        holds=holds,
        checks_passed=_checks_passed(data),
        unread=unread,
        stage=_stage(data),
    )
