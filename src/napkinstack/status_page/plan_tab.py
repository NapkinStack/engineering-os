"""The Plan tab: one block per lot, one row per deliverable.

Pure: a model in, HTML out.
Every text read is escaped, and no inline style is ever written: the sheet
paints each state from the row's own state class.
"""

from __future__ import annotations

from collections.abc import Sequence
from html import escape

from .filters import NOT_IN_A_LOT, form, lot_name, row_data
from .lots_map import (
    WORDS,
    anchors,
    deliverables_of,
    early_sentence,
    icon,
    listing,
    sentence,
    unlocks_of,
    who_label,
)
from .marks import marks
from .model import Deliverable, Lot, LotState, Page, Project, State
from .reads import pulls_unread
from .state import APART, DELIVERED, depths, lot_states

# The four cells of a track, left to right.
TRACK = (State.FREE, State.PROGRESS, State.REVIEW, State.DONE)

# How many cells the track fills for each state; `accepted` stands on `done`.
FILLED: dict[State, int] = {
    State.FREE: 1,
    State.PROGRESS: 2,
    State.REVIEW: 3,
    State.DONE: 4,
    State.ACCEPTED: 4,
}

CRITERION_NOT_READ = "This criterion could not be read."


def plan_tab(page: Page) -> str:
    """The whole tab: open pull requests not read, the four names once, then blocks of lots, or one list
    when there is no lot."""
    if not page.deliverables and not page.lots:
        return "<p>No deliverable is planned.</p>"
    try:
        lots = _in_order(page.lots)
    except ValueError:
        lots = list(page.lots)
    return pulls_unread(page) + form(page, lots) + _track_head() + _blocks(page)


def _in_order(lots: Sequence[Lot]) -> list[Lot]:
    """The lots in the order of their blocks: by depth, then as the page holds them."""
    depth = depths(lots)
    return sorted(lots, key=lambda lot: depth[lot.id])


def _track_head() -> str:
    """The four names of the track, on the same grid as the rows, above them.
    One child, `.names`, so the header stays one grid item of five columns.
    Hidden from a screen reader, the word of each row says the state."""
    names = "".join(f"<span>{word}</span>" for word in TRACK_WORDS)
    return f'<div class="track-head" aria-hidden="true"><div class="names">{names}</div></div>'


# The four names of the track cells.
TRACK_WORDS = ("Free", "In progress", "In review", "Delivered")


def _blocks(page: Page) -> str:
    """One block per lot, in `depths` order then page order; the deliverables
    of no lot close the page in a last block. A broken graph keeps the page
    whole: the message stands, then the list as without lots."""
    if not page.lots:
        return _list(page.deliverables, page)
    try:
        lots = _in_order(page.lots)
        states = lot_states(page.deliverables, page.lots)
    except ValueError as error:
        return f"<p>The plan could not be drawn: {escape(str(error))}</p>{_list(page.deliverables, page)}"
    in_a_lot: set[str] = set()
    lines: list[str] = []
    linked = anchors(page.lots)
    for lot in lots:
        lines.append(_lot_block(page, lot, states[lot.id], linked))
        in_a_lot.update(lot.deliverables)
    loose = [item for item in page.deliverables if item.id not in in_a_lot]
    if loose:
        lines.append(_loose_block(loose, page))
    return "".join(lines)


def _lot_block(page: Page, lot: Lot, found: LotState, linked: dict[str, str]) -> str:
    """The block of a lot, the source of its side panel too: every lot it names
    is a link to that lot's block."""
    return (
        f'<article class="plan-lot {found.state.value}" id="{linked[lot.id]}">'
        f"{_title(lot)}"
        f'<p class="is">{icon(found.state)}{_said(page, lot, found, linked)}</p>'
        f"{_early_line(found, linked)}"
        f"{_unlocks(page, lot.id, linked)}"
        f"{_list(deliverables_of(page, lot), page)}"
        "</article>"
    )


def _said(page: Page, lot: Lot, found: LotState, linked: dict[str, str]) -> str:
    """The state's sentence; here a waiting lot names every lot it waits for,
    where its card counts them from three. The links stand in one `span`, so the
    line's flex lays the sentence out as one piece."""
    if found.state == State.WAITING:
        return f"<span>{WORDS[State.WAITING]} for {_lot_links(found.waits_for, linked)}</span>"
    return escape(sentence(page, lot, found))


def _early_line(found: LotState, linked: dict[str, str]) -> str:
    """A lot whose work started while it waits says so: the waiting sentence
    names what it waits for, `early` is the second fact, and the same join
    reads the names, so a sentence never joins two ways."""
    if not found.early:
        return ""
    return f'<p class="early">{early_sentence(found, _lot_links(found.waits_for, linked))}</p>'


def _lot_links(idents: Sequence[str], linked: dict[str, str]) -> str:
    """The lots named, each a link to its block."""
    return listing([f'<a href="#{linked[ident]}">{escape(ident)}</a>' for ident in idents])


def _title(lot: Lot) -> str:
    """The lot's key square and its name."""
    return f'<h3><span class="key">{escape(lot.id)}</span>{escape(lot_name(lot))}</h3>'


def _unlocks(page: Page, ident: str, linked: dict[str, str]) -> str:
    """The lots that come after this one, in the page's order; no line when none."""
    after = unlocks_of(page, ident)
    if not after:
        return ""
    return f'<p class="unlocks">Unlocks {_lot_links(after, linked)}</p>'


def _loose_block(items: Sequence[Deliverable], page: Page) -> str:
    """The deliverables no lot holds: the same rows, one block without a lot."""
    return f'<article class="plan-lot"><h3>{NOT_IN_A_LOT}</h3>{_list(items, page)}</article>'


def _list(items: Sequence[Deliverable], page: Page) -> str:
    """The rows of a block: a deferred or dropped deliverable leaves `ul.rows`
    and sits under "Set apart"; no header when none is set apart."""
    apart = [item for item in items if item.state in APART]
    rows = [item for item in items if item.state not in APART]
    out = '<ul class="rows">' + "".join(_row(item, page) for item in rows) + "</ul>"
    if apart:
        out += "<h4>Set apart</h4>"
        out += '<ul class="rows apart">' + "".join(_row(item, page) for item in apart) + "</ul>"
    return out


def _row(item: Deliverable, page: Page) -> str:
    """One deliverable, a native `details`: the `summary` holds the five cells,
    the state is on it, so the sheet paints its fill from the row's own class;
    the proof of the deliverable opens below, in `div.more`."""
    cells = (
        f'<span class="id">{escape(item.id)}</span>'
        f'<span class="title">{marks(escape(item.title))}{_still_after(item, page)}</span>'
        f"{_state(item.state)}"
        f"{_holder_cell(item, page.project.name)}"
        f'<span class="pr">{escape(f"#{item.pull_request}") if item.pull_request else ""}</span>'
    )
    return (
        f'<li class="row-item" {row_data(item, page)}>'
        f'<details><summary class="row {item.state.value}">{cells}</summary>'
        f"{_more(item, page)}"
        "</details>"
        "</li>"
    )


def _still_after(item: Deliverable, page: Page) -> str:
    """What the deliverable comes after and is known not to be delivered, under its
    title; the space before it keeps the search from joining two words."""
    of = {other.id: other.state for other in page.deliverables}
    settled = DELIVERED | APART
    left = [i for i in item.after if of.get(i, State.UNKNOWN) not in settled | {State.UNKNOWN}]
    if item.state in settled or not left:
        return ""
    return f' <span class="order">After {escape(listing(left))}, still to be delivered</span>'


def _order(item: Deliverable, page: Page) -> list[str]:
    """The place the plan gives the deliverable among the others, both ways."""
    unlocks = [other.id for other in page.deliverables if item.id in other.after]
    said = (("After", item.after), ("Unlocks", unlocks))
    return [f"<p>{word} {escape(listing(idents))}</p>" for word, idents in said if idents]


def _holder_cell(item: Deliverable, project: str) -> str:
    """The holder cell: the name as it reads, the full one in `title`."""
    every, shown = who_label(item.holders, project)
    if not every:
        return '<span class="holder"></span>'
    if item.stale:
        every, shown = f"{every}, hold gone stale", f"{shown} (stale)"
    return f'<span class="holder" title="{escape(every)}">{escape(shown)}</span>'


def _more(item: Deliverable, page: Page) -> str:
    """What orders and proves the deliverable, only what
    exists; nothing recorded says so, never a guess."""
    project = page.project
    facts = _order(item, page)
    if item.criteria:
        criteria = "".join(f"<li>{_criterion(criterion)}</li>" for criterion in item.criteria)
        facts.append(f"<h4>Acceptance criteria</h4><ul>{criteria}</ul>")
    if item.module:
        facts.append(f"<p>Module: {escape(item.module)}</p>")
    if item.issue is not None:
        facts.append(f"<p>Issue {forge_link(project, f'issues/{item.issue}', f'#{item.issue}')}</p>")
    if item.pull_request is not None:
        facts.append(
            f"<p>Pull request {forge_link(project, f'pull/{item.pull_request}', f'#{item.pull_request}')}</p>"
        )
    if not facts:
        return '<div class="more"><p>No criterion, module or issue is recorded.</p></div>'
    return '<div class="more">' + "".join(facts) + "</div>"


def _criterion(text: str | None) -> str:
    return CRITERION_NOT_READ if text is None else marks(escape(text))


def forge_link(project: Project, path: str, text: str) -> str:
    """A link to the forge, or the same text plain when the project has no web address."""
    if not (project.url or "").startswith(("https://", "http://")):
        return escape(text)
    return f'<a href="{escape(f"{project.url}/{path}")}">{escape(text)}</a>'


def _state(state: State) -> str:
    """The track and the one word of the state now. The track holds four cells
    and its icon only, hidden from a screen reader: the word stands beside it,
    the only one said. A state apart fills no cell, so its word is on the page
    and it keeps no track: `unknown` keeps its dashed track."""
    filled = FILLED.get(state, 0)
    said = (
        f'<span class="sr">{WORDS[state]}</span>' if filled else f'<span class="word">{WORDS[state]}</span>'
    )
    if state in APART:
        return f'<span class="state">{said}</span>'
    cells = "".join(
        f'<i class="on">{icon(state) if no == filled - 1 else ""}</i>' if no < filled else "<i></i>"
        for no in range(len(TRACK))
    )
    return f'<span class="state"><span class="track" aria-hidden="true">{cells}</span>{said}</span>'
