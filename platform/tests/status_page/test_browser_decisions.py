"""The Decisions tab in a real browser: a tile chosen, a search, the live page, paper."""

from dataclasses import replace
from datetime import date
from typing import Any

import page_builders as build
import page_serving as serving
import page_showcase as show
import pytest

from napkinstack.status_page.model import Standing
from napkinstack.status_page.render import render

SHEETS = "[...document.querySelectorAll('.record')].filter(r => r.offsetParent).map(r => r.querySelector('.rid').textContent)"
ROWS = (
    "[...document.querySelectorAll('.all-records .record-row')].filter(r => r.checkVisibility())"
    ".map(r => r.querySelector('.rid').textContent)"
)
FADED = "[...document.querySelectorAll('.tile.faded .rid')].map(r => r.textContent)"
WIDE = "document.documentElement.scrollWidth > document.documentElement.clientWidth"


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> str:
    file = tmp_path_factory.mktemp("decisions") / "page.html"
    file.write_text(render(show.full()), encoding="utf-8")
    return file.as_uri()


def test_a_tile_shows_its_sheet_by_the_pointer_and_by_the_arrows(opened: Any) -> None:
    tab = opened("#decisions")
    assert tab.evaluate(SHEETS) == ["ADR-0007"]
    tab.get_by_role("tab", name="PDR 2, Choice 2, Check date passed").click()
    assert tab.evaluate(SHEETS) == ["PDR-0002"]
    tab.keyboard.press("ArrowRight")
    assert tab.evaluate(SHEETS) == ["PDR-0003"]
    tab.keyboard.press("ArrowDown")
    assert tab.evaluate(SHEETS) == ["PDR-0002"]
    tab.keyboard.press("ArrowUp")
    assert tab.evaluate(SHEETS) == ["PDR-0003"]
    tab.keyboard.press("Home")
    assert tab.evaluate(SHEETS) == ["ADR-0001"]
    assert tab.evaluate("location.hash") == "#decisions"
    assert tab.evaluate("document.querySelectorAll('.tile[tabindex=\"0\"]').length") == 1


def test_the_search_keeps_what_matches_and_clear_brings_all_back(opened: Any) -> None:
    tab = opened("#decisions")
    assert tab.evaluate(ROWS) == []  # the list is folded
    tab.fill("#decision-search", "choice 4")
    assert tab.evaluate(ROWS) == ["ADR-0004"]
    assert tab.evaluate(FADED) == ["ADR 1", "PDR 2", "PDR 3", "ADR 5", "ADR 6", "ADR 7"]
    assert tab.inner_text(".record-filters [role=status]") == "1 of 8 decisions shown"
    assert not tab.locator(".worth").is_visible()
    tab.fill("#decision-search", "nowhere")
    assert tab.inner_text(".record-filters [role=status]") == "No decision matches."
    tab.click(".record-filters .clear")
    assert (tab.evaluate(ROWS), tab.evaluate(FADED)) == ([], [])
    assert tab.locator(".worth").is_visible()


def test_the_short_name_of_a_tile_finds_it_alone(opened: Any, tmp_path: Any) -> None:
    file = tmp_path / "many.html"
    nameless = build.decision(id="ADR", file="docs/adr/our-way.md", title="\u00c9crire")
    page = build.page(decisions=(*(build.decision(no) for no in (7, 17, 70)), nameless))
    file.write_text(render(page), encoding="utf-8")
    tab = opened("#decisions", page=file.as_uri())
    for said in ("adr 7", "ADR-7"):
        tab.fill("#decision-search", said)
        assert tab.evaluate(ROWS) == ["ADR-0007"]
    tab.fill("#decision-search", "adr")
    assert len(tab.evaluate(ROWS)) == 4
    tab.fill("#decision-search", "ecrire")
    assert tab.evaluate(ROWS) == ["ADR"]


def test_in_force_includes_what_is_past_its_check_date(opened: Any) -> None:
    tab = opened("#decisions")
    tab.click(".pill.holds")
    assert tab.evaluate(ROWS) == ["ADR-0007", "PDR-0002", "ADR-0001", "ADR-0008"]
    tab.click(".pill.holds")
    tab.click(".pill.late")
    assert tab.evaluate(ROWS) == ["PDR-0002"]


def test_the_search_key_stays_in_the_tab(opened: Any) -> None:
    tab = opened("#decisions")
    tab.keyboard.press("/")
    assert tab.evaluate("document.activeElement.id") == "decision-search"


def test_a_list_the_reader_opened_stays_open(opened: Any) -> None:
    tab = opened("#decisions")
    tab.click(".all-records > summary")
    tab.fill("#decision-search", "4")
    tab.fill("#decision-search", "")
    assert len(tab.evaluate(ROWS)) == 8


def test_a_narrow_page_scrolls_the_shelf_alone(opened: Any) -> None:
    tab = opened("#decisions", viewport={"width": 390, "height": 800})
    assert not tab.evaluate(WIDE)
    shelf = "(() => { const f = document.querySelector('.weeks-frame'); return [f.scrollLeft, f.scrollWidth - f.clientWidth]; })()"
    left, room = tab.evaluate(shelf)
    assert room > 0 and abs(left - room) <= 1  # it opens on the last decisions


def test_without_the_script_the_newest_sheet_and_the_whole_list_are_read(opened: Any) -> None:
    tab = opened("#decisions", java_script_enabled=False)
    assert tab.locator(".record:visible .rid").all_text_contents() == ["ADR-0007"]
    assert not tab.locator(".record-filters").is_visible() and not tab.locator(".choice").is_visible()
    tab.click(".all-records > summary")
    assert tab.locator(".all-records .record-row:visible").count() == 8


@pytest.mark.parametrize("script", [True, False])
def test_paper_holds_every_decision_and_no_control(opened: Any, script: bool) -> None:
    tab = opened("#decisions", java_script_enabled=script)
    tab.emulate_media(media="print")
    assert tab.locator(".all-records .record-row").last.is_visible()
    assert not tab.locator(".record-filters").is_visible()
    frame = "document.querySelector('.weeks-frame')"
    if script:
        assert tab.evaluate(f"{frame}.scrollWidth <= {frame}.clientWidth")


def test_the_live_page_keeps_the_choice_and_the_search(served: Any) -> None:
    held = tuple(build.decision(no, on=date(2026, 12, no)) for no in (1, 2, 9))
    page = replace(serving.page(), decisions=held)
    one = served("#decisions", page=page)
    one.tab.get_by_role("tab", name="ADR 2, Choice 2").click()
    one.tab.fill("#decision-search", "choice")
    new = build.decision(3, "pdr", on=date(2026, 12, 1), file="docs/pdr/0003-a.md", title="Another")
    late = replace(held[1], standing=Standing.LATE, due=date(2026, 12, 3))
    one.read(replace(page, decisions=(new, held[0], late, held[2])))
    assert one.tab.evaluate(SHEETS) == ["ADR-0002"]
    assert one.tab.locator(".tile[aria-selected=true] .rid").all_text_contents() == ["ADR 2"]
    assert "late" in one.tab.get_attribute(".tile[aria-selected=true]", "class")
    assert one.tab.evaluate(FADED) == ["PDR 3"]
    assert one.tab.inner_text(".record-filters [role=status]") == "3 of 4 decisions shown"


def test_the_live_page_ends_as_the_page_written_anew(served: Any) -> None:
    page = replace(serving.page(), decisions=show.decisions())
    content = "document.querySelector('#decisions').outerHTML.replaceAll(/ (class|title)=\"\"/g, '')"
    one = served(page=page)
    for minute, decisions in enumerate((show.decisions()[2:], (), show.decisions()), 1):
        change = replace(page, decisions=decisions)
        one.read(change, minute)
        assert one.tab.evaluate(content) == served(page=serving.later(change, minute)).tab.evaluate(content), minute
