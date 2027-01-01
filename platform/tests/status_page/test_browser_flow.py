"""The cells of the runs as they are painted, in a real browser."""

from datetime import date, datetime
from typing import Any

import page_builders as build
import pytest

from napkinstack.status_page.model import Flow, Page, Repeated, Verdict
from napkinstack.status_page.render import render

ANSWERS = (True, False, None)


def _page(runs: tuple[Repeated, ...]) -> Page:
    seen = Flow(
        "Now", date(2026, 12, 1), date(2026, 12, 14), True, (Verdict("repeated-checks", 3, runs, ()),)
    )
    acme = build.project(commit="abc", read_at=datetime(2026, 12, 10, 9, 0))
    return build.page(project=acme, flow=seen)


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
    tab.get_by_role("button", name="Copy for my agent").click()
    tab.get_by_text("Copied. Paste it to your agent.").wait_for()
    assert tab.evaluate("window.copied") == tab.locator(".ask pre").text_content()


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
