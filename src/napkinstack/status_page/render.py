"""The page: `render(page)` returns the whole HTML document, as a string.

Pure: no disk (except the style and the scripts), no clock, no network. Every section has its
own function and a stable id.
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable

from napkinstack.provenance import PUBLISHED

from .assets import policy, scripts, sheet
from .board import state_board
from .dates import day_label
from .decisions_tab import decisions_tab
from .guide_tab import guide_tab
from .hints import figure, term
from .history_tab import history_tab
from .lots_map import icon, lots_map
from .merge_line import merge_line
from .model import Cycle, Deliverable, Page, Project, State
from .needs import needs_card
from .pen import underline
from .plan_tab import forge_link, plan_tab
from .reads import pulls_unread, unread_line
from .stack import stack
from .state import DELIVERED
from .tokens import tokens, tokens_line
from .tour import TOUR_BUTTON, tour_card
from .versions_tab import versions_tab
from .who_tab import who_tab

# A sun and a moon; the script names the button.
_THEME_BUTTON = (
    '<button type="button" class="theme" aria-label="Use the dark theme" hidden>'
    '<svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" aria-hidden="true">'
    '<circle cx="8" cy="8" r="5.5"/><path d="M8 2.5v11a5.5 5.5 0 0 0 0-11z" fill="currentColor"/>'
    "</svg></button>"
)

# One tooltip for every word and figure: the script fills it and moves it.
_TOOLTIP = '<div id="tip" class="tip" role="tooltip" hidden></div>'

# Empty and closed: the script fills it with a copy of a lot's block from Plan.
_PANEL = "\n".join(
    [
        '<dialog id="panel" class="panel" aria-labelledby="panel-title">',
        '<div class="panel-head"><button type="button" class="close">'
        '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 3l10 10M13 3L3 13"/></svg>'
        '<span class="sr">Close</span></button></div>',
        '<div class="panel-slot"></div>',
        "</dialog>",
    ]
)

# One row per section: ident, label, the question the tab answers, its body function.
# Kept in display order.
_SECTIONS: dict[str, tuple[str, str, Callable[[Page], str]]] = {
    "overview": (
        "Overview",
        "What needs you? Where is the cycle? What is moving?",
        lambda page: _overview(page),  # a lambda: _SECTIONS is built at import
    ),
    "plan": (
        "Plan",
        (
            f"Which {term('lot', 'lots')}, in which order, "
            f"what is each {term('deliverable', 'deliverable')} waiting for?"
        ),
        plan_tab,
    ),
    "who": (
        "Who did what",
        "Who works on what, and what was delivered?",
        lambda page: (
            # With no cycle open, the tokens are those of the last one that ended.
            _cycle_missing(page, term("cycle", "cycle")) + tokens(page) if page.cycle is None else who_tab(page)
        ),
    ),
    "history": (
        "History",
        f"How did the past {term('cycle', 'cycles')} go?",
        history_tab,
    ),
    "decisions": ("Decisions", "What was decided, and does it still hold?", decisions_tab),
    "versions": ("Versions", "Which nstack is used here, and what did it change?", versions_tab),
    "guide": (
        "Guide",
        "How does a team work with nstack, and what does this page say?",
        lambda page: guide_tab(page),  # a lambda: _SECTIONS is built at import
    ),
}


_COMMIT_RE = re.compile(r"[0-9a-fA-F]{7,64}")


def render(page: Page, live: bool = False) -> str:
    """The full document; `live`, with what keeps it up to date from the address it is served at."""
    project = page.project
    css, run = sheet(live), scripts(live)
    head_lines = [
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f'<meta http-equiv="Content-Security-Policy" content="{policy(css, run, live)}">',
        f"<title>{_title(project, page.cycle)}</title>",
    ]
    body = "\n".join(
        [
            '<a class="skip" href="#content">Skip to content</a>',
            _header(page),
            # After the header: from its last button, Tab goes on into the page.
            tour_card({ident: row[0] for ident, row in _SECTIONS.items()}),
            _main(page),
            _footer(project),
            _PANEL,
            _TOOLTIP,
        ]
    )
    return "\n".join(
        [
            "<!doctype html>",
            '<html lang="en">',
            "<head>",
            *head_lines,
            f"<style>{css}</style>",
            "</head>",
            "<body>",
            f"{body}",
            *(f"<script>{script}</script>" for script in run),
            "</body>",
            "</html>",
            "",
        ]
    )


def _escape(text: str) -> str:
    return html.escape(text, quote=True)


def _title(project: Project, cycle: Cycle | None) -> str:
    if cycle is None:
        return _escape(project.name)
    return f"{_escape(project.name)}, cycle {cycle.number}"


def _header(page: Page) -> str:
    project = page.project
    used = page.versions.project if page.versions else None
    number = f" {_escape(used.removeprefix('v'))}" if used and PUBLISHED.fullmatch(used) else ""
    links = "\n".join(f'<li><a href="#{ident}">{row[0]}</a></li>' for ident, row in _SECTIONS.items())
    name_row = (
        '<div class="name-row">'
        f"<h1>{_escape(project.name)}</h1>"
        f'<p><a href="#versions">Powered by nstack{number}</a></p>'
        "</div>"
    )
    return "\n".join(
        [
            "<header>",
            name_row,
            f'<nav aria-label="Sections">\n<ul>\n{links}\n</ul>\n</nav>',
            _read_line(project),
            TOUR_BUTTON,
            _THEME_BUTTON,
            "</header>",
        ]
    )


def _read_line(project: Project) -> str:
    # The same line is written twice: CSS hides the header copy below 760px,
    # where the content copy becomes the first line. One of the two is shown
    # at a time, never both.
    moment = project.read_at
    return (
        f'<p class="read-line">Read <time datetime="{moment.isoformat()}">{_read_label(project)}</time></p>'
    )


def _read_label(project: Project) -> str:
    moment = project.read_at
    return f"{day_label(moment)}, {moment:%H:%M}"


def _main(page: Page) -> str:
    sections = "\n".join(_section(page, ident, row) for ident, row in _SECTIONS.items())
    return f'<main id="content">\n{_read_line(page.project)}\n{sections}\n</main>'


def _section(page: Page, ident: str, row: tuple[str, str, Callable[[Page], str]]) -> str:
    label, question, body_of = row
    # Overview opens on its headline: its title and question are kept for a screen reader.
    title, asked = (' class="sr"', " sr") if ident == "overview" else ("", "")
    return "\n".join(
        [
            f'<section id="{ident}" aria-labelledby="{ident}-title">',
            f'<h2 id="{ident}-title"{title}>{label}</h2>',
            f'<p class="question{asked}">{question}</p>',
            body_of(page),
            "</section>",
        ]
    )


def _overview(page: Page) -> str:
    blocks = [
        _headline(page),
        needs_card(page),
        unread_line(page),
        _cycle_block(page),
        lots_map(page),
        state_board(page),
        merge_line(page),
    ]
    return "\n".join(block for block in blocks if block)


def _headline(page: Page) -> str:
    if page.stage == "unframed" and not page.needs and not _needs_unread(page):
        return '<p class="headline">This project has no charter yet</p>'
    if page.needs is None:
        return '<p class="headline">What waits on you could not be read</p>'
    count = len(page.needs)
    shown = {0: "Nothing", 1: "One"}.get(count, str(count))
    rest = {0: "waits", 1: "thing waits"}.get(count, "things wait")
    said = f"{figure('needs', shown)} {rest} on you"
    klass = "said" if count else "said calm"
    return f'<p class="headline"><span class="{klass}">{said}{underline()}</span></p>'


def _needs_unread(page: Page) -> bool:
    """True when nstack could not read the needs: the unread headline stays and
    "no charter yet" would hide what could not be checked."""
    return any(item.what == "needs" for item in page.unread)


def _cycle_block(page: Page) -> str:
    if page.cycle is None:
        return _cycle_missing(page) + tokens_line(page)
    cycle = page.cycle
    delivered = sum(1 for item in page.deliverables if item.state in DELIVERED)
    total = sum(1 for item in page.deliverables if item.state not in (State.DEFERRED, State.DROPPED))
    figure = _delivered(delivered, total, sum(item.state == State.UNKNOWN for item in page.deliverables))
    if cycle.day < 1:
        # The cycle has not started: no day number, the start date instead.
        figure += f", starts {day_label(cycle.start)}"
    elif page.project.read_at.date() >= cycle.end:
        # `end` is the first day it is over, the day nstack's own words name.
        figure += f", over since {day_label(cycle.end)}"
    else:
        figure += f", day {cycle.day} of {cycle.length}"
    lines = [
        '<div class="cycle">',
        f'<p class="cycle-name">{term("cycle", "Cycle")} {cycle.number}, {_escape(cycle.name)}</p>',
        f'<p class="figure">{figure}</p>',
    ]
    pile, states = stack(page.deliverables), _states(page.deliverables)
    lines.append(f'<div class="standing">\n{pile}\n{states}\n</div>' if pile else states)
    if unread := pulls_unread(page):
        lines.append(unread)
    days = _days(cycle)
    if days:
        lines.append(days)
    lines.append(f'<p class="dates">{day_label(cycle.start)} to {day_label(cycle.last)}</p>')
    if line := tokens_line(page):
        lines.append(line)
    lines.append("</div>")
    return "\n".join(lines)


def _delivered(delivered: int, total: int, unread: int) -> str:
    """ "5 of 9 delivered, 2 not read"; no count at all when no state was read."""
    if unread and unread == total:
        return "Deliveries <strong>not read</strong>"
    count = f'<strong><span class="count">{delivered}</span> of {total}</strong>'
    if total and delivered == total:
        # A cycle of one delivery is not "All 1".
        words = f"<strong>All {total}</strong>" if total > 1 else count
        count = f'<span class="all">{words}{underline()}</span>'
    said = f"{figure('delivered', count)} delivered"
    return f"{said}, {unread} not read" if unread else said


def _cycle_missing(page: Page, cycle: str = "cycle") -> str:
    """An unreadable stage never gives a cycle, so "no cycle" would be a fact the
    reading did not give: the block says the cycle could not be read."""
    if any(item.what in ("plan", "cycle") for item in page.unread) or page.stage == "unreadable":
        return f"<p>The {cycle} could not be read.</p>"
    return f'<p class="no-cycle">No {cycle} is open.</p>'


def _days(cycle: Cycle) -> str:
    if cycle.length > 60:
        return ""
    items = []
    for day_no in range(1, cycle.length + 1):
        if day_no < cycle.day:
            klass = "past"
        elif day_no == cycle.day:
            klass = "today"
        else:
            klass = "next"
        items.append(f'<li class="{klass}"></li>')
    return f'<ul class="days" aria-hidden="true">\n{"\n".join(items)}\n</ul>'


def _states(deliverables: tuple[Deliverable, ...]) -> str:
    counts: dict[State, int] = {}
    for item in deliverables:
        counts[item.state] = counts.get(item.state, 0) + 1
    rows = [
        ("free", "Free"),
        ("progress", "In progress"),
        ("review", "In review"),
        ("done", "Delivered"),
    ]
    unread = counts.get(State.UNKNOWN, 0)
    lines = ['<dl class="states">']
    for klass, word in rows:
        state = State(klass)
        # The delivered row counts every delivered state, the same as the figure above.
        count = sum(counts.get(s, 0) for s in DELIVERED) if klass == "done" else counts.get(state, 0)
        # A zero among states not all read was not read: no row says it.
        if count or not unread:
            named = f"{icon(state)}{term(state, word)}"
            lines.append(f'<div class="{klass}"><dt>{named}</dt><dd>{count}</dd></div>')
    if unread:
        lines.append(f'<div class="unknown"><dt>{icon(State.UNKNOWN)}Not read</dt><dd>{unread}</dd></div>')
    lines.append("</dl>")
    return "\n".join(lines)


def _footer(project: Project) -> str:
    lines = ['<p><a href="https://github.com/NapkinStack">NapkinStack</a></p>']
    if project.commit and _COMMIT_RE.fullmatch(project.commit):
        link = forge_link(project, f"commit/{project.commit}", project.commit[:8])
        lines.append(f"<p>{link}</p>")
    lines.append('<p class="updates">This page does not update itself.</p>')
    return "\n".join(["<footer>", *lines, "</footer>"])
