"""The printed page and the fingers' targets, in a real browser."""

from dataclasses import replace
from datetime import date
from typing import Any

import page_builders as build
import pytest
from page_samples import overview_page

from napkinstack.status_page.model import Need, State
from napkinstack.status_page.render import render

# Every control of the shown tab smaller than a finger's 44px; a link inside a sentence is none.
SMALL = (
    "[...document.querySelectorAll('nav a, header button, .shown :is(summary, button, .cycle-pile)')]"
    ".filter(e => e.checkVisibility() && !e.matches('.term')).filter(e => {"
    " const r = e.getBoundingClientRect(); return r.width < 44 || r.height < 44"
    "}).map(e => e.outerHTML.slice(0, 90))"
)
PAST = build.past_cycle(
    2,
    name="Before",
    file="cycles/before.md",
    start=date(2026, 12, 1),
    end=date(2026, 12, 14),
    counts={State.DONE: 3},
)


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> str:
    file = tmp_path_factory.mktemp("paper") / "page.html"
    page = overview_page()
    needs = tuple(Need(f"Approve the change number {n}") for n in range(6))
    file.write_text(render(replace(page, needs=needs, past=(PAST,))), encoding="utf-8")
    return file.as_uri()


@pytest.mark.parametrize("tab_name", ["overview", "plan", "who", "history", "decisions", "versions", "guide"])
def test_a_finger_finds_every_control(opened: Any, tab_name: str) -> None:
    tab = opened(viewport={"width": 390, "height": 850}, has_touch=True, is_mobile=True)
    tab.click(f"#tab-{tab_name}")
    assert tab.evaluate(SMALL) == []


@pytest.mark.parametrize("script", [True, False])
def test_paper_prints_the_lists_and_the_tables_but_no_proof(opened: Any, script: bool) -> None:
    tab = opened(java_script_enabled=script)
    tab.emulate_media(media="print")
    for name in (".more-needs li", ".merges details li", ".all-cycles td"):
        assert tab.locator(name).last.is_visible(), name
    assert not tab.locator("#plan .more").first.is_visible()


def test_a_section_flows_and_a_row_is_never_cut(opened: Any) -> None:
    tab = opened()
    tab.emulate_media(media="print")
    style = "([s, name]) => getComputedStyle(document.querySelector(s))[name]"
    assert tab.evaluate(style, ["#overview", "breakInside"]) == "auto"
    assert tab.evaluate(style, ["#plan .row-item", "breakInside"]) == "avoid"
    assert tab.evaluate(style, ["#plan h3", "breakAfter"]) == "avoid"
