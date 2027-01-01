"""The cells of the runs as they are painted, in a real browser."""

from dataclasses import replace
from datetime import date, datetime
from typing import Any

import page_builders as build
import page_serving as serving
import pytest

from napkinstack.status_page.model import Flow, Page, Repeated, Verdict
from napkinstack.status_page.render import render

ANSWERS = (True, False, None)
SAID = "() => document.querySelector('.copied').textContent === 'Copied. Paste it to your agent.'"
CLIPBOARD = "Object.defineProperty(navigator, 'clipboard', { value: { writeText: async () => {} } })"


def _page(runs: tuple[Repeated, ...]) -> Page:
    seen = Flow(
        "Now", date(2026, 12, 1), date(2026, 12, 14), True, (Verdict("repeated-checks", 3, runs, ()),)
    )
    acme = build.project(commit="abc", read_at=datetime(2026, 12, 10, 9, 0))
    return build.page(project=acme, flow=seen)


def _live(*numbers: int) -> Page:
    runs = tuple(Repeated(number, (True,) * 3, ()) for number in numbers)
    return replace(serving.page(), flow=_page(runs).flow)


@pytest.fixture(scope="module")
def address(tmp_path_factory: pytest.TempPathFactory) -> str:
    runs = tuple(Repeated(number, (answer,) * 3, ()) for number, answer in enumerate(ANSWERS, 1))
    file = tmp_path_factory.mktemp("flow") / "page.html"
    file.write_text(render(_page(runs)), encoding="utf-8")
    return file.as_uri()


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_three_answers_are_painted_differently(opened: Any, scheme: str) -> None:
    tab = opened("#history", color_scheme=scheme, reduced_motion="reduce")
    painted = [tab.locator(".runs").nth(at).screenshot() for at in range(len(ANSWERS))]
    assert len(set(painted)) == len(ANSWERS)


def test_many_runs_stay_inside_their_card(opened: Any, tmp_path: Any) -> None:
    runs = (Repeated(1, (True, False) * 15, ()),)
    file = tmp_path / "many.html"
    file.write_text(render(_page(runs)), encoding="utf-8")
    tab = opened("#history", page=file.as_uri(), viewport={"width": 390, "height": 800})
    assert tab.evaluate("document.documentElement.scrollWidth") <= 390


def test_the_button_copies_the_text_and_says_so(opened: Any) -> None:
    tab = opened("#history")
    # Each browser asks for the clipboard its own way: what the page hands over is what counts.
    tab.evaluate(
        "Object.defineProperty(navigator, 'clipboard',"
        " { value: { writeText: async (text) => { window.copied = text; } } })"
    )
    button = tab.get_by_role("button", name="Copy for my agent")
    wide = button.bounding_box()["width"]
    button.click()
    tab.wait_for_function(SAID)
    assert tab.evaluate("window.copied") == tab.locator(".ask pre").text_content()
    faces = "[...document.querySelectorAll('.copy .face > *')].map(e => getComputedStyle(e).opacity)"
    tab.wait_for_function(f"() => {faces}.join() === '0,1,0,1'")
    assert button.bounding_box()["width"] == wide, "it answers in its own place"
    assert tab.locator(".copied").bounding_box()["width"] <= 1, "said to a screen reader alone"
    tab.wait_for_function(f"() => !document.querySelector('.copy.did') && {faces}.join() === '1,0,1,0'")
    assert tab.locator(".copied").text_content() == ""


def test_a_second_press_keeps_the_answer_for_as_long_again(served: Any) -> None:
    one = served("#history", page=_live(1))
    one.tab.evaluate(CLIPBOARD)
    button = one.tab.get_by_role("button", name="Copy for my agent")
    button.click()
    one.tab.wait_for_function(SAID)
    one.tab.clock.run_for(1500)
    button.click()
    one.tab.clock.run_for(1500)
    assert one.tab.locator(".copy.did").count() == 1
    one.tab.clock.run_for(800)
    assert one.tab.locator(".copy.did").count() == 0


@pytest.mark.parametrize("how", ["keyboard", "reduced"])
def test_the_button_answers_at_once_without_motion(opened: Any, how: str) -> None:
    tab = opened("#history", **({"reduced_motion": "reduce"} if how == "reduced" else {}))
    tab.evaluate("Promise.all(document.getAnimations().map(a => a.finish())).then(() => 0)")
    tab.evaluate(CLIPBOARD)
    if how == "keyboard":
        tab.keyboard.press("Tab")
        tab.focus(".copy")
        tab.keyboard.press("Enter")
    else:
        tab.click(".copy")
    tab.wait_for_function(SAID)
    assert tab.evaluate("document.querySelector('.copy').getAnimations({ subtree: true }).length") == 0


def test_the_cells_drawn_have_their_words_and_no_other(opened: Any, tmp_path: Any) -> None:
    tab = opened("#history")
    assert tab.locator(".run-legend > span").all_inner_texts() == ["passed", "failed", "not read"]
    file = tmp_path / "passed.html"
    file.write_text(render(_page((Repeated(1, (True,) * 3, ()),))), encoding="utf-8")
    tab = opened("#history", page=file.as_uri())
    assert tab.locator(".run-legend > span").all_inner_texts() == ["passed"]


def test_where_the_clipboard_is_refused_the_text_is_shown_and_selected(opened: Any) -> None:
    tab = opened("#history")
    # As on a page served to another device, which has no clipboard.
    tab.evaluate("Object.defineProperty(navigator, 'clipboard', { value: undefined })")
    tab.get_by_role("button", name="Copy for my agent").click()
    tab.get_by_text("Not copied: the text is selected, copy it from here.").wait_for()
    assert tab.locator(".ask pre").is_visible()
    selected = tab.evaluate("getSelection().toString()")
    assert selected.split() == tab.locator(".ask pre").text_content().split()


def test_the_text_opens_without_widening_a_narrow_page(opened: Any) -> None:
    tab = opened("#history", viewport={"width": 390, "height": 800})
    tab.get_by_text("See the text").click()
    assert tab.locator(".ask pre").is_visible()
    assert tab.evaluate("document.documentElement.scrollWidth") <= 390


@pytest.mark.parametrize("script", [True, False])
def test_paper_leaves_the_text_out(opened: Any, script: bool) -> None:
    tab = opened("#history", java_script_enabled=script)
    assert tab.locator(".ask").is_visible()
    tab.emulate_media(media="print")
    assert tab.locator(".flow .fact").is_visible()
    assert not tab.locator(".ask").is_visible()


def test_without_the_script_the_text_is_there_and_the_button_is_not(opened: Any) -> None:
    tab = opened("#history", java_script_enabled=False)
    assert not tab.locator(".copy").is_visible()
    tab.get_by_text("See the text").click()
    assert tab.locator(".ask pre").is_visible()


def test_live_an_open_text_stays_open_and_copied_is_said_of_the_text_copied(served: Any) -> None:
    one = served("#history", page=_live(1))
    one.tab.evaluate(CLIPBOARD)
    one.tab.get_by_text("See the text").click()
    button = one.tab.get_by_role("button", name="Copy for my agent")
    did = one.tab.locator(".copy.did")
    # Pressed a second before the answer comes: it is still said as the page changes.
    one.tab.clock.run_for(4500)
    button.click()
    one.tab.wait_for_function(SAID)
    one.page = serving.later(_live(1))
    one.wait(1)
    assert did.count() == 1
    one.wait(3.5)
    button.click()
    one.tab.wait_for_function(SAID)
    one.page = serving.later(_live(1, 2), 2)
    one.wait(1)
    one.tab.get_by_text("pull/2").first.wait_for()  # the answer waits for the button to end its movement
    assert one.tab.locator(".ask pre").is_visible()
    assert did.count() == 0 and one.tab.locator(".copied").text_content() == ""


def test_live_the_failure_stays_until_the_text_changes(served: Any) -> None:
    one = served("#history", page=_live(1))
    one.tab.evaluate("Object.defineProperty(navigator, 'clipboard', { value: undefined })")
    one.tab.get_by_role("button", name="Copy for my agent").click()
    said = one.tab.get_by_text("Not copied: the text is selected, copy it from here.")
    said.wait_for()
    one.read(_live(1))
    assert said.is_visible() and said.bounding_box()["width"] > 100
    one.read(_live(1, 2), 2)
    assert said.count() == 0
