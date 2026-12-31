"""A project without lots: its deliverables, one column per state present.

The lot map has no card to draw here, so the overview names the deliverables
itself.
"""

from __future__ import annotations

from html import escape

from .hints import term
from .lots_map import WORDS, icon, open_map, who_label
from .marks import marks
from .model import Deliverable, Page, State
from .state import DELIVERED

# Over this many deliverables in one column: the rest hide behind a `details`.
_MAX_ITEMS = 5

# The columns read as the rest of the page: from free to delivered, then the
# states set apart. Only a lot waits, so no column does.
_ORDER = (
    State.FREE,
    State.PROGRESS,
    State.REVIEW,
    State.DONE,
    State.ACCEPTED,
    State.DEFERRED,
    State.DROPPED,
    State.UNKNOWN,
)


def state_board(page: Page) -> str:
    """The whole block, or nothing when the project has lots or no deliverable."""
    if page.lots or not page.deliverables:
        return ""
    lines = [open_map(_sentence(page)), '<ol class="cols board">']
    for state, deliverables in _by_state(page.deliverables):
        lines.extend(_column(state, deliverables, page.project.name))
    lines.extend(["</ol>", "</div>", "</div>"])
    return "".join(lines)


def _sentence(page: Page) -> str:
    """What the columns are, after the lots nstack refused: the Guide holds the reason."""
    refused = any(item.what == "lots" for item in page.unread)
    if refused:
        return f"The {term('lot', 'lots')} could not be read, the Guide says why. Each column is a state."
    return f"This cycle has no {term('lot', 'lots')}: each column is a state."


def _by_state(deliverables: tuple[Deliverable, ...]) -> list[tuple[State, list[Deliverable]]]:
    """The deliverables of each state present, in the order of `_ORDER`,
    each one keeping its place in the page's order."""
    grouped: dict[State, list[Deliverable]] = {}
    for deliverable in deliverables:
        grouped.setdefault(deliverable.state, []).append(deliverable)
    return [(state, grouped[state]) for state in _ORDER if state in grouped]


def _column(state: State, deliverables: list[Deliverable], project: str) -> list[str]:
    shown, rest = deliverables[:_MAX_ITEMS], deliverables[_MAX_ITEMS:]
    title = f"{WORDS[state]}, {len(deliverables)}"
    lines = [
        f'<li class="col {state.value}"><p class="when">{icon(state)}{escape(title)}</p>',
        f'<ul class="items">{"".join(_item(item, project) for item in shown)}</ul>',
    ]
    if rest:
        lines.append(f"<details><summary>{len(rest)} more</summary>")
        lines.append(f'<ul class="items">{"".join(_item(item, project) for item in rest)}</ul></details>')
    lines.append("</li>")
    return lines


def _item(deliverable: Deliverable, project: str) -> str:
    """One deliverable: its key, its title, and who has it while it is not delivered."""
    holder = _holder_of(deliverable, project)
    title = escape(deliverable.title)
    return (
        f'<li class="item"><span class="key">{escape(deliverable.id)}</span>'
        f'<span class="what" title="{title}">{marks(title)}</span>{holder}</li>'
    )


def _holder_of(deliverable: Deliverable, project: str) -> str:
    """The holder by its short name, the full one in `title`; empty for
    none and for a delivered deliverable: its holder is past news once the work
    has landed."""
    if not deliverable.holders or deliverable.state in DELIVERED:
        return ""
    every, shown = who_label(deliverable.holders, project)
    if deliverable.stale:
        every, shown = f"{every}, hold gone stale", f"{shown} (stale)"
    return f'<span class="who" title="{escape(every)}">{escape(shown)}</span>'
