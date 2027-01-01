"""The side panel: what the page writes for it, and what the script does with it."""

import re

import page_builders as build
import pytest
from page_html import plain

from napkinstack.status_page.assets import SCRIPT_FILE
from napkinstack.status_page.lots_map import card, lots_map
from napkinstack.status_page.model import Lot, LotState, Page, State
from napkinstack.status_page.plan_tab import plan_tab
from napkinstack.status_page.render import _states, render

SCRIPT = SCRIPT_FILE.read_text(encoding="utf-8")


def _page(lots: list[Lot], states: dict[str, str] | None = None) -> Page:
    """One deliverable per lot, `<lot>-1`, free unless `states` says otherwise."""
    items = tuple(
        build.deliverable(i, (states or {}).get(i, "free")) for lot in lots for i in lot.deliverables
    )
    return build.page(items, lots)


def _lot(ident: str, after: tuple[str, ...] = ()) -> Lot:
    return build.lot(ident, (f"{ident}-1",), after)


def test_the_page_holds_one_closed_empty_dialog_outside_main() -> None:
    html = render(_page([]))
    assert html.count("<dialog") == 1
    dialog = (
        '<dialog id="panel" class="panel" aria-labelledby="panel-title">\n'
        '<div class="panel-head"><button type="button" class="close">'
        '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 3l10 10M13 3L3 13"/></svg>'
        '<span class="sr">Close</span></button></div>\n'
        '<div class="panel-slot"></div>\n'
        "</dialog>"
    )
    assert dialog in html.split("</main>", 1)[1]


def test_a_card_links_to_the_block_of_its_lot_in_plan() -> None:
    """Three ids cleaning to one key: each card still reaches its own block."""
    page = _page([_lot("a.b"), _lot("a-b"), _lot("a b")])
    card_links = re.findall(
        r'<span class="key">([^<]+)</span><strong[^>]*><a href="#([^"]+)"', lots_map(page)
    )
    block_ids = re.findall(
        r'<article class="plan-lot[^"]*" id="([^"]+)"><h3><span class="key">([^<]+)</span>', plan_tab(page)
    )
    cards = dict(card_links)
    blocks = {key: anchor for anchor, key in block_ids}
    assert cards == blocks
    assert len(set(cards.values())) == 3


def test_the_name_of_a_card_is_its_only_link_escaped() -> None:
    named = build.lot("B", name="Notes <&>")
    page = _page([_lot("C")])
    markup = card(page, named, LotState(State.FREE, (), False), "lot-B")
    assert markup.count("<a ") == 1
    assert '<strong><a href="#lot-B">Notes &lt;&amp;&gt;</a></strong>' in markup
    unnamed = card(page, _lot("C"), LotState(State.FREE, (), False), "lot-C")
    assert '<strong class="names"><a href="#lot-C">C-1</a></strong>' in unnamed


def test_the_card_of_the_guide_has_no_link() -> None:
    guide = render(_page([])).split('<section id="guide"', 1)[1].split("</section>\n</main>", 1)[0]
    lot_card = re.search(r'<li class="lot [a-z]+">.*?</li>', guide)
    assert lot_card is not None
    assert "<a " not in lot_card[0]


def test_plan_names_every_lot_waited_for_as_a_link() -> None:
    lots = [_lot("A"), _lot("B"), _lot("C"), _lot("D", ("A", "B", "C"))]
    block = plan_tab(_page(lots)).split('id="lot-D">', 1)[1]
    assert (
        '<span>Waiting for <a href="#lot-A">A</a>, <a href="#lot-B">B</a> and <a href="#lot-C">C</a></span>'
        in block
    )


def test_plan_links_the_lots_an_early_lot_started_before() -> None:
    lots = [_lot("A"), _lot("B", ("A",))]
    block = plan_tab(_page(lots, {"B-1": "progress"})).split('id="lot-B">', 1)[1]
    assert '<p class="early">Started before <a href="#lot-A">A</a> is delivered</p>' in block


def test_a_lot_link_reads_its_name_escaped() -> None:
    markup = plan_tab(_page([_lot("<b>"), _lot("C", ("<b>",))]))
    assert '<a href="#lot--b-">&lt;b&gt;</a>' in markup


@pytest.mark.parametrize(
    "said",
    [
        "cloneNode(true)",
        '["id", "aria-labelledby", "aria-describedby", "for"]',
        '.id = "panel-title"',
        "showModal()",
        '.lot a, .panel a[href^="#lot-"]',
        "event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return",
        'addEventListener("close"',
        ".focus({ preventScroll: true })",
        "event.target === dialog && pressed === dialog",
        'addEventListener("popstate", () => dialog.close())',
    ],
)
def test_the_script_opens_the_panel_on_a_copy_without_ids(said: str) -> None:
    assert said in SCRIPT


def _rows(states: list[str]) -> dict[str, int]:
    items = tuple(build.deliverable(f"D{n}", state, title="T") for n, state in enumerate(states))
    written = re.findall(r"<dt><svg.*?</svg>([^<]+)</dt><dd>(\d+)</dd>", plain(_states(items)))
    return {word: int(number) for word, number in written}


def test_a_zero_count_is_not_written_when_some_states_were_not_read() -> None:
    assert _rows(["unknown", "free", "done"]) == {"Free": 1, "Delivered": 1, "Not read": 1}
    assert _rows(["free"]) == {"Free": 1, "In progress": 0, "In review": 0, "Delivered": 0}
