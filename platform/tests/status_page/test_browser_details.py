"""Small faults of the page, seen in a real browser and kept away."""

from dataclasses import replace
from pathlib import Path
from typing import Any

import page_builders as build
import pytest
from page_serving import page

from napkinstack.status_page.model import State
from napkinstack.status_page.render import render

LONG = "A title that is long enough to take two lines or three wherever the row stands on a narrow page"
# The middle of the first line of a cell, and the chevron's.
FIRST_LINE = """(row) => {
  const top = (cell) => {
    const range = document.createRange();
    range.selectNodeContents(row.querySelector(cell));
    const box = range.getClientRects()[0];
    return box.top + box.height / 2;
  };
  const box = row.getBoundingClientRect();
  const chevron = getComputedStyle(row, '::before');
  const middle = box.top + parseFloat(chevron.top) + parseFloat(chevron.height) / 2;
  return [top('.id'), top('.title'), top('.pr'), middle];
}"""


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> str:
    whole = page(10)
    first = build.deliverable("D1", State.REVIEW, "ann", title=LONG, pull_request=41, after=("D2",))
    file = tmp_path_factory.mktemp("details") / "index.html"
    items = (first, *whole.deliverables[1:])
    file.write_text(render(replace(whole, deliverables=items, past=())), encoding="utf-8")
    return Path(file).as_uri()


def test_the_shelf_of_one_cycle_has_no_bar_of_its_own(opened: Any) -> None:
    tab = opened("#history", viewport={"width": 1440, "height": 900})
    high = tab.evaluate("(f => [f.scrollHeight, f.clientHeight])(document.querySelector('.shelf-frame'))")
    assert high[0] == high[1]


def test_the_track_head_leaves_with_the_last_row(opened: Any) -> None:
    tab = opened("#plan", viewport={"width": 1440, "height": 900})
    head = tab.locator(".track-head")
    assert head.is_visible()
    tab.fill("#filter-search", "nothing is called so")
    assert not head.is_visible()
    tab.fill("#filter-search", "D2")
    assert head.is_visible()


def test_a_stacked_row_starts_on_one_line_with_its_chevron(opened: Any) -> None:
    tab = opened("#plan", viewport={"width": 700, "height": 900})
    lines = tab.locator("#plan .row").first.evaluate(FIRST_LINE)
    assert max(lines) - min(lines) <= 3, lines
    tab = opened(viewport={"width": 1440, "height": 900})
    tab.locator(".lot a").first.click()
    lines = tab.locator(".panel .row").first.evaluate(FIRST_LINE)
    assert max(lines) - min(lines) <= 3, lines


def test_the_open_panel_reaches_the_edge_and_the_page_behind_does_not_move(opened: Any) -> None:
    # A headless browser hides its scrollbars: the place of one is asked for by hand.
    tab = opened(viewport={"width": 1440, "height": 500})
    tab.evaluate(
        "Object.defineProperty(document.documentElement, 'clientWidth', { get: () => innerWidth - 15 })"
    )
    tab.locator(".lot a").first.click()
    root = "getComputedStyle(document.documentElement)"
    assert tab.evaluate(f"{root}.paddingRight") == "15px"
    assert tab.evaluate(f"{root}.scrollbarGutter") == "auto"
    tab.wait_for_function("() => !document.querySelector('.panel').getAnimations().length")
    margin = 12
    right = tab.evaluate("document.querySelector('.panel').getBoundingClientRect().right")
    assert right == 1440 - margin
    tab.keyboard.press("Escape")
    assert tab.evaluate(f"{root}.paddingRight") == "0px"
