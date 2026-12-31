"""`plan_tab.py`: the Plan tab, one block per lot, one row per deliverable."""

import re

import page_builders as build
import pytest
from page_html import read

from napkinstack.status_page.lots_map import icon
from napkinstack.status_page.model import State
from napkinstack.status_page.plan_tab import plan_tab as written
from napkinstack.status_page.render import render

# What a row of a deliverable with nothing recorded opens on.
NOTHING = "No criterion, module or issue is recorded."


def plan_tab(page):
    """The tab without what only the filters read, which `test_filters.py` holds."""
    return re.sub(r'<form class="filters".*?</form>|(?<=<li class="row-item") data-[^>]*', "", written(page))


def item(ident="D1", state="free", **fields):
    return build.deliverable(ident, state, **fields)


def lot(ident="B", *held, after=(), name=None):
    return build.lot(ident, held, after, name=name)


def one_lot(*items, url=None, project="Demo"):
    """These deliverables, all in lot B."""
    held = lot("B", *(one.id for one in items))
    return build.page(items, (held,), project=build.project(project, url))


def rows(markup):
    """(id, state) of each row, in the order of the page."""
    found = read(markup).find("summary", "row")
    return [(one.find(cls="id")[0].text, one.classes[1]) for one in found]


def test_a_project_with_nothing_planned_says_so_in_the_plan_section():
    assert plan_tab(build.page()) == "<p>No deliverable is planned.</p>"
    section = render(build.page()).split('<section id="plan"', 1)[1].split("</section>", 1)[0]
    assert "No deliverable is planned." in section


def test_one_block_per_lot_by_depth_then_page_order_each_with_its_name():
    lots = (lot("C", "D3", after="B"), lot("B", "D1"), lot("D", "D4", after="B", name="Notes"))
    page = build.page([item(one) for one in ("D1", "D2", "D3", "D4")], lots)
    blocks = read(plan_tab(page)).find("article")
    assert [(one.attrs.get("id"), one.classes[1:], one.find("h3")[0].text) for one in blocks] == [
        ("lot-B", ("free",), "BLot B"),
        ("lot-C", ("waiting",), "CLot C"),
        ("lot-D", ("waiting",), "DNotes"),
        (None, (), "Not in a lot"),
    ]
    assert [one.find(cls="key")[0].text for one in blocks[:3]] == ["B", "C", "D"]


@pytest.mark.parametrize(
    ("ids", "anchors"),
    [
        (["a.b", "a-b", "a b"], ["lot-a-b", "lot-a-b-2", "lot-a-b-3"]),
        (["a-2", "a", "a."], ["lot-a-2", "lot-a", "lot-a-"]),
        (["B1", "<b>T>"], ["lot-B1", "lot--b-T-"]),
    ],
    ids=["three clean alike", "each clean apart", "markup cleaned away"],
)
def test_a_block_has_an_anchor_of_its_own_made_of_safe_characters(ids, anchors):
    lots = [lot(ident, f"D{no}") for no, ident in enumerate(ids)]
    markup = plan_tab(build.page([item(f"D{no}") for no in range(len(ids))], lots))
    assert [one.attrs["id"] for one in read(markup).find("article")] == anchors
    assert "<b>" not in markup


@pytest.mark.parametrize(
    ("after_a", "said"),
    [("", None), ("F", "Unlocks F"), ("FD", "Unlocks F and D"), ("FDG", "Unlocks F, D and G")],
)
def test_the_lots_that_come_after_are_linked_in_page_order(after_a, said):
    lots = (lot("A", "DA"), *(lot(one, f"D{one}", after="A" if one in after_a else "") for one in "FDG"))
    markup = plan_tab(build.page([item(f"D{one}") for one in "AFDG"], lots))
    first = read(markup).find("article")[0]
    assert [one.text for one in first.find("p", "unlocks")] == ([said] if said else [])
    links = [(one.attrs["href"], one.text) for line in first.find("p", "unlocks") for one in line.find("a")]
    assert links == [(f"#lot-{one}", one) for one in after_a]


@pytest.mark.parametrize(
    ("first", "said"),
    [("progress", "Started before B is delivered"), ("free", None)],
    ids=["started before its turn", "not started"],
)
def test_the_state_line_says_the_lot_sentence_and_a_lot_started_early(first, said):
    items = [item("D1", "review", pull_request=1915), item("D2", first)]
    markup = plan_tab(build.page(items, [lot("B", "D1"), lot("T", "D2", after="B")]))
    before, late = read(markup).find("article")
    assert before.find("p", "is")[0].text == "In review, #1915"
    assert f'<p class="is">{icon(State.REVIEW)}In review, #1915</p>' in markup
    assert [one.text for one in late.find("p", "early")] == ([said] if said else [])
    assert [one.attrs["href"] for p in late.find("p", "early") for one in p.find("a")] == (
        ["#lot-B"] if said else []
    )


# state: cells filled (none: no track), the word seen on the page rather than only said
STATES = [
    ("free", 1, False, "Free"),
    ("progress", 2, False, "In progress"),
    ("review", 3, False, "In review"),
    ("done", 4, False, "Delivered"),
    ("accepted", 4, False, "Accepted"),
    ("unknown", 0, True, "Not read"),
    ("deferred", None, True, "Deferred"),
    ("dropped", None, True, "Dropped"),
]


@pytest.mark.parametrize(("state", "filled", "seen", "word"), STATES, ids=[one[0] for one in STATES])
def test_a_row_says_its_state_in_words_and_on_a_track_of_four(state, filled, seen, word):
    markup = plan_tab(one_lot(item(state=state)))
    assert rows(markup) == [("D1", state)]
    (cell,) = read(markup).find("summary")[0].find("span", "state")
    said = cell.find("span", "word" if seen else "sr")
    assert [one.text for one in said] == [word] == [cell.text]
    tracks = cell.find("span", "track")
    if filled is None:
        assert not tracks
        return
    assert tracks[0].attrs["aria-hidden"] == "true"
    cells = tracks[0].find("i")
    assert [one.classes for one in cells] == [("on",)] * filled + [()] * (4 - filled)
    # The drawing of the state sits in the last filled cell, alone.
    assert [len(one.find("svg")) for one in cells] == [int(no == filled - 1) for no in range(4)]
    if filled:
        assert f'<i class="on">{icon(State(state))}</i>' in markup


def test_the_four_track_names_stand_once_above_the_rows():
    root = read(plan_tab(one_lot(item())))
    (head,) = root.find(cls="track-head")
    (names,) = head.children
    assert (head.attrs["aria-hidden"], names.classes) == ("true", ("names",))
    assert [one.text for one in names.children] == ["Free", "In progress", "In review", "Delivered"]


@pytest.mark.parametrize(
    ("holder", "title", "shown", "pull_request", "number"),
    [
        (None, None, "", None, ""),
        ("Sal", "Sal", "Sal", 1915, "#1915"),
        ("acme-milo[bot]", "acme-milo[bot]", "milo", None, ""),
        ("[bot]", "[bot]", "[bot]", None, ""),
        ("acme-", "acme-", "acme-", None, ""),
        ("acme-<i>[bot]", "acme-<i>[bot]", "<i>", None, ""),
    ],
    ids=["empty cells", "both", "short", "mark alone", "prefix alone", "hostile"],
)
def test_the_holder_and_the_pull_request_of_a_row(holder, title, shown, pull_request, number):
    page = one_lot(item(holder=holder, pull_request=pull_request), project="Acme")
    markup = plan_tab(page)
    (summary,) = read(markup).find("summary")
    cell = summary.find("span", "holder")[0]
    assert (cell.attrs.get("title"), cell.text) == (title, shown)
    assert summary.find("span", "pr")[0].text == number
    assert not summary.find("a")  # a row opens its proof: nothing in it is a link
    assert "<i>[" not in markup


@pytest.mark.parametrize(
    ("fields", "url", "said", "links"),
    [
        ({}, None, [("p", NOTHING)], []),
        (
            {
                "module": "plan_tab",
                "pull_request": 15,
                "issue": 12,
                "criteria": ("A holds", None, "read `a_b`"),
            },
            None,
            [
                ("h4", "Acceptance criteria"),
                ("ul", "A holdsThis criterion could not be read.read a_b"),
                ("p", "Module: plan_tab"),
                ("p", "Issue #12"),
                ("p", "Pull request #15"),
            ],
            [],
        ),
        (
            {"pull_request": 15, "issue": 12},
            "https://github.com/acme/acme",
            [("p", "Issue #12"), ("p", "Pull request #15")],
            ["https://github.com/acme/acme/issues/12", "https://github.com/acme/acme/pull/15"],
        ),
        ({"pull_request": 15}, 'https://x/a"b', [("p", "Pull request #15")], ['https://x/a"b/pull/15']),
        (
            {"module": 'mod"ule', "criteria": ("<b>criterion</b>",)},
            None,
            [("h4", "Acceptance criteria"), ("ul", "<b>criterion</b>"), ("p", 'Module: mod"ule')],
            [],
        ),
    ],
    ids=["nothing", "all, in order", "linked to the forge", "a quote in the url", "hostile"],
)
def test_a_row_opens_on_what_is_recorded_and_nothing_else(fields, url, said, links):
    markup = plan_tab(one_lot(item(**fields), url=url))
    (more,) = read(markup).find("div", "more")
    assert more.parent.tag == "details" and more.parent.parent.classes == ("row-item",)
    assert [(one.tag, one.text) for one in more.children] == said
    assert [one.attrs["href"] for one in more.find("a")] == links
    assert "<b>" not in markup and 'mod"' not in markup and 'a"b' not in markup
    assert [one.text for one in more.find("code")] == (["a_b"] if "A holds" in str(fields) else [])


def blocks(markup):
    """For each block, its title and its lists: (classes, ids)."""
    return [
        (
            one.find("h3")[0].text,
            [(ul.classes, [i.text for i in ul.find("span", "id")]) for ul in one.find("ul", "rows")],
        )
        for one in read(markup).find("article")
    ]


def test_rows_keep_the_order_of_the_lot_and_those_apart_leave_under_a_title():
    states = {"D1": "free", "D2": "dropped", "D3": "deferred", "D4": "free", "D5": "dropped"}
    items = [item(ident, state) for ident, state in states.items()]
    markup = plan_tab(build.page(items, [lot("B", "D3", "D4", "D2", "D1")]))
    assert blocks(markup) == [
        ("BLot B", [(("rows",), ["D4", "D1"]), (("rows", "apart"), ["D3", "D2"])]),
        ("Not in a lot", [(("rows",), []), (("rows", "apart"), ["D5"])]),
    ]
    assert [one.text for one in read(markup).find("h4")] == ["Set apart", "Set apart"]
    assert "Set apart" not in plan_tab(one_lot(item()))


def test_without_lots_one_list_in_page_order_and_no_block():
    markup = plan_tab(build.page([item("D2"), item("D1"), item("D3", "dropped")]))
    assert rows(markup) == [("D2", "free"), ("D1", "free"), ("D3", "dropped")]
    assert not read(markup).find("article") and "Not in a lot" not in markup
    assert [one.text for one in read(markup).find("h4")] == ["Set apart"]


@pytest.mark.parametrize(
    ("lots", "message"),
    [
        ((lot("B", "D1"), lot("B", "D2")), "two lots are named B"),
        ((lot("<B>", "D1", after=["ghost"]),), "&lt;B&gt; comes after ghost, which is not a lot"),
        ((lot("B"),), ""),
    ],
    ids=["two of one name", "after a lot that is not", "a lot with nothing"],
)
def test_a_broken_lot_graph_is_said_and_the_list_stands(lots, message):
    markup = plan_tab(build.page([item("D1"), item("D2")], lots))
    said = read(markup).find("p")[0].text
    assert said.startswith("The plan could not be drawn:") and read(f"<p>{message}</p>").text in said
    assert rows(markup) == [("D1", "free"), ("D2", "free")] and "<article" not in markup
    assert "<B>" not in markup


def test_every_text_read_is_escaped_and_no_inline_style_is_written():
    one = item(title="<b>bold</b>", holder="<i>Sal</i>", pull_request=1)
    markup = plan_tab(build.page([one], [lot("<L>", "D1", name="&Name")]))
    for raw in ("<b>", "<i>Sal", "<L>", "&Name", "style="):
        assert raw not in markup
    text = read(markup).text
    assert "<b>bold</b>" in text and "<L>&Name" in text


def test_a_stale_hold_is_said_in_the_plan():
    markup = plan_tab(build.page([build.deliverable("D1", "progress", "ada", stale=True)]))
    assert '<span class="holder" title="ada, hold gone stale">ada (stale)</span>' in markup
