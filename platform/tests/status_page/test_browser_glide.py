"""The tabs, the first display, the cards and the theme as they move."""

from functools import partial
from pathlib import Path
from typing import Any

import pytest
from page_moving import AT_ONCE, ENDED, HOLD, MOVING, whole

from napkinstack.status_page.render import render

WIDE = {"width": 1440, "height": 900}
SHOWN = "document.querySelector('main > section.shown').id"
LINES = "document.getAnimations().filter(a => a.effect.pseudoElement === '::after')"


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> str:
    file = tmp_path_factory.mktemp("glide") / "index.html"
    file.write_text(render(whole()), encoding="utf-8")
    return Path(file).as_uri()


@pytest.fixture
def opened(opened: Any) -> Any:
    return partial(opened, init=HOLD, viewport=WIDE)


def _still(opened: Any, anchor: str = "", **options: Any) -> Any:
    tab = opened(anchor, **options)
    tab.evaluate(ENDED)
    return tab


def _of(tab: Any, how: str) -> list[list[Any]]:
    return [one for one in tab.evaluate(MOVING) if one[2] == how]


def test_a_card_and_a_sheet_start_below_and_above_their_place(opened: Any) -> None:
    tab = opened(init=AT_ONCE)
    at = "s => new DOMMatrix(getComputedStyle(document.querySelector(s)).transform).f"
    assert tab.evaluate(at, ".field .lot") == pytest.approx(8)
    assert tab.evaluate(at, ".stack .sheet") == pytest.approx(-8)
    line = "getComputedStyle(document.querySelector('.said > .pen')).transform"
    assert tab.evaluate(line).startswith("matrix(0,")


def test_the_line_glides_from_the_old_tab_to_the_new_one(opened: Any) -> None:
    tab = _still(opened)
    old = tab.locator("#tab-overview").bounding_box()
    tab.click("#tab-history")
    line = [one for one in tab.evaluate(MOVING) if one[1] == "::after"]
    assert [(how, end) for _, _, how, end in line] == [("opacity,transform", 200)]
    new = tab.locator("#tab-history").bounding_box()
    first = tab.evaluate(f"{LINES}[0].effect.getKeyframes()[0].transform")
    moved, scaled = [float(part.split("(")[1].rstrip(")px")) for part in first.split()]
    assert moved == pytest.approx(old["x"] - new["x"], abs=1)
    assert scaled == pytest.approx(old["width"] / new["width"], abs=0.01)
    tab.evaluate(ENDED)
    assert tab.evaluate("getComputedStyle(document.querySelector('#tab-history'), '::after').opacity") == "0"


def test_the_line_is_seen_while_it_glides_as_it_stands_at_rest(opened: Any) -> None:
    tab = _still(opened)
    tab.click("#tab-history")
    tab.evaluate("document.getAnimations().forEach(a => { a.currentTime = 199.99 })")
    box = tab.locator("#tab-history").bounding_box()
    under = {"x": box["x"], "y": box["y"] + box["height"] - 4, "width": box["width"], "height": 4}
    moving = tab.screenshot(clip=under)
    tab.evaluate(ENDED)
    tab.mouse.move(0, 0)
    assert moving == tab.screenshot(clip=under)


def test_a_tab_chosen_while_the_line_glides_takes_it_from_where_it_is(opened: Any) -> None:
    tab = _still(opened)
    tab.click("#tab-guide")
    tab.evaluate(f"{LINES}[0].currentTime = 100")
    at = tab.evaluate(
        "(() => { const t = document.querySelector('#tab-guide'), s = getComputedStyle(t, '::after');"
        " return t.getBoundingClientRect().left + new DOMMatrix(s.transform).e })()"
    )
    tab.click("#tab-plan")
    assert tab.evaluate(SHOWN) == "plan"
    assert tab.evaluate(f"{LINES}.length") == 1
    first = tab.evaluate(f"{LINES}[0].effect.getKeyframes()[0].transform")
    plan = tab.locator("#tab-plan").bounding_box()
    assert float(first.split("(")[1].split("px")[0]) == pytest.approx(at - plan["x"], abs=1)


@pytest.mark.parametrize("options", [{}, {"reduced_motion": "reduce"}])
def test_no_line_glides_by_the_keyboard_or_with_reduced_motion(opened: Any, options: dict[str, str]) -> None:
    tab = _still(opened, **options)
    if options:
        tab.click("#tab-plan")
    else:
        tab.focus("#tab-overview")
        tab.keyboard.press("ArrowRight")
    assert tab.evaluate(MOVING) == []


def test_the_first_display_lands_within_600ms_and_keeps_the_text_readable(opened: Any) -> None:
    tab = opened()
    moving = tab.evaluate(MOVING)
    assert max(end for *_, end in moving) <= 600
    assert [end for what, _, how, end in moving if (what, how) == ("pen", "transform")] == [300]
    sheets = sorted(end for what, _, _, end in moving if what == "sheet")
    assert sorted(set(sheets))[:3] == [240, 270, 300] and len(set(sheets)) <= 8
    cards = [end for what, _, how, end in moving if what.startswith("lot ") and how == "opacity,transform"]
    assert cards == [240, 290, 340]
    seen = "[...document.querySelectorAll('.headline, .field .lot')].map(e => getComputedStyle(e).opacity)"
    assert min(float(one) for one in tab.evaluate(seen)) >= 0.6


def test_a_click_while_the_page_arrives_is_taken(opened: Any) -> None:
    tab = opened()
    tab.click(".field .lot a >> nth=0")
    assert tab.is_visible("#panel[open]")


@pytest.mark.parametrize("options", [{}, {"reduced_motion": "reduce"}])
def test_the_arrival_is_the_final_frame_without_motion(opened: Any, options: dict[str, str]) -> None:
    if options:
        assert opened(**options).evaluate(MOVING) == []
    else:
        tab = _still(opened, "#plan")
        tab.focus("#tab-plan")
        tab.keyboard.press("ArrowLeft")
        assert tab.evaluate(MOVING) == []


def test_a_card_lifts_under_the_pointer_and_shrinks_pressed(opened: Any) -> None:
    tab = _still(opened)
    card = tab.locator(".field .lot >> nth=1")
    style = "e => [getComputedStyle(e).transform, getComputedStyle(e).boxShadow]"
    rest = card.evaluate(style)
    card.hover()
    assert [(how, end) for _, _, how, end in tab.evaluate(MOVING) if how == "transform"] == [
        ("transform", 150)
    ]
    tab.evaluate(ENDED)
    lifted, shadow = card.evaluate(style)
    assert lifted == "matrix(1, 0, 0, 1, 0, -2)" and shadow != rest[1]
    tab.mouse.down()
    tab.evaluate(ENDED)
    assert card.evaluate(style)[0] == "matrix(0.98, 0, 0, 0.98, 0, -2)"
    tab.mouse.up()


@pytest.mark.parametrize(
    "options",
    [{"reduced_motion": "reduce"}, {"has_touch": True, "is_mobile": True}],
)
def test_no_card_moves_with_reduced_motion_or_under_a_finger(opened: Any, options: dict[str, Any]) -> None:
    tab = _still(opened, **options)
    tab.locator(".field .lot >> nth=1").hover()
    assert [one for one in tab.evaluate(MOVING) if one[2] == "transform"] == []
    if "has_touch" in options:
        card = tab.locator(".field .lot >> nth=1")
        assert card.evaluate("e => getComputedStyle(e).transform") == "none"


def test_the_theme_cross_fades_in_200ms_and_takes_a_click_meanwhile(opened: Any) -> None:
    tab = _fading(opened)
    fades = [one for one in tab.evaluate(MOVING) if one[1] and one[1].startswith("::view-transition")]
    assert fades and {end for *_, end in fades} == {200}
    assert tab.evaluate("document.documentElement.dataset.theme") == "dark"
    tab.mouse.click(*_middle(tab, "#tab-plan"))
    assert tab.evaluate(SHOWN) == "plan"


def _fading(opened: Any, anchor: str = "") -> Any:
    tab = _still(opened, anchor)
    tab.click(".theme")
    tab.wait_for_function("() => window.faded")
    return tab


def test_a_modified_click_during_the_fade_keeps_its_key(opened: Any) -> None:
    tab = _fading(opened)
    tab.evaluate(
        "addEventListener('click', e => { e.preventDefault();"
        " if (e.target.closest('.lot a')) window.held = e.ctrlKey; })"
    )
    tab.keyboard.down("Control")
    tab.mouse.click(*_middle(tab, ".lot a[href='#lot-L0']"))
    assert tab.evaluate("window.held") is True
    assert tab.locator(".panel[open]").count() == 0


def test_a_field_clicked_during_the_fade_takes_the_focus(opened: Any) -> None:
    tab = _fading(opened, "#plan")
    tab.mouse.click(*_middle(tab, "#plan input[type=search]"))
    assert tab.evaluate("document.activeElement.type") == "search"


def _middle(tab: Any, selector: str) -> tuple[float, float]:
    box = tab.locator(selector).bounding_box()
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


@pytest.mark.parametrize("how", ["keyboard", "reduced", "without"])
def test_the_theme_changes_at_once(opened: Any, how: str) -> None:
    tab = _still(opened, **({"reduced_motion": "reduce"} if how == "reduced" else {}))
    if how == "without":
        tab.evaluate("document.startViewTransition = undefined")
    if how == "keyboard":
        tab.focus(".theme")
        tab.keyboard.press("Enter")
    else:
        tab.click(".theme")
    assert tab.evaluate("document.documentElement.dataset.theme") == "dark"
    assert tab.evaluate(MOVING) == []
