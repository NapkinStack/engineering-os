"""Guide tab: what the words and figures mean.

Returns HTML with four sections, each a <section> with its <h3>:
1. How to read a lot
2. The life of a deliverable
3. Where the figures come from
4. Words used here
"""

from __future__ import annotations

import html
from datetime import date, datetime

from .hints import FIGURE_SOURCES, GUIDE_WORDS, LIFE, term
from .lots_map import WORDS, card, icon
from .model import Cycle, Deliverable, Lot, LotState, Page, Project, State
from .reads import sources
from .state import lot_states

# Invented data: lot B, holder Robin, one delivered, one in progress, one free.
_INVENTED_PROJECT = Project(name="Acme", url=None, commit=None, read_at=datetime(2026, 12, 24, 19, 2))
_INVENTED_CYCLE = Cycle(
    number=3,
    name="Alpha",
    file="cycles/alpha.yaml",
    start=date(2026, 12, 1),
    end=date(2026, 12, 15),
    day=1,
    length=14,
)
_INVENTED_DELIVERABLES = (
    Deliverable(
        id="D101",
        title="Deliverable D101",
        module=None,
        state=State.DONE,
        holder=None,
        pull_request=None,
        issue=None,
        criteria=(),
    ),
    Deliverable(
        id="D102",
        title="Deliverable D102",
        module=None,
        state=State.PROGRESS,
        holder="Robin",
        pull_request=None,
        issue=None,
        criteria=(),
    ),
    Deliverable(
        id="D103",
        title="Deliverable D103",
        module=None,
        state=State.FREE,
        holder=None,
        pull_request=None,
        issue=None,
        criteria=(),
    ),
)
_INVENTED_LOT = Lot(id="B", name="B", deliverables=("D101", "D102", "D103"), after=())


def _build_invented_page() -> Page:
    """Minimal Page containing the invented lot and its three deliverables."""
    return Page(
        project=_INVENTED_PROJECT,
        cycle=_INVENTED_CYCLE,
        deliverables=_INVENTED_DELIVERABLES,
        lots=(_INVENTED_LOT,),
        needs=None,
        checks_passed=None,
        past=(),
        unread=(),
    )


def _lot_state_for_lot(page: Page) -> LotState:
    states = lot_states(page.deliverables, page.lots)
    return states[_INVENTED_LOT.id]


def _capitalise_first_char(word: str) -> str:
    return word[:1].upper() + word[1:]


# The four rarer states listed below the main five, one sentence each.
_BELOW = (
    (
        State.WAITING,
        "Said of a lot only: a lot it comes after is not wholly delivered yet.",
    ),
    (State.DEFERRED, "Put off to a later cycle: it holds nothing back and never counts as delivered."),
    (State.DROPPED, "Given up: it holds nothing back and never counts as delivered."),
    (State.UNKNOWN, "What was read is not enough to tell its state, so it is not guessed."),
)

_NOTES = (
    (1, "Key", "The lot's short name in the plan."),
    (2, "Deliverables", "The ids of what the lot brings. Past two, the rest is counted."),
    (3, "State sentence", "Where the lot stands, from the states of its deliverables."),
    (4, "Holder", "Who holds its work. Several holders read as one name and a count."),
    (5, "Strip", "One segment for each deliverable, painted by its state. Past twelve, one for each state."),
    (
        6,
        "Link",
        "A line to another lot: solid when the way is clear, dashed when something is still to merge.",
    ),
)


# The hand-drawn leader lines, one per note, from the note's first line to the mark
# beside its part. Drawn in the fixed box of `.annotated` at its wide width (style/guide.css).
_LEADERS = (
    "M224 12C242 13 244 47 252 82S264 141 281 143",
    "M712 13C684 11 678 48 668 84S642 137 620 138",
    "M224 124C244 122 240 149 254 160S268 169 281 170",
    "M712 123C688 126 684 142 668 154S640 171 620 170",
    "M224 236C243 239 243 222 254 211S267 202 281 203",
    "M712 236C696 239 694 222 682 214S668 206 656 207",
)


def _leaders() -> str:
    paths = "".join(f'<path d="{d}"/>' for d in _LEADERS)
    return (
        '<svg class="leaders" width="936" height="336" viewBox="0 0 936 336" aria-hidden="true">'
        f"{paths}</svg>"
    )


def _life_li(state: State, true_sentence: str, next_sentence: str | None = None) -> str:
    """One <li> of the life section: the state's class, its icon and word, then one or two sentences."""
    drawing = icon(state)
    word = WORDS[state]
    true = html.escape(true_sentence)
    if state == State.ACCEPTED:  # the tab's first "cycle"
        true = true.replace("cycle", term("cycle", "cycle"))
    parts = [f'<p class="is">{drawing}{html.escape(word)}</p>', f"<p>{true}</p>"]
    if next_sentence is not None:
        parts.append(f"<p>{html.escape(next_sentence)}</p>")
    return f'<li class="{state.value}">' + "".join(parts) + "</li>"


def _note(number: int, word: str, text: str) -> str:
    """One note; the first two hold the tab's first "lot" and "deliverable"."""
    said = html.escape(text)
    if number == 1:
        said = said.replace("lot", term("lot", "lot"))
    if number == 2:
        word = term("deliverable", word)
    return f'<li><span class="num">{number}</span> <strong>{word}</strong>: {said}</li>'


def _part1_how_to_read() -> str:
    """First section: a real lot card inside a napkin, six numbered marks on it, six notes."""
    invent_page = _build_invented_page()
    lot_state = _lot_state_for_lot(invent_page)
    lot_card = card(invent_page, _INVENTED_LOT, lot_state)
    marks = "".join(f'<span class="num n{i}">{i}</span>' for i in range(1, 7))
    notes = "\n".join(_note(*note) for note in _NOTES)
    return (
        f'<section id="how-to-read-a-lot" aria-labelledby="how-to-read-a-lot-title">\n'
        f'  <h3 id="how-to-read-a-lot-title">How to read a lot</h3>\n'
        f'  <div class="annotated">\n'
        f'  <ul class="napkin" aria-hidden="true">\n'
        f"  {lot_card}\n"
        f'  <li class="marks">{marks}</li>\n'
        f"  </ul>\n"
        f"  {_leaders()}\n"
        f'  <ol class="notes">\n{notes}\n</ol>\n'
        f"  </div>\n"
        f"</section>"
    )


def _part2_life_of_deliverable() -> str:
    """Second section: five main sheets in an ordered list and four rarer states below."""
    five = "".join(
        _life_li(state, true_sentence, next_sentence) for state, true_sentence, next_sentence in LIFE
    )
    below = "".join(_life_li(state, sentence) for state, sentence in _BELOW)
    return (
        f'<section id="the-life-of-a-deliverable" aria-labelledby="the-life-of-a-deliverable-title">\n'
        f'  <h3 id="the-life-of-a-deliverable-title">The life of a deliverable</h3>\n'
        f'  <ol class="life">{five}</ol>\n'
        f"  <ul>{below}</ul>\n"
        f"</section>"
    )


def _part3_sources(page: Page) -> str:
    """Third section: sources read or not read, wrapped in a list."""
    figures = "".join(
        f'<p id="figure-{name}">{html.escape(said)}</p>' for name, said in FIGURE_SOURCES.items()
    )
    return (
        f'<section id="sources" aria-labelledby="where-the-figures-come-from-title">\n'
        f'  <h3 id="where-the-figures-come-from-title">Where the figures come from</h3>\n'
        f"  {sources(page)}\n"
        f"  {figures}\n"
        f"</section>"
    )


def _part4_words() -> str:
    """Fourth section: the words list, each word capitalised on its first character."""
    dt_dd = "\n".join(
        f"<dt>{_capitalise_first_char(word)}</dt><dd>{html.escape(definition)}</dd>"
        for word, definition in GUIDE_WORDS.items()
    )
    return (
        f'<section id="words-used-here" aria-labelledby="words-used-here-title">\n'
        f'  <h3 id="words-used-here-title">Words used here</h3>\n'
        f"  <dl>\n{dt_dd}\n  </dl>\n"
        f"</section>"
    )


def guide_tab(page: Page) -> str:
    part1 = _part1_how_to_read()
    part2 = _part2_life_of_deliverable()
    part3 = _part3_sources(page)
    part4 = _part4_words()
    return f"{part1}\n\n{part2}\n\n{part3}\n\n{part4}"
