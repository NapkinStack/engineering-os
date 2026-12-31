"""`history_tab.py`: the History tab, one pile of sheets per cycle, the table below."""

import re
from datetime import date

import page_builders as build
import pytest
from page_html import read

from napkinstack.status_page.history_tab import history_tab
from napkinstack.status_page.model import State, Unread
from napkinstack.status_page.render import render

FORGE = "https://github.com/example/acme"
SHA = "abcdef0123456789"
ACME = build.project(url=FORGE, commit=SHA)
NOW = build.cycle(number=23, name="Second pass", start=date(2026, 12, 15), end=date(2026, 12, 29), day=14)
DONE, ACCEPTED, DEFERRED, FREE, UNKNOWN = (
    State.DONE,
    State.ACCEPTED,
    State.DEFERRED,
    State.FREE,
    State.UNKNOWN,
)


def past(number=22, counts=None, **fields):
    defaults = {"ended_on": date(2026, 11, 14), "outcome": "accepted", "counts": counts or {}}
    return build.past_cycle(number, **{**defaults, **fields})


SALE = past(
    name="First sale",
    file="docs/cycles/22-first-sale.md",
    start=date(2026, 12, 1),
    end=date(2026, 12, 20),
    ended_on=date(2026, 12, 14),
    counts={ACCEPTED: 32, DEFERRED: 2, FREE: 1},
)


def page(*cycles, now=None, states=(), project=ACME, unread=()):
    items = tuple(build.deliverable(f"D{no}", state) for no, state in enumerate(states))
    return build.page(items, project=project, cycle=now, past=cycles, unread=unread)


def tab(*cycles, **fields):
    return history_tab(page(*cycles, **fields))


def piles(markup):
    """For each pile, its number and its sheets bottom to top: (kind, y, height)."""
    return [
        (
            int(one.find("p", "number")[0].text),
            [(r.classes[0], float(r.attrs["y"]), float(r.attrs["height"])) for r in one.find("rect")],
        )
        for one in read(markup).find("li", "cycle-pile")
    ]


def kinds(markup):
    return ["".join(kind for kind, _, _ in sheets) for _, sheets in piles(markup)]


def rows(markup):
    """The table: its column names, then each row's cells."""
    (table,) = read(markup).find("table")
    heads = [one.text for one in table.find("thead")[0].find("th")]
    return heads, [[one.text for one in row.children] for row in table.find("tbody")[0].find("tr")]


@pytest.mark.parametrize(
    ("cycles", "unread", "said"),
    [
        ((), (), "No past cycles."),
        ((), ("holds",), "No past cycles."),
        ((), ("plan",), "The past cycles could not be read. The Guide says why."),
        ((), ("cycle",), "The past cycles could not be read. The Guide says why."),
        ((), ("past cycles",), "The past cycles could not be read. The Guide says why."),
        ((SALE,), ("past cycles",), "Some past cycles could not be read. The Guide says why."),
        ((SALE,), ("holds",), None),
    ],
)
def test_past_cycles_not_read_are_never_said_absent(cycles, unread, said):
    markup = tab(*cycles, unread=tuple(Unread(what, "x") for what in unread))
    notes = [
        one.text
        for one in read(markup).children
        if one.tag == "p" and one.classes in ((), ("note",), ("unread",))
    ]
    assert notes == ([said] if said else [])
    if not cycles:
        assert markup == (f'<p class="unread">{said}</p>' if "not be" in said else f"<p>{said}</p>")


@pytest.mark.parametrize(
    ("cycles", "now", "numbers"),
    [
        ((), NOW, [23]),
        ((SALE,), None, [22]),
        (tuple(past(no) for no in range(20, 0, -1)), None, list(range(1, 21))),
        (tuple(past(no) for no in range(1, 22)), NOW, [*range(2, 22), 23]),
    ],
    ids=["the current alone", "one past", "twenty", "the twenty latest and the current"],
)
def test_the_shelf_stands_the_piles_oldest_left_and_the_table_holds_them_all(cycles, now, numbers):
    markup = tab(*cycles, now=now)
    assert [number for number, _ in piles(markup)] == numbers
    live = [one for one in read(markup).find("li", "cycle-pile") if "live" in one.classes]
    assert len(live) == (now is not None)
    every = sorted([one.number for one in cycles] + ([now.number] if now else []), reverse=True)
    assert [int(row[0]) for row in rows(markup)[1]] == every
    # One card is in sight: that of the last closed cycle.
    cards = read(markup).find("div", "shelf-label")
    seen = [no for no, one in zip(numbers, cards, strict=True) if "hidden" not in one.attrs]
    assert seen == ([max(one.number for one in cycles)] if cycles else [])


@pytest.mark.parametrize(
    ("counts", "sheets", "said"),
    [
        ({FREE: 1, DEFERRED: 1, ACCEPTED: 2, DONE: 1}, "dddro", "3 delivered, 1 deferred, 1 other"),
        ({DONE: 1, FREE: 0}, "d", "1 delivered"),
        ({UNKNOWN: 1}, "o", "1 other"),  # closed with no verdict
        ({}, "", "no deliverable"),
    ],
    ids=["bottom to top", "no sheet, no word", "no verdict", "empty"],
)
def test_a_past_pile_and_its_sentence(counts, sheets, said):
    markup = tab(past(counts=counts, name="Cycle"))
    assert kinds(markup) == [sheets]
    ys = [y for _, y, _ in piles(markup)[0][1]]
    assert ys == sorted(ys, reverse=True)
    assert [one.text for one in read(markup).find("p", "sr")] == [f"Cycle 22, Cycle: {said}"]


@pytest.mark.parametrize(
    ("states", "sheets", "said"),
    [
        ((FREE, DEFERRED, ACCEPTED, DONE, UNKNOWN), "ddrou", "2 delivered, 1 deferred, 1 other, 1 not read"),
        ((DONE,), "d", "1 delivered"),
    ],
    ids=["one not read", "all read"],
)
def test_the_current_pile_is_counted_from_its_deliverables(states, sheets, said):
    markup = tab(SALE, now=NOW, states=states)
    assert kinds(markup)[1] == sheets
    assert [one.text for one in read(markup).find("p", "sr")][1] == f"Cycle 23, Second pass: {said}"
    unread = UNKNOWN in states
    legend = [one.text for one in read(markup).find("ul", "shelf-legend")[0].find("li")]
    assert legend == ["Delivered", "Deferred", "Other"] + ["Not read"] * unread
    assert rows(markup)[0] == ["Cycle", "Name", "Dates", "Days", *legend]


@pytest.mark.parametrize(
    ("counts", "tall", "sheet"),
    [(40, 258.5, 5.0), (41, 260, round(5 * 260 / (41 * 6.5 - 1.5), 3))],
    ids=["forty keep their size", "forty one shrink"],
)
def test_a_tall_pile_shrinks_every_pile_to_fit_in_260(counts, tall, sheet):
    markup = tab(past(21, {DONE: 1}), past(22, {DONE: counts}))
    heights = [
        float(one.attrs["height"]) for one in read(markup).find("div", "stand") for one in one.children
    ]
    assert heights == [sheet, tall]
    assert {size for _, sheets in piles(markup) for _, _, size in sheets} == {sheet}
    (_, first, size), (_, second, _) = piles(markup)[1][1][:2]
    assert (first - second - size) / size == pytest.approx(1.5 / 5, rel=0.02)


def test_a_huge_pile_is_one_visible_block_per_kind():
    markup = tab(past(21, {DONE: 3}), past(22, {DONE: 900, DEFERRED: 1, FREE: 99}))
    assert kinds(markup) == ["d", "dro"]
    heights = [size for _, sheets in piles(markup) for _, _, size in sheets]
    assert min(heights) >= 1 and max(heights) < 260


def test_the_drawing_is_hidden_the_deferred_sheets_hatched_and_the_frame_named():
    markup = tab(SALE, now=NOW)
    root = read(markup)
    assert {one.attrs["aria-hidden"] for one in root.find("svg")} == {"true"}
    hatched = [one.classes[0] for one in root.find("rect") if one.attrs.get("fill") == "url(#shelf-hatch)"]
    assert hatched == ["r"] * 3  # the legend's and the two deferred
    (frame,) = root.find(cls="shelf-frame")
    assert (frame.attrs["role"], frame.attrs["tabindex"]) == ("group", "0")
    assert frame.attrs["aria-label"] == "Cycles on the shelf"
    assert frame.children[0].tag == "ol" and not root.find("button")
    for stand in root.find("li", "cycle-pile"):
        assert [one.tag for one in stand.children] == ["div", "p", "p"]  # sheets, number, sentence
    assert [len(one.find("svg", "pen")) for one in root.find("p", "number")] == [0, 1]
    page_markup = render(page(SALE, now=NOW, states=(DEFERRED,)))
    assert "style=" not in markup and page_markup.count('id="shelf-hatch"') == 1
    assert 'class="shelf"' in page_markup.split('<section id="history"', 1)[1]


def test_the_card_of_a_cycle_says_its_dates_counts_outcome_and_file():
    (card, _) = read(tab(SALE, now=NOW)).find("div", "shelf-label")
    assert [one.text for one in card.children] == [
        "First sale",
        "1 Dec to 14 Dec, 14 days",
        "32 delivered, 2 deferred, 1 other",
        "Outcome: accepted",
        "Cycle file",
    ]
    assert card.find("a")[0].attrs["href"] == f"{FORGE}/blob/{SHA}/docs/cycles/22-first-sale.md"


@pytest.mark.parametrize(("url", "commit"), [(None, None), (FORGE, None), (None, SHA)])
def test_without_a_url_and_a_commit_the_file_is_plain_text(url, commit):
    markup = tab(SALE, project=build.project(url=url, commit=commit))
    assert "docs/cycles/22-first-sale.md" in read(markup).find(cls="shelf-label")[0].text
    assert "<a " not in markup


DEC_1, DEC_14 = date(2026, 12, 1), date(2026, 12, 14)


@pytest.mark.parametrize(
    ("fields", "dates", "days"),
    [
        ({"start": DEC_1, "end": DEC_1, "ended_on": DEC_1}, "1 Dec", "1 day"),
        ({"ended_on": None}, "1 Nov to 14 Nov", "14 days"),  # the planned end is the day after
        (
            {"start": date(2025, 12, 28), "end": date(2026, 1, 10), "ended_on": date(2026, 1, 10)},
            "28 Dec 2025 to 10 Jan 2026",
            "14 days",
        ),
    ],
    ids=["one day", "no real end", "two years"],
)
def test_the_dates_and_days_of_a_past_cycle(fields, dates, days):
    markup = tab(past(**fields))
    assert read(markup).find(cls="shelf-label")[0].children[1].text == f"{dates}, {days}"
    assert rows(markup)[1][0][2:4] == [dates, days.split()[0]]


def test_cycles_of_several_years_all_say_their_year():
    old = past(3, start=date(2025, 12, 1), end=date(2025, 12, 14), ended_on=date(2025, 12, 14))
    assert [row[2] for row in rows(tab(old, SALE))[1]] == [
        "1 Dec 2026 to 14 Dec 2026",
        "1 Dec 2025 to 14 Dec 2025",
    ]


def test_the_table_is_the_text_equivalent_the_current_cycle_first():
    markup = tab(SALE, now=NOW, states=(DONE, DONE, DEFERRED))
    (details,) = read(markup).find("details")
    assert details.find("summary")[0].text == "All the cycles, as a table"
    assert details.find("caption") and details.find("div")[0].attrs["tabindex"] == "0"
    assert rows(markup)[1] == [
        ["23", "Second pass", "15 Dec to 28 Dec, in progress", "14", "2", "1", "0"],
        ["22", "First sale", "1 Dec to 14 Dec", "14", "32", "2", "1"],
    ]


def test_a_name_an_outcome_and_a_file_are_escaped_everywhere():
    name = '<b>bold</b> "quote"'
    markup = tab(past(name=name, outcome="<i>x</i>", file='a"<u>'), project=build.project())
    assert markup.count("&lt;b&gt;bold&lt;/b&gt; &quot;quote&quot;") == 3  # sentence, card, table
    assert re.search(r"<(b|i|u)>", markup) is None
