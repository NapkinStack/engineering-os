"""The map of lots on the overview page: columns by depth, each lot its card."""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, replace
from html import escape

from .hints import term
from .layout import Link, Map, place
from .model import Deliverable, Lot, LotState, Page, State
from .state import APART, DELIVERED, chain, count, lot_states

# One sentence per lot state that needs no look-up.
WORDS = {
    State.ACCEPTED: "Accepted",
    State.DONE: "Delivered",
    State.REVIEW: "In review",
    State.PROGRESS: "In progress",
    State.WAITING: "Waiting",
    State.FREE: "Free",
    State.DEFERRED: "Deferred",
    State.DROPPED: "Dropped",
    State.UNKNOWN: "Not read",
}

# The drawing of each state, written inside its own card, without a shared
# symbol and without an inline style: the sheet paints the colour from the
# card's state class.
ICONS = {
    State.DONE: '<path d="M3.5 8.5l3 3 6-7"/>',
    State.REVIEW: (
        '<path d="M1.5 8s2.4-4.5 6.5-4.5S14.5 8 14.5 8s-2.4 4.5-6.5 4.5S1.5 8 1.5 8z"/>'
        '<circle cx="8" cy="8" r="1.8"/>'
    ),
    State.PROGRESS: '<circle cx="8" cy="8" r="6"/><path d="M8 4.5V8l2.5 1.8"/>',
    State.WAITING: '<path d="M5.5 3.5v9M10.5 3.5v9"/>',
    State.FREE: '<circle cx="8" cy="8" r="5.5" stroke-dasharray="3 2.6"/>',
    State.ACCEPTED: '<circle class="fill" cx="8" cy="8" r="7"/>'
    '<path class="mark" d="M5 8.2l2.2 2.2 3.8-4.4"/>',
    State.DROPPED: '<path d="M4 4l8 8M12 4l-8 8"/>',
    State.UNKNOWN: (
        '<circle cx="8" cy="8" r="6.5"/><path d="M6 6.4a2 2 0 1 1 3.3 1.6L8 9.3v1.1"/><path d="M8 12.3v.1"/>'
    ),
    State.DEFERRED: '<path d="M4.5 8h6.5M8 5l3 3-3 3"/>',
}


def icon(state: State) -> str:
    """The state's drawing, written in the card: the sentence already says the
    state, so the icon is hidden from a screen reader. Its colour comes from
    the card's state class in the sheet, never from an inline style."""
    return f'<svg class="i" viewBox="0 0 16 16" aria-hidden="true">{ICONS[state]}</svg>'


# Over this many deliverables in one lot: one segment per state, its width by
# the count. Up to it, one segment per deliverable, in the lot's own order.
_MAX_SEGMENTS = 12


# The words of the text equivalent, lowercase: `WORDS` in lower case. None of
# them takes an s, at any count.


def _strip(deliverables: list[Deliverable], counts: dict[State, int]) -> str:
    """The deliverables of the lot as one strip: one segment per deliverable up
    to 12, then one per state present, the width scaled on 12. No inline style:
    the sheet paints every segment from its state class."""
    if len(deliverables) <= _MAX_SEGMENTS:
        segments = "".join(f'<i class="{d.state.value}"></i>' for d in deliverables)
    else:
        total = len(deliverables)
        segments = "".join(
            f'<i class="{state.value} n{max(1, round(count * _MAX_SEGMENTS / total))}"></i>'
            for state, count in counts.items()
            if count
        )
    return f'<p class="strip" aria-hidden="true">{segments}</p>'


def _strip_text(deliverables: list[Deliverable], counts: dict[State, int]) -> str:
    """The strip said in words, for a screen reader: "4 deliverables: 2 in
    progress, 2 free.", the states in the order of the `State` enum."""
    parts = [f"{count} {WORDS[state].lower()}" for state, count in counts.items() if count]
    total = len(deliverables)
    label = "deliverable" if total == 1 else "deliverables"
    return f'<p class="sr">{total} {label}: {", ".join(parts)}.</p>'


def deliverables_of(page: Page, lot: Lot) -> list[Deliverable]:
    """The lot's deliverables, in the lot's own order."""
    by_id = {d.id: d for d in page.deliverables}
    return [by_id[ident] for ident in lot.deliverables]


def sentence(page: Page, lot: Lot, found: LotState) -> str:
    if found.state == State.REVIEW:
        return _review_sentence(page, lot)
    if found.state == State.WAITING:
        return _waiting_sentence(found)
    return WORDS[found.state]


def _review_sentence(page: Page, lot: Lot) -> str:
    numbers = _review_pull_requests(page, lot)
    if not numbers:
        return WORDS[State.REVIEW]
    if len(numbers) == 1:
        return f"In review, #{numbers[0]}"
    return f"In review, {len(numbers)} PRs"


def _review_pull_requests(page: Page, lot: Lot) -> list[int]:
    by_id = {d.id: d for d in page.deliverables}
    numbers = set()
    for ident in lot.deliverables:
        deliverable = by_id.get(ident)
        if deliverable is None or deliverable.state != State.REVIEW:
            continue
        if deliverable.pull_request is not None:
            numbers.add(deliverable.pull_request)
    return sorted(numbers)


def _collapsed(names: Sequence[str]) -> str:
    """The lots a sentence names, in one reading: "B", "B and T", "3 lots".
    The join is `listing`, so a sentence never joins two ways."""
    return f"{len(names)} lots" if len(names) >= 3 else listing(names)


def _waiting_sentence(found: LotState) -> str:
    return f"Waiting for {_collapsed(found.waits_for)}"


def early_sentence(found: LotState, named: str = "") -> str:
    """A lot whose work started while it waits says so: "Started before B
    is delivered", "Started before B and T are delivered",
    "Started before 3 lots are delivered". No escaping and no final
    period: each caller escapes and punctuates as it writes. `named` takes the
    place of the collapsed names where every lot has room to be named."""
    verb = "is" if len(found.waits_for) == 1 else "are"
    return f"Started before {named or _collapsed(found.waits_for)} {verb} delivered"


def _early_sign(found: LotState) -> str:
    """A lot whose work started while it waits says so, for a screen reader: the
    names it waits for, the same as the state's own sentence."""
    if not found.early:
        return ""
    return f'<span class="sr">{escape(early_sentence(found))}.</span>'


def listing(names: Sequence[str]) -> str:
    """'F', 'F and D', 'F, D and G': the last name joins with "and", as every
    sentence of the page says. Escaping stays with whoever writes the HTML."""
    if len(names) >= 3:
        return f"{', '.join(names[:-1])} and {names[-1]}"
    return " and ".join(names)


def anchors(lots: Sequence[Lot]) -> dict[str, str]:
    """The id of each lot's block in Plan, by the lot's id, for every link to it:
    the key cleaned to the id characters, and a second lot of the same key reads
    `-2`, the first keeping the name it reads."""
    found: dict[str, str] = {}
    taken: set[str] = set()
    for lot in lots:
        clean = re.sub(r"[^A-Za-z0-9_-]", "-", lot.id)
        anchor, no = f"lot-{clean}", 1
        while anchor in taken:
            no += 1
            anchor = f"lot-{clean}-{no}"
        taken.add(anchor)
        found[lot.id] = anchor
    return found


def unlocks_of(page: Page, ident: str) -> list[str]:
    """The ids of the lots that come after this one, in the page's order."""
    return [other.id for other in page.lots if ident in other.after]


def _who_works(page: Page, lot: Lot) -> tuple[str, str]:
    """Who has the lot in hand, as `who_label` says it: those of its deliverables still
    to be delivered, without a duplicate, in alphabetical order."""
    left = [d for d in page.deliverables if d.id in lot.deliverables and d.state not in DELIVERED]
    names = sorted({name for item in left for name in item.holders})
    return who_label(names, page.project.name, stale_names(left))


def who_label(names: Sequence[str], project: str, stale: Collection[str] = ()) -> tuple[str, str]:
    """The first holder by short name, the rest counted: every full name for the
    `title`, one comma and a space apart, `Milo +1` beyond the first. `stale` names
    those whose hold was not renewed in time: said of each, once when it is all of them."""
    if not names:
        return "", ""
    extra = len(names) - 1
    shown = short_name(names[0], project)
    shown = f"{shown} +{extra}" if extra else shown
    if not any(name in stale for name in names):
        return ", ".join(names), shown
    if all(name in stale for name in names):
        return f"{', '.join(names)}, hold gone stale", f"{shown} (stale)"
    late = sum(name in stale for name in names)
    every = ", ".join(f"{name} (hold gone stale)" if name in stale else name for name in names)
    return every, f"{shown} ({late} stale)"


def stale_names(deliverables: Iterable[Deliverable]) -> set[str]:
    """Who has a stale hold on one of these."""
    return {name for item in deliverables if item.stale for name in item.holders}


def short_name(holder: str, project: str) -> str:
    """A holder as it reads beside a state's sentence: the `[bot]` mark and the
    project's own prefix fall away, case apart. Nothing is ever cut down to an
    empty name, so a name that is only the mark or only the prefix stays as it
    is; one prefix is cut, never two. An empty project has no prefix to cut."""
    name = holder[: -len("[bot]")] if holder.endswith("[bot]") else holder
    prefix = f"{project}-" if project else ""
    if prefix and name.lower().startswith(prefix.lower()) and len(name) > len(prefix):
        name = name[len(prefix) :]
    return name or holder


# Two deliverable ids stand in the name slot of a card; the rest is counted.
_IDS_SHOWN = 2


def _names_of_lot(lot: Lot) -> str:
    """What the name slot says when the lot carries no name: its deliverable ids,
    "D242", "D242, D243", then "D242, D243 and 1 more" beyond two. No name is
    invented."""
    ids = list(lot.deliverables)
    if len(ids) <= _IDS_SHOWN:
        return ", ".join(ids)
    return f"{', '.join(ids[:_IDS_SHOWN])} and {len(ids) - _IDS_SHOWN} more"


def _name_slot(lot: Lot, anchor: str, described: str) -> str:
    """The name of the lot, bold; the deliverable ids in its place when the lot
    has no name of its own, in normal weight and the same size. With an anchor
    the name is the link to the lot's block, which the sheet stretches over the
    whole card."""
    if lot.name != lot.id:
        opening, name = "<strong>", lot.name
    else:
        opening, name = '<strong class="names">', _names_of_lot(lot)
    text = escape(name)
    if anchor:
        text = f'<a href="#{anchor}"{described}>{text}</a>'
    return f"{opening}{text}</strong>"


def _sentence(page: Page, lot: Lot, found: LotState) -> str:
    """The state's sentence, escaped once, in the span that keeps it in its own
    place and in the `title` that reads it whole when the browser cuts it."""
    text = escape(sentence(page, lot, found))
    return f'<span class="says" title="{text}">{text}</span>'


@dataclass(frozen=True)
class Followed:
    """What a card of the map holds for the script, which computes nothing: the
    lot's rank among the lots, the ranks of its chain, and its sentence."""

    rank: int
    chain: tuple[int, ...]
    sentence: str


def followed(page: Page, lot: Lot, states: dict[str, LotState]) -> Followed:
    rank = {other.id: no for no, other in enumerate(page.lots)}
    before, after = chain(page.lots, lot.id)
    return Followed(
        rank[lot.id],
        tuple(sorted(rank[ident] for ident in before + after)),
        _chain_sentence(page, lot, states),
    )


def _chain_without(
    page: Page, lot: Lot, states: dict[str, LotState], out: set[State]
) -> Sequence[Sequence[str]]:
    """The lots before and after `lot`, none reached through a lot whose state is in `out`."""
    kept = {other.id for other in page.lots if other is lot or states[other.id].state not in out}
    cut = [replace(o, after=tuple(i for i in o.after if i in kept)) for o in page.lots if o.id in kept]
    return chain(cut, lot.id)


def _chain_sentence(page: Page, lot: Lot, states: dict[str, LotState]) -> str:
    """ "Meeting waits for Notes. Then it unlocks Screenshots." A lot delivered or
    set apart waits for nothing, and no lot waits for it nor through it; one set
    apart unlocks none; one state not read leaves what is waited for unknown."""
    own = states[lot.id].state
    names = {other.id: other.name if other.name != other.id else f"Lot {other.id}" for other in page.lots}
    settled = DELIVERED | APART
    waited, after = _chain_without(page, lot, states, APART if own in DELIVERED else settled)
    if own in settled:
        waited = ()
    if own in APART:
        after = ()
    before = chain(page.lots, lot.id)[0]
    waits = _collapsed([names[i] for i in waited])
    unlocks = _collapsed([names[i] for i in after])
    name = names[lot.id]
    if waited and State.UNKNOWN in {states[ident].state for ident in (lot.id, *waited)}:
        return f"What {name} waits for was not read. It unlocks {unlocks or 'no lot'}."
    if waited and after:
        return f"{name} waits for {waits}. Then it unlocks {unlocks}."
    if waited:
        return f"{name} waits for {waits}. It unlocks no lot."
    if before and all(states[ident].state in DELIVERED for ident in before):
        return f"Everything before {name} is delivered. It unlocks {unlocks or 'no lot'}."
    if after:
        return f"{name} waits for no lot. It unlocks {unlocks}."
    return f"{name} waits for no lot and unlocks none."


def card(page: Page, lot: Lot, found: LotState, anchor: str = "", follow: Followed | None = None) -> str:
    """The card of a lot; the Guide's invented one has no block to link to, and
    no chain to follow."""
    key = escape(lot.id)
    data, described, said = "", "", ""
    if follow:
        ident = f"chain-{follow.rank}"
        data = f' data-lot="{follow.rank}" data-chain="{" ".join(map(str, follow.chain))}"'
        described = f' aria-describedby="{ident}"'
        said = f'<span class="sr chain" id="{ident}">{escape(follow.sentence)}</span>'
    name = _name_slot(lot, anchor, described)
    full, shown = _who_works(page, lot)
    worker = f'<span class="who" title="{escape(full)}">{escape(shown)}</span>' if full else ""
    deliverables = deliverables_of(page, lot)
    counts = count(deliverables)
    return (
        f'<li class="lot {found.state.value}"{data}>'
        f'<p class="name"><span class="key">{key}</span>{name}</p>'
        f'<p class="is">{icon(found.state)}{_sentence(page, lot, found)}{worker}</p>'
        f"{_strip(deliverables, counts)}{_strip_text(deliverables, counts)}{_early_sign(found)}{said}"
        "</li>"
    )


def lots_map(page: Page) -> str:
    """The whole map block, or nothing when the project has no lots.

    A broken `after` graph or a lot naming an unknown deliverable keeps the
    page whole: the block then says only that the map could not be drawn.
    """
    if not page.lots:
        return ""
    try:
        states = lot_states(page.deliverables, page.lots)
        placed = place(page.lots)
    except ValueError as error:
        # A broken graph must not take the page down with it: the block keeps
        # its title and says what is wrong.
        return _broken(str(error))
    by_id = {lot.id: lot for lot in page.lots}
    return _block(page, placed, by_id, states)


def open_map(sentence: str) -> str:
    """The opening the map block always starts with: its box, its title, its
    question and the scrolling canvas named by that title. Both blocks that
    write a map call it, so the region and its label stay the same."""
    return (
        '<div class="map">'
        '<h3 id="map-title">What is moving</h3>'
        f"<p>{sentence}</p>"
        '<div class="canvas" role="region" aria-labelledby="map-title" tabindex="0">'
    )


def _broken(message: str) -> str:
    return (
        '<div class="map">'
        '<h3 id="map-title">What is moving</h3>'
        f"<p>The map could not be drawn: {escape(message)}</p>"
        "</div>"
    )


def _block(page: Page, placed: Map, by_id: dict[str, Lot], states: dict[str, LotState]) -> str:
    # The legend says what is seen at rest.
    kinds = {_kind(link, states) for link in placed.links if not _hidden(link, states)}
    lines = [
        open_map(f"Each card is a {term('lot', 'lot')}."),
        '<div class="field" data-rest>',
    ]
    if placed.links:
        lines.append(_links(page, placed, states))
    lines.append('<ol class="cols">')
    linked = anchors(page.lots)
    columns = _columns(placed)
    for column_no, column in enumerate(columns):
        lines.append(f'<li class="col"><p class="when">{_title(column_no, len(columns))}</p>')
        lines.append("<ul>")
        lines.extend(
            card(page, by_id[ident], states[ident], linked[ident], followed(page, by_id[ident], states))
            for ident in column
        )
        lines.append("</ul></li>")
    lines.append("</ol>")
    lines.append("</div>")  # field
    lines.append("</div>")  # canvas
    if kinds:
        lines.append(_legend(kinds))
    # The script shows this line at rest, and again after a followed chain.
    lines.append(f"<template>Point at a {term('lot', 'lot')} to follow its chain.</template>")
    lines.append("</div>")  # map
    return "".join(lines)


def _hidden(link: Link, states: dict[str, LotState]) -> bool:
    """A delivered link that jumps a column is seen only when its chain is followed."""
    return link.jumps and _kind(link, states) == "met"


def _kind(link: Link, states: dict[str, LotState]) -> str:
    """`met` when the lot the link comes from is delivered, `open` otherwise."""
    return "met" if states[link.before].state in DELIVERED else "open"


def _links(page: Page, placed: Map, states: dict[str, LotState]) -> str:
    """One SVG layer of curves under the cards, the size the layout gives the map.
    No inline style: the sheet paints every path from its class."""
    rank = {lot.id: no for no, lot in enumerate(page.lots)}
    paths = "".join(
        f'<path class="{_kind(link, states)}{" far" if _hidden(link, states) else ""}" d="{_curve(link)}" '
        f'data-from="{rank[link.before]}" data-to="{rank[link.after]}"/>'
        for link in placed.links
    )
    return (
        f'<svg class="links" aria-hidden="true" width="{placed.width}" height="{placed.height}" '
        f'viewBox="0 0 {placed.width} {placed.height}">{paths}</svg>'
    )


def _curve(link: Link) -> str:
    """A curve from the start to the end port, horizontal at both ends: the
    control points sit at the middle of the gap, at the height of each port."""
    x1, y1 = link.start
    x2, y2 = link.end
    middle = _number((x1 + x2) / 2)
    return (
        f"M{_number(x1)} {_number(y1)} C{middle} {_number(y1)} "
        f"{middle} {_number(y2)} {_number(x2)} {_number(y2)}"
    )


def _number(value: float) -> str:
    """One decimal at most, and no trailing zero: the markup stays short."""
    return f"{round(value, 1):g}"


# What each kind of line says, in the order they are drawn.
LEGEND = {"met": "Way is clear", "open": "Still to merge"}


def _legend(kinds: set[str]) -> str:
    """What each kind of line means, under the map, only for the kinds drawn.
    Each line is the small drawing of the link itself, same class, same sheet."""
    lines = "".join(
        f'<li><svg class="{kind}" width="32" height="8" aria-hidden="true">'
        f'<path d="M1 4 H31"/></svg>{LEGEND[kind]}</li>'
        for kind in ("met", "open")
        if kind in kinds
    )
    return f'<ul class="legend">{lines}</ul>'


def _columns(placed: Map) -> list[list[str]]:
    """Lots per column, left to right, top to bottom: the placed corners say both."""
    columns: dict[int, list[str]] = {}
    for ident, (x, _y) in placed.cards.items():
        columns.setdefault(int(x), []).append(ident)
    return [sorted(column, key=lambda i: placed.cards[i][1]) for _, column in sorted(columns.items())]


def _title(column_no: int, total: int) -> str:
    """What the reader needs to know of one column: when its lots may start."""
    if column_no == 0:
        return "Can start at once"
    if column_no == total - 1:
        return "Last"
    return "Then"
