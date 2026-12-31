"""Choosing a pile of the shelf, in a real browser."""

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import page_builders as build
import pytest

from napkinstack.status_page.model import Page, State
from napkinstack.status_page.render import render

PILE = ".cycle-pile >> nth={}"
# The title of every card in sight, and the number of the chosen pile.
SEEN = (
    "[...document.querySelectorAll('.shelf-label')]"
    ".filter(c => c.offsetParent).map(c => c.firstChild.textContent)"
)
CHOSEN = "[...document.querySelectorAll('.cycle-pile[aria-selected=true] .number')].map(n => n.textContent)"
PLACES = (
    "[...document.querySelectorAll('.cycle-pile .number, .shelf-frame')]"
    ".map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })"
)
SIDEWAYS = "[scrollX, document.documentElement.scrollWidth > document.documentElement.clientWidth]"


def _page(past: int) -> Page:
    cycles = []
    for number in range(1, past + 1):
        start = date(2025, 1, 1) + timedelta(days=14 * number)
        end = start + timedelta(days=13)
        counts = {State.DONE: number % 3, State.DEFERRED: number % 2}
        outcome = "shipped" if number % 2 else None
        cycles.append(
            build.past_cycle(
                number,
                name=f"Name {number}",
                file=f"cycles/{number}.md",
                start=start,
                end=end,
                ended_on=end,
                outcome=outcome,
                counts=counts,
            )
        )
    number = past + 1
    now = build.cycle(
        number=number,
        name="Now",
        file="cycles/now.md",
        start=date(2026, 12, 15),
        end=date(2026, 12, 28),
        length=13,
    )
    item = build.deliverable("D1", title="Title")
    acme = build.project(
        url="https://github.com/example/acme", commit="abc", read_at=datetime(2026, 12, 20, 9, 0)
    )
    return build.page((item,), project=acme, cycle=now, past=tuple(cycles))


def _write(folder: Path, past: int) -> str:
    file = folder / f"{past}.html"
    file.write_text(render(_page(past)), encoding="utf-8")
    return file.as_uri()


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> str:
    return _write(tmp_path_factory.mktemp("piles"), 22)


def test_the_last_closed_cycle_is_chosen_at_first_and_the_piles_are_one_tab_stop(opened: Any) -> None:
    tab = opened("#history")
    assert tab.evaluate(CHOSEN) == ["22"]
    assert tab.evaluate(SEEN) == ["Name 22"]
    assert tab.locator(".shelf [role=tab][tabindex='0']").count() == 1
    assert tab.get_attribute(".shelf-frame", "tabindex") == "-1"
    tab.focus("#tab-history")
    for _ in range(5):  # the two header buttons, the panel, the word of the question, then the piles
        tab.keyboard.press("Tab")
    assert tab.evaluate("document.activeElement.matches('.cycle-pile')")
    assert tab.evaluate("document.activeElement.textContent.includes('Cycle 22, Name 22')")
    tab.keyboard.press("Tab")  # the card
    assert tab.evaluate("document.activeElement.className") == "shelf-label"


def test_a_screen_reader_hears_each_pile_as_before_and_once(opened: Any) -> None:
    tab = opened("#history")
    said = "Cycle 22, Name 22: 1 delivered"
    assert tab.get_by_role("tab", name=said, exact=True).count() == 1
    assert tab.get_by_role("tablist", name="Cycles on the shelf").count() == 1
    assert tab.get_by_role("tabpanel", name=said, exact=True).count() == 1


def test_arrows_home_and_end_move_and_choose_without_touching_the_address(opened: Any) -> None:
    tab = opened("#history")
    entries = tab.evaluate("history.length")
    tab.focus(".cycle-pile[tabindex='0']")
    for key, number in [
        ("ArrowRight", "23"),
        ("ArrowRight", "3"),
        ("ArrowLeft", "23"),
        ("Home", "3"),
        ("End", "23"),
    ]:
        tab.keyboard.press(key)
        assert tab.evaluate(CHOSEN) == [number], key
        assert tab.evaluate("document.activeElement.getAttribute('aria-selected')") == "true"
    assert tab.evaluate(SEEN) == ["Now"]
    assert (tab.evaluate("location.hash"), tab.evaluate("history.length")) == ("#history", entries)


def test_a_click_chooses_and_nothing_above_the_card_moves(opened: Any) -> None:
    tab = opened("#history")
    before = tab.evaluate(PLACES)
    tab.click(PILE.format(4))
    assert tab.evaluate(CHOSEN) == ["7"]
    assert tab.evaluate(SEEN) == ["Name 7"]
    assert tab.evaluate(PLACES) == before


@pytest.mark.parametrize("width", [1440, 390])
def test_the_table_stays_where_it_is_whatever_the_card(opened: Any, width: int) -> None:
    tab = opened("#history", viewport={"width": width, "height": 900})
    tab.focus(".cycle-pile[tabindex='0']")
    tops = set()
    for _ in range(3):  # an outcome, the current cycle, none
        tab.keyboard.press("ArrowRight")
        tops.add(tab.evaluate("document.querySelector('.all-cycles').offsetTop"))
    assert len(tops) == 1


def test_a_pile_out_of_sight_comes_into_view_and_the_page_never_scrolls_sideways(opened: Any) -> None:
    tab = opened("#history", viewport={"width": 390, "height": 800})
    inside = (
        "(() => { const f = document.querySelector('.shelf-frame').getBoundingClientRect();"
        " const p = document.activeElement.getBoundingClientRect();"
        " return p.left >= f.left - 1 && p.right <= f.right + 1; })()"
    )
    tab.focus(".cycle-pile[tabindex='0']")
    for key in ["Home", "End", "Home", "ArrowRight", "ArrowLeft", "ArrowLeft"]:
        tab.keyboard.press(key)
        assert tab.evaluate(inside), key
        assert tab.evaluate(SIDEWAYS) == [0, False], key


def test_the_box_and_the_ring_clear_the_drawing(opened: Any) -> None:
    tab = opened("#history")
    clear = (
        "[...document.querySelectorAll('.cycle-pile')].every(p => {"
        " const r = p.getBoundingClientRect(), s = p.querySelector('.sheets').getBoundingClientRect();"
        " const pen = p.querySelector('.pen')?.getBoundingClientRect();"
        " return s.top - r.top >= 6 && (!pen || r.bottom - pen.bottom >= 4); })"
    )
    assert tab.evaluate(clear)


def test_the_chosen_pile_is_boxed_and_the_focus_ringed(opened: Any) -> None:
    tab = opened("#history")
    chosen = "document.querySelector('.cycle-pile[aria-selected=true]')"
    box = f"getComputedStyle({chosen}, '::before').borderTopStyle"
    assert tab.evaluate(box) == "solid"
    assert tab.locator(".cycle-pile.live .pen").count() == 1
    tab.focus(".cycle-pile[tabindex='0']")
    tab.keyboard.press("ArrowRight")
    ring = "(s => [s.outlineStyle, s.outlineWidth])(getComputedStyle(document.activeElement))"
    assert tab.evaluate(ring) == ["solid", "2px"]


@pytest.mark.parametrize(
    "options,high",
    [
        ({}, 24),
        ({"viewport": {"width": 700, "height": 800}}, 44),
        ({"has_touch": True, "is_mobile": True}, 44),
    ],
)
def test_the_target_of_the_lowest_pile_is_large_enough(opened: Any, options: dict, high: int) -> None:
    tab = opened("#history", **options)
    # Pile of cycle 6 holds no sheet: the lowest one. Probe the edges of the wanted target;
    # its width is the piles' own step.
    pile = tab.locator(PILE.format(3))
    assert pile.locator("rect").count() == 0
    pile.evaluate("e => e.scrollIntoView({block: 'center', inline: 'center'})")
    box = pile.bounding_box()
    assert max(40, high) <= box["width"] <= 72
    x, bottom = box["x"] + box["width"] / 2, box["y"] + box["height"]
    hit = "([x, y]) => document.elementFromPoint(x, y)?.closest('.cycle-pile')?.textContent"
    for point in ([x, bottom - 2], [x, bottom - high + 1], [x - 19, bottom - 2], [x + 19, bottom - 2]):
        assert "Cycle 6," in (tab.evaluate(hit, point) or ""), point


def test_with_no_past_cycle_the_current_one_is_chosen(opened: Any, tmp_path: Path) -> None:
    tab = opened("#history", page=_write(tmp_path, 0))
    assert tab.evaluate(CHOSEN) == ["1"]
    assert tab.evaluate(SEEN) == ["Now"]


def test_without_the_script_one_card_no_button_and_the_frame_as_before(opened: Any) -> None:
    tab = opened("#history", java_script_enabled=False)
    assert tab.locator(".shelf-label:visible").count() == 1
    assert tab.locator(".shelf [role], .shelf button, .shelf [tabindex]").count() == 0
    assert tab.locator(".shelf-frame[tabindex='0'][role=group]").count() == 1
