"""The Decisions tab: what was decided, and whether it still holds.

Pure: a model in, HTML out. The shelf holds one column a week, or more, and one tile a decision; the script
makes each tile a choice, which shows its sheet. The list below holds them all, with or without it.
"""

from __future__ import annotations

from datetime import date, timedelta
from html import escape
from itertools import batched
from urllib.parse import quote

from .dates import MONTHS, day_label, plural
from .hints import term
from .marks import marks
from .model import Decision, Page, Project, Standing
from .plan_tab import forge_link

_WORDS = {
    Standing.HOLDS: "In force",
    Standing.LATE: "Check date passed",
    Standing.PROPOSED: "Proposed",
    Standing.REPLACED: "Replaced",
    Standing.ABANDONED: "Abandoned",
    Standing.UNKNOWN: "State not read",
}
_ICONS = {
    Standing.HOLDS: '<path d="M3.5 8.5l3 3 6-7"/>',
    Standing.LATE: '<circle cx="8" cy="8" r="6"/><path d="M8 4.5V8l2.5 1.8"/>',
    Standing.PROPOSED: '<circle cx="8" cy="8" r="6" stroke-dasharray="2.4 2.2"/>',
    Standing.REPLACED: '<path d="M3 8h9M9 5l3 3-3 3"/>',
    Standing.ABANDONED: '<path d="M4 4l8 8M12 4l-8 8"/>',
    Standing.UNKNOWN: '<path d="M4 8h8" stroke-dasharray="2 2"/>',
}
_IN_FORCE = (Standing.HOLDS, Standing.LATE)
_EMPTY = 4  # more weeks in a row without a decision take one column
_FULL = 8  # decisions in one column: a busier week takes more


def decisions_tab(page: Page) -> str:
    """The count, the shelf and its sheets, what is worth a look, then every decision."""
    unread = "".join(
        f'<p class="unread">{escape(item.what)} could not be read: {escape(item.reason)}.</p>'
        for item in page.decisions_unread
    )
    found = page.decisions
    if not found:
        return unread or "<p>No decision is recorded in docs/adr or docs/pdr.</p>"
    dated = sorted((one for one in found if one.on), key=_age)
    undated = [one for one in found if not one.on]
    return "".join(
        [
            unread,
            _count(found),
            _legend(),
            _form(found),
            _shelf(dated, page.project.read_at.year) if dated else "",
            _note(len(undated)),
            *(_sheet(one, page, hidden=one is not dated[-1]) for one in dated),
            _look(found, page),
            '<details class="all-records"><summary>All the decisions, newest first</summary>',
            _list([*reversed(dated), *undated], page),
            "</details>",
        ]
    )


def _age(one: Decision) -> tuple[date, str]:
    return one.on or date.max, one.file


def _count(found: tuple[Decision, ...]) -> str:
    late = sum(one.standing is Standing.LATE for one in found)
    held = sum(one.standing in _IN_FORCE for one in found)
    again = f", {late} past {"its" if late == 1 else "their"} check date" if late else ""
    return f'<p class="in-force">{plural(held, "decision")} in force{again}</p>'


def _legend() -> str:
    return (
        '<ul class="tile-legend">'
        f'<li><i class="tile adr"></i><span>{term("ADR", "ADR")}, how it is built</span></li>'
        f'<li><i class="tile pdr"></i><span>{term("PDR", "PDR")}, what the product does</span></li></ul>'
    )


def _form(found: tuple[Decision, ...]) -> str:
    """Hidden until the script can answer it. What is past its check date is in force too, and counted so."""
    counts = {standing: sum(one.standing is standing for one in found) for standing in Standing}
    counts[Standing.HOLDS] += counts[Standing.LATE]
    pills = "".join(
        f'<button type="button" class="pill {standing.value}" aria-pressed="false" '
        f'data-standing="{standing.value}">{_icon(standing)}{_WORDS[standing]} {count}</button>'
        for standing, count in counts.items()
        if count
    )
    return (
        f'<form class="record-filters" role="search" autocomplete="off" hidden data-total="{len(found)}">'
        '<div class="find"><label for="decision-search">Search</label>'
        '<input id="decision-search" type="search" autocomplete="off"></div>'
        f'<div class="pills" role="group" aria-label="State">{pills}</div>'
        f'<p class="found"><span role="status">{plural(len(found), "decision")}</span> '
        '<button type="button" class="clear" hidden>Clear</button></p></form>'
    )


def _icon(standing: Standing) -> str:
    return f'<svg class="i" viewBox="0 0 16 16" aria-hidden="true">{_ICONS[standing]}</svg>'


def _shelf(dated: list[Decision], year: int) -> str:
    """Oldest left, in a named frame that scrolls itself, never the page."""
    weeks: dict[date, list[Decision]] = {}
    for one in dated:
        assert one.on is not None
        weeks.setdefault(one.on - timedelta(days=one.on.weekday()), []).append(one)
    columns, before, month = "", None, 0
    for monday, held in weeks.items():
        between = (monday - before).days // 7 - 1 if before else 0
        empty = [] if between > _EMPTY else [monday - timedelta(days=7 * no) for no in range(between, 0, -1)]
        if between > _EMPTY:
            columns += f'<li class="empty-weeks"><p class="week" aria-hidden="true">{between} empty weeks</p></li>'
        # A week is named by its first decision: its Monday may be of the month before.
        for day in [*empty, held[0].on]:
            label = "" if (day.year, day.month) == (year, month) else MONTHS[day.month - 1]
            if day.year != year:
                label += f" {day.year}"
            year, month = day.year, day.month
            for tiles in batched(held, _FULL) if day is held[0].on else [()]:
                columns += f'<li><div class="tiles">{"".join(map(_tile, tiles))}</div><p class="week" aria-hidden="true">{label}</p></li>'
                label = ""
        before = monday
    return (
        '<div class="weeks-frame" role="group" aria-label="Decisions on the shelf" tabindex="0">'
        f'<ol class="weeks">{columns}</ol></div>'
        '<p class="soft">One column a week, more when it is full.<span class="choice"> Choose a decision to read it.</span></p>'
    )


def _tile(one: Decision) -> str:
    """The short name; the sentence says the title and the state to a screen reader."""
    drawn = "" if one.standing is Standing.HOLDS else _icon(one.standing)
    return (
        f'<div class="tile {_kind(one)} {one.standing.value}" data-record="{escape(one.file)}">{drawn}'
        f'<span class="rid" aria-hidden="true">{_short(one)}</span>'
        f'<span class="sr">{_short(one)}, {marks(escape(one.title))}, {_state_words(one)}</span></div>'
    )


def _kind(one: Decision) -> str:
    return one.id[:3].lower()


def _short(one: Decision) -> str:
    kind, _, number = one.id.partition("-")
    return f"{kind} {int(number)}" if number else kind


def _state_words(one: Decision) -> str:
    by = f" by {escape(one.by)}" if one.standing is Standing.REPLACED and one.by else ""
    return f"{_WORDS[one.standing]}{by}"


def _state(one: Decision) -> str:
    return f'<span class="standing-word">{_icon(one.standing)}{_state_words(one)}</span>'


def _note(undated: int) -> str:
    if not undated:
        return ""
    return f'<p class="soft">{plural(undated, "decision")} without a date that could be read: in the list below.</p>'


def _sheet(one: Decision, page: Page, hidden: bool) -> str:
    """One decision: its state, its dates, what will show that it was right, and its file."""
    assert one.on is not None
    decided = {Standing.PROPOSED: "Proposed", Standing.UNKNOWN: "Dated"}.get(one.standing, "Decided")
    if one.standing in _IN_FORCE and one.due:
        late = one.standing is Standing.LATE
        run = (page.project.read_at.date() - one.on).days / max((one.due - one.on).days, 1)
        when = (
            f'<p class="elapsed"><span>{decided} {day_label(one.on)}</span>'
            '<svg viewBox="0 0 100 8" preserveAspectRatio="none" aria-hidden="true">'
            f'<rect class="whole" width="100" height="8"/>'
            f'<rect width="{round(100 * min(max(run, 0), 1))}" height="8"/></svg>'
            f'<span>{"Was to be checked" if late else "To check by"} {day_label(one.due)}</span></p>'
        )
    else:
        said = _when(one, page) if one.standing in _IN_FORCE else ""
        when = f'<p class="soft">{decided} {day_label(one.on)}.{f" {said}." if said else ""}</p>'
    if one.due and one.checked:
        when += f'<p class="soft">{_checked(one)}.</p>'
    items = "".join(f"<li>{marks(escape(item))}</li>" for item in one.criterion[1:])
    criterion = (
        f"<h4>How we will know it was right</h4><p>{marks(escape(one.criterion[0]))}</p>"
        f"{f'<ul>{items}</ul>' if items else ''}"
        if one.criterion
        else ""
    )
    return (
        f'<article class="record {one.standing.value}" id="decision-{escape(quote(one.file, safe=""))}"'
        f'{" hidden" if hidden else ""}><p class="record-head"><span class="rid">{escape(one.id)}</span>{_state(one)}</p>'
        f"<h3>{marks(escape(one.title))}</h3>{when}{criterion}"
        f'<p>{_file(one, page.project, "Read the decision")}</p></article>'
    )


def _file(one: Decision, project: Project, text: str) -> str:
    """The link to the file, or its path when the project has no web address."""
    if not (project.url and project.commit):
        return escape(one.file)
    return forge_link(project, f"blob/{project.commit}/{quote(one.file)}", text)


def _when(one: Decision, page: Page) -> str:
    """What the dates of a decision say, short."""
    if one.standing is Standing.PROPOSED:
        days = (page.project.read_at.date() - one.on).days if one.on else 0
        return f"Proposed for {plural(days, 'day')}" if days > 0 else ""
    if one.standing not in _IN_FORCE:
        return ""
    if _unmet(one):
        return _checked(one)
    if one.due:
        late = one.standing is Standing.LATE
        return f"{day_label(one.due)}, no reading found" if late else f"To check by {day_label(one.due)}"
    if one.cycle:
        return f"To check at the closure of {escape(one.cycle)}"
    return _checked(one) if one.checked else "No check date read"


def _checked(one: Decision) -> str:
    """Its last reading, in the file's word."""
    assert one.checked is not None
    return f"Checked {day_label(one.checked)}: {one.outcome}"


def _unmet(one: Decision) -> bool:
    return one.standing in _IN_FORCE and one.outcome in ("missed", "superseded")


def _look(found: tuple[Decision, ...], page: Page) -> str:
    late = sorted((one for one in found if one.standing is Standing.LATE), key=lambda one: (one.due, one.file))
    proposed = sorted((one for one in found if one.standing is Standing.PROPOSED), key=_age)
    unmet = sorted((one for one in found if _unmet(one) and one not in late), key=_age)
    if not late and not proposed and not unmet:
        return ""
    return (
        '<div class="worth"><h3>Worth a look</h3>'
        f'<p class="soft">A {term("check date", "check date")} that passed with no {term("reading", "reading")} found, a criterion read as missed or superseded, '
        "or a decision still marked as proposed. "
        f"The file may simply be behind.</p>{_list([*late, *unmet, *proposed], page)}</div>"
    )


def _list(shown: list[Decision], page: Page) -> str:
    return f'<ul class="records">{"".join(_row(one, page) for one in shown)}</ul>'


def _row(one: Decision, page: Page) -> str:
    """One line; without a web address, the file's path stands under the title."""
    linked = bool(page.project.url and page.project.commit)
    name = _file(one, page.project, one.id) if linked else escape(one.id)
    path = "" if linked else f'<span class="soft">{escape(one.file)}</span>'
    return (
        f'<li class="record-row {one.standing.value}" data-record="{escape(one.file)}" '
        f'data-standing="{one.standing.value}" data-short="{_short(one)}"><span class="rid">{name}</span>'
        f'<span class="record-title">{marks(escape(one.title))}{path}</span>{_state(one)}'
        f'<span class="soft">{_when(one, page)}</span></li>'
    )
