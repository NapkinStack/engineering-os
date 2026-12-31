"""`board.py`: a project without lots shows its deliverables, one column per state."""

import re
from datetime import datetime

import page_builders as build
import pytest
from page_builders import deliverable, lot
from page_html import plain

from napkinstack.status_page.board import state_board
from napkinstack.status_page.lots_map import icon
from napkinstack.status_page.model import State, Unread
from napkinstack.status_page.render import render

READ_AT = datetime(2026, 12, 28, 19, 2)


def page(deliverables=(), lots=(), project="Demo", unread=()):
    return build.page(
        deliverables,
        lots,
        project=build.project(project, read_at=READ_AT),
        unread=tuple(unread),
    )


def test_a_project_with_lots_has_no_state_board():
    assert state_board(page([deliverable("D1", "free")], lots=[lot("B", ["D1"])])) == ""


def test_a_project_without_deliverables_has_no_state_board():
    assert state_board(page()) == ""


def test_the_block_and_its_region():
    markup = plain(state_board(page([deliverable("D1", "free")])))
    assert markup == (
        '<div class="map">'
        '<h3 id="map-title">What is moving</h3>'
        "<p>This cycle has no lots: each column is a state.</p>"
        '<div class="canvas" role="region" aria-labelledby="map-title" tabindex="0">'
        '<ol class="cols board">'
        f'<li class="col free"><p class="when">{icon(State.FREE)}Free, 1</p>'
        '<ul class="items">'
        '<li class="item"><span class="key">D1</span><span class="what" title="Title D1">Title D1</span></li>'
        "</ul>"
        "</li>"
        "</ol>"
        "</div>"
        "</div>"
    )


def test_one_column_per_state_present_in_the_page_order():
    deliverables = [
        deliverable("D1", "progress"),
        deliverable("D2", "free"),
        deliverable("D3", "review"),
        deliverable("D4", "done"),
    ]
    markup = state_board(page(deliverables))
    titles = re.findall(r'<p class="when">.*?</svg>([^<]+)</p>', markup)
    assert titles == ["Free, 1", "In progress, 1", "In review, 1", "Delivered, 1"]


def test_a_state_with_no_deliverable_gets_no_column():
    markup = state_board(page([deliverable("D1", "review")]))
    assert "Free" not in markup and "Delivered" not in markup
    assert markup.count('<li class="col') == 1


def test_the_deliverables_keep_the_page_order_in_their_column():
    deliverables = [
        deliverable("D2", "progress"),
        deliverable("D9", "progress"),
        deliverable("D5", "progress"),
    ]
    markup = state_board(page(deliverables))
    keys = markup.split('<ul class="items">')[1].split("<li")[1:]
    assert [key.split('<span class="key">')[1].split("<")[0] for key in keys] == ["D2", "D9", "D5"]


def test_exactly_five_deliverables_have_no_details():
    deliverables = [deliverable(f"D{i}", "free") for i in range(1, 6)]
    assert "<details" not in state_board(page(deliverables))


def test_a_sixth_deliverable_goes_under_a_details():
    deliverables = [deliverable(f"D{i}", "free") for i in range(1, 7)]
    markup = state_board(page(deliverables))
    assert "<details><summary>1 more</summary>" in markup
    assert markup.count('<ul class="items">') == 2
    assert '<span class="key">D6</span>' in markup.split("<summary>")[1]


def test_a_twelfth_deliverable_says_twelve_more():
    deliverables = [deliverable(f"D{i}", "free") for i in range(1, 21)]
    assert "<summary>15 more</summary>" in state_board(page(deliverables))


def test_the_holder_shows_only_while_the_deliverable_is_not_delivered():
    markup = state_board(
        page(
            [
                deliverable("D1", "review", "Milo"),
                deliverable("D2", "done", "Milo"),
                deliverable("D3", "accepted", "Milo"),
            ]
        )
    )
    assert '<span class="who" title="Milo">Milo</span>' in markup
    assert markup.count('<span class="who"') == 1


def test_every_read_text_is_escaped():
    tricky = build.deliverable('D<b>&"1', State.REVIEW, 'A <b>&"', title='Title <b>&"')
    markup = state_board(page([tricky]))
    assert '<span class="key">D&lt;b&gt;&amp;&quot;1</span>' in markup
    assert "Title &lt;b&gt;&amp;&quot;" in markup
    assert '<span class="who" title="A &lt;b&gt;&amp;&quot;">A &lt;b&gt;&amp;&quot;</span>' in markup
    assert "<b>" not in markup


@pytest.mark.parametrize("state", [s.value for s in State if s is not State.WAITING])
def test_every_column_carries_its_own_state_class(state: str) -> None:
    """The sheet paints the icon from `.col.<state> .i`, so the class is the only
    thing that ties a column to its state: a column without it draws no icon."""
    markup = state_board(page([deliverable("D1", state)]))
    assert f'<li class="col {state}">' in markup


def test_the_board_writes_no_inline_style() -> None:
    """`style` and `style=` are both forbidden: the sheet owns every colour."""
    deliverables = [
        deliverable("D1", "review", "Milo"),
        deliverable("D2", "progress"),
        deliverable("D3", "done"),
    ]
    markup = state_board(page(deliverables + [deliverable(f"D{i}", "free") for i in range(4, 12)]))
    assert "style" not in markup


def test_a_summary_of_the_state_board_lands_inside_its_column():
    """The board writes `<details>` next to `ul.items`, inside `li.col`: the
    markup is read here, its look in `test_browser_look.py`."""
    markup = state_board(page([deliverable(f"D{i}", "free") for i in range(1, 10)]))
    column = markup.split('<li class="col free">')[1]
    assert "<details><summary>" in column
    assert column.count('<ul class="items">') == 2
    assert "</details>" in column, "the list of the rest closes under the summary"


def test_the_whole_page_of_a_project_without_lots():
    page_without_lots = page([deliverable("D1", "review", "Milo")])
    html = render(page_without_lots)
    assert '<div class="map">' in html
    assert '<p class="question">' in html
    assert html.count('<p class="when">') == 1


def test_the_columns_go_from_free_to_delivered_then_the_states_set_apart():
    order = ["free", "progress", "review", "done", "accepted", "deferred", "dropped", "unknown"]
    markup = state_board(page([deliverable(f"D{i}", state) for i, state in enumerate(reversed(order))]))
    assert re.findall(r'<li class="col (\w+)"', markup) == order


def test_a_holder_reads_by_its_short_name_the_full_one_in_the_title():
    markup = state_board(page([deliverable("D1", "progress", "acme-nell[bot]")], project="Acme"))
    assert '<span class="who" title="acme-nell[bot]">nell</span>' in markup


def test_a_hostile_holder_stays_text():
    markup = state_board(page([deliverable("D1", "progress", '"><b>')]))
    assert '<span class="who" title="&quot;&gt;&lt;b&gt;">&quot;&gt;&lt;b&gt;</span>' in markup


def test_refused_lots_are_said_without_their_reason():
    items = [deliverable("D1", "free")]
    refused = plain(state_board(page(items, unread=[Unread("lots", "lot A: one deliverable")])))
    assert "<p>The lots could not be read, the Guide says why. Each column is a state.</p>" in refused
    assert "one deliverable" not in refused
    assert "<p>This cycle has no lots: each column is a state.</p>" in plain(
        state_board(page(items, unread=[Unread("tokens", "no session")]))
    )


def test_a_stale_hold_is_said_on_the_board():
    markup = state_board(page([deliverable("D1", "progress", "ada", stale=True)]))
    assert '<span class="who" title="ada, hold gone stale">ada (stale)</span>' in markup
