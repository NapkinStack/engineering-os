"""Looks and behaviours of the script that no other browser test saw."""

from typing import Any

import page_serving as serving
import pytest
from page_moving import AT_ONCE

from napkinstack.status_page.model import State
from napkinstack.status_page.render import render


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> str:
    file = tmp_path_factory.mktemp("gaps") / "index.html"
    file.write_text(render(serving.page(15)), encoding="utf-8")
    return file.as_uri()


def test_a_filter_by_state_is_a_pill(opened: Any) -> None:
    pill = opened("#plan", viewport={"width": 1280, "height": 800}).locator(".pill").first
    radius = pill.evaluate("e => parseFloat(getComputedStyle(e).borderTopLeftRadius)")
    assert radius >= pill.bounding_box()["height"] / 2


def test_each_step_of_the_merge_order_has_its_number_in_its_own_row(opened: Any) -> None:
    tab = opened(reduced_motion="reduce", bypass_csp=True)  # to hide the numbers afterwards
    rows = tab.locator(".merges > ol > li")
    assert rows.count() > 1

    def margins() -> list[bytes]:
        """The left margin of each row, where its number stands."""
        found = []
        for row in rows.all():
            row.scroll_into_view_if_needed()
            box = row.bounding_box()
            found.append(tab.screenshot(clip={**box, "width": 26}, animations="disabled"))
        return found

    numbered = margins()
    tab.add_style_tag(content=".merges li::before { visibility: hidden !important; }")
    assert all(with_one != without for with_one, without in zip(numbered, margins(), strict=True))


def test_a_dark_page_prints_light(opened: Any) -> None:
    colours = "[getComputedStyle(document.body).color, getComputedStyle(document.body).backgroundColor]"
    light = opened().evaluate(colours)
    tab = opened(color_scheme="dark")
    dark = tab.evaluate(colours)
    assert dark != light
    tab.evaluate("dispatchEvent(new Event('beforeprint'))")
    assert tab.evaluate(colours) == light
    tab.evaluate("dispatchEvent(new Event('afterprint'))")
    assert tab.evaluate(colours) == dark


@pytest.mark.parametrize(("motion", "still"), [("reduce", True), ("no-preference", False)])
def test_with_reduced_motion_the_ring_of_a_change_does_not_fade(
    served: Any, motion: str, still: bool
) -> None:
    one = served("#plan", reduced_motion=motion)
    one.tab.wait_for_function(serving.STILL)
    one.tab.evaluate(AT_ONCE)
    one.held = True
    one.page = serving.later(serving.having(one.page, D1=State.DONE))
    one.wait()
    ring = (
        "document.getAnimations().find(a => a.effect.getKeyframes().some(k => k.outlineColor || k.outline))"
    )
    one.tab.wait_for_function(f"() => {ring}")
    at = f"""(time) => {{ const a = {ring}; a.currentTime = time;
        return getComputedStyle(a.effect.target).outlineColor; }}"""
    assert (one.tab.evaluate(at, 0) == one.tab.evaluate(at, 800)) is still


def test_a_page_already_hidden_asks_nothing(served: Any) -> None:
    """Opened in a background tab: no change of visibility is ever said."""
    one = served()
    one.tab.evaluate("Object.defineProperty(document, 'hidden', { value: true })")
    one.wait(60)
    assert one.asked == 1  # the page itself
