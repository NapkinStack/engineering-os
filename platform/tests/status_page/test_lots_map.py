"""`lots_map.py`: the card of a lot, its words, and the map that places the cards and their links."""

import re
from itertools import count

import page_builders as build
import pytest
from page_html import plain, read

from napkinstack.status_page.layout import place
from napkinstack.status_page.lots_map import (
    card,
    deliverables_of,
    early_sentence,
    icon,
    listing,
    lots_map,
    sentence,
    short_name,
    unlocks_of,
)
from napkinstack.status_page.model import LotState, State
from napkinstack.status_page.render import render
from napkinstack.status_page.state import lot_states


def lot(ident, *held, name=None, after=()):
    return build.lot(ident, held, after, name=name)


def page(states=(), lots=(), holders=(), project="Acme"):
    """D1, D2... in these states; `review 12` carries its pull request."""
    items = []
    for no, state, holder in zip(count(1), states, [*holders, *[None] * len(states)], strict=False):
        word, _, number = state.partition(" ")
        items.append(build.deliverable(f"D{no}", word, holder, pull_request=int(number) if number else None))
    return build.page(items, lots, project=build.project(project))


def found(state, waits_for=(), early=False):
    return LotState(State(state), tuple(waits_for), early)


def held_by_b(states, **of):
    return lot("B", *(f"D{no}" for no in range(1, len(states) + 1)), **of)


def one_card(states, holders=(), lot_state=None, **of):
    """The markup of the card of lot B, which holds every deliverable."""
    built = page(states, holders=holders)
    return card(built, held_by_b(states, **of), lot_state or found("progress"))


def texts(markup, tag="", cls=""):
    return [one.text for one in read(markup).find(tag, cls)]


@pytest.mark.parametrize(
    ("state", "word"),
    [
        (found("accepted"), "Accepted"),
        (found("done"), "Delivered"),
        (found("progress"), "In progress"),
        (found("free"), "Free"),
        (found("deferred"), "Deferred"),
        (found("dropped"), "Dropped"),
        (found("unknown"), "Not read"),
        (found("waiting", "B"), "Waiting for B"),
        (found("waiting", "BT"), "Waiting for B and T"),
        (found("waiting", "BTS"), "Waiting for 3 lots"),
    ],
)
def test_the_sentence_of_a_state(state, word):
    assert sentence(page(), lot("B"), state) == word


@pytest.mark.parametrize(
    ("states", "word"),
    [
        (["review"], "In review"),
        (["review 12", "review"], "In review, #12"),
        (["review 12", "review 12", "review 15", "progress 9", "free"], "In review, 2 PRs"),
    ],
    ids=["no number", "one", "each counted once, only those in review"],
)
def test_review_names_the_pull_requests(states, word):
    assert sentence(page(states), held_by_b(states), found("review")) == word


def test_the_card_of_a_lot_says_everything_read_escaped_once():
    hostile = found("waiting", ("T", "<1"))
    markup = one_card(["free"], holders=['A < "B"'], name='Notes <&>"', lot_state=hostile)
    said = read(markup)
    assert said.find("li")[0].classes == ("lot", "waiting")
    assert [texts(markup, cls=cls) for cls in ("key", "says", "who", "sr")] == [
        ["B"],
        ["Waiting for T and <1"],
        ['A < "B"'],
        ["1 deliverable: 1 free."],
    ]
    assert texts(markup, "strong") == ['Notes <&>"']
    assert [said.find(cls=cls)[0].attrs["title"] for cls in ("says", "who")] == [
        "Waiting for T and <1",
        'A < "B"',
    ]
    for raw in ("<&", "<1", '< "B"'):
        assert raw not in markup
    assert "&amp;lt;" not in markup and "style=" not in markup


def test_every_state_has_its_own_drawing_hidden_from_a_screen_reader():
    """The sentence says the state; the page's policy refuses an inline style."""
    drawings = [icon(state) for state in State]
    assert len(set(drawings)) == len(State)
    assert all('aria-hidden="true"' in one and "style=" not in one for one in drawings)
    # The sheet fills the circle of `accepted` and draws its check by these two classes.
    assert {one for shape in read(icon(State.ACCEPTED)).all() for one in shape.classes} >= {"fill", "mark"}


@pytest.mark.parametrize(
    ("states", "holders", "title", "shown"),
    [
        (["progress", "done"], ["Milo", "Milo"], "Milo", "Milo"),
        (["progress"] * 3, ["Milo", "Bea", "Kit"], "Bea, Kit, Milo", "Bea +2"),
        (["progress"] * 2, ["acme-milo[bot]", "acme-nell[bot]"], "acme-milo[bot], acme-nell[bot]", "milo +1"),
        (["progress"], ["acme-<b>[bot]"], "acme-<b>[bot]", "<b>"),
        (["done", "accepted"], ["Milo", "Bea"], None, None),
    ],
    ids=["once", "counted by name", "short", "hostile", "delivered names no one"],
)
def test_who_has_the_work_still_to_do(states, holders, title, shown):
    said = read(one_card(states, holders=holders)).find(cls="who")
    assert [(one.attrs["title"], one.text) for one in said] == ([(title, shown)] if title else [])


@pytest.mark.parametrize(
    ("holder", "project", "shown"),
    [
        ("acme-milo[bot]", "Acme", "milo"),
        ("ACME-Milo[bot]", "acme", "Milo"),
        ("Acme-milo", "ACME", "milo"),
        ("Milo", "Acme", "Milo"),
        ("acme-acme-milo", "acme", "acme-milo"),
        ("acme-", "acme", "acme-"),
        ("acme-[bot]", "Acme", "acme-"),
        ("[bot]", "Acme", "[bot]"),
        ("-milo", "", "-milo"),
        ("acme-milo[bot]", "", "acme-milo"),
    ],
)
def test_a_holder_reads_short_and_never_as_nothing(holder, project, shown):
    assert short_name(holder, project) == shown


@pytest.mark.parametrize(
    ("states", "strip", "words"),
    [
        (["done"], ["done"], "1 deliverable: 1 delivered."),
        (["free", "progress"] * 6, ["free", "progress"] * 6, "12 deliverables: 6 in progress, 6 free."),
        (["free"] * 7 + ["done"] * 7, ["done n6", "free n6"], "14 deliverables: 7 delivered, 7 free."),
        (["done"] * 30 + ["free"] * 13, ["done n8", "free n4"], "43 deliverables: 30 delivered, 13 free."),
        (
            ["progress"] * 30 + ["free"],
            ["progress n12", "free n1"],
            "31 deliverables: 30 in progress, 1 free.",
        ),
    ],
    ids=["one", "twelve, in the lot's order", "by state past twelve", "by its share", "one at least"],
)
def test_the_strip_and_its_words(states, strip, words):
    markup = one_card(states)
    assert [" ".join(one.classes) for one in read(markup).find("i")] == strip
    assert texts(markup, "p", "sr") == [words]
    assert read(markup).find("p", "strip")[0].attrs["aria-hidden"] == "true"
    assert "style=" not in markup


def test_the_deliverables_of_a_lot_keep_its_own_order():
    built = build.page((build.deliverable("D2"), build.deliverable("D1")))
    assert [one.id for one in deliverables_of(built, lot("B", "D1", "D2"))] == ["D1", "D2"]


@pytest.mark.parametrize(
    ("ids", "written"),
    [
        (["D1"], "D1"),
        (["D1", "D2"], "D1, D2"),
        (["D1", "D2", "D3"], "D1, D2 and 1 more"),
        (["D1", "D2", "D3", "D4"], "D1, D2 and 2 more"),
        (["D<&1", "D2"], "D<&1, D2"),
    ],
)
def test_a_lot_without_a_name_shows_its_deliverables(ids, written):
    built = build.page([build.deliverable(one) for one in ids])
    markup = card(built, lot("B", *ids), found("free"))
    assert [(one.classes, one.text) for one in read(markup).find("strong")] == [(("names",), written)]
    assert "D<&" not in markup


@pytest.mark.parametrize(
    ("waits_for", "word"),
    [
        (("<b>",), "Started before <b> is delivered"),
        (("B", "T"), "Started before B and T are delivered"),
        (("B", "T", "S"), "Started before 3 lots are delivered"),
    ],
)
def test_a_lot_started_before_its_turn_says_what_it_waits_for(waits_for, word):
    early = found("progress", waits_for, True)
    assert early_sentence(early) == word
    markup = one_card(["progress"], lot_state=early)
    assert f"{word}." in texts(markup, "span", "sr") and "<b>" not in markup
    assert "Started" not in one_card(["progress"], lot_state=found("progress", waits_for))


def test_the_listing_joins_the_last_name_with_and():
    assert [listing(names) for names in ("F", "FD", "FDG")] == ["F", "F and D", "F, D and G"]


def test_the_unlocks_of_a_lot_are_the_lots_that_come_after_it_in_page_order():
    lots = (lot("A"), lot("F", after="A"), lot("D"), lot("G", after="A"))
    built = build.page(lots=lots)
    assert (unlocks_of(built, "A"), unlocks_of(built, "D")) == (["F", "G"], [])


def test_no_lot_gives_no_map():
    assert lots_map(page()) == ""


def test_the_map_of_one_lot_is_a_named_region_and_ends_the_overview():
    built = page(["free"], [lot("B", "D1", name="Notes")])
    markup = lots_map(built)
    root = read(plain(markup))
    title, (canvas,) = root.find("h3")[0], root.find(cls="canvas")
    assert (title.text, canvas.attrs["role"], canvas.attrs["tabindex"]) == ("What is moving", "region", "0")
    assert canvas.attrs["aria-labelledby"] == title.attrs["id"]
    assert [one.text for one in root.find("p")][0] == "Each card is a lot."
    assert root.find("template")[0].text == "Point at a lot to follow its chain."
    (link,) = root.find("a")
    (said,) = root.find(cls="chain")
    assert (link.attrs["href"], link.text) == ("#lot-B", "Notes")
    assert link.attrs["aria-describedby"] == said.attrs["id"]
    assert said.text == "Notes waits for no lot and unlocks none."
    assert not root.find(cls="links") and not root.find(cls="legend")
    overview = render(built).split('<section id="overview"')[1].split("</section>")[0]
    assert overview.rstrip().endswith(markup)


@pytest.mark.parametrize("broken", [lot("B", "D1", after="B"), lot("B", "D9")], ids=["a loop", "unknown"])
def test_a_broken_map_says_why_and_keeps_the_page(broken):
    built = page(["free"], [broken])
    with pytest.raises(ValueError) as raised:
        lot_states(built.deliverables, built.lots)
        place(built.lots)
    said = read(lots_map(built))
    assert [one.text for one in said.all() if one.tag in ("h3", "p")] == [
        "What is moving",
        f"The map could not be drawn: {raised.value}",
    ]
    assert lots_map(built) in render(built)


def chained(*states):
    """B, C and S in a row, T beside B; S also comes after T, a link that jumps a column."""
    lots = [lot("B", "D1"), lot("C", "D2", after="B"), lot("T", "D3"), lot("S", "D4", after="CT")]
    return page(states, lots)


def test_the_cards_stand_by_column_then_by_row_under_when_they_can_start():
    root = read(lots_map(chained("free", "free", "free", "free")))
    assert [
        (column.find(cls="when")[0].text, [one.text for one in column.find(cls="key")])
        for column in root.find(cls="col")
    ] == [("Can start at once", ["B", "T"]), ("Then", ["C"]), ("Last", ["S"])]
    # For the script: each card's rank among the lots, and the ranks of its chain.
    assert [(one.attrs["data-lot"], one.attrs["data-chain"]) for one in root.find(cls="lot")] == [
        ("0", "1 3"),
        ("2", "3"),
        ("1", "0 3"),
        ("3", "0 1 2"),
    ]


@pytest.mark.parametrize(
    ("states", "kinds", "legend"),
    [
        (["free"] * 4, ["open", "open", "open"], ["open"]),
        (["done", "accepted", "done", "free"], ["met", "met", "met far"], ["met"]),
        (["free", "free", "done", "free"], ["open", "open", "met far"], ["open"]),
        (["done", "free", "free", "free"], ["met", "open", "open"], ["met", "open"]),
    ],
    ids=["all open", "all met", "a met link that jumps is not named", "both"],
)
def test_a_link_says_if_its_way_is_clear_and_the_legend_names_what_is_seen(states, kinds, legend):
    words = {"met": "Way is clear", "open": "Still to merge"}
    markup = lots_map(chained(*states))
    root = read(markup)
    links = {
        (one.attrs["data-from"], one.attrs["data-to"]): " ".join(one.classes)
        for one in root.find(cls="links")[0].find("path")
    }
    assert links == dict(zip([("0", "1"), ("1", "3"), ("2", "3")], kinds, strict=True))
    (under,) = root.find("ul", "legend")
    assert "map" in under.parent.classes  # under the scrolling box, never inside it
    assert [(one.find("svg")[0].classes, one.text) for one in under.find("li")] == [
        ((kind,), words[kind]) for kind in legend
    ]
    assert "style=" not in markup


def test_a_link_is_drawn_from_port_to_port_in_a_hidden_layer_of_the_size_of_the_map():
    built = chained("free", "free", "free", "free")
    placed = place(built.lots)
    markup = lots_map(built)
    (field,) = read(markup).find(cls="field")
    assert [one.tag for one in field.children] == ["svg", "ol"]  # the links under the cards
    layer = field.children[0]
    assert layer.attrs["aria-hidden"] == "true"
    assert (layer.attrs["width"], layer.attrs["height"]) == (str(placed.width), str(placed.height))
    assert layer.attrs["viewbox"] == f"0 0 {placed.width} {placed.height}"
    drawn = re.findall(r' d="(M[^"]+)"', markup)
    assert "M176 52 C200 52 200 112 224 112" in drawn
    assert "M176 172 C312 172 312 117 448 117" in drawn


@pytest.mark.parametrize(
    ("late", "title", "shown"),
    [
        ((), "ada, bo", "ada +1"),
        (("D2",), "ada, bo (hold gone stale)", "ada +1 (1 stale)"),
        (("D1", "D2"), "ada, bo, hold gone stale", "ada +1 (stale)"),
    ],
)
def test_a_lot_says_whose_hold_is_stale(late, title, shown):
    items = [build.deliverable(f"D{no}", "progress", name, stale=f"D{no}" in late) for no, name in ((1, "ada"), (2, "bo"))]
    who = read(card(build.page(items), held_by_b(["progress"] * 2), found("progress"))).find(cls="who")[0]
    assert (who.attrs["title"], who.text) == (title, shown)
