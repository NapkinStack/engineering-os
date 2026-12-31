"""The order the plan gives the deliverables, said in Plan with or without lots; the marks of a title."""

from datetime import datetime

import page_builders as build
import pytest

from napkinstack.status_page.board import state_board
from napkinstack.status_page.model import Deliverable, Lot, Page, State
from napkinstack.status_page.plan_tab import plan_tab


def _item(ident: str, state: State = State.FREE, *after: str, title: str = "Title") -> Deliverable:
    return build.deliverable(ident, state, title=title, after=after)


def _page(*items: Deliverable, lots: tuple[Lot, ...] = ()) -> Page:
    return build.page(items, lots, project=build.project(read_at=datetime(2026, 12, 31)))


@pytest.mark.parametrize("lots", [(), (build.lot("A", ("D1", "D2", "D3", "D4")),)])
def test_a_deliverable_says_what_it_comes_after_and_what_it_unlocks(lots):
    items = (_item("D1"), _item("D2", State.DONE), _item("D3"), _item("D4", State.FREE, "D1", "D2", "D3"))
    markup = plan_tab(_page(*items, lots=lots))
    assert 'Title <span class="order">After D1 and D3, still to be delivered</span></span>' in markup
    assert '<div class="more"><p>After D1, D2 and D3</p></div>' in markup
    assert markup.count("<p>Unlocks D4</p>") == 3


@pytest.mark.parametrize(
    ("own", "before"),
    [
        (State.DONE, State.FREE),
        (State.DROPPED, State.FREE),
        (State.FREE, State.ACCEPTED),
        (State.FREE, State.DEFERRED),
        (State.FREE, State.UNKNOWN),
    ],
)
def test_the_line_names_only_what_is_known_to_be_still_to_deliver(own, before):
    markup = plan_tab(_page(_item("D1", before), _item("D2", own, "D1")))
    assert "still to be delivered" not in markup
    assert "<p>After D1</p>" in markup


def test_a_name_the_cycle_does_not_hold_is_said_in_the_details_alone_and_escaped():
    markup = plan_tab(_page(_item("D2", State.FREE, "<b>")))
    assert "<p>After &lt;b&gt;</p>" in markup
    assert "still to be delivered" not in markup


def test_a_title_carries_its_marks_and_stays_text():
    item = _item("D1", title="Say `--live` & <b>go</b>")
    said = "Say <code>--live</code> &amp; &lt;b&gt;go&lt;/b&gt;"
    assert said in plan_tab(_page(item))
    assert said in state_board(_page(item))
