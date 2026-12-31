"""The page's script, run in a real browser: the other tests only read its text. `../conftest.py` says how."""

from pathlib import Path
from typing import Any

import page_builders as build
import pytest

from napkinstack.status_page.model import Lot, State
from napkinstack.status_page.render import render

SHOWN = "[...document.querySelectorAll('main > section')].filter(s => s.offsetHeight).map(s => s.id).join()"
MOTION = "document.getAnimations().map(a => a.animationName)"
FOCUS = "document.activeElement.textContent.trim()"


def _write(folder: Path, lots: tuple[Lot, ...], done: tuple[str, ...] = ()) -> str:
    items = tuple(
        build.deliverable(i, State.DONE if i in done else State.FREE)
        for lot in lots
        for i in lot.deliverables
    )
    page = build.page(items, lots)
    file = folder / "index.html"
    file.write_text(render(page), encoding="utf-8")
    return file.as_uri()


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> str:
    lots = (build.lot("A", ("D1",), name="Checkout"), build.lot("B", ("D2",), ("A",), name="Invoices"))
    return _write(tmp_path_factory.mktemp("page"), lots)


@pytest.fixture(scope="module")
def chained(tmp_path_factory: pytest.TempPathFactory) -> str:
    """A, B, C in a row, a delivered link from A that jumps to C, and D alone."""
    lots = (
        build.lot("A", ("D1",), name="Checkout"),
        build.lot("B", ("D2",), ("A",), name="Invoices"),
        build.lot("C", ("D3",), ("A", "B"), name="Reports"),
        build.lot("D", ("D4",), name="Archive"),
    )
    return _write(tmp_path_factory.mktemp("chain"), lots, done=("D1",))


def test_the_arrows_home_and_end_choose_a_tab_and_back_returns(opened: Any) -> None:
    tab = opened()
    assert tab.evaluate(SHOWN) == "overview"
    tab.focus("#tab-overview")
    for key, expected in (
        ("ArrowRight", "plan"),
        ("ArrowLeft", "overview"),
        ("ArrowLeft", "guide"),
        ("ArrowRight", "overview"),
        ("End", "guide"),
        ("Home", "overview"),
    ):
        tab.keyboard.press(key)
        assert tab.evaluate(SHOWN) == expected
        assert tab.evaluate("[location.hash, document.activeElement.id]") == [
            f"#{expected}",
            f"tab-{expected}",
        ]
        assert tab.evaluate(MOTION) == []
    tab.go_back()
    # Firefox tells the page a moment after `go_back` returns.
    tab.wait_for_function(f"({SHOWN}) === 'guide'")


def test_only_the_chosen_tab_is_a_step_of_the_keyboard(opened: Any) -> None:
    tab = opened()
    tab.click("#tab-plan")
    steps = "[...document.querySelectorAll('[role=tab]')].filter(t => t.tabIndex === 0).map(t => t.id)"
    assert tab.evaluate(steps) == ["tab-plan"]


@pytest.mark.parametrize(
    ("anchor", "expected"),
    [("#plan", "plan"), ("#lot-B", "plan"), ("#sources", "guide"), ("#unknown", "overview")],
)
def test_an_address_opens_the_tab_that_holds_it(opened: Any, anchor: str, expected: str) -> None:
    assert opened(anchor).evaluate(SHOWN) == expected


def test_the_first_key_reaches_the_link_past_the_header(opened: Any) -> None:
    tab = opened()
    tab.keyboard.press("Tab")
    assert tab.evaluate("document.activeElement.className") == "skip"


def test_the_skip_link_and_a_reload_keep_the_tab_in_sight(opened: Any) -> None:
    tab = opened("#plan")
    # The browser says that the address changed a moment after the click: reloading before that is no gesture.
    tab.evaluate(
        "new Promise(done => { addEventListener('hashchange', () => done(), {once: true});"
        " document.querySelector('.skip').click(); })"
    )
    assert tab.evaluate(SHOWN) == "plan"
    tab.reload()
    assert tab.evaluate(SHOWN) == "plan"


@pytest.mark.parametrize("anchor", ["", "#who", "#guide"])
def test_the_chosen_tab_is_whole_in_sight_on_a_narrow_screen(opened: Any, anchor: str) -> None:
    tab = opened(anchor, viewport={"width": 320, "height": 700})
    inside = """() => {
      const [tab, list] = ["[aria-selected=true]", "[role=tablist]"]
        .map(s => document.querySelector(s).getBoundingClientRect());
      return tab.left >= list.left - 1 && tab.right <= list.right + 1;
    }"""
    assert tab.evaluate(inside)
    assert tab.evaluate("scrollY") == 0


def test_the_theme_button_changes_the_theme_and_the_choice_is_kept(opened: Any) -> None:
    tab = opened()
    said = "[document.documentElement.dataset.theme, document.querySelector('.theme').ariaLabel]"
    assert tab.is_visible(".theme")
    assert tab.evaluate(said) == ["light", "Use the dark theme"]
    tab.click(".theme")
    tab.wait_for_selector("html[data-theme=dark]")
    assert tab.evaluate(said) == ["dark", "Use the light theme"]
    tab.reload()
    assert tab.evaluate(said) == ["dark", "Use the light theme"]


def test_a_card_opens_its_lot_and_escape_returns_to_it(opened: Any) -> None:
    tab = opened()
    tab.focus(".lot >> nth=1 >> a")
    tab.keyboard.press("Enter")
    assert "Invoices" in tab.inner_text("#panel[open] #panel-title")
    assert tab.evaluate(FOCUS) == "Close"
    assert tab.evaluate("location.hash") == ""
    ids = tab.evaluate("[...document.querySelectorAll('[id]')].map(e => e.id)")
    assert len(ids) == len(set(ids))
    tab.keyboard.press("Escape")
    tab.wait_for_selector("#panel", state="hidden")
    assert tab.evaluate(FOCUS) == "Invoices"


def test_a_lot_named_in_the_panel_takes_its_place(opened: Any) -> None:
    tab = opened()
    tab.click(".lot >> nth=1")
    tab.click("#panel a[href='#lot-A']")
    assert "Checkout" in tab.inner_text("#panel[open] #panel-title")
    tab.click("#panel .close")
    tab.wait_for_selector("#panel", state="hidden")


def test_the_veil_closes_the_panel_and_its_inside_does_not(opened: Any) -> None:
    tab = opened(viewport={"width": 1440, "height": 900})
    tab.click(".lot >> nth=0")
    tab.click("#panel-title")
    assert tab.is_visible("#panel")
    tab.mouse.click(20, 400)
    tab.wait_for_selector("#panel", state="hidden")


def test_a_ctrl_click_on_a_card_keeps_the_meaning_of_a_link(opened: Any) -> None:
    tab = opened()
    with tab.context.expect_page() as other:
        tab.click(".lot >> nth=1", modifiers=["Control"])
    assert other.value.url.endswith("#lot-B")
    assert not tab.is_visible("#panel")


def test_a_ctrl_click_on_a_tab_keeps_the_meaning_of_a_link(opened: Any) -> None:
    tab = opened()
    with tab.context.expect_page() as other:
        tab.click("#tab-plan", modifiers=["Control"])
    assert other.value.url.endswith("#plan")
    assert tab.evaluate(SHOWN) == "overview"


def test_paper_leaves_the_open_panel_out(opened: Any) -> None:
    tab = opened()
    tab.click(".lot >> nth=0")
    assert tab.is_visible("#panel")
    tab.emulate_media(media="print")
    assert not tab.is_visible("#panel")


def test_reduced_motion_leaves_the_panel_an_opacity_and_nothing_else(opened: Any) -> None:
    tab = opened(reduced_motion="reduce")
    tab.click("#tab-plan")
    assert tab.evaluate(MOTION) == []
    tab.click("#tab-overview")
    tab.click(".lot >> nth=0")
    assert tab.evaluate(MOTION) == ["panel-in"]


def test_the_lots_a_block_names_do_not_stretch_their_line(opened: Any) -> None:
    tab = opened("#plan")
    height = "s => document.querySelector(s).getBoundingClientRect().height"
    assert tab.evaluate(height, ".unlocks") < 24
    assert tab.evaluate(height, ".unlocks a") >= 24


# What the map shows: the lit cards, the lit links, the hidden link's opacity, the sentence.
CHAIN = """() => [
  [...document.querySelectorAll('.map.following .lot.lit .key')].map(k => k.textContent).join(''),
  document.querySelectorAll('.map.following path.lit').length,
  getComputedStyle(document.querySelector('path.far')).opacity,
  document.querySelector('.map > h3 + p').textContent,
]"""
REST = ["", 0, "0", "Point at a lot to follow its chain."]
REPORTS = ["ABC", 3, "1", "Reports waits for Invoices. It unlocks no lot."]
WHERE = "[...document.querySelectorAll('.map .lot')].map(c => JSON.stringify(c.getBoundingClientRect()))"


def test_the_mouse_on_a_lot_lights_its_chain_and_moves_nothing(opened: Any, chained: str) -> None:
    tab = opened(page=chained, reduced_motion="reduce")
    assert tab.evaluate(CHAIN) == REST
    before = tab.evaluate(WHERE)
    tab.hover(".lot:has(.name:has-text('Reports'))")
    assert tab.evaluate(CHAIN) == REPORTS
    assert tab.evaluate(WHERE) == before
    tab.mouse.move(0, 0)
    assert tab.evaluate(CHAIN) == REST


def test_the_keyboard_follows_a_lot_and_gets_it_back_after_the_mouse_and_the_panel(
    opened: Any, chained: str
) -> None:
    tab = opened(page=chained, reduced_motion="reduce")
    tab.focus(".canvas")
    for _ in range(4):
        tab.keyboard.press("Tab")
        if tab.evaluate(FOCUS) == "Reports":
            break
    assert tab.evaluate(CHAIN) == REPORTS
    tab.hover(".lot:has(.name:has-text('Archive'))")
    assert tab.evaluate(CHAIN)[0] == "D"
    tab.mouse.move(0, 0)
    assert tab.evaluate(CHAIN) == REPORTS
    tab.keyboard.press("Enter")
    assert tab.evaluate(CHAIN) == REST
    # The panel says that it closed a moment later, and only then gives the focus back.
    tab.evaluate(
        "window.gone = new Promise(done =>"
        " document.querySelector('#panel').addEventListener('close', () => done(), {once: true})); null"
    )
    tab.keyboard.press("Escape")
    tab.evaluate("window.gone")
    assert tab.evaluate(CHAIN) == REPORTS
    tab.focus("#tab-overview")
    assert tab.evaluate(CHAIN) == REST


def test_the_mouse_takes_no_focused_word_away_and_paper_points_at_nothing(opened: Any, chained: str) -> None:
    tab = opened(page=chained)
    tab.focus(".map > h3 + p .term")
    tab.hover(".lot:has(.name:has-text('Reports'))")
    assert tab.evaluate("document.activeElement.textContent") == "lot"
    tab.emulate_media(media="print")
    assert not tab.is_visible(".map > h3 + p")


@pytest.mark.parametrize("width", [390, 760, 1024])
def test_the_sentence_of_a_chain_is_read_whole(opened: Any, tmp_path: Path, width: int) -> None:
    lots = (
        build.lot("A", ("D1",), name="Invoices and credit notes"),
        build.lot("B", ("D2",), ("A",), name="Reports for accountants"),
        build.lot("C", ("D3",), ("B",), name="Archive and retention"),
        build.lot("D", ("D4",), ("B",), name="Notifications centre"),
    )
    tab = opened(page=_write(tmp_path, lots), viewport={"width": width, "height": 800})
    tab.hover(".lot:has(.name:has-text('Reports'))")
    said = "p => [p.textContent.startsWith('Reports'), p.scrollHeight <= p.clientHeight]"
    assert tab.eval_on_selector(".map > h3 + p", said) == [True, True]


def test_a_finger_on_a_lot_opens_the_panel_and_lights_nothing(opened: Any, chained: str) -> None:
    tab = opened(page=chained, has_touch=True, is_mobile=True, viewport={"width": 390, "height": 800})
    assert tab.inner_text(".map > h3 + p") == "Each card is a lot."
    tab.evaluate(
        "new MutationObserver(() => { if (document.querySelector('.following')) window.lit = 1; })"
        ".observe(document.querySelector('.map'), {attributes: true, subtree: true})"
    )
    tab.tap(".lot:has(.name:has-text('Reports'))")
    assert tab.is_visible("#panel")
    tab.tap("#panel .close")
    assert tab.evaluate("window.lit") is None
    assert tab.inner_text(".map > h3 + p") == "Each card is a lot."
