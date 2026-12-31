"""What merges next: the expected order of `merge_order`, in Overview's right column.

The first step is the one raised card, four follow as rows and the rest fold.
"""

from __future__ import annotations

from html import escape

from .dates import plural
from .filters import lot_name
from .lots_map import WORDS, short_name, stale_names, who_label
from .marks import marks
from .model import Deliverable, Lot, MergeStep, Page, State
from .plan_tab import forge_link
from .sources.forge import OPEN
from .state import APART, DELIVERED, lot_states, merge_order

# Rows under the card before the rest fold.
_ROWS = 4


def merge_line(page: Page) -> str:
    """The whole block, or nothing when there is nothing true to say."""
    if page.cycle is None:
        return ""
    unread = any(item.what == OPEN for item in page.unread)
    notes = ["<p>Pull requests could not be read.</p>"] if unread else []
    try:
        steps = merge_order(page.deliverables, page.lots)
        states = lot_states(page.deliverables, page.lots)
    except ValueError:
        notes.append("<p>The order of merges could not be worked out.</p>")
        return _section(notes)
    if not steps:
        counted = [item.state for item in page.deliverables if item.state not in APART]
        # Without lots, work with no pull request yet is in no step: something is left.
        if counted and not unread and all(state in DELIVERED for state in counted):
            notes.append("<p>Nothing is left to merge.</p>")
        return _section(notes) if notes else ""
    of = {item.id: item for item in page.deliverables}
    lots = {lot.id: lot for lot in page.lots}
    first = steps[0]
    state = State.REVIEW if first.lot is None else states[first.lot].state
    parts = [*notes, _card(page, first, state, of, lots)]
    rows, rest = steps[1 : _ROWS + 1], steps[_ROWS + 1 :]
    if rows:
        parts.append(_list(page, 2, rows, of, lots))
    if rest:
        parts.append(
            f"<details><summary>{len(rest)} more, in expected order</summary>"
            f"{_list(page, _ROWS + 2, rest, of, lots)}</details>"
        )
    order = "the lots ask for" if page.lots else "of the pull request numbers"
    parts.append(f'<p class="promise">The order {order}. It can change.</p>')
    return _section(parts)


def _section(parts: list[str]) -> str:
    return "\n".join(
        [
            '<section class="merges" aria-labelledby="merges-title">',
            '<h3 id="merges-title">Expected next</h3>',
            *parts,
            "</section>",
        ]
    )


def _card(page: Page, step: MergeStep, state: State, of: dict[str, Deliverable], lots: dict[str, Lot]) -> str:
    """Its colour is its state's, and the state's word stands in it."""
    lines = [f'<div class="next {state.value}">', f'<p class="word">{WORDS[state]}</p>']
    if step.lot is None:
        link = forge_link(page.project, f"pull/{step.pull_request}", f"Pull request #{step.pull_request}")
        lines.append(f'<p class="title">{link}</p>')
        lines.extend(f"<p>{marks(escape(of[ident].title or ident))}</p>" for ident in step.deliverables)
    else:
        lines.append(f'<p class="title">{escape(lot_name(lots[step.lot]))}</p>')
        unread = _unread(step, of)
        coming = len(step.deliverables) - unread
        said = [f"{plural(coming, 'deliverable')} to come"] if coming else []
        if unread:
            said.append(f"{unread} not read" if coming else f"{plural(unread, 'deliverable')} not read")
        lines.append(f"<p>{', '.join(said)}</p>")
    names = sorted({name for ident in step.deliverables for name in of[ident].holders})
    if names:
        late = stale_names(of[ident] for ident in step.deliverables)
        shown = ", ".join(short_name(name, page.project.name) + " (stale)" * (name in late) for name in names)
        every = who_label(names, page.project.name, late)[0]
        lines.append(f'<p class="holders"><span title="{escape(every)}">{escape(shown)}</span></p>')
    lines.append("</div>")
    return "".join(lines)


def _unread(step: MergeStep, of: dict[str, Deliverable]) -> int:
    """How many may be delivered already: nothing says they are still to come."""
    return sum(of[ident].state == State.UNKNOWN for ident in step.deliverables)


def _list(
    page: Page,
    start: int,
    steps: tuple[MergeStep, ...],
    of: dict[str, Deliverable],
    lots: dict[str, Lot],
) -> str:
    rows = []
    for step in steps:
        if step.lot is None:
            link = forge_link(page.project, f"pull/{step.pull_request}", f"#{step.pull_request}")
            titles = ", ".join(marks(escape(of[ident].title or ident)) for ident in step.deliverables)
            rows.append(f'<li class="request"><p>{link} {titles}</p></li>')
        else:
            unread = ", not read" if _unread(step, of) == len(step.deliverables) else ""
            rows.append(f'<li class="coming"><p>{escape(lot_name(lots[step.lot]))}{unread}</p></li>')
    return f'<ol start="{start}">{"".join(rows)}</ol>'
