"""The "Who did what" tab: the loom, one lane per holder, and its table.

Pure: a model in, HTML out. Every text read is escaped;
positions are SVG attributes, never an inline style. No ranking: lanes go by the name shown.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from html import escape

from .dates import day_label
from .hints import term
from .lots_map import WORDS, listing, short_name, stale_names
from .model import Cycle, Lane, Page, Thread, Work
from .plan_tab import forge_link
from .state import DELIVERED
from .tokens import tokens

CAPTION = "A thread is the time between first and last work, not the effort."
_NOTE = (
    f"A delivered {term('deliverable', 'deliverable')} stands under who opened its pull requests: "
    "its hold is not kept."
)
_SOURCES = {"holds", "open pull requests", "merged pull requests"}

_GRID = 1120  # the width aimed at for the days, in px
_DAY_MIN, _DAY_MAX = 8, 160
_LINE = 24  # one line of a lane; a thread is 20px high
_NARROW = 48  # under it, the id stands beside the thread
_CHAR = 8  # the width of one mono character, rounded up
_CHECK = 14


@dataclass(frozen=True)
class _Grid:
    first: date
    days: int
    width: int  # of one day
    today: date | None

    def x(self, day: date) -> int:
        return (day - self.first).days * self.width


def who_tab(page: Page) -> str:
    """The whole tab."""
    return _work(page) + tokens(page)


def _work(page: Page) -> str:
    work = page.work
    if work is None or page.cycle is None or not (work.lanes or work.threads):
        return _empty(page)
    grid = _grid(page.cycle, work, page.project.read_at.date())
    project = page.project.name
    lanes = sorted(work.lanes, key=lambda lane: (short_name(lane.holder, project).casefold(), lane.holder))
    threads = {thread.deliverable: thread for thread in work.threads}
    body = "".join(_lane(lane, threads, grid, project) for lane in lanes)
    return "".join(
        [
            f'<p class="caption">{CAPTION}</p>',
            f'<p class="note">{_NOTE}</p>',
            _partial(page),
            '<div class="loom" role="region" aria-label="Threads of work" tabindex="0">'
            f"{_axis(grid)}{body}</div>",
            _no_holder(work),
            _table(page, work),
        ]
    )


def _empty(page: Page) -> str:
    """Nothing to draw is said empty only when every source was read."""
    if any(item.what in _SOURCES for item in page.unread):
        return '<p class="unread">Who did what could not be read. The Guide says why.</p>'
    return '<p class="none">No work recorded.</p>'


def _partial(page: Page) -> str:
    if not any(item.what in _SOURCES for item in page.unread):
        return ""
    return '<p class="note">A source could not be read in full. The Guide says why.</p>'


def _grid(cycle: Cycle, work: Work, today: date) -> _Grid:
    """The cycle's days, both ends included, widened to hold any work outside them."""
    firsts = [t.first for t in work.threads if t.first] + [cycle.start]
    lasts = [t.last for t in work.threads if t.last] + [cycle.last]
    days = (max(lasts) - min(firsts)).days + 1
    width = max(_DAY_MIN, min(_DAY_MAX, _GRID // days))
    return _Grid(min(firsts), days, width, today if cycle.start <= today <= cycle.last else None)


def _day(day: date | None) -> str:
    return "Not read" if day is None else day_label(day, year=False)


def _counts(lane: Lane) -> str:
    def said(count: int | None, word: str) -> str:
        return f"{word} not read" if count is None else f"{count} {word}"

    last = "not read" if lane.last_work is None else _day(lane.last_work)
    own = f"{said(lane.held, 'held')}, {said(lane.delivered, 'delivered')}"
    requests = f"{said(lane.opened, 'open')}, {said(lane.merged, 'merged')}"
    return f"{own[0].upper()}{own[1:]}. Pull requests: {requests}. Last work {last}."


def _axis(grid: _Grid) -> str:
    """The first and the last day, and today under them, above every lane."""
    end = grid.days * grid.width
    last = grid.first + timedelta(days=grid.days - 1)
    now = ""
    if grid.today is not None:
        x = grid.x(grid.today) + grid.width // 2
        anchor = "start" if x < end // 2 else "end"
        now = f'<text class="now" x="{x}" y="{_LINE + 12}" text-anchor="{anchor}">Today</text>'
    return (
        f'<div class="axis"><svg class="weave" aria-hidden="true" width="{end + 1}" height="{2 * _LINE - 4}">'
        f'<text x="0" y="14">{_day(grid.first)}</text>'
        f'<text x="{end}" y="14" text-anchor="end">{_day(last)}</text>{now}</svg></div>'
    )


def _lane(lane: Lane, threads: dict[str, Thread], grid: _Grid, project: str) -> str:
    own = [threads[ident] for ident in lane.deliverables]
    dated = [t for t in own if t.first and t.last]
    undated = [t.deliverable for t in own if not (t.first and t.last)]
    name = escape(short_name(lane.holder, project))
    if lane.at_work:
        name += '<span class="at-work" role="img" aria-label="At work" title="At work"></span>'
    under = ""
    if undated:
        under = f'<p class="undated">{escape(listing(undated))}, dates not read</p>'
    return (
        '<div class="lane"><div class="lane-who">'
        f'<p class="lane-name" title="{escape(lane.holder)}">{name}</p>'
        f'<p class="counts">{_counts(lane)}</p>{under}</div>'
        f"{_weave(dated, grid)}</div>"
    )


def _weave(threads: list[Thread], grid: _Grid) -> str:
    """The lane's drawing: each thread on the first line free of the ones before it, ordered by
    start then id. A line is busy up to the end of what is drawn, the id beside included."""
    ends: list[int] = []  # where each line is free again, in px
    drawn = []
    for thread in sorted(threads, key=lambda t: (t.first or date.min, t.deliverable)):
        assert thread.first and thread.last
        left = grid.x(thread.first)
        width = grid.x(thread.last + timedelta(days=1)) - left
        right = left + width
        if width < _NARROW:
            right += 4 + _CHECK * (thread.state in DELIVERED) + _CHAR * len(thread.deliverable)
        line = next((no for no, end in enumerate(ends) if end <= left), len(ends))
        ends[line : line + 1] = [right]
        drawn.append(_thread(thread, left, line * _LINE + 2, width))
    height = max(len(ends), 1) * _LINE
    total = max([grid.days * grid.width, *ends]) + 1  # room for the last stroke
    return (
        f'<svg class="weave" aria-hidden="true" width="{total}" height="{height}">'
        f"{_days(grid, height)}{''.join(drawn)}</svg>"
    )


def _days(grid: _Grid, height: int) -> str:
    lines = "".join(
        f'<line class="day" x1="{no * grid.width}" y1="0" x2="{no * grid.width}" y2="{height}"/>'
        for no in range(grid.days + 1)
    )
    if grid.today is None:
        return lines
    x = grid.x(grid.today) + grid.width // 2
    return f'{lines}<line class="today" x1="{x}" y1="0" x2="{x}" y2="{height}"/>'


def _thread(thread: Thread, x: int, y: int, width: int) -> str:
    """One thread: its box, its id inside, or beside when narrow, and a check once merged."""
    merged = thread.state in DELIVERED
    narrow = width < _NARROW
    check_x = x + width + 2 if narrow else x + width - _CHECK
    check = f'<path class="check" d="M{check_x} {y + 10}l3 3 5-6"/>' if merged else ""
    text_x = x + width + 4 + _CHECK * merged if narrow else x + 6
    return (
        f'<g class="{thread.state.value}"><rect x="{x}" y="{y}" width="{width}" height="20" rx="6"/>'
        f'{check}<text x="{text_x}" y="{y + 15}">{escape(thread.deliverable)}</text></g>'
    )


def _no_holder(work: Work) -> str:
    ids = [t.deliverable for t in work.threads if not t.holders]
    if not ids:
        return ""
    return f'<p class="undated">Holder not read: {escape(listing(ids))}</p>'


_HEADS = (
    "Deliverable",
    "Holder",
    "First work",
    "Last work",
    "Pull request",
    "State",
    "Days from hold to merge",
)


def _table(page: Page, work: Work) -> str:
    """The text equivalent of the loom, with the days from hold to merge."""
    heads = "".join(f'<th scope="col">{head}</th>' for head in _HEADS)
    rows = "".join(_row(page, thread) for thread in work.threads)
    return (
        '<details class="work-table"><summary>Table of work</summary>'
        '<div class="scroll" role="region" aria-label="Table of work" tabindex="0">'
        f"<table><thead><tr>{heads}</tr></thead><tbody>{rows}</tbody></table></div></details>"
    )


def _row(page: Page, thread: Thread) -> str:
    project = page.project
    late = stale_names(item for item in page.deliverables if item.id == thread.deliverable)
    holders = ", ".join(escape(short_name(name, project.name) + " (stale)" * (name in late)) for name in thread.holders)
    requests = ", ".join(forge_link(project, f"pull/{n}", f"#{n}") for n in thread.pull_requests)
    days = "Not known" if thread.days_to_merge is None else str(thread.days_to_merge)
    cells = (
        holders or "Not read",
        _day(thread.first),
        _day(thread.last),
        requests or "No pull request read",
        WORDS[thread.state],
        days,
    )
    return (
        f'<tr><th scope="row">{escape(thread.deliverable)}</th>'
        + "".join(f"<td>{cell}</td>" for cell in cells)
        + "</tr>"
    )
