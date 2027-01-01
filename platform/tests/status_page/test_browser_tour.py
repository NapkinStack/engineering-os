"""The guided tour, walked in a real browser."""

from datetime import date, datetime
from pathlib import Path
from typing import Any

import page_builders as build
import pytest

from napkinstack.status_page.model import Page, State
from napkinstack.status_page.render import render

TABS = ["overview", "plan", "who", "history", "decisions", "versions", "guide"]
SHOWN = "[...document.querySelectorAll('main > section')].filter(s => s.offsetHeight).map(s => s.id).join()"
TITLE = "document.getElementById(document.querySelector('.tour').getAttribute('aria-labelledby')).textContent"
RINGED = (
    "[...document.querySelectorAll('.ringed')]"
    ".map(e => e.closest('main > section').id + ' ' + e.tagName + '.' + e.classList[0])"
)
ACTIVE = "document.activeElement.className"
# The ring in sight, and no part of it under the card. Smooth scrolling is waited for.
CLEAR = """() => {
  const r = document.querySelector('.ringed').getBoundingClientRect();
  const c = document.querySelector('.tour').getBoundingClientRect();
  const under = r.left < c.right && r.right > c.left && r.top < c.bottom && r.bottom > c.top;
  const heads = [...document.querySelectorAll('.track-head')].map(h => h.getBoundingClientRect());
  if (heads.some(h => h.height && r.top < h.bottom && r.bottom > h.top)) return false;
  return r.top >= 0 && r.bottom <= innerHeight && !under;
}"""
BOXES = (
    "[...document.querySelectorAll('main > section.shown *')].slice(0, 80)"
    ".map(e => { const r = e.getBoundingClientRect();"
    " return [r.x + scrollX, r.y + scrollY, r.width, r.height].join() }).join(';')"
)


def _full() -> Page:
    today, start = date(2026, 12, 20), date(2026, 12, 15)
    items = tuple(
        build.deliverable(f"D{n}", State.DONE if n < 4 else State.FREE, title=f"Title {n}")
        for n in range(1, 13)
    )
    lots = (
        build.lot("A", tuple(item.id for item in items[:6]), name="Checkout"),
        build.lot("B", tuple(item.id for item in items[6:]), ("A",), name="Invoices"),
    )
    thread = build.thread(
        "D1", holders=("zoe",), first=start, last=today, pull_requests=(4,), state=State.DONE, days_to_merge=2
    )
    work = build.work(
        (build.lane("zoe", ("D1",), held=1, delivered=1, merged=1, last_work=today),), (thread,)
    )
    past = build.past_cycle(
        2,
        name="Before",
        file="cycles/before.md",
        start=date(2026, 12, 1),
        end=date(2026, 12, 14),
        counts={State.DONE: 5},
    )
    return build.page(
        items,
        lots,
        project=build.project(read_at=datetime(2026, 12, 20, 9, 0)),
        cycle=build.cycle(name="Now", file="cycles/now.md", start=start, end=date(2026, 12, 28), length=13),
        needs=(),
        past=(past,),
        decisions=(build.decision(),),
        versions=build.versions(),
        work=work,
    )


def _empty() -> Page:
    return build.page(project=build.project(read_at=datetime(2026, 12, 20, 9, 0)))


def _write(folder: Path, name: str, page: Page) -> str:
    file = folder / f"{name}.html"
    file.write_text(render(page), encoding="utf-8")
    return file.as_uri()


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("tour")


@pytest.fixture(scope="module")
def address(folder: Path) -> str:
    return _write(folder, "full", _full())


@pytest.fixture(scope="module")
def empty(folder: Path) -> str:
    return _write(folder, "empty", _empty())


def _start(tab: Any) -> None:
    tab.click(".tour-button")
    tab.wait_for_selector(".tour", state="visible")


RINGS = {
    "full": [
        "overview P.headline",
        "plan LI.row-item",
        "who DIV.lane-who",
        "history DIV.shelf-frame",
        "decisions DIV.weeks-frame",
        "versions DIV.pair",
        "guide H3.ringed",
    ],
    "empty": [
        "overview P.headline",
        "plan H2.ringed",
        "who H2.ringed",
        "history H2.ringed",
        "decisions H2.ringed",
        "versions H2.ringed",
        "guide H3.ringed",
    ],
}


@pytest.mark.parametrize(("width", "height"), [(1440, 900), (390, 844)])
@pytest.mark.parametrize("name", ["full", "empty"])
def test_seven_steps_switch_the_tab_ring_one_element_and_never_cover_it(
    opened: Any, folder: Path, address: str, empty: str, name: str, width: int, height: int
) -> None:
    page = address if name == "full" else empty
    tab = opened(page=page, viewport={"width": width, "height": height}, reduced_motion="reduce")
    _start(tab)
    for at, ident in enumerate(TABS):
        assert tab.evaluate(SHOWN) == ident
        assert tab.evaluate("location.hash") == f"#{ident}"
        assert tab.evaluate(ACTIVE) == "tour"
        assert tab.inner_text(".tour .tour-count:visible") == f"{at + 1} of 7"
        assert tab.evaluate(RINGED) == [RINGS[name][at]]
        tab.wait_for_function(CLEAR)
        assert tab.is_visible(".tour-back") == (at > 0)
        assert tab.inner_text(".tour-next") == ("Done" if at == 6 else "Next")
        box = tab.locator(".tour").bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= width
        assert box["width"] == 320
        assert tab.evaluate("document.documentElement.scrollWidth") <= width
        tab.click(".tour-next")
    assert tab.is_hidden(".tour")
    assert tab.evaluate(RINGED) == []
    assert tab.evaluate(ACTIVE) == "tour-button"


def test_back_returns_a_step_and_the_history_gains_no_entry(opened: Any) -> None:
    tab = opened()
    before = tab.evaluate("history.length")
    _start(tab)
    tab.click(".tour-next")
    tab.click(".tour-next")
    tab.click(".tour-back")
    assert tab.evaluate(SHOWN) == "plan"
    assert tab.evaluate(TITLE) == "Plan"
    assert tab.evaluate("history.length") == before
    tab.click(".tour-close")
    assert tab.is_hidden(".tour")
    assert tab.evaluate(SHOWN) == "plan"


def test_the_ring_moves_nothing_and_the_page_stays_usable(opened: Any) -> None:
    tab = opened("#plan", reduced_motion="reduce")
    before = tab.evaluate(BOXES)
    _start(tab)
    tab.click(".tour-next")
    assert tab.evaluate(BOXES) == before
    tab.fill(".filters input", "Title 1")
    assert tab.is_visible(".tour")


def test_the_keyboard_walks_it_and_escape_closes(opened: Any) -> None:
    tab = opened()
    tab.focus(".tour-button")
    tab.keyboard.press("Enter")
    assert tab.evaluate(ACTIVE) == "tour"
    tab.keyboard.press("Tab")
    assert tab.evaluate(ACTIVE) == "tour-close"
    tab.keyboard.press("Tab")
    assert tab.evaluate(ACTIVE) == "tour-next"
    tab.keyboard.press("Enter")
    assert tab.evaluate(SHOWN) == "plan"
    assert tab.evaluate(ACTIVE) == "tour"
    tab.keyboard.press("Escape")
    assert tab.is_hidden(".tour")
    assert tab.evaluate(ACTIVE) == "tour-button"


def test_escape_empties_the_search_of_the_decisions_before_it_closes(opened: Any) -> None:
    tab = opened()
    _start(tab)
    tab.click("#tab-decisions")
    tab.fill("#decision-search", "4")
    tab.keyboard.press("Escape")
    assert tab.input_value("#decision-search") == "" and tab.is_visible(".tour")
    tab.keyboard.press("Escape")
    assert tab.is_hidden(".tour")


def test_escape_closes_an_open_tooltip_first(opened: Any) -> None:
    tab = opened()
    _start(tab)
    tab.focus("#overview .cycle-name .term")
    tab.keyboard.press("Escape")
    assert tab.is_hidden("#tip") and tab.is_visible(".tour")
    tab.keyboard.press("Escape")
    assert tab.is_hidden(".tour")


def test_the_panel_opened_during_the_tour_closes_first_and_leaves_the_step(opened: Any) -> None:
    tab = opened()
    _start(tab)
    tab.click(".lot a >> nth=0")
    assert tab.evaluate("document.getElementById('panel').open")
    assert tab.evaluate("document.querySelectorAll('.panel .ringed').length") == 0
    tab.keyboard.press("Escape")
    assert not tab.evaluate("document.getElementById('panel').open")
    assert tab.is_visible(".tour") and tab.evaluate(TITLE) == "Overview"


def test_a_tab_chosen_by_hand_takes_the_card_to_its_step(opened: Any) -> None:
    tab = opened()
    _start(tab)
    tab.click("#tab-history")
    assert tab.evaluate(TITLE) == "History"
    assert tab.inner_text(".tour .tour-count:visible") == "4 of 7"
    assert tab.evaluate(RINGED) == ["history DIV.shelf-frame"]
    assert tab.evaluate("document.activeElement.id") == "tab-history"
    tab.keyboard.press("ArrowRight")
    assert tab.evaluate(TITLE) == "Decisions"
    assert tab.evaluate("document.activeElement.id") == "tab-decisions"
    tab.go_back()
    assert tab.evaluate(TITLE) == "History"


def test_the_button_starts_again_at_the_first_step(opened: Any) -> None:
    tab = opened("#history")
    _start(tab)
    assert tab.evaluate(TITLE) == "Overview" and tab.evaluate(SHOWN) == "overview"
    tab.click(".tour-next")
    tab.click(".tour-button")
    assert tab.evaluate(TITLE) == "Overview"


def test_touch_targets_are_44px_on_a_phone(opened: Any) -> None:
    tab = opened(has_touch=True, viewport={"width": 390, "height": 844})
    tab.tap(".tour-button")
    tab.tap(".tour-next")
    for selector in (".tour-button", ".tour-back", ".tour-next", ".tour-close"):
        box = tab.locator(selector).bounding_box()
        assert box["width"] >= 44 and box["height"] >= 44, selector


def test_without_the_script_neither_button_nor_card_is_seen(opened: Any) -> None:
    tab = opened(java_script_enabled=False)
    assert tab.is_hidden(".tour-button") and tab.is_hidden(".tour")


def test_paper_holds_no_card_and_no_ring(opened: Any) -> None:
    tab = opened()
    _start(tab)
    tab.emulate_media(media="print")
    assert tab.is_hidden(".tour") and tab.is_hidden(".tour-button")
    assert tab.evaluate("getComputedStyle(document.querySelector('.ringed')).outlineStyle") == "none"


@pytest.mark.parametrize("size", [(1440, 500), (1440, 380), (1000, 400)])
def test_on_a_low_screen_the_ring_stands_clear_of_the_plan_s_sticky_line(
    opened: Any, size: tuple[int, int]
) -> None:
    tab = opened(viewport={"width": size[0], "height": size[1]}, reduced_motion="reduce")
    tab.click(".tour-button")
    tab.click(".tour-next")
    tab.wait_for_function(CLEAR)
