"""The tooltip of the words and figures, in a real browser."""

from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

import page_builders as build
import pytest

from napkinstack.status_page.hints import FIGURE_SOURCES, GUIDE_WORDS
from napkinstack.status_page.model import Need
from napkinstack.status_page.render import render

PLAN_LOTS = "#plan .question .term >> nth=0"
SAID = "document.querySelector('#tip').hidden ? '' : document.querySelector('#tip').textContent"
TELL_WAITS = (
    "waits = []; addEventListener('animationstart', (event) => waits.push(event.animationName), true)"
)
WAITS = "document.querySelector('#tip').getAnimations().map(a => a.animationName)"


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> str:
    items = tuple(build.deliverable(i) for i in ("D1", "D2"))
    lots = (build.lot("A", ("D1",), name="Checkout"), build.lot("B", ("D2",), ("A",), name="Invoices"))
    cycle = build.cycle(day=3, length=13)
    acme = build.project(read_at=datetime(2026, 12, 3, 9, 0))
    needs = (Need("Choose the price"), Need("Approve the request"))
    file = tmp_path_factory.mktemp("hints") / "index.html"
    file.write_text(render(build.page(items, lots, project=acme, cycle=cycle, needs=needs)), encoding="utf-8")
    return Path(file).as_uri()


def test_the_mouse_opens_after_a_moment_and_may_go_onto_the_tooltip(opened: Any) -> None:
    # Told as it starts: 150ms may be over before a busy machine looks.
    tab = opened("#plan", init=TELL_WAITS)
    tab.hover(PLAN_LOTS)
    tab.wait_for_selector("#tip", state="visible")
    assert tab.evaluate("waits")[0] == "tip-wait"
    fades = "getComputedStyle(document.querySelector('#tip')).animationName"
    assert tab.evaluate(fades) == "tip-wait, tip-in"
    assert tab.evaluate(SAID) == GUIDE_WORDS["lot"]
    tab.hover("#tip")
    assert tab.evaluate(SAID) == GUIDE_WORDS["lot"]
    tab.mouse.move(1, 1)
    assert tab.evaluate(SAID) == ""


def test_the_keyboard_opens_a_figure_on_its_source_and_escape_closes(opened: Any) -> None:
    tab = opened()
    tab.focus("#tab-overview")
    tab.keyboard.press("Tab")  # the panel
    while tab.evaluate("document.activeElement.dataset.figure") is None:
        tab.keyboard.press("Tab")
    assert tab.evaluate(SAID) == FIGURE_SOURCES["needs"]
    tab.keyboard.press("Escape")
    assert tab.evaluate(SAID) == ""


def test_the_tooltip_stays_when_the_focus_scrolls_to_its_word_and_closes_at_a_scroll(opened: Any) -> None:
    tab = opened(viewport={"width": 700, "height": 200})
    tab.evaluate(
        "new Promise(done => { addEventListener('scroll', () => done(), {once: true});"
        " document.querySelector('dl.states .term').focus(); })"
    )
    assert tab.evaluate(SAID)
    tab.evaluate(
        "new Promise(done => { addEventListener('scroll', () => done(), {once: true}); scrollBy(0, -40); })"
    )
    assert tab.evaluate(SAID) == ""


def test_a_tap_opens_at_once_and_a_tap_elsewhere_closes(opened: Any) -> None:
    tab = opened("#plan", has_touch=True, viewport={"width": 390, "height": 800})
    tab.tap(PLAN_LOTS)
    assert tab.evaluate(SAID) == GUIDE_WORDS["lot"]
    assert tab.evaluate(WAITS) == []
    tab.touchscreen.tap(380, 780)
    assert tab.evaluate(SAID) == ""


def test_in_the_panel_the_tooltip_is_above_it_and_escape_closes_it_first(opened: Any) -> None:
    tab = opened()
    tab.click(".lot >> nth=0")
    # No word of a lot's block is a button today: one is copied there, as the panel copies a block.
    tab.evaluate(
        "document.querySelector('.panel-slot article')"
        ".prepend(document.querySelector('#plan .question .term').cloneNode(true))"
    )
    tab.focus(".panel-slot .term")
    assert tab.evaluate(SAID) == GUIDE_WORDS["lot"]
    tab.wait_for_selector("#panel #tip", state="visible")
    tab.keyboard.press("Escape")
    assert tab.evaluate(SAID) == ""
    assert tab.is_visible("#panel")
    tab.keyboard.press("Escape")
    tab.wait_for_selector("#panel", state="hidden")


# Each word on screen: its tooltip inside the screen and touching it; where the finger lands.
PLACED = """(word) => {
  const tip = document.querySelector('#tip').getBoundingClientRect();
  const box = word.getBoundingClientRect();
  return tip.left >= 0 && tip.top >= 0 && tip.right <= innerWidth && tip.bottom <= innerHeight
    && Math.min(Math.abs(tip.top - box.bottom), Math.abs(tip.bottom - box.top)) < 1;
}"""


@pytest.mark.parametrize("height", [800, 300])
def test_every_tooltip_touches_its_word_and_stays_on_a_narrow_screen(opened: Any, height: int) -> None:
    tab = opened(viewport={"width": 390, "height": height}, reduced_motion="reduce")
    for name in ("overview", "plan", "history", "decisions", "versions", "guide"):
        tab.click(f"#tab-{name}")
        tab.mouse.move(0, 0)  # a word scrolled under the mouse would take the tooltip
        for word in tab.query_selector_all(f"#{name} .term"):
            if not word.is_visible():  # a step of the Guide's road not reached
                continue
            word.evaluate("w => w.scrollIntoView({block: 'end'})")
            word.focus()
            assert tab.evaluate(SAID), name
            assert word.evaluate(PLACED), (name, word.text_content())
            word.evaluate("w => w.blur()")
    assert tab.evaluate("document.documentElement.scrollWidth") <= 390


def test_the_words_make_no_line_taller_and_their_target_is_large_enough(opened: Any) -> None:
    for touch, size, width in ((False, 24, 1440), (True, 44, 390)):
        tab = opened(has_touch=touch, viewport={"width": width, "height": 900})
        heights = (
            "[...document.querySelectorAll('.question, .headline, .figure, dl.states > div, .map > h3 + p')]"
            ".map(e => e.getBoundingClientRect().height)"
        )
        written = tab.evaluate(heights)
        word = tab.query_selector("#overview .cycle-name .term")
        assert word
        hit = word.evaluate(
            """(w, size) => { const b = w.getBoundingClientRect(), x = b.x + b.width / 2;
              const y = side => b.y + b.height / 2 + side * (size / 2 - 1);
              return [-1, 1].every(side => document.elementFromPoint(x, y(side)) === w); }""",
            size,
        )
        assert hit, size
        tab.evaluate("document.querySelectorAll('.term').forEach(b => b.replaceWith(...b.childNodes))")
        assert tab.evaluate(heights) == written


def test_without_scripts_a_word_reads_as_text_and_stops_no_keyboard(opened: Any) -> None:
    tab = opened(java_script_enabled=False)
    assert set(tab.eval_on_selector_all(".term", "all => all.map(w => w.tagName)")) == {"SPAN"}
    look = "w => [getComputedStyle(w).textDecorationLine, getComputedStyle(w).cursor]"
    assert tab.eval_on_selector("#overview .cycle-name .term", look) == ["none", "auto"]
    assert tab.is_visible("#figure-delivered")


def test_a_browser_that_anchors_nothing_shows_the_tooltip_at_the_bottom(
    opened: Any, address: str, tmp_path: Path
) -> None:
    source = Path(unquote(urlsplit(address).path)).read_text(encoding="utf-8")
    old = tmp_path / "old.html"
    old.write_text(source.replace("position-area", "position-unknown"), encoding="utf-8")
    for width in (1440, 390):
        tab = opened(page=old.as_uri(), bypass_csp=True, viewport={"width": width, "height": 800})
        tab.focus("#overview .cycle-name .term")
        tab.wait_for_selector("#tip", state="visible")
        box = tab.query_selector("#tip").bounding_box()
        assert box["x"] >= 16 and box["x"] + box["width"] <= width - 16
        assert box["y"] + box["height"] == 800 - 16
        assert 20 < box["height"] < 200
