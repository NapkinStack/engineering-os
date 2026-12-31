"""The search and filters of Plan: the form, and what each row carries for it.

Pure: a model in, HTML out. The form is `hidden`: without the script nothing
could answer it. A row says its holders and lots by rank, the same ranks as the
options, so no name is ever cut apart again in the browser.
"""

from __future__ import annotations

from collections.abc import Sequence
from html import escape

from .lots_map import WORDS, icon
from .model import Deliverable, Lot, Page, State

NOT_IN_A_LOT = "Not in a lot"

# The page's usual order: the track, then what stands apart, then what was not read.
_PILLS = (
    State.FREE,
    State.PROGRESS,
    State.REVIEW,
    State.DONE,
    State.ACCEPTED,
    State.DEFERRED,
    State.DROPPED,
    State.UNKNOWN,
)


def lot_name(lot: Lot) -> str:
    """A lot whose name is its id is called "Lot B", never a guess of a name it
    does not carry."""
    return f"Lot {lot.id}" if lot.name == lot.id else lot.name


def row_data(item: Deliverable, page: Page) -> str:
    """The attributes of a row's item: its rank, state, holders and lots."""
    names = _holders(page)
    holders = " ".join(str(names.index(name)) for name in item.holders)
    lots = " ".join(str(no) for no, lot in enumerate(page.lots) if item.id in lot.deliverables)
    return (
        f'data-n="{page.deliverables.index(item)}" data-state="{item.state.value}" '
        f'data-holders="{holders}" data-lots="{lots}"'
    )


def form(page: Page, lots: Sequence[Lot]) -> str:
    """The form above the track head; `lots` in the order of their blocks."""
    total = len(page.deliverables)
    if not total:
        return ""
    return (
        f'<form class="filters" role="search" autocomplete="off" hidden data-total="{total}">'
        '<div class="find"><label for="filter-search">Search</label>'
        '<input id="filter-search" type="search" autocomplete="off" aria-keyshortcuts="/">'
        '<button type="button" class="slash" aria-pressed="true">Shortcut <kbd>/</kbd></button></div>'
        '<details class="choices"><summary>Filters</summary><div class="choice-row">'
        f"{_pills(page)}{_lot_select(page, lots)}{_holder_select(page)}"
        "</div></details>"
        f'<p class="found"><span role="status">{total} deliverable{"" if total == 1 else "s"}</span> '
        '<button type="button" class="clear" hidden>Clear</button></p>'
        "</form>"
    )


def _holders(page: Page) -> list[str]:
    """Every full holder name, alphabetically, case apart."""
    names = {name for item in page.deliverables for name in item.holders}
    return sorted(names, key=lambda name: (name.casefold(), name))


def _pills(page: Page) -> str:
    present = {item.state for item in page.deliverables}
    pills = "".join(
        f'<button type="button" class="pill {state.value}" aria-pressed="false" '
        f'data-state="{state.value}">{icon(state)}{WORDS[state]}</button>'
        for state in _PILLS
        if state in present
    )
    return f'<div class="pills" role="group" aria-label="State">{pills}</div>'


def _lot_select(page: Page, lots: Sequence[Lot]) -> str:
    choices = [(str(page.lots.index(lot)), lot_name(lot)) for lot in lots]
    held = {ident for lot in page.lots for ident in lot.deliverables}
    if any(item.id not in held for item in page.deliverables):
        choices.append(("none", NOT_IN_A_LOT))
    return _select("filter-lot", "Lot", "All lots", choices)


def _holder_select(page: Page) -> str:
    choices = [(str(no), name) for no, name in enumerate(_holders(page))]
    if any(not item.holders for item in page.deliverables):
        choices.append(("none", "No holder"))
    return _select("filter-holder", "Holder", "All holders", choices)


def _select(ident: str, label: str, every: str, choices: list[tuple[str, str]]) -> str:
    """A labelled select; none when there is nothing to choose between."""
    if len(choices) < 2:
        return ""
    options = "".join(
        f'<option value="{value}">{escape(text)}</option>' for value, text in [("", every), *choices]
    )
    return (
        f'<div class="choose"><label for="{ident}">{label}</label>'
        f'<select id="{ident}" autocomplete="off">{options}</select></div>'
    )
