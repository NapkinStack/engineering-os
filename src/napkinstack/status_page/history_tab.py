"""The History tab: the past cycles stand on one shelf, a pile of sheets per cycle.

The rules are the spec's "History: the shelf". Pure: a model in, HTML out.
Every text read is escaped, and no inline style is written: the page's policy
refuses one, so each pile is an SVG whose sheets are placed by attributes and
painted by the sheet's classes.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from html import escape

from .dates import day_label, plural
from .flow import flow
from .marks import marks
from .model import Cycle, Page, PastCycle, Project, State
from .pen import underline
from .state import DELIVERED

# A sheet of 5px and a gap of 1.5px. Over `_SHRINK_AFTER` sheets in one pile,
# every sheet and gap shrinks by one ratio so the tallest pile is `_TALL` high.
_SHEET = 5.0
_GAP = 1.5
_WIDE = 28
_TALL = 260
_SHRINK_AFTER = 40
_THIN = 2.0  # a sheet under it is no longer drawn: one block per kind
_PILES = 20  # past cycles on the shelf; the table holds them all

# The kinds of sheet, bottom to top: its class and its word. The last is shown only when it has a sheet.
_KINDS = (("d", "Delivered"), ("r", "Deferred"), ("o", "Other"), ("u", "Not read"))

_Kinds = tuple[tuple[str, str], ...]
_SOURCES = {"plan", "cycle", "past cycles"}  # what past cycles come from

_HATCH = "shelf-hatch"  # the id of the deferred sheets' pattern, once in the page


@dataclass(frozen=True)
class _Pile:
    """One cycle as sheets of each kind."""

    number: int
    name: str
    delivered: int
    deferred: int
    other: int
    unread: int = 0
    live: bool = False

    @property
    def counts(self) -> tuple[int, int, int, int]:
        return self.delivered, self.deferred, self.other, self.unread

    @property
    def said(self) -> str:
        """ "32 delivered, 2 deferred"; a kind with no sheet is not said."""
        parts = [f"{n} {word.lower()}" for n, (_, word) in zip(self.counts, _KINDS, strict=True) if n]
        return ", ".join(parts) or "no deliverable"


@dataclass(frozen=True)
class _Entry:
    """One cycle as its label card and its row of the table say it."""

    pile: _Pile
    file: str
    dates: str
    days: int
    outcome: str | None = None


def history_tab(page: Page) -> str:
    """The shelf, one label card per pile and the table of every cycle. With no
    past cycle, one line says so; a current cycle still shows. Then what the rules found."""
    past = sorted(page.past, key=lambda cycle: cycle.number)
    spans = [(cycle.start, _last_day(cycle)) for cycle in past]
    if page.cycle is not None:
        spans.append((page.cycle.start, page.cycle.end))
    year = len({day.year for span in spans for day in span}) > 1
    entries = [_past_entry(cycle, year) for cycle in past]
    shelved = entries[-_PILES:]
    if page.cycle is not None:
        live = _live_entry(page.cycle, page, year)
        entries.append(live)
        shelved.append(live)
    parts = [_missing(page)]
    if shelved:
        piles = [entry.pile for entry in shelved]
        kinds = _KINDS if any(pile.unread for pile in piles) else _KINDS[:-1]
        parts.append(_legend(kinds))
        parts.append(_shelf(piles))
        # The last closed cycle's card is the one seen; the script shows the others.
        seen = len(shelved) - (2 if page.cycle is not None else 1) if past else None
        parts.extend(_label(entry, page.project, at != seen) for at, entry in enumerate(shelved))
        parts.append(_table(entries, kinds))
    parts.append(flow(page))
    return "".join(parts)


def _missing(page: Page) -> str:
    """No past cycle is said only when the plan was read whole."""
    unread = {item.what for item in page.unread}
    if page.past:
        if "past cycles" not in unread:
            return ""
        return '<p class="note">Some past cycles could not be read. The Guide says why.</p>'
    if unread & _SOURCES or page.stage == "unreadable":
        return '<p class="unread">The past cycles could not be read. The Guide says why.</p>'
    return "<p>No past cycles.</p>"


def _pile(number: int, name: str, states: Iterable[tuple[State, int]], live: bool) -> _Pile:
    """A state not read is said for the open cycle; in a past one, `unknown` is a deliverable the
    cycle's file closed with no verdict, which is one of the others."""
    delivered = deferred = other = unread = 0
    for state, count in states:
        if state in DELIVERED:
            delivered += count
        elif state is State.DEFERRED:
            deferred += count
        elif live and state is State.UNKNOWN:
            unread += count
        else:
            other += count
    return _Pile(number, name, delivered, deferred, other, unread, live)


def _past_entry(cycle: PastCycle, year: bool) -> _Entry:
    pile = _pile(cycle.number, cycle.name, cycle.counts.items(), live=False)
    dates = _dates(cycle.start, _last_day(cycle), year)
    return _Entry(pile, cycle.file, dates, _length(cycle), cycle.outcome)


def _live_entry(cycle: Cycle, page: Page, year: bool) -> _Entry:
    """The current cycle: its planned dates, its pile counted from its deliverables."""
    states = ((item.state, 1) for item in page.deliverables)
    pile = _pile(cycle.number, cycle.name, states, live=True)
    return _Entry(pile, cycle.file, _dates(cycle.start, cycle.end, year), cycle.length)


def _legend(kinds: _Kinds) -> str:
    """The words, each beside a sheet, and the one hatching pattern."""
    keys = "".join(
        '<li><svg class="sheets" aria-hidden="true" width="28" height="5">'
        f"{_sheet(kind, 0, _SHEET)}</svg>{word}</li>"
        for kind, word in kinds
    )
    return (
        '<svg class="hatching" aria-hidden="true" width="0" height="0"><defs>'
        f'<pattern id="{_HATCH}" width="4" height="4" patternUnits="userSpaceOnUse" '
        'patternTransform="rotate(45)"><rect width="2" height="4"/></pattern></defs></svg>'
        f'<ul class="shelf-legend">{keys}</ul>'
    )


def _shelf(piles: list[_Pile]) -> str:
    """Oldest left, in a named frame that scrolls itself, never the page."""
    tallest = max(sum(pile.counts) for pile in piles)
    ratio = 1.0
    if tallest > _SHRINK_AFTER:
        ratio = _TALL / (tallest * _SHEET + (tallest - 1) * _GAP)
    items = "".join(_item(pile, ratio) for pile in piles)
    return (
        '<div class="shelf-frame" role="group" aria-label="Cycles on the shelf" tabindex="0">'
        f'<ol class="shelf">{items}</ol></div>'
    )


def _item(pile: _Pile, ratio: float) -> str:
    """The sheets, then the number; the sentence says both to a screen reader."""
    live = " live" if pile.live else ""
    drawn = underline() if pile.live else ""
    return (
        f'<li class="cycle-pile{live}"><div class="stand">{_sheets(pile, ratio)}</div>'
        f'<p class="number" aria-hidden="true">{pile.number}{drawn}</p>'
        f'<p class="sr">Cycle {pile.number}, {escape(pile.name)}: {pile.said}</p></li>'
    )


def _sheets(pile: _Pile, ratio: float) -> str:
    """One rect per sheet, written bottom to top; one per kind when a sheet would be too thin to see."""
    sheet, gap = _SHEET * ratio, _GAP * ratio
    present = [(kind, count) for count, (kind, _) in zip(pile.counts, _KINDS, strict=True) if count]
    if sheet < _THIN:
        blocks = [(kind, max(count * (sheet + gap) - gap, _THIN)) for kind, count in present]
    else:
        blocks = [(kind, sheet) for kind, count in present for _ in range(count)]
    height = max(sum(tall + gap for _, tall in blocks) - gap, 0)
    rects, y = "", height
    for kind, tall in blocks:
        rects += _sheet(kind, y - tall, tall)
        y -= tall + gap
    return f'<svg class="sheets" aria-hidden="true" width="{_WIDE}" height="{_px(height)}">{rects}</svg>'


def _sheet(kind: str, y: float, height: float) -> str:
    """A rect half a pixel inside its place, so a 1px outline is not cut."""
    inset = 0 if kind == "d" else 0.5
    # An attribute, not the sheet: the style file holds no `url(`.
    hatch = f' fill="url(#{_HATCH})"' if kind == "r" else ""
    return (
        f'<rect class="{kind}"{hatch} x="{_px(inset)}" y="{_px(y + inset)}" '
        f'width="{_px(_WIDE - 2 * inset)}" height="{_px(height - 2 * inset)}"/>'
    )


def _px(value: float) -> str:
    return f"{round(value, 3):g}"


def _last_day(cycle: PastCycle) -> date:
    """The day the cycle really ended, else its planned end."""
    return cycle.ended_on or cycle.end


def _dates(first: date, last: date, year: bool) -> str:
    """ "1 Dec to 14 Dec", or "1 Dec" alone; `year` when the cycles span several."""
    if first == last:
        return day_label(first, year=year)
    return f"{day_label(first, year=year)} to {day_label(last, year=year)}"


def _length(cycle: PastCycle) -> int:
    """The days of a cycle. nstack's planned `end` is the day after the last one; `ended_on` was worked."""
    if cycle.ended_on is None:
        return (cycle.end - cycle.start).days
    return (cycle.ended_on - cycle.start).days + 1


def _label(entry: _Entry, project: Project, hidden: bool) -> str:
    """The label card of a cycle: name, dates and days, counts, outcome, file."""
    if project.url and project.commit:
        href = escape(f"{project.url}/blob/{project.commit}/{entry.file}")
        file = f'<a href="{href}">Cycle file</a>'
    else:
        file = escape(entry.file)
    live = ", in progress" if entry.pile.live else ""
    outcome = f"<p>Outcome: {marks(escape(entry.outcome))}</p>" if entry.outcome else ""
    return (
        f'<div class="shelf-label"{" hidden" if hidden else ""}><h3>{escape(entry.pile.name)}</h3>'
        f"<p>{entry.dates}, {plural(entry.days, 'day')}{live}</p>"
        f"<p>{entry.pile.said}</p>{outcome}<p>{file}</p></div>"
    )


def _table(entries: list[_Entry], kinds: _Kinds) -> str:
    """The text equivalent: every cycle, the current one first, then newest first."""
    rows = "".join(_row(entry, len(kinds)) for entry in reversed(entries))
    heads = "".join(
        f'<th scope="col">{head}</th>'
        for head in ("Cycle", "Name", "Dates", "Days", *(word for _, word in kinds))
    )
    return (
        '<details class="all-cycles"><summary>All the cycles, as a table</summary>'
        '<div class="scroll" role="region" aria-label="All the cycles" tabindex="0">'
        "<table><caption>All the cycles, newest first</caption>"
        f"<thead><tr>{heads}</tr></thead><tbody>{rows}</tbody></table></div></details>"
    )


def _row(entry: _Entry, kinds: int) -> str:
    pile = entry.pile
    live = ", in progress" if pile.live else ""
    counts = "".join(f"<td>{count}</td>" for count in pile.counts[:kinds])
    return (
        f'<tr><th scope="row">{pile.number}</th><td>{escape(pile.name)}</td>'
        f"<td>{entry.dates}{live}</td><td>{entry.days}</td>{counts}</tr>"
    )
