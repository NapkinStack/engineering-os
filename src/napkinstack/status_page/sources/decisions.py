"""Read the decision records, `docs/pdr` and `docs/adr` at the project's root, as rule C10 reads them."""

from __future__ import annotations

import os
import re
from datetime import date
from itertools import takewhile
from pathlib import Path

from napkinstack.fitness.plan import CYCLES, DAY, NUMBERED, RECORDS, as_date, names_cycle, read_record, records

from ..model import Decision, Standing, Unread

# A name that begins with a day has no number.
_NUMBERED = re.compile(r"(?!\d{4}-\d\d-\d\d)(?:[AP]DR[-_ ]*)?(\d+)(?:[-_ ]+(.*))?", re.I)
_BEFORE = re.compile(r"\A\ufeff?(?:---\n.*?\n---\n)?|<!--.*?-->", re.S)  # what may stand before a title
_TITLE = re.compile(r"^#[ \t]+(.+)", re.M)
_OWN_ID = re.compile(r"^[AP]DR[- ]?\d+[\s—–:.-]*", re.I)
_STATUS = re.compile(r"^[-* \t]*+Status\**[ \t]*:\**[ \t]*superseded[ \t]+(in part|partly|partially|by\W*([AP]DR-\d+))", re.M | re.I)
_LINK = re.compile(r"\[([^\]]+)\]\([^)\s]*\)")
# A criterion is read by paragraph, and a list by item.
_APART = re.compile(r"\n[>\s]*\n|\n(?=[>\s]*(?:[-*+]|\d+[.)])\s)")
_ITEM = re.compile(r"[>\s]*(?:[-*+]|\d+[.)])\s")
_MARKER = re.compile(r"^(?:[>\s]|(?:[-*+]|\d+[.)])\s)+", re.M)
_STANDINGS = {
    "accepted": Standing.HOLDS,
    "proposed": Standing.PROPOSED,
    "superseded": Standing.REPLACED,
    "abandoned": Standing.ABANDONED,
}


def read_decisions(root: Path, today: date) -> tuple[tuple[Decision, ...], tuple[Unread, ...]]:
    """Every record, the product's first, and the folders that could not be opened."""
    open_, unread = [], []
    for folder in RECORDS:
        try:
            # One gesture alone misses a case: listed but not entered, or entered but not listed.
            os.listdir(root / folder)
            os.stat(f"{root / folder}{os.sep}.")
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError as error:
            unread.append(Unread(folder.as_posix(), error.strerror or "not opened"))
        else:
            open_.append(folder)
    cycles = sorted(path.stem for path in (root / CYCLES).glob("*.md")) if open_ else []
    files = [path for folder in open_ for path in records(root, (folder,))]
    return tuple(_read(root, path, cycles, today) for path in files), tuple(unread)


def _read(root: Path, path: Path, cycles: list[str], today: date) -> Decision:
    kind, file = path.parent.name.upper(), path.relative_to(root).as_posix()
    numbered = _NUMBERED.fullmatch(path.stem)
    ident = f"{kind}-{numbered[1]}" if numbered else kind
    named = re.sub(r"[-_]+", " ", (numbered[2] or "") if numbered else path.stem).strip() or path.stem
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return Decision(ident, named, file, Standing.UNKNOWN)
    header, criterion, readings = read_record(text)
    criterion = criterion or ""
    title = _TITLE.search(_BEFORE.sub("", text))
    standing = _STANDINGS.get(header.get("status", "").lower(), Standing.UNKNOWN)
    replaced = _STATUS.search(text.split("\n## ", 1)[0])
    if replaced and not replaced[2]:
        standing = Standing.UNKNOWN  # in part: neither in force nor replaced
    _, checked, outcome = max(readings, key=lambda reading: reading[1], default=(None, None, None))
    days = sorted(day for said in DAY.findall(criterion) if (day := as_date(said)))
    due = next((day for day in days if checked is None or checked < day), None)
    if standing is Standing.HOLDS and due is not None and due < today:
        standing = Standing.LATE
    shown = due or (days[-1] if days else None)
    numbers = NUMBERED.search(criterion)
    cycle = next((stem for stem in cycles if names_cycle(criterion, stem)), f"cycle {numbers[1]}" if numbers else None)
    return Decision(
        id=ident,
        title=_plain(_OWN_ID.sub("", title[1])) or named if title else named,
        file=file,
        standing=standing,
        on=as_date(header.get("date", "")),
        by=replaced[2].upper() if replaced and replaced[2] else None,
        due=due,
        checked=checked,
        outcome=outcome,
        cycle=None if days or checked else cycle,
        criterion=_holding(criterion, shown) if shown else (),
    )


def _holding(criterion: str, day: date) -> tuple[str, ...]:
    """The paragraph, or the one item, that holds the date, with the list it announces, if any;
    nothing of a table, whose cells say nothing without their heads."""
    parts = _APART.split(criterion)
    at = next(at for at, part in enumerate(parts) if f"**{day}**" in part)
    if parts[at].lstrip("> \t\n").startswith("|"):
        return ()
    said = [_plain(_MARKER.sub("", parts[at]))]
    if said[0].endswith(":"):
        inside = _depth(parts[at]) if _ITEM.match(parts[at]) else -1
        said += [
            _plain(_MARKER.sub("", part))
            for part in takewhile(lambda part: _ITEM.match(part) and _depth(part) > inside, parts[at + 1:])
        ]
    return tuple(said)


def _depth(part: str) -> int:
    return len(part) - len(part.lstrip())


def _plain(text: str) -> str:
    """One line, a link as its words: the page links to the file itself."""
    return " ".join(_LINK.sub(r"\1", text).split())
