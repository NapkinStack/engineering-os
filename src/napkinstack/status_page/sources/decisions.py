"""Read the decision records, `docs/pdr` and `docs/adr` at the project's root, as rule C10 reads them."""

from __future__ import annotations

import os
import re
from datetime import date
from itertools import takewhile
from pathlib import Path

from napkinstack.fitness.plan import DAY, RECORDS, as_date, read_record, records

from ..model import Decision, Standing, Unread

_NUMBERED = re.compile(r"(\d+)[-_ ]*(.*)")
_TITLE = re.compile(r"^#[ \t]+(?:[AP]DR[- ]?\d+[ \t]*[—–:.-]*[ \t]*)?(\S.*)", re.M | re.I)
_REPLACED_BY = re.compile(r"^[-*\s]*\**Status\**\s*:\**\s*superseded by\W*([AP]DR-\d+)", re.M | re.I)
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
    """Every record, the product's first, and the folders that could not be listed."""
    unread = []
    for folder in RECORDS:
        try:
            os.listdir(root / folder)
        except (FileNotFoundError, NotADirectoryError):
            pass
        except OSError as error:
            unread.append(Unread(folder.as_posix(), error.strerror or "not listed"))
    closed = {item.what for item in unread}
    files = [path for path in records(root) if path.parent.relative_to(root).as_posix() not in closed]
    # By folder as they are named, not by path: the product's decisions come first.
    files.sort(key=lambda path: path.parent.name != RECORDS[0].name)
    return tuple(_read(root, path, today) for path in files), tuple(unread)


def _read(root: Path, path: Path, today: date) -> Decision:
    kind, file = path.parent.name.upper(), path.relative_to(root).as_posix()
    numbered = _NUMBERED.fullmatch(path.stem)
    ident = f"{kind}-{numbered[1]}" if numbered else kind
    named = re.sub(r"[-_]+", " ", numbered[2] if numbered else path.stem).strip() or path.stem
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return Decision(ident, named, file, Standing.UNKNOWN)
    header, criterion, readings = read_record(text)
    title = _TITLE.search(text)
    standing = _STANDINGS.get(header.get("status", "").lower(), Standing.UNKNOWN)
    replaced = _REPLACED_BY.search(text.split("\n## ", 1)[0])
    checked = max((day for _, day in readings), default=None)
    days = [day for said in DAY.findall(criterion or "") if (day := as_date(said))]
    due = min((day for day in days if checked is None or checked < day), default=None)
    if standing is Standing.HOLDS and due is not None and due < today:
        standing = Standing.LATE
    return Decision(
        id=ident,
        title=_plain(title[1]) if title else named,
        file=file,
        standing=standing,
        on=as_date(header.get("date", "")),
        by=replaced[1].upper() if replaced else None,
        due=due,
        checked=checked,
        criterion=_holding(criterion, due) if criterion and due else (),
    )


def _holding(criterion: str, due: date) -> tuple[str, ...]:
    """The paragraph, or the one item, that holds the date; with the list it announces, if any."""
    parts = _APART.split(criterion)
    at = next(at for at, part in enumerate(parts) if f"**{due}**" in part)
    said = [_plain(_MARKER.sub("", parts[at]))]
    if said[0].endswith(":"):
        said += [_plain(_MARKER.sub("", part)) for part in takewhile(_ITEM.match, parts[at + 1:])]
    return tuple(said)


def _plain(text: str) -> str:
    """One line, a link as its words: the page links to the file itself."""
    return " ".join(_LINK.sub(r"\1", text).split())
