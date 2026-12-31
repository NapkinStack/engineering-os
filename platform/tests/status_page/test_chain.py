"""A lot's chain: who it holds, and what the map writes for the script that follows it."""

import re

import page_builders as build
import pytest
from page_html import plain

from napkinstack.status_page.lots_map import lots_map
from napkinstack.status_page.model import Lot, State
from napkinstack.status_page.state import chain


def _lot(ident: str, *after: str, name: str = "") -> Lot:
    return build.lot(ident, (f"{ident}-1",), after, name=name or ident)


def _map(lots: tuple[Lot, ...], states: dict[str, State] | None = None) -> str:
    items = tuple(
        build.deliverable(i, (states or {}).get(i, State.FREE), title="Acme")
        for lot in lots
        for i in lot.deliverables
    )
    return lots_map(build.page(items, lots))


def _said(markup: str) -> list[str]:
    return re.findall(r'<span class="sr chain" id="chain-\d+">([^<]*)</span>', markup)


DIAMOND = (_lot("A"), _lot("B", "A"), _lot("C", "A"), _lot("D", "B", "C"), _lot("E"))


@pytest.mark.parametrize(
    ("ident", "expected"),
    [
        ("A", ((), ("B", "C", "D"))),
        ("B", (("A",), ("D",))),
        ("D", (("A", "B", "C"), ())),
        ("E", ((), ())),
        ("Z", ((), ())),
    ],
)
def test_a_chain_is_every_lot_before_and_every_lot_after(ident, expected):
    assert chain(DIAMOND, ident) == expected


@pytest.mark.parametrize(
    "lots",
    [(_lot("A", "B"), _lot("B", "A")), (_lot("A", "Z"),), (_lot("A"), _lot("A"))],
)
def test_a_broken_graph_has_an_empty_chain(lots):
    assert chain(lots, "A") == ((), ())


def test_cards_and_links_hold_the_chain_by_rank_and_never_by_id():
    markup = _map((_lot('a "b'), _lot("c d", 'a "b'), _lot("E")))
    assert re.findall(r'data-lot="(\d+)" data-chain="([\d ]*)"', markup) == [
        ("0", "1"),
        ("2", ""),
        ("1", "0"),
    ]
    assert re.findall(r'data-from="(\d+)" data-to="(\d+)"', markup) == [("0", "1")]


def test_each_link_of_a_card_is_described_by_its_own_sentence():
    markup = _map(DIAMOND)
    pairs = re.findall(r'aria-describedby="(chain-\d+)".*?<span class="sr chain" id="(chain-\d+)">', markup)
    assert len(pairs) == len(DIAMOND)
    assert all(link == span for link, span in pairs)
    assert len({span for _, span in pairs}) == len(DIAMOND)


def test_a_delivered_link_that_jumps_is_written_hidden_and_kept_out_of_the_legend():
    lots = (_lot("A"), _lot("B", "A"), _lot("C", "A", "B"))
    markup = _map(lots, {"A-1": State.DONE})
    assert re.findall(r'<path class="([a-z ]+)"[^>]*data-from="0" data-to="2"', markup) == ["met far"]
    legend = markup.split('<ul class="legend">')[1]
    assert legend.count("<li>") == 2
    assert "far" not in legend


@pytest.mark.parametrize(
    ("lots", "sentence"),
    [
        (
            (_lot("A", name="Notes"), _lot("B", "A", name="Meeting"), _lot("C", "B", name="Shots")),
            "Meeting waits for Notes. Then it unlocks Shots.",
        ),
        ((_lot("B"), _lot("C", "B")), "Lot B waits for no lot. It unlocks Lot C."),
        ((_lot("A"), _lot("B", "A")), "Lot B waits for Lot A. It unlocks no lot."),
        ((_lot("B"),), "Lot B waits for no lot and unlocks none."),
        (
            (_lot("B"), _lot("C", "B"), _lot("D", "B"), _lot("E", "D")),
            "Lot B waits for no lot. It unlocks 3 lots.",
        ),
    ],
)
def test_the_sentence_of_a_followed_lot(lots, sentence):
    assert sentence in _said(_map(lots))


def test_a_delivered_lot_is_waited_for_by_nobody_and_waits_for_none():
    lots = (_lot("A"), _lot("B", "A"), _lot("C", "B"))
    said = _said(_map(lots, {"A-1": State.DONE}))
    assert "Everything before Lot B is delivered. It unlocks Lot C." in said
    assert "Lot C waits for Lot B. It unlocks no lot." in said
    said = _said(_map(lots, {"B-1": State.DONE}))
    assert "Lot B waits for no lot. It unlocks Lot C." in said


@pytest.mark.parametrize("settled", [State.DONE, State.DROPPED])
def test_no_lot_waits_through_a_lot_that_holds_nothing_back(settled):
    lots = (_lot("A"), _lot("B", "A"), _lot("C", "B"))
    assert _said(_map(lots, {"B-1": settled})) == [
        "Lot A waits for no lot and unlocks none.",
        "Lot B waits for no lot. It unlocks Lot C."
        if settled is State.DONE
        else "Lot B waits for no lot and unlocks none.",
        "Lot C waits for no lot and unlocks none.",
    ]


def test_what_a_lot_waits_for_is_never_guessed_from_a_state_not_read():
    lots = (_lot("A"), _lot("B", "A"), _lot("C", "B"))
    said = _said(_map(lots, {"A-1": State.UNKNOWN}))
    assert said == [
        "Lot A waits for no lot. It unlocks Lot B and Lot C.",
        "What Lot B waits for was not read. It unlocks Lot C.",
        "What Lot C waits for was not read. It unlocks no lot.",
    ]


def test_a_name_is_escaped_in_the_sentence():
    assert "&lt;b&gt; waits for no lot and unlocks none." in _said(_map((_lot("A", name="<b>"),)))


def test_the_map_holds_the_sentence_it_shows_at_rest():
    markup = plain(_map((_lot("A"),)))
    assert '<div class="field" data-rest>' in markup
    assert markup.endswith("<template>Point at a lot to follow its chain.</template></div>")
