"""Where Overview puts its blocks, in a real browser."""

from typing import Any

import pytest
from page_samples import overview_page
from page_serving import STILL
from page_showcase import full

from napkinstack.status_page.render import render

BOX = "e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom] }"
# Texts of Overview wider than their box; a state word's enlarged target is none.
CUT = (
    "[...document.querySelectorAll('#overview :is(.merges *, .states dd, .headline, .unread-line)')]"
    ".filter(e => e.clientWidth && e.scrollWidth > e.clientWidth + 1).map(e => e.outerHTML)"
)


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> str:
    file = tmp_path_factory.mktemp("overview") / "page.html"
    file.write_text(render(overview_page()), encoding="utf-8")
    return file.as_uri()


def _box(tab: Any, selector: str) -> list[float]:
    return tab.locator(f"#overview > {selector}").evaluate(BOX)


@pytest.mark.parametrize("width", [1440, 1040, 800, 390])
def test_nothing_overflows_or_overlaps(opened: Any, width: int) -> None:
    tab = opened(viewport={"width": width, "height": 900})
    assert tab.evaluate("document.documentElement.scrollWidth") <= width
    assert tab.evaluate(CUT) == []
    boxes = [_box(tab, name) for name in (".cycle", ".map", ".merges")]
    for at, one in enumerate(boxes):
        for other in boxes[at + 1 :]:
            assert one[2] <= other[0] or other[2] <= one[0] or one[3] <= other[1] or other[3] <= one[1]


def test_from_1360px_the_merges_stand_right_under_the_cycle(opened: Any) -> None:
    tab = opened(viewport={"width": 1440, "height": 900})
    cycle, map_, merges = (_box(tab, name) for name in (".cycle", ".map", ".merges"))
    assert merges[0] == cycle[0] and merges[1] - cycle[3] < 32
    assert map_[1] < merges[1] and map_[2] < merges[0]


@pytest.mark.parametrize("width", [1040, 390])
def test_below_1360px_the_merges_follow_the_map_over_the_whole_width(opened: Any, width: int) -> None:
    tab = opened(viewport={"width": width, "height": 900})
    map_, merges = _box(tab, ".map"), _box(tab, ".merges")
    assert merges[1] >= map_[3] and merges[0] == map_[0] and merges[2] == map_[2]


SHIFT = "g => getComputedStyle(g).transform"


def test_pointing_at_a_state_row_draws_its_sheets_out(opened: Any) -> None:
    tab = opened(viewport={"width": 1440, "height": 900})
    tab.hover("#overview dl.states .done dd")
    tab.evaluate("Promise.all(document.getAnimations().map(a => a.finished)).then(() => null)")
    assert tab.locator(".stack > .done").evaluate(SHIFT) == "matrix(1, 0, 0, 1, -9, 0)"
    assert tab.locator(".stack > .free").evaluate(SHIFT) == "none"


def test_with_reduced_motion_no_sheet_moves(opened: Any) -> None:
    tab = opened(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    tab.hover("#overview dl.states .done dd")
    assert tab.locator(".stack > .done").evaluate(SHIFT) == "none"


@pytest.mark.parametrize("width", [1440, 390])
def test_the_stack_stands_left_of_its_rows_on_one_line(opened: Any, width: int) -> None:
    tab = opened(viewport={"width": width, "height": 900})
    drawn = tab.locator("#overview .stack").evaluate(BOX)
    rows = tab.locator("#overview dl.states").evaluate(BOX)
    assert drawn[2] <= rows[0] and abs(drawn[3] - rows[3]) < 1
    assert drawn[3] - drawn[1] <= 150


def test_a_sheet_slides_and_a_calm_headline_has_the_colour_of_done(opened: Any) -> None:
    tab = opened()
    style = "e => { const s = getComputedStyle(e); return [s.transitionProperty, s.stroke] }"
    assert tab.locator(".stack > .done").evaluate(style)[0] == "transform"
    calm, done = tab.locator(".said.calm > .pen"), tab.locator("#overview .stack .done path").first
    assert calm.evaluate(style)[1] == done.evaluate("e => getComputedStyle(e).fill")


def test_paper_prints_the_folded_merges(opened: Any) -> None:
    tab = opened(java_script_enabled=False)
    last = tab.locator(".merges details li").last
    assert not last.is_visible()
    tab.emulate_media(media="print")
    assert last.is_visible() and last.evaluate("e => e.getBoundingClientRect().height") > 20


@pytest.mark.parametrize("width", [1440, 390])
def test_a_number_stands_level_with_its_request(opened: Any, width: int) -> None:
    tab = opened(viewport={"width": width, "height": 900})
    tab.wait_for_function(STILL)  # the list rises as the page opens
    row = tab.locator(".merges .request").first
    link = row.locator("a").evaluate("e => { const r = e.getClientRects()[0]; return r.top + r.height / 2 }")
    top = row.evaluate("e => e.getBoundingClientRect().top + parseFloat(getComputedStyle(e, '::before').top)")
    assert abs(top + 13 - link) <= 3


@pytest.mark.parametrize("width", [1440, 390])
def test_the_tokens_line_opens_who_did_what_at_its_table(browser: Any, tmp_path: Any, width: int) -> None:
    file = tmp_path / "page.html"
    file.write_text(render(full()), encoding="utf-8")
    context = browser.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce")
    tab = context.new_page()
    tab.goto(file.as_uri())
    link = tab.locator("#overview .tokens-line a")
    assert link.bounding_box()["height"] >= (44 if width < 760 else 24)
    link.focus()
    tab.keyboard.press("Enter")
    tab.wait_for_selector("#who.shown #tokens")
    top = tab.locator("#tokens").bounding_box()["y"]
    context.close()
    assert 0 <= top < 900
