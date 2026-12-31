"""What merges next: the order of `merge_order`, said in the right column."""

import re
from datetime import datetime

import page_builders as build
import pytest
from page_html import plain

from napkinstack.status_page.merge_line import merge_line
from napkinstack.status_page.model import Deliverable, Lot, Page, State, Unread
from napkinstack.status_page.render import render

URL = "https://example.org/acme/acme"


def _item(
    n: int,
    state: State,
    pr: int | None = None,
    holder: str | None = None,
    title: str = "Show the map",
) -> Deliverable:
    return build.deliverable(f"D{n}", state, holder, title=title, pull_request=pr)


def _page(
    items: tuple[Deliverable, ...],
    lots: tuple[Lot, ...] = (),
    url: str | None = URL,
    unread: tuple[Unread, ...] = (),
) -> Page:
    cycle = build.cycle()
    project = build.project(url=url, read_at=datetime(2026, 12, 6, 9, 0))
    return build.page(items, lots, project=project, cycle=cycle, needs=(), unread=unread)


def _lots(count: int) -> tuple[Page, str]:
    """`count` lots still to come, one after the other."""
    items = tuple(_item(n, State.FREE) for n in range(count))
    lots = tuple(
        build.lot(f"L{n}", (f"D{n}",), (f"L{n - 1}",) if n else (), name=f"Lot number {n}")
        for n in range(count)
    )
    page = _page(items, lots)
    return page, merge_line(page)


def test_the_first_step_is_a_card_with_its_pull_request_titles_and_holders() -> None:
    items = (
        _item(1, State.REVIEW, 15, "acme-milo[bot]", 'A <b> and a "quote"'),
        _item(2, State.REVIEW, 15, "acme-nina[bot]", "Second"),
    )
    markup = merge_line(_page(items))
    assert markup.startswith('<section class="merges" aria-labelledby="merges-title">')
    assert '<h3 id="merges-title">Expected next</h3>' in markup
    card = markup.split('<div class="next review">')[1].split("</div>")[0]
    assert f'<a href="{URL}/pull/15">Pull request #15</a>' in card
    assert "A &lt;b&gt; and a &quot;quote&quot;" in card and "Second" in card
    assert '<span title="acme-milo[bot], acme-nina[bot]">milo, nina</span>' in card
    assert "In review" in card


def test_without_a_url_the_pull_request_is_plain_text() -> None:
    markup = merge_line(_page((_item(1, State.REVIEW, 15),), url=None))
    assert "Pull request #15" in markup and "<a " not in markup


@pytest.mark.parametrize(("name", "said"), [("Notes", "Notes"), ("B", "Lot B")])
def test_a_lot_to_come_is_named_and_counted(name: str, said: str) -> None:
    items = (_item(1, State.FREE), _item(2, State.FREE))
    markup = merge_line(_page(items, (build.lot("B", ("D1", "D2"), name=name),)))
    card = markup.split('<div class="next free">')[1].split("</div>")[0]
    assert said in card and "2 deliverables to come" in card and "Free" in card


@pytest.mark.parametrize(("count", "rows", "more"), [(1, 0, 0), (5, 4, 0), (6, 4, 1), (11, 4, 6)])
def test_four_rows_follow_the_card_and_the_rest_fold(count: int, rows: int, more: int) -> None:
    _, markup = _lots(count)
    assert "The order the lots ask for. It can change." in markup
    listed = re.findall(r'<ol start="2">(.*?)</ol>', markup, re.DOTALL)
    assert (listed[0].count("<li ") if listed else 0) == rows
    if more:
        assert f"<summary>{more} more, in expected order</summary>" in markup
        assert markup.split('<ol start="6">')[1].count("<li ") == more
    else:
        assert "<details" not in markup


def test_a_row_says_its_pull_request_or_its_lot() -> None:
    items = (_item(1, State.REVIEW, 15), _item(2, State.REVIEW, 16), _item(3, State.FREE))
    markup = merge_line(_page(items, (build.lot("A", ("D1", "D2", "D3"), name="Notes"),)))
    assert f'<li class="request"><p><a href="{URL}/pull/16">#16</a> Show the map</p></li>' in markup
    assert '<li class="coming"><p>Notes</p></li>' in markup


def test_a_delivered_cycle_has_nothing_left_and_no_card() -> None:
    markup = merge_line(_page((_item(1, State.DONE), _item(2, State.DROPPED))))
    assert "<p>Nothing is left to merge.</p>" in markup and "<div" not in markup


@pytest.mark.parametrize("items", [(), (_item(1, State.DEFERRED),), (_item(1, State.FREE),)])
def test_nothing_is_written_when_nothing_can_be_said(items: tuple[Deliverable, ...]) -> None:
    assert merge_line(_page(items)) == ""


def test_an_order_that_cannot_be_worked_out_is_said_and_the_page_stays_whole() -> None:
    page = _page((_item(1, State.REVIEW),))
    assert "<p>The order of merges could not be worked out.</p>" in merge_line(page)
    assert "</html>" in render(page)


def test_unread_pull_requests_are_said_before_the_list() -> None:
    unread = (Unread("open pull requests", "not signed in"),)
    said = "<p>Pull requests could not be read.</p>"
    markup = merge_line(
        _page((_item(1, State.UNKNOWN),), (build.lot("A", ("D1",), name="Notes"),), unread=unread)
    )
    assert markup.index(said) < markup.index('<div class="next unknown">')
    alone = merge_line(_page((_item(1, State.DONE),), unread=unread))
    assert said in alone and "Nothing is left" not in alone


def test_the_merges_follow_the_cycle_and_the_map_in_the_overview() -> None:
    page = _page((_item(1, State.FREE),), (build.lot("A", ("D1",), name="Notes"),))
    overview = plain(render(page)).split('<section id="overview"')[1].split("</section>\n<section id=")[0]
    assert overview.index('class="cycle"') < overview.index('class="map"') < overview.index('class="merges"')
    assert merge_line(build.page(project=page.project, needs=())) == ""


def test_what_was_not_read_is_not_said_to_be_still_to_come() -> None:
    unknown, free = State.UNKNOWN, State.FREE
    items = tuple(_item(n, s) for n, s in enumerate((unknown, unknown, free, unknown, unknown), 1))
    lots = (build.lot("A", ("D1", "D2"), name="Notes"), build.lot("B", ("D3", "D4"), ("A",), name="Map"))
    markup = merge_line(_page(items, (*lots, build.lot("C", ("D5",), ("B",), name="Guide"))))
    assert "<p>2 deliverables not read</p>" in markup and "to come" not in markup
    assert "<p>Map</p>" in markup and "<p>Guide, not read</p>" in markup
    mixed = merge_line(_page(items[2:4], (build.lot("B", ("D3", "D4"), name="Map"),)))
    assert "<p>1 deliverable to come, 1 not read</p>" in mixed


def test_a_stale_hold_is_said_in_what_is_expected_next() -> None:
    items = tuple(build.deliverable(f"D{n}", State.REVIEW, name, pull_request=15, stale=n == 2) for n, name in ((1, "ada"), (2, "bo")))
    assert '<span title="ada, bo (hold gone stale)">ada, bo (stale)</span>' in merge_line(_page(items))
