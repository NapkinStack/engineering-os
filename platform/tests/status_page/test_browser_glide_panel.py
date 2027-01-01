"""The side panel, the filters and what a `details` opens, as they move."""

from functools import partial
from pathlib import Path
from typing import Any

import page_serving as serving
import pytest
from page_moving import ENDED, HOLD, MOVING, whole

from napkinstack.status_page.render import render

WIDE = {"width": 1440, "height": 900}
SHOWN = "document.querySelector('main > section.shown').id"
TITLE = "document.querySelector('#panel-title')?.textContent"
EMPTY = "() => !document.querySelector('.panel-slot').childElementCount"
CARD = ".field .lot a >> nth=0"
LEAVES = "() => CSS.supports('overlay', 'auto')"  # without it the panel goes at once
RINGED = "[...document.querySelectorAll('.lot.opened a')].map(a => a.hash)"


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> str:
    file = tmp_path_factory.mktemp("glide-panel") / "index.html"
    file.write_text(render(whole()), encoding="utf-8")
    return Path(file).as_uri()


@pytest.fixture
def opened(opened: Any) -> Any:
    def still(anchor: str = "", **options: Any) -> Any:
        tab = partial(opened, init=HOLD, viewport=WIDE)(anchor, **options)
        tab.evaluate(ENDED)
        return tab

    return still


def _panel(tab: Any) -> list[tuple[str, int]]:
    return [(how, end) for what, _, how, end in tab.evaluate(MOVING) if what == "panel"]


def _closed(tab: Any) -> Any:
    tab.click(CARD)
    tab.evaluate(ENDED)
    tab.click("#panel .close")
    return tab


@pytest.mark.parametrize("leave", ["button", "escape", "veil"])
def test_the_panel_leaves_as_it_came_and_is_emptied_after(opened: Any, leave: str) -> None:
    tab = opened()
    tab.click(CARD)
    assert ("dialog-slide", 220) in _panel(tab)
    tab.evaluate(ENDED)
    leaves = tab.evaluate(LEAVES)
    if leave == "button":
        tab.click("#panel .close")
    elif leave == "escape":
        tab.keyboard.press("Escape")
        tab.wait_for_function("() => !document.querySelector('#panel').open")
    else:
        tab.mouse.click(20, 400)
    if not leaves:  # the same page, without that movement
        assert _panel(tab) == []
        tab.wait_for_function(EMPTY)
        return
    gone = _panel(tab)
    assert {end for _, end in gone} == {180} and {"transform", "opacity"} <= {how for how, _ in gone}
    veil = [one for one in tab.evaluate(MOVING) if one[1] == "::backdrop" and one[2] == "opacity"]
    assert [end for *_, end in veil] == [180]
    assert not tab.evaluate(EMPTY), "the content stays while the panel is seen"
    assert tab.evaluate("document.activeElement.closest('.lot') !== null")
    tab.wait_for_function(f"() => !{RINGED}.length")
    tab.evaluate(ENDED)
    tab.wait_for_function(EMPTY)
    assert not tab.is_visible("#panel")


def test_the_card_keeps_its_ring_while_its_panel_is_open(opened: Any) -> None:
    tab = opened()
    tab.click(".field .lot a >> nth=1")
    assert tab.evaluate(RINGED) == ["#lot-L1"]
    tab.evaluate(ENDED)
    ring = "getComputedStyle(document.querySelector('.lot.opened')).outlineStyle"
    assert tab.evaluate(ring) == "solid"
    tab.click("#panel a[href='#lot-L0'] >> nth=0")
    assert tab.evaluate(RINGED) == ["#lot-L0"]


def test_a_card_clicked_while_the_panel_leaves_opens_and_keeps_its_content(opened: Any) -> None:
    tab = _closed(opened())
    tab.click(".field .lot a >> nth=2", force=True)
    assert tab.evaluate("document.querySelector('#panel').open")
    tab.evaluate(ENDED)
    assert "Lot 2" in tab.evaluate(TITLE)
    assert tab.is_visible("#panel-title")


def test_the_page_takes_a_click_while_the_panel_leaves(opened: Any) -> None:
    tab = _closed(opened())
    tab.click("#tab-plan")
    assert tab.evaluate(SHOWN) == "plan"


@pytest.mark.parametrize("how", ["reduced", "without"])
def test_the_panel_goes_at_once(opened: Any, how: str) -> None:
    tab = opened(reduced_motion="reduce") if how == "reduced" else opened()
    if how == "without":
        # The page's policy takes no new style: the rule is removed instead.
        tab.evaluate(
            "[...document.styleSheets[0].cssRules].forEach((rule, at, all) => {"
            " if (rule.conditionText?.includes('allow-discrete'))"
            " while (rule.cssRules.length) rule.deleteRule(0); })"
        )
    _closed(tab)
    assert _panel(tab) == []
    assert not tab.is_visible("#panel")
    tab.wait_for_function(EMPTY)


def _plan(opened: Any, **options: Any) -> Any:
    return opened("#plan", **options)


def _slides(tab: Any) -> list[tuple[str, int]]:
    return [(how, end) for what, _, how, end in tab.evaluate(MOVING) if what.startswith("row-item")]


PLACE = "(() => document.querySelectorAll('#plan .row-item:not([hidden])')[0].getBoundingClientRect().top)()"


def test_the_rows_left_slide_to_their_new_place(opened: Any) -> None:
    tab = _plan(opened)
    row = tab.locator("#plan .row-item", has_text="Title 6").first
    was = row.bounding_box()["y"]
    tab.click("#plan .pill.free")
    slides = _slides(tab)
    assert slides and set(slides) == {("transform", 220)}
    assert row.bounding_box()["y"] == pytest.approx(was, abs=1), "it starts where it was"
    tab.click("#plan .pill.free", force=True)
    assert tab.locator("#plan .row-item:not([hidden])").count() == 15
    tab.evaluate(ENDED)
    assert row.bounding_box()["y"] == pytest.approx(was, abs=1)


def test_a_select_and_clear_slide_the_rows_too(opened: Any) -> None:
    tab = _plan(opened)
    tab.click("#filter-holder")
    tab.select_option("#filter-holder", "bob")
    assert _slides(tab)
    tab.evaluate(ENDED)
    tab.click("#plan .clear")
    assert _slides(tab)


@pytest.mark.parametrize("how", ["typing", "keyboard", "select", "reduced"])
def test_no_row_slides_when_typing_by_the_keyboard_or_reduced(opened: Any, how: str) -> None:
    tab = _plan(opened, **({"reduced_motion": "reduce"} if how == "reduced" else {}))
    if how == "typing":
        tab.click("#filter-search")
        tab.keyboard.type("Title 1")
    elif how == "keyboard":
        tab.focus("#plan .pill.free")
        tab.keyboard.press("Space")
    elif how == "select":
        tab.click("#filter-search")
        tab.focus("#filter-holder")
        tab.keyboard.press("ArrowDown")
    else:
        tab.click("#plan .pill.free")
    assert tab.locator("#plan .row-item[hidden]").count()
    assert _slides(tab) == []


def _unfolding(tab: Any) -> list[tuple[str, str, int]]:
    return [(what, how, end) for what, _, how, end in tab.evaluate(MOVING) if how == "opacity,transform"]


def test_an_opened_row_fades_its_details_in_and_turns_its_chevron(opened: Any) -> None:
    tab = _plan(opened)
    tab.click("#plan summary.row >> nth=0")
    assert _unfolding(tab) == [("more", "opacity,transform", 180)]
    chevron = [one for one in tab.evaluate(MOVING) if one[1] == "::before"]
    assert [(how, end) for _, _, how, end in chevron] == [("transform", 150)]
    tab.click("#plan summary.row >> nth=0")
    assert tab.evaluate("document.querySelector('#plan .row-item details').open") is False


@pytest.mark.parametrize("how", ["keyboard", "reduced"])
def test_a_row_opens_at_once(opened: Any, how: str) -> None:
    tab = _plan(opened, **({"reduced_motion": "reduce"} if how == "reduced" else {}))
    if how == "keyboard":
        tab.focus("#plan summary.row >> nth=0")
        tab.keyboard.press("Enter")
    else:
        tab.click("#plan summary.row >> nth=0")
    assert tab.locator("#plan .more").first.is_visible()
    assert tab.evaluate(MOVING) == []


def test_the_other_native_details_fade_in_too(opened: Any) -> None:
    tab = opened("#history")
    tab.click("#history .all-cycles > summary")
    assert [end for *_, end in _unfolding(tab)] == [180]


GESTURES = {
    "tab": lambda tab: tab.click("#tab-plan"),
    "panel": lambda tab: (tab.click(CARD), tab.evaluate(ENDED), tab.click("#panel .close")),
    "letter": lambda tab: tab.click(CARD),
    "filter": lambda tab: (tab.click("#tab-plan"), tab.evaluate(ENDED), tab.click("#plan .pill.free")),
    "details": lambda tab: (
        tab.click("#tab-plan"),
        tab.evaluate(ENDED),
        tab.click("#plan summary.row >> nth=0"),
    ),
    "theme": lambda tab: (tab.click(".theme"), tab.wait_for_function("() => window.faded")),
    "hover": lambda tab: tab.hover(".field .lot >> nth=1"),
}


@pytest.mark.parametrize("gesture", GESTURES)
def test_a_reading_that_arrives_during_a_movement_waits_for_it(served: Any, gesture: str) -> None:
    one = served("", whole(), viewport=WIDE)
    one.tab.evaluate(HOLD)
    one.tab.wait_for_function(serving.STILL)
    GESTURES[gesture](one.tab)
    if gesture == "panel" and not one.tab.evaluate(LEAVES):
        pytest.skip("this browser takes the panel away at once")
    assert one.tab.evaluate("document.getAnimations().map(a => a.pause()).length")
    one.held = True
    one.page = serving.later(serving.having(whole(), D4=serving.State.DONE))
    one.wait(6)
    state = "document.querySelector('#plan .plan-lot .row-item:nth-child(4) summary').className"
    assert "review" in one.tab.evaluate(state)
    one.tab.evaluate("document.getAnimations().forEach(a => a.finish())")
    one.tab.wait_for_function(f"() => {state}.includes('done')")
    one.held = False
